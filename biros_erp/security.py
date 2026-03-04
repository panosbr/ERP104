"""Security & password policy helpers.

Canonical refactor: move password policy/expiry logic out of app.py.
"""

from __future__ import annotations

import os
import secrets
import string
from datetime import datetime, timedelta


MIN_PASSWORD_LEN = max(10, int(os.environ.get("MIN_PASSWORD_LEN", "10")))
PASSWORD_MAX_AGE_DAYS = int(os.environ.get("PASSWORD_MAX_AGE_DAYS", "60"))  # 2 months ≈ 60 days


def is_password_expired(password_changed_at: str | None) -> bool:
    """Return True if password is older than PASSWORD_MAX_AGE_DAYS."""
    if not password_changed_at:
        return False
    try:
        last = datetime.fromisoformat(password_changed_at)
        return datetime.utcnow() - last > timedelta(days=PASSWORD_MAX_AGE_DAYS)
    except Exception:
        return False


def password_days_left(password_changed_at: str | None) -> int | None:
    """Days left until expiry (can be <=0). Returns None if unknown."""
    if not password_changed_at:
        return None
    try:
        last = datetime.fromisoformat(password_changed_at)
        delta = datetime.utcnow() - last
        days_used = int(delta.total_seconds() // 86400)
        return PASSWORD_MAX_AGE_DAYS - days_used
    except Exception:
        return None


def validate_password(pw: str) -> tuple[bool, str]:
    """Password policy:
    - min length MIN_PASSWORD_LEN
    - must include: lowercase, uppercase, digit, symbol

    Unicode-aware (π.χ. Ελληνικά κεφαλαία/μικρά μετράνε κανονικά).
    """
    if len(pw) < MIN_PASSWORD_LEN:
        return False, f"Ο κωδικός πρέπει να έχει τουλάχιστον {MIN_PASSWORD_LEN} χαρακτήρες."
    if not any(ch.islower() for ch in pw):
        return False, "Ο κωδικός πρέπει να περιέχει τουλάχιστον ένα μικρό γράμμα."
    if not any(ch.isupper() for ch in pw):
        return False, "Ο κωδικός πρέπει να περιέχει τουλάχιστον ένα κεφαλαίο γράμμα."
    if not any(ch.isdigit() for ch in pw):
        return False, "Ο κωδικός πρέπει να περιέχει τουλάχιστον έναν αριθμό."
    if not any(not ch.isalnum() for ch in pw):
        return False, "Ο κωδικός πρέπει να περιέχει τουλάχιστον ένα σύμβολο (π.χ. !@#)."
    return True, ""


def generate_temp_password(length: int = 14) -> str:
    """Generate a temporary password that passes validate_password()."""
    length = max(length, MIN_PASSWORD_LEN)
    lowers = string.ascii_lowercase
    uppers = string.ascii_uppercase
    digits = string.digits
    symbols = "!@#$%^&*()-_=+[]{};:,.?"

    chars = [
        secrets.choice(lowers),
        secrets.choice(uppers),
        secrets.choice(digits),
        secrets.choice(symbols),
    ]
    allset = lowers + uppers + digits + symbols
    while len(chars) < length:
        chars.append(secrets.choice(allset))

    for i in range(len(chars) - 1, 0, -1):
        j = secrets.randbelow(i + 1)
        chars[i], chars[j] = chars[j], chars[i]
    return "".join(chars)
