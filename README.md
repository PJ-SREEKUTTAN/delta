# DELTA: College Assistant
Intelligence Beyond Boundaries. Created by OG Studios, for Sree Rama Government Polytechnic College.

## Run (Windows PowerShell, inside the DELTA folder)
    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    pip install -r requirements.txt
    copy .env.example .env      # then add your Gemini key in notepad
    python -m uvicorn backend.main:app --reload
Open http://127.0.0.1:8000

Make yourself admin: sign up in the app, then run `python make_admin.py your@email.com` and reload.

College photo for the login page: save it as `frontend/assets/college.jpg`.

Tests: `pip install -r requirements-dev.txt` then `python -m pytest -q`

## Working
Login/signup, remember me, streaming Gemini chat (English, Malayalam, Manglish), stop, regenerate, copy,
saved chats (rename/delete), resources, admin entries, uploads, announcements, student list, dark mode.
Without a Gemini key, chat only returns matching admin entries.

## Placeholders
Google and Microsoft sign-in, password reset, chat file attachments.
The S4 to S6 syllabus cards link to the SITTTR Kerala homepage, not the exact syllabus. Replace them in Admin.

## Before putting it online
Use HTTPS, back up `data/delta.db`, and add email verification. Uploaded files are readable by anyone who has the link.
The session token is kept in browser storage.
