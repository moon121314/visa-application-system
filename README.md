# Visa Application System

Multi-tenant Django application for visa applications with an agency admin panel.

## Windows PowerShell setup

Run these commands from the repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Review `.env` before starting. `DJANGO_DEBUG=1` enables local HTTP development;
accepted true values are `true`, `1`, `yes`, and `on`. Process environment
variables take precedence over values loaded from `.env`. Use a strong, private
`DJANGO_SECRET_KEY` and set `DJANGO_DEBUG=0` in production.

Initialize the existing SQLite database and cache table:

```powershell
python manage.py migrate
python manage.py createcachetable
python manage.py init_local --optional
python manage.py createsuperuser
python manage.py runserver
```

`init_local` is idempotent: it creates the default agency, reference data, and
its default public link without deleting existing records. The application uses Django's SQLite database at `db.sqlite3` and Django's
`DatabaseCache` backend with the `django_cache_table` table. Do not delete or
reset the database as part of normal setup.

### OCR prerequisites on Windows

The Python packages `Pillow`, `pytesseract`, and `pdf2image` are installed by
`requirements.txt`. OCR also requires these external programs:

- Install Tesseract OCR and ensure it is available at the path configured in
  `visa_app/ocr.py` (`C:\Program Files\Tesseract-OCR\tesseract.exe`), or update
  that path for the local installation.
- Install the Windows build of Poppler and ensure the `POPPLER_PATH` in
  `visa_app/ocr.py` points to its `Library\bin` directory.

OCR business logic is unchanged by the development configuration fixes.

## Routes

- Public form: `/apply/default-agency/`
- Track application: `/apply/default-agency/track/`
- Admin login: `/admin-panel/login/`
- Dashboard: `/admin-panel/dashboard/`
- Django admin: `/admin/`

Keep `.env`, `.venv`, the SQLite database, and uploaded media out of version
control. Never commit secret keys, passwords, or SMS API credentials.
