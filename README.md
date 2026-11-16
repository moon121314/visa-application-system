# Visa Application System

Multi-tenant Django app for visa applications with an agency admin panel.

## Setup

    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    brew install tesseract poppler
    python3 manage.py migrate
    python3 manage.py createcachetable
    python3 manage.py createsuperuser
    python3 manage.py seed_all --optional
    python3 manage.py runserver

## Routes

- Public form     `/apply/default-agency/`
- Track           `/apply/default-agency/track/`
- Admin login     `/admin-panel/login/`
- Dashboard       `/admin-panel/dashboard/`
- Django admin    `/admin/`

## Reset DB

    rm db.sqlite3
    python3 manage.py migrate
    python3 manage.py createcachetable
    python3 manage.py createsuperuser
    python3 manage.py seed_all --optional

## Backup / Restore

    sqlite3 db.sqlite3 .dump > docs/projectdump.txt
    python3 manage.py dumpdata --indent 2 \
      -e contenttypes -e auth.Permission -e sessions \
      > docs/projectdump.json

Restore:

    rm db.sqlite3
    sqlite3 db.sqlite3 < docs/projectdump.txt
