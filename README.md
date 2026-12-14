# Meridian Academy of Sciences — Demo Prototype

> **DEMO / PROTOTYPE NOTICE:** Meridian Academy of Sciences is a fictional academic coaching institution built to demonstrate a complete Django 5.2 + PostgreSQL web application. All faculty profiles, qualifications, 2024–2026 results, campus addresses, phone numbers, email addresses, and legal templates are illustrative demonstration data and must never be represented as real institutional facts.

---

## Tech Stack & Pinned Dependencies

- **Backend:** Python `3.14.10`, Django `5.2.20` (LTS), Django ORM, CSRF, Forms, Admin, Sitemaps.
- **Database:** PostgreSQL (`psycopg==3.3.10`, `psycopg-binary==3.3.10`, `dj-database-url==3.1.2`) configured via `.env` (`DATABASE_URL` or `DB_*`).
- **Hosting / Static:** `gunicorn==27.0.1` + `whitenoise==6.12.0` (`render.yaml` + `build.sh` ready for free Render + Neon hosting).
- **Frontend:** Exclusively semantic HTML5, custom CSS3 (`tokens.css`, `layout.css`, `components.css`, `pages.css`, `responsive.css`), and Vanilla JavaScript (zero frontend frameworks).
- **Assets & PDF:** `pillow==13.0.0` (image validation + WebP conversion), `reportlab==5.1.3` (2026 editorial prospectus PDF), `python-dotenv==1.2.4`.

All pinned package versions are recorded in `requirements.txt`.

---

## Local Setup & Running

1. **Create and activate virtual environment, install dependencies:**
   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```

2. **Configure environment variables:**
   Copy `.env.example` to `.env` and ensure PostgreSQL is running with:
   ```env
   DB_NAME=elite_academy_demo
   DB_USER=academy_user
   DB_PASSWORD=demo_pass_123
   DB_HOST=127.0.0.1
   DB_PORT=5432
   ```

3. **Apply migrations and seed demonstration data:**
   ```bash
   .venv/bin/python manage.py migrate
   .venv/bin/python manage.py seed_demo
   ```

   Running `seed_demo` is idempotent and populates:
   - 8 demonstration courses (`Foundation`, `Class 9–10`, `Class 11–12`, `JEE`, `Offline`/`Hybrid`)
   - 6 fictional faculty profiles with 4:5 (`640×800`) WebP portrait plates
   - 12 fictional 2024–2026 results across JEE Advanced, JEE Main, Board Results, and Olympiads
   - `SiteSettings` singleton
   - `static/docs/prospectus-2026.pdf` and `static/images/*`

4. **Start the local development server:**
   ```bash
   .venv/bin/python manage.py runserver 127.0.0.1:8000
   ```

---

## Local Demo Administrator Credentials (`DEBUG=True` Only)

When `DEBUG=True`, `seed_demo` creates a local administrator account for demonstration:

- **Admin URL:** `http://127.0.0.1:8000/admin/`
- **Username:** `admin`
- **Password:** `admin123`

**SECURITY WARNING:** `seed_demo` strictly refuses to create this account when `DEBUG=False`. Never use these credentials in staging or production; create a dedicated superuser with a strong password (`createsuperuser`) and configure `ADMIN_URL_PREFIX`, `SECRET_KEY`, `ALLOWED_HOSTS`, and HTTPS settings in `.env`.

For production `DatabaseCache` rate limiting (`config/settings/production.py`), also run:
```bash
.venv/bin/python manage.py createcachetable
```

---

## Free Cloud Deployment (Render + Neon PostgreSQL — \$0)

1. Create a free PostgreSQL database on [Neon](https://neon.tech/) (no credit card, no 30-day expiry) and copy its `DATABASE_URL`.
2. In [Render](https://render.com/), choose **New + → Blueprint** (or **Web Service**) and connect this GitHub repository (`render.yaml` configures `build.sh`, `gunicorn`, `whitenoise`, and `config.settings.production`).
3. Set the `DATABASE_URL` environment variable in Render to your Neon connection string and deploy.
4. Once deployed, create a secure production admin user from Render's shell (`python manage.py createsuperuser`); `seed_demo` never creates `admin`/`admin123` when `DEBUG=False`.

---

## Verification & Management Commands

- **Run full automated test suite (39 tests):**
  ```bash
  .venv/bin/python manage.py test -v 2
  ```
- **Run launch verification script:**
  ```bash
  .venv/bin/python scripts/verify_launch.py
  ```
- **Run Playwright Firefox E2E & responsive smoke suite (`requirements-dev.txt`):**
  ```bash
  .venv/bin/python scripts/browser_smoke.py
  ```
- **Retry eligible pending/failed Google Sheets syncs:**
  ```bash
  .venv/bin/python manage.py retry_failed_syncs
  ```

---

## Known Limitations & Scope Notes

- **Google Sheets Integration:** Operates in safe dry-run mode (`demo_skipped` + sanitized `LeadSyncLog` payload) when `GOOGLE_SHEETS_SPREADSHEET_ID` and `GOOGLE_SERVICE_ACCOUNT_JSON` are unset; connecting live spreadsheets requires adding an external Google API client transport.
- **Email Backend:** Uses Django's `console.EmailBackend` in `DEBUG=True` so no real external emails are sent during demo testing.
- **Legal Pages:** Privacy Policy, Terms & Conditions, Cookie Policy, and Refund Policy are structural demonstration templates marked `LEGAL REVIEW REQUIRED` and do not constitute legal certification.
- **Browser Automation / Lighthouse:** Playwright (`requirements-dev.txt`) with its Firefox binary is verified via `scripts/browser_smoke.py` across desktop (`1280×800`) and mobile (`390×844`) viewports; Chromium-based Lighthouse audits are deferred to a separate stage with Chrome/Chromium installed.
