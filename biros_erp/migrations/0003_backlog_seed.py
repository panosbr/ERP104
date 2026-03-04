from __future__ import annotations

from datetime import datetime

BACKLOG_SEED = [
    ("Customers: πλήρες CRUD + DB model", "Πίνακας customers, φόρμες, λίστα, αναζήτηση, εκτύπωση. Στόχος: 1.1.x", "Planned", "High", "1.1"),
    ("Inventory module", "Αποθήκη/είδη, κινήσεις, ελάχιστα όρια. Στόχος: 1.2.x", "Planned", "High", "1.2"),
    ("Order management", "Παραγγελίες, κατάσταση, εκτυπώσεις. Στόχος: 1.2.x", "Planned", "High", "1.2"),
    ("RBAC granular permissions", "Πιο λεπτομερής έλεγχος δικαιωμάτων ανά module/ενέργεια.", "Planned", "Medium", "1.2"),
    ("Production logging config", "Rotating logs, level via env, request id.", "Planned", "Medium", "1.1"),
    ("Backup automation", "Αυτόματο backup του /data/app.db και retention.", "Planned", "Medium", "1.1"),
    ("Remove legacy ensure_* schema fallback", "Αφαίρεση legacy ALTER/ensure όταν σταθεροποιηθεί το migration system.", "Planned", "Low", "1.2"),
    ("Unit tests base setup", "pytest smoke tests για auth, db, migrations.", "Planned", "Low", "1.2"),
]


def apply(conn) -> None:
    # backlog_items table is created by backlog module; create here too for deterministic installs
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS backlog_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Planned',
            priority TEXT NOT NULL DEFAULT 'Medium',
            target_version TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            created_by TEXT NOT NULL DEFAULT '',
            updated_by TEXT NOT NULL DEFAULT ''
        )
        """
    )

    existing = {r[0] for r in conn.execute("SELECT title FROM backlog_items").fetchall()}
    now = datetime.utcnow().isoformat(timespec="seconds")
    for title, desc, status, priority, target_version in BACKLOG_SEED:
        if title in existing:
            continue
        conn.execute(
            """
            INSERT INTO backlog_items (title, description, status, priority, target_version, created_at, updated_at, created_by, updated_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'system', 'system')
            """,
            (title, desc, status, priority, target_version, now, now),
        )
