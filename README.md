# Visa Application Management System

Multi-tenant Django application for visa applications with an agency admin panel.

Applicants can submit and track applications, while agency staff manage documents, requirements, and workflows. The project includes passport OCR assistance and OTP verification.

**Stack:** Python, Django 5.2, SQLite (local), HTML, CSS, JavaScript, Tesseract OCR and Poppler.

**Jump to:** [Features](#features) | [Technology stack](#technology-stack) | [Windows setup](#windows-powershell-setup) | [Installation](#installation) | [Project structure](#project-structure)

## Demo

A blank visa application form running locally:

![Visa application form](docs/visa-application-demo.png)

## Local validation

On Windows, using an existing virtual environment, `python manage.py check` reported no issues and `python manage.py test visa_app.tests.test_local_setup` passed 2 tests. A fresh install, the full test suite, OCR and external services were not verified in this check.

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
A Django-powered visa application platform designed to simplify visa application processing, document collection, applicant tracking, and agency administration.

The system provides a public application interface, agency management tools, configurable document checklists, application tracking, passport OCR assistance, OTP verification, and shareable application links.

---

## Overview

- Public form: `/apply/default-agency/`
- Track application: `/apply/default-agency/track/`
- Admin login: `/admin-panel/login/`
- Dashboard: `/admin-panel/dashboard/`
- Django admin: `/admin/`

Keep `.env`, `.venv`, the SQLite database, and uploaded media out of version
control. Never commit secret keys, passwords, or SMS API credentials.
The Visa Application Management System is designed to help visa agencies manage their application workflow through a centralized web application.

Applicants can submit visa applications and supporting documents, while authorized staff can manage applications, agencies, staff accounts, document requirements, and application workflows from an administrative dashboard.

## Features

### Applicant Portal

- Online visa application forms
- Dynamic visa types and document requirements
- Passport information entry and OCR-assisted data extraction
- Applicant document uploads
- OTP verification workflow
- Application confirmation
- Application tracking

### Administration

- Administrative dashboard
- Application management and status tracking
- Application detail views
- Printable application records
- Document download functionality
- Applicant and client management
- Company and agency management
- Staff management
- Company activation, suspension, and archiving workflows

### Document Management

- Configurable document checklists
- Country-specific requirements
- Agency-specific requirements
- Global document requirements
- Applicant profile-based requirements
- Document visibility and requirement management

### Public Application Links

- Shareable application links
- QR code generation
- Public application link management
- Application tracking through public links
- Link preview functionality

### Additional Features

- Bengali language support
- Frontend customization
- OCR-assisted passport processing
- Responsive user interfaces
- Django administrative interface

---

## Technology Stack

| Technology | Purpose |
| --- | --- |
| Python | Backend programming |
| Django 5.2 | Web framework |
| SQLite | Local development database |
| HTML, CSS, JavaScript | Frontend |
| Pillow | Image processing |
| Tesseract OCR | Optical character recognition |
| pytesseract | Python OCR integration |
| Poppler | PDF processing support |
| pdf2image | PDF-to-image conversion |
| Requests | HTTP requests |
| django-ratelimit | Request rate-limiting integration |
| WhiteNoise | Static file serving |
| Gunicorn | WSGI application server |
| dj-database-url | Database URL configuration |
| qrcode | QR code generation |
| python-dotenv | Environment configuration |

---

## Project Structure

```text
visa-application-system/
├── config/                     # Django project configuration
├── visa_app/                    # Main application
│   ├── management/
│   │   └── commands/             # Custom management commands
│   ├── migrations/               # Database migrations
│   ├── tests/                    # Application tests
│   ├── models.py
│   ├── views.py
│   ├── forms.py
│   ├── urls.py
│   └── ocr.py
├── templates/
│   ├── visa_app/                 # Applicant-facing pages
│   └── admin_panel/               # Administration interface
├── static/
│   ├── css/
│   ├── js/
│   └── images/
├── scripts/                        # Development and maintenance utilities
├── locale/                         # Translation files
├── docs/                            # Documentation
├── media/                            # Uploaded files (local)
├── manage.py
├── requirements.txt
├── .env.example
└── README.md
```

---

## Getting Started

### Prerequisites

Install the following before running the project:

- Python
- pip
- Git
- Tesseract OCR
- Poppler

OCR functionality requires Tesseract and Poppler to be installed and available to the operating system.

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/moon121314/visa-application-system.git
cd visa-application-system
```

### 2. Create a virtual environment

#### Windows (PowerShell)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

#### Linux / macOS

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Python dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a local `.env` file using the example configuration.

#### Windows Environment Setup

```powershell
Copy-Item .env.example .env
```

#### Linux / macOS Environment Setup

```bash
cp .env.example .env
```

Review the `.env` file and adjust the configuration for your environment.

### 5. Initialize the database

```bash
python manage.py migrate
```

### 6. Create an administrator account

```bash
python manage.py createsuperuser
```

### 7. Run the development server

```bash
python manage.py runserver
```

Open the application in your browser:

<http://127.0.0.1:8000/>

---

## Environment Configuration

The application uses environment variables for configuration.

Example `.env`:

```dotenv
DJANGO_SECRET_KEY=replace-me-with-a-long-random-string
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
MAX_UPLOAD_SIZE_MB=5
```

| Variable | Description |
| --- | --- |
| `DJANGO_SECRET_KEY` | Django application secret key |
| `DJANGO_DEBUG` | Enables or disables debug mode |
| `DJANGO_ALLOWED_HOSTS` | Allowed hostnames |
| `MAX_UPLOAD_SIZE_MB` | Upload size limit in megabytes |

Use environment-specific configuration for development, testing, and deployment.

---

## OCR Requirements

Passport OCR processing requires external system dependencies in addition to Python packages.

### Tesseract OCR

Install Tesseract OCR and ensure the executable is accessible from your system PATH.

### Poppler

Install Poppler utilities required for PDF processing and ensure they are accessible to the application.

The Python packages `pytesseract`, `Pillow`, and `pdf2image` provide integration with these tools.

---

## Application Routes

### Public Pages

| Route | Description |
| --- | --- |
| `/` | Welcome page |
| `/apply/<company_slug>/` | Visa application form |
| `/apply/<company_slug>/track/` | Application tracking |
| `/f/<token>/` | Application through a public link |
| `/f/<token>/track/` | Tracking through a public link |

### Administrative Routes

| Route | Description |
| --- | --- |
| `/admin-panel/login/` | Staff login |
| `/admin-panel/dashboard/` | Administrative dashboard |
| `/admin-panel/applications/` | Application management |
| `/admin-panel/companies/` | Company management |
| `/admin-panel/staff/` | Staff management |
| `/admin-panel/public-links/` | Public link management |
| `/admin-panel/checklist/` | Document checklist management |
| `/admin-panel/frontend-settings/` | Frontend customization |
| `/admin/` | Django admin |

---

## Management Commands

The application provides custom Django management commands.

| Command | Purpose |
| --- | --- |
| `ensure_company_links` | Ensure company-related links are available |
| `seed_all` | Initialize application data using the project seed workflow |
| `seed_demo` | Initialize demonstration data |
| `seed_global_checklists` | Populate global document checklist data |
| `seed_requirements` | Populate document requirements |

To view available commands:

```bash
python manage.py help
```

To inspect the options of a specific command:

```bash
python manage.py help seed_all
```

Review seed command options before running them, particularly options that reset or overwrite existing data.

---

## Testing

Run the Django test suite:

```bash
python manage.py test
```

Run Django's system checks:

```bash
python manage.py check
```

The test suite includes coverage for:

- Application models
- Application views
- Public links
- Tenant isolation

---

## Translation

The project includes Bengali translation support.

Extract translatable messages:

```bash
python manage.py makemessages -l bn
```

Compile translations:

```bash
python manage.py compilemessages
```

---

## Development Utilities

Additional development utilities are available inside `scripts/`.

These scripts support diagnostic checks, document requirement maintenance, and optional browser testing.

Review individual scripts before executing them.

---

## Database

The local development environment uses SQLite.

Apply migrations:

```bash
python manage.py migrate
```

Check migration status:

```bash
python manage.py showmigrations
```

Back up your database before performing database maintenance or running commands that modify existing data.

---

## Contributing

Contributions, improvements, bug reports, and feature suggestions are welcome.

For changes:

1. Create a branch for your work.
2. Keep changes focused.
3. Test your changes.
4. Review the resulting diff.
5. Submit a pull request.

---

## License

No license has been specified yet. All rights reserved by default until a license is added to this repository.
