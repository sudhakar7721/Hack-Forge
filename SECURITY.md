# MAATRAM Student Lifecycle Platform — Production Security & Operations Guide

> **Honest Security Statement:** No application can be guaranteed 100% unhackable. This guide documents the defense-in-depth controls implemented in the repository and the **mandatory manual actions** required before deploying to production.

---

## 1. Mandatory Action: Git History Secret Remediation

An audit of the repository history detected previously committed credential artifacts (`Maatram_Login_Credentials.csv` and `Maatram_Login_Credentials.pdf`). Even though those files were deleted from the latest commit, **they remain recoverable in Git history** until rewritten.

1. **Rotate all passwords** for every account that appeared in those historical files immediately.
2. **Treat any secret ever stored in Git or `.env` as compromised** and generate new values for:
   - MySQL database passwords (`maatram_app`, `maatram_migrator`, `maatram_backup`)
   - `GITHUB_SESSION_SECRET` (`python -c "import secrets; print(secrets.token_urlsafe(48))"`)
   - `GITHUB_CLIENT_SECRET` (revoke & regenerate in GitHub Developer Settings)
   - `BACKUP_ENCRYPTION_KEY`
3. **Scrub Git history** (after coordinating with collaborators, using a clean backup mirror):
   ```bash
   pip install git-filter-repo
   git filter-repo --invert-paths \
     --path Maatram_Login_Credentials.csv \
     --path Maatram_Login_Credentials.pdf \
     --path-glob "*Credentials*"
   ```
   Then force-push only with team approval and rotate any cached forks/clones.
4. **Keep the repository private** unless you have completed a full history audit and secret scrub.

---

## 2. Production Environment Checklist (`backend/.env`)

- `ENVIRONMENT=production`
- `DATABASE_URL=mysql+pymysql://maatram_app:<STRONG_PASSWORD>@127.0.0.1:3306/maatram_student_lifecycle?charset=utf8mb4`
- `DB_SSL_CA=/path/to/ca.pem` (when MySQL is not local loopback)
- `GITHUB_SESSION_SECRET=<at least 32 random chars>`
- `CORS_ALLOWED_ORIGINS=https://your-real-domain.org`
- `PUBLIC_API_URL=https://your-real-domain.org`
- `ENABLE_API_DOCS=false`
- `TRUST_PROXY_HEADERS=true` (only behind trusted Nginx config in `deploy/nginx.conf.example`)
- `BACKUP_ENCRYPTION_KEY=<strong random passphrase>` (install `cryptography` in production venv)
- Configure a real SMS gateway before enabling self-service phone OTP password resets in production.
- Add multi-factor authentication (TOTP/WebAuthn) for `admin` accounts before public production launch.
- Run Uvicorn/Gunicorn as a **non-root user** bound to `127.0.0.1:8000` (never `--reload`, never `0.0.0.0`).
- Block external TCP port `3306` (MySQL) and `8000` (FastAPI) at the cloud/host firewall; expose only `80` (redirect) and `443` (HTTPS).

---

## 3. Reverse Engineering Exposure Reality (React + Vite)

Frontend JavaScript delivered to the browser **can always be inspected** by users and cannot be made impossible to reverse engineer. Therefore:
- All secrets, DB credentials, signing keys, and authorization logic live exclusively on the FastAPI backend.
- Production Vite builds disable public source maps (`build.sourcemap: false`) and strip `console.*` / `debugger` statements (`esbuild.drop`).
- Never rely on hidden buttons, hidden routes, or client-side role checks as security controls.

---

## 4. Backup, Encryption & Disaster Recovery Runbook

1. Application-level JSON backups created via `POST /api/admin/system/backups`:
   - Redact `users.hashed_password` and `user_session_records.token_hash` so credential hashes are never stored in plaintext JSON.
   - Are Fernet-encrypted (`.json.enc`) when `BACKUP_ENCRYPTION_KEY` is configured and `cryptography` is installed.
   - Are written with restrictive permissions (`0600`) inside gitignored `backend/backups/`.
   - **Important:** Because password hashes are redacted from JSON backups, pair them with encrypted **MySQL native backups (`mysqldump`)** stored off-host for full disaster recovery.
2. Example encrypted off-host MySQL backup (run as `maatram_backup`):
   ```bash
   mysqldump --single-transaction --routines --triggers -u maatram_backup -p maatram_student_lifecycle \
     | gzip \
     | openssl enc -aes-256-cbc -pbkdf2 -salt -out /secure-offhost/maatram_$(date +%F).sql.gz.enc
   ```
3. **Retention & Ransomware Resilience:**
   - Retain daily backups for 30 days and monthly snapshots for 12 months in immutable/versioned off-host storage (e.g., S3 Object Lock or separate account).
   - **Test restoration quarterly** into an isolated staging database and verify row counts, logins, and document downloads before claiming recovery readiness.

---

## 5. Privacy & Data Minimization Policy (Guidance)

- Collect only personal fields required for scholarship, mentorship, and alumni operations.
- Parent contact details, addresses, resumes, certificates, and verification comments must remain accessible only to the record owner and authorized roles.
- Use `POST /api/data-corrections` for audited student/alumni record correction requests.
- Establish retention periods (e.g., archive/anonymize inactive non-converted applicant records after the organization's policy window) and obtain legal review for applicable local data protection laws (e.g., India's DPDP Act).

---

## 6. Known Limitations / Remaining Recommended Hardening

- **Multi-worker rate limiting & OTP store:** Current rate limiter, login throttle, and OTP store are in-memory per process. For multi-worker or multi-instance production deployments, migrate them to Redis or database-backed storage.
- **Malware scanning:** Uploads validate extensions, MIME types, sizes, and magic bytes. For high-risk deployments, integrate ClamAV (`clamd`) scanning on uploaded files.
- **MFA for privileged accounts:** Add TOTP (RFC 6238) MFA for `admin` and `core` accounts.
- **Dependency vulnerability scanning:** Run `pip-audit` (Python) and `npm audit` (frontend) in CI/CD before each release.
- **HttpOnly session cookie migration:** The frontend currently stores the revokable bearer token in `localStorage` for SPA compatibility; migrating to `HttpOnly; Secure; SameSite=Lax` cookies with CSRF tokens is recommended as a next-phase hardening step to further reduce XSS token-theft impact.
