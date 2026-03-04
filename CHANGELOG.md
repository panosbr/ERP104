# BIROS ERP — Changelog

## 1.0.2 (Build 2026.03.03-C) — Refactor Step 2
- Moved password policy + expiry helpers into `biros_erp/security.py`.
- Moved audit logging helpers into `biros_erp/audit.py`.
- Top-left brand now shows version dynamically and the BIROS logo links to Home.
- No functional changes intended (pure refactor + UI polish).

## 1.0.1 (Build 2026.03.03-B) — Refactor Step 1
- Moved DB bootstrap + lightweight migrations into `biros_erp/db.py`.
- `app.py` now uses shared DB helpers via `register_db(app)`.
- No functional changes intended (pure refactor).

## 1.0.0 (Build 2026.03.03-A) — Canonical Stable Base
- Established canonical line and semantic versioning.
- Added full Backlog module (status, priority, target version).
- Retained existing stable functionality (customers, settings, security, audit log, 3-step login).

## 1.0.3 (2026.03.03-D)
- Fix: version display no longer shows vv42; APP_VERSION env is normalized.
- Fix: handle missing templates with a friendly error page (prevents generic 500).
- Fix: docker-compose no longer hardcodes APP_VERSION=v42.
