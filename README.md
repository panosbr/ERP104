## Canonical Line

This is the canonical stable base for BIROS ERP.

- Version: 1.0.4
- Build: 2026.03.04-A

# BIROS ERP (demo) — Synology-ready

Ρυθμίσεις (Docker):
- Host port: **8501**
- Container port: **5000**
- `network_mode: bridge` (για να αποφύγουμε project-network issues)
- χωρίς `container_name` (για να αποφύγουμε συγκρούσεις)

Δεδομένα:
- Χρησιμοποιεί SQLite βάση στο **`/data/app.db`**
- Το `docker-compose.yml` κάνει χρησιμοποιεί **named Docker volume**: **`appdata_v11` -> `/data`**.
  - Σε κάθε νέο zip (μέχρι να πεις αλλιώς) αλλάζουμε το volume name για να ξεκινάς με **καθαρή βάση**.

Login:
- Η εφαρμογή ξεκινάει με login σελίδα: **/login**
- Default χρήστης (μόνο για αρχή): `super` / `Super@123456`
  - Μπορείς να το αλλάξεις με env: `INITIAL_SUPER_PASSWORD`

Ρόλοι (δικαιώματα):
- **super user**: πρόσβαση σε όλα
- **admin**: όλα **εκτός** από Ρυθμίσεις → Users
- **sales / delivery**: μόνο Μενού Πελατών

Άνοιγμα:
- http://<SYNOLOGY_IP>:8501
- ή http://<TAILSCALE_IP>:8501

## Ασφάλεια & Sessions

- Session timeout λόγω αδράνειας: default **60 λεπτά** (env: `SESSION_TIMEOUT_MINUTES`).
- Πολιτική κωδικού (για νέους/αλλαγές):
  - minimum μήκος: default **10** (env: `MIN_PASSWORD_LEN`, αλλά ποτέ κάτω από 10)
  - απαιτεί: **κεφαλαία + μικρά + αριθμούς + σύμβολο**
- Cookies: `HttpOnly`, `SameSite=Lax` (env: `SESSION_COOKIE_SAMESITE`).
  - Αν το τρέχεις πίσω από HTTPS reverse proxy μπορείς να βάλεις `SESSION_COOKIE_SECURE=1`.
- Αν δεν ορίσεις `FLASK_SECRET_KEY`, η εφαρμογή δημιουργεί νέο secret key σε κάθε start, ώστε να **ακυρώνονται** παλιά session cookies μετά από redeploy.

## Audit Log

Υπάρχει σελίδα **Ρυθμίσεις → Audit Log** (χρόνος σε **UTC**) με:
- φίλτρα (χρήστης, ενέργεια, OK/FAILED, ημερομηνίες, αναζήτηση)
- σελιδοποίηση
- export σε CSV (max 5000 γραμμές)
Καταγράφονται: login/logout, αποτυχημένα login, αλλαγές χρηστών, προσπάθειες πρόσβασης χωρίς δικαίωμα.


## Emergency admin reset (CLI)

Αν χάσεις πρόσβαση στο Authenticator (2FA) για κάποιον χρήστη, μπορείς να κάνεις **break‑glass recovery** από το terminal του container (Synology Container Manager).

✅ Δεν υπάρχει bypass / backdoor. Χρειάζεται πρόσβαση στο container.

### 1) Μπες στο container

```bash
docker ps
docker exec -it <container_name> sh
cd /app
```

### 2) Δες στοιχεία χρήστη (χωρίς αλλαγές)

```bash
python emergency_reset.py --email user@example.com --show
```

### 3) Reset 2FA (ο χρήστης θα αναγκαστεί να ξανακάνει setup)

```bash
python emergency_reset.py --email user@example.com --reset-2fa
```

### 4) Reset 2FA + νέο password

```bash
python emergency_reset.py --email user@example.com --reset-2fa --new-password 'NEOS_KODIKOS'
```

### Backup + Audit

- Πριν από κάθε αλλαγή, γίνεται **αυτόματο backup** της βάσης σε `<db_dir>/backups/` (UTC timestamp).
  - Αν θέλεις να το παρακάμψεις (δεν προτείνεται): `--skip-backup`
  - Αν θέλεις άλλο φάκελο: `--backup-dir /data/my_backups`
- Γράφεται **audit log** στη βάση στον πίνακα `emergency_audit` (δημιουργείται αν δεν υπάρχει).
  - Μπορείς να δηλώσεις “ποιος το έκανε” με `--actor 'το_όνομά_σου'` ή env `BIROS_ADMIN_ACTOR`.


## v37
- Νέο login 3 βημάτων: username → password → OTP.
- Βελτίωση εμφάνισης logo (login + sidebar).
