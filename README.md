# NovaTrade

A simple Flask app with auth, user dashboard, investments (daily accrual on visits), admin panel, withdrawals moderation, KYC uploads, complaints, and markets page with a large chart.

## Quick start
- Build: `pip install -r requirements.txt`
- Start: `gunicorn run:app` (Render), or `flask run` locally
- Set environment from `.env.example`

## Structure
- `app/` Flask app with blueprints: `core`, `auth`, `admin`
- `templates/` pages
- `static/` CSS + images
- `run.py` WSGI entry
