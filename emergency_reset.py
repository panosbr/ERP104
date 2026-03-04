#!/usr/bin/env python3
"""
Emergency admin reset (CLI) for BIROS ERP.

Break-glass recovery tool when you (the admin) have access to the container/NAS
but a user cannot complete 2FA (lost phone, etc.).

✅ It DOES NOT bypass authentication.
It can only:
- reset 2FA fields in the DB (totp_enabled=0, totp_secret=NULL)
- set a new password hash

Safety features:
- Automatic DB backup BEFORE any write (unless --skip-backup)
- Audit log entry stored in the DB table 'emergency_audit' (created if missing)

Default DB path: /data/app.db  (same as the running app)
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import os
import shutil
import sqlite3
import sys
from typing import Optional, Tuple, Dict, Any

from werkzeug.security import generate_password_hash


def _utc_now_iso() -> str:
    return _dt.datetime.now(tz=_dt.timezone.utc).replace(microsecond=0).isoformat()


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _ensure_audit_table(cur: sqlite3.Cursor) -> None:
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS emergency_audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts_utc TEXT NOT NULL,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            target_user_id INTEGER,
            target_username TEXT,
            target_email TEXT,
            details TEXT
        )
        """
    )


def _write_audit(
    cur: sqlite3.Cursor,
    *,
    actor: str,
    action: str,
    target_user_id: int,
    target_username: str,
    target_email: str,
    details: str,
) -> None:
    _ensure_audit_table(cur)
    cur.execute(
        """
        INSERT INTO emergency_audit (ts_utc, actor, action, target_user_id, target_username, target_email, details)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (_utc_now_iso(), actor, action, target_user_id, target_username, target_email, details),
    )


def _backup_db(db_path: str, backup_dir: Optional[str], keep_last: int) -> Tuple[str, str]:
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"DB file not found: {db_path}")

    if keep_last < 1:
        raise ValueError("--keep-backups must be >= 1")

    if backup_dir is None:
        backup_dir = os.path.join(os.path.dirname(db_path) or ".", "backups")
    os.makedirs(backup_dir, exist_ok=True)

    ts = _dt.datetime.now(tz=_dt.timezone.utc).strftime("%Y%m%d_%H%M%S")
    base_name = os.path.basename(db_path)
    backup_path = os.path.join(backup_dir, f"{base_name}.{ts}.bak")
    shutil.copy2(db_path, backup_path)
    backup_sha = _sha256_file(backup_path)

    # Retention: keep only the most recent N backups for this DB file
    try:
        prefix = f"{base_name}."
        backups = []
        for fn in os.listdir(backup_dir):
            if fn.startswith(prefix) and fn.endswith(".bak"):
                full = os.path.join(backup_dir, fn)
                try:
                    mtime = os.path.getmtime(full)
                except OSError:
                    mtime = 0
                backups.append((mtime, full))
        backups.sort(reverse=True)  # newest first
        for _, old_path in backups[keep_last:]:
            try:
                os.remove(old_path)
            except OSError:
                pass
    except Exception:
        # Never block recovery due to retention cleanup problems
        pass

    return backup_path, backup_sha



def get_user(cur: sqlite3.Cursor, *, email: Optional[str], username: Optional[str]):
    if email:
        cur.execute(
            "SELECT id, username, email, user_type, totp_enabled, totp_secret FROM users WHERE email = ? COLLATE NOCASE",
            (email,),
        )
        row = cur.fetchone()
        if row:
            return row
    if username:
        cur.execute(
            "SELECT id, username, email, user_type, totp_enabled, totp_secret FROM users WHERE username = ? COLLATE NOCASE",
            (username,),
        )
        return cur.fetchone()
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="Emergency admin reset for BIROS ERP")
    ap.add_argument("--db", default="/data/app.db", help="SQLite DB path (default: /data/app.db)")
    ap.add_argument("--email", help="Find user by email (users.email)")
    ap.add_argument("--username", help="Find user by username (users.username)")
    ap.add_argument("--reset-2fa", action="store_true", help="Disable 2FA for the user (clears totp_secret, totp_enabled=0)")
    ap.add_argument("--new-password", help="Set a new password for the user")
    ap.add_argument("--show", action="store_true", help="Only show user info, do not change anything")

    ap.add_argument("--skip-backup", action="store_true", help="Skip DB backup before writing (NOT recommended)")
    ap.add_argument("--backup-dir", default=None, help="Backup directory (default: <db_dir>/backups)")
    ap.add_argument("--keep-backups", type=int, default=30, help="How many DB backups to keep (default: 30)")
    ap.add_argument("--actor", default=os.environ.get("BIROS_ADMIN_ACTOR") or os.environ.get("USER") or "cli-admin", help="Audit actor name (default: env BIROS_ADMIN_ACTOR/USER or 'cli-admin')")

    args = ap.parse_args()

    if not args.email and not args.username:
        ap.error("You must provide --email or --username")

    if not (args.show or args.reset_2fa or args.new_password):
        ap.error("Nothing to do. Use --show, and/or --reset-2fa, and/or --new-password")

    # Open DB
    try:
        db = sqlite3.connect(args.db)
    except Exception as e:
        print(f"[ERROR] Cannot open DB at {args.db}: {e}", file=sys.stderr)
        return 2

    db.row_factory = sqlite3.Row
    cur = db.cursor()

    # Basic sanity check
    try:
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users'")
        if not cur.fetchone():
            print("[ERROR] Table 'users' not found in DB. Is this the right database?", file=sys.stderr)
            return 2
    except Exception as e:
        print(f"[ERROR] DB check failed: {e}", file=sys.stderr)
        return 2

    user = get_user(cur, email=args.email, username=args.username)
    if not user:
        print("[ERROR] User not found.", file=sys.stderr)
        return 1

    uid = int(user["id"])
    uname = str(user["username"] or "")
    uemail = str(user["email"] or "")
    print("User found:")
    print(f"  id           : {uid}")
    print(f"  username     : {uname}")
    print(f"  email        : {uemail}")
    print(f"  user_type    : {user['user_type']}")
    print(f"  totp_enabled : {user['totp_enabled']}")
    print(f"  has_totp_secret : {bool(user['totp_secret'])}")

    if args.show:
        db.close()
        return 0

    # Prepare updates
    updates = []
    params = []
    actions = []

    if args.reset_2fa:
        updates.append("totp_enabled = 0")
        updates.append("totp_secret = NULL")
        actions.append("reset_2fa")

    if args.new_password:
        updates.append("password_hash = ?")
        params.append(generate_password_hash(args.new_password))
        actions.append("set_password")

    if not updates:
        db.close()
        print("[ERROR] No updates requested.", file=sys.stderr)
        return 2

    # Backup BEFORE any write (copy the DB file on disk)
    backup_path = None
    backup_sha = None
    if not args.skip_backup:
        try:
            # Close connection first to reduce chances of copying a partially-written file
            db.close()
            backup_path, backup_sha = _backup_db(args.db, args.backup_dir, args.keep_backups)
            # Reopen after backup
            db = sqlite3.connect(args.db)
            db.row_factory = sqlite3.Row
            cur = db.cursor()
        except Exception as e:
            print(f"[ERROR] Backup failed: {e}", file=sys.stderr)
            return 2

    # Apply updates + write audit (single transaction)
    params.append(uid)
    sql = f"UPDATE users SET {', '.join(updates)} WHERE id = ?"

    details_parts = []
    if backup_path:
        details_parts.append(f"backup={backup_path}")
        details_parts.append(f"backup_sha256={backup_sha}")
    if args.reset_2fa:
        details_parts.append("totp_enabled=0")
        details_parts.append("totp_secret=NULL")
    if args.new_password:
        details_parts.append("password_hash=UPDATED")

    try:
        cur.execute("BEGIN")
        cur.execute(sql, tuple(params))
        _write_audit(
            cur,
            actor=str(args.actor),
            action="+".join(actions),
            target_user_id=uid,
            target_username=uname,
            target_email=uemail,
            details=";".join(details_parts),
        )
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"[ERROR] Update failed: {e}", file=sys.stderr)
        return 2
    finally:
        db.close()

    print("\n✅ Done.")
    if backup_path:
        print(f"- DB backup: {backup_path}")
        print(f"  sha256: {backup_sha}")
    if args.reset_2fa:
        print("- 2FA has been reset (disabled + secret cleared).")
        print("  On next login, the app will force the user to setup 2FA again (mandatory policy).")
    if args.new_password:
        print("- Password has been changed.")
    print("- Audit log: written to DB table 'emergency_audit'.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
