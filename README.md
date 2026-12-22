# Visa Application Management System

A multi-tenant Django application for visa agencies to collect applications and documents, track application progress, manage requirements, and provide secure public application links.

## Local setup on Windows PowerShell

Run these commands from the repository root.

### 1. Create and activate the virtual environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation for the current user:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### 2. Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 3. Configure the environment

```powershell
Copy-Item .env.example .env
```

For local development, use a private key and settings similar to:

```dotenv
DJANGO_SECRET_KEY=replace-this-with-a-long-random-local-key
DJANGO_DEBUG=1
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
MAX_UPLOAD_SIZE_MB=5
IGL_API_KEY=
IGL_SENDER_ID=
```

`DJANGO_DEBUG` accepts `true`, `1`, `yes`, and `on` as true values. Process environment variables take precedence over `.env` values. Never commit `.env`, real secret keys, passwords, SMS credentials, or uploaded files.

### 4. Apply migrations and create the cache table

The project uses SQLite locally and Django's `DatabaseCache` backend.

```powershell
python manage.py migrate
python manage.py createcachetable
```

Do not delete, reset, or recreate `db.sqlite3` when preserving existing local data.

### 5. Initialize safe local data

This command is idempotent. It creates or updates local reference data, the default agency, and its public link without deleting existing records.

```powershell
python manage.py init_local --optional
```

The default local URLs are:

```text
http://127.0.0.1:8001/apply/default-agency/
http://127.0.0.1:8001/apply/default-agency/track/
```

### 6. Create an administrator and start the server

```powershell
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8001
```

Open:

- Homepage: http://127.0.0.1:8001/
- Staff login: http://127.0.0.1:8001/admin-panel/login/
- Staff dashboard: http://127.0.0.1:8001/admin-panel/dashboard/
- Django Admin: http://127.0.0.1:8001/admin/

## Main features

- Public visa application form with agency isolation.
- Meaningful agency URLs and secure token-based public links.
- Application tracking and status history.
- Applicant document uploads with extension, size, and magic-byte validation.
- Configurable global and agency document requirements.
- Agency, staff, client, and application management.
- QR codes and public-link previews.
- OTP verification through the configured SMS provider.
- Passport OCR assistance for supported images and PDFs.
- English and Bangla language switching.
- Responsive public and admin interfaces.

## OCR requirements for Windows

The Python packages `Pillow`, `pytesseract`, and `pdf2image` are installed from `requirements.txt`. OCR also requires two external programs:

1. Install Tesseract OCR: https://github.com/tesseract-ocr/tesseract
2. Install the Windows build of Poppler: https://github.com/oschwartz10612/poppler-windows

The current OCR module uses Windows paths configured in `visa_app/ocr.py`:

```text
C:\Program Files\Tesseract-OCR\tesseract.exe
<Poppler installation>\Library\bin
```

Update those paths for your machine before testing OCR. OCR is not available until both external dependencies are installed.

## Routes

### Public routes

| Route | Purpose |
| --- | --- |
| `/` | Welcome page |
| `/apply/<company_slug>/` | Agency application form |
| `/apply/<company_slug>/track/` | Agency application tracking |
| `/f/<token>/` | Token-based application form |
| `/f/<token>/track/` | Token-based tracking |
| `/lang/en/` | Switch to English |
| `/lang/bn/` | Switch to Bangla |

### Staff routes

| Route | Purpose |
| --- | --- |
| `/admin-panel/login/` | Staff login |
| `/admin-panel/dashboard/` | Agency dashboard |
| `/admin-panel/applications/` | Application management |
| `/admin-panel/clients/` | Client directory |
| `/admin-panel/companies/` | Root-admin company management |
| `/admin-panel/staff/` | Staff management |
| `/admin-panel/public-links/` | Public-link management |
| `/admin-panel/checklist/` | Document checklist management |
| `/admin-panel/frontend-settings/` | Applicant-facing settings |
| `/admin-panel/django-admin/` | Embedded Django Admin workspace |
| `/admin/` | Built-in Django Admin |

## Useful management commands

```powershell
python manage.py help
python manage.py init_local --optional
python manage.py ensure_company_links
python manage.py seed_global_checklists
python manage.py showmigrations
```

Review seed-command options before using any command that may modify existing data.

## Translations

The project includes Bengali translations. On a machine with GNU gettext installed:

```powershell
python manage.py makemessages -l bn
python manage.py compilemessages
```

Compiled `.mo` files are generated locally and are intentionally excluded from Git. Run `compilemessages` after changing translation files and before deployment.

## Validation

Run the standard checks from the activated virtual environment:

```powershell
python -m pip check
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py showmigrations
python manage.py test
```

The test suite covers models, views, public links, local setup, settings, and tenant-isolation behavior. External SMS, Tesseract, and Poppler functionality requires its credentials or system dependencies and should be reported as blocked when unavailable rather than bypassed.

## Project structure

```text
config/                 Django project configuration
visa_app/               Application code, models, views, forms, OCR, tests
visa_app/migrations/    Database migrations
visa_app/management/    Custom management commands
templates/              Public, staff, and Django Admin templates
static/                 CSS, JavaScript, images, and favicon
locale/                 Translation catalogs
scripts/                Development and diagnostic utilities
docs/                   Project documentation
manage.py               Django command-line entry point
requirements.txt        Python dependencies
.env.example            Safe environment-variable template
```

## Security notes

- Use a long random `DJANGO_SECRET_KEY` outside local development.
- Set `DJANGO_DEBUG=0` in production.
- Set production `DJANGO_ALLOWED_HOSTS` explicitly.
- Never expose `.env`, `db.sqlite3`, `media/`, API keys, OTPs, or passwords in Git.
- Keep uploaded documents behind authenticated, tenant-scoped download views.
- Use HTTPS for production, including the SMS provider integration.

## License

No license has been specified. Until a license is added, all rights are reserved.
