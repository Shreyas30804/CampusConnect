# CampusConnect

A lightweight Flask + Supabase web app for discovering, hosting, and registering for campus events.

## Project Structure

```text
CampusConnect/
├── Backend/
│   ├── app.py              # Flask REST API & static frontend host
│   ├── requirements.txt    # Python runtime dependencies
│   ├── .env.example        # Environment variable template
│   ├── .env                # Local secrets (gitignored)
│   └── tests/
│       └── test_app.py     # Unit tests (mocked Supabase client)
├── frontend/
│   ├── index.html
│   └── assets/
│       ├── app.js          # Vanilla JS UI
│       └── styles.css      # Responsive styling
├── supabase/
│   └── migrations/
│       └── 001_initial_schema.sql
└── scripts/
    └── build_workflow_deck.py  # Generates CampusConnect_Workflow.pptx
```

## Setup

1. Copy the environment template and fill in your Supabase credentials:
   ```bash
   cp Backend/.env.example Backend/.env
   ```
   Set `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` (the `NEXT_PUBLIC_*` aliases are also supported). To enable writes when RLS restricts the publishable key, add `SUPABASE_SERVICE_ROLE_KEY`.

2. Apply the database schema (if starting from a fresh Supabase project):
   Run [supabase/migrations/001_initial_schema.sql](supabase/migrations/001_initial_schema.sql) in the Supabase SQL Editor. It creates `users`, `events`, and `registrations` with `ON DELETE CASCADE`, a unique `(event_id, user_id)` constraint, and an atomic `register_for_event` RPC function to prevent overbooking races.

3. Install dependencies in a virtual environment (skip if `Backend/.venv` is already prepared):
   ```bash
   python3 -m venv Backend/.venv
   Backend/.venv/bin/pip install -r Backend/requirements.txt
   ```

## Running the App

```bash
Backend/.venv/bin/python Backend/app.py
```

The app starts on `http://127.0.0.1:5001` (override with `PORT`). Set `FLASK_DEBUG=1` only for local development.

Health check:
```bash
curl http://127.0.0.1:5001/health
```

## API Endpoints

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/health` | Server, database, auth, and write-key status |
| `POST` | `/api/auth/signup` | Create a Supabase Auth account (`email`, `password`, `role`) |
| `POST` | `/api/auth/login` | Sign in and set `HttpOnly` session cookies |
| `POST` | `/api/auth/logout` | Sign out and clear session cookies |
| `GET` | `/api/auth/me` | Return the currently authenticated user |
| `GET` | `/api/users` | List users *(auth required)* |
| `GET` | `/api/events` | List events with derived status and attendees *(auth required)* |
| `POST` | `/api/events` | Create an event (`title`, `capacity`) *(organizer only)* |
| `PATCH` | `/api/events/<event_id>` | Update `title`, `capacity`, or `status` *(event owner only)* |
| `DELETE` | `/api/events/<event_id>` | Delete an event and its registrations *(event owner only)* |
| `POST` | `/api/events/<event_id>/register` | Register the signed-in user *(auth required)* |
| `DELETE` | `/api/events/<event_id>/register` | Cancel the signed-in user's registration *(auth required)* |
| `DELETE` | `/api/events/<event_id>/register/<user_id>` | Cancel a registration *(own registration only)* |
| `GET` | `/api/announcements` | List announcements across events you host or attend *(auth required)* |
| `GET` | `/api/events/<event_id>/announcements` | List an event's announcements *(organizer or registered attendee)* |
| `POST` | `/api/events/<event_id>/announcements` | Post an announcement (`message`) *(event owner only)* |
| `DELETE` | `/api/events/<event_id>/announcements/<id>` | Delete an announcement *(event owner only)* |
| `POST` / `DELETE` | `/api/events/<event_id>/save` | Bookmark or unbookmark an event *(auth required)* |
| `POST` / `DELETE` | `/api/events/<event_id>/waitlist` | Join or leave the waitlist for a full open event *(auth required)* |
| `GET` | `/api/events/<event_id>/calendar.ics` | Download an `.ics` calendar invite *(auth required)* |

## Running Tests

```bash
Backend/.venv/bin/python -m unittest discover -s Backend/tests -v
```

## Rebuilding the Workflow Deck

```bash
Backend/.venv/bin/python scripts/build_workflow_deck.py
```
Requires `python-pptx`, `pillow`, and `lxml` (already installed in `Backend/.venv`).

## Deployment (Render / Railway)

The repo includes [Procfile](Procfile), [render.yaml](render.yaml), and [.python-version](.python-version) configured for `gunicorn`.

1. **Push to GitHub:**
   ```bash
   cd /home/lenovo/CampusConnect
   git init
   git status   # verify Backend/.env and Backend/.venv are NOT staged
   git add .
   git commit -m "Initial CampusConnect deployment setup"
   git remote add origin <your-github-repo-url>
   git push -u origin main
   ```
2. **Deploy the web service:**
   - **Render:** Create a **Blueprint** from your repo (reads [render.yaml](render.yaml) automatically).
   - **Railway / Heroku:** Auto-detects [Procfile](Procfile) (`gunicorn --chdir Backend app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 60`).
3. **Set environment variables on your host:**
   - `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SERVICE_ROLE_KEY`
   - `FLASK_DEBUG=0`
   - `FLASK_COOKIE_SECURE=1` *(HTTPS cookies + HSTS)*
   - `SHOW_PUBLIC_EMAILS=0` *(masks other users' emails from non-organizers)*
   - `ORGANIZER_INVITE_CODE=<secret>` *(optional: restricts Organizer sign-ups)*
4. **Supabase production checklist:**
   - Ensure all three migrations in `supabase/migrations/` (`001`, `002`, `003`) have been run.
   - Verify **RLS is enabled** on `users`, `events`, `registrations`, `announcements`, `saved_events`, and `waitlist`.
   - Under **Authentication → URL Configuration**, set **Site URL** to your live HTTPS URL and enable **Confirm email**.
   - Remove or separate the seeded `demo.*` rows before opening to real students.
