# Amikas Hostel Management

A database-backed hostel management website for 28 single rooms. It supports tenant admission and release, room availability, rent charges, terms acceptance, and M-Pesa STK Push payment prompts.

## Live website and server

The `docs/` directory is the public website source. It connects to the FastAPI server and PostgreSQL database configured by `render.yaml`.

Create the server and database on Render with this deploy link:

[Deploy Amikas Hostel server](https://render.com/deploy?repo=https://github.com/Bukeni/amikas-hostel)

When Render asks for `ADMIN_PASSWORD`, enter the initial admin password. The default admin username is `admin`. The server creates the primary admin account on first start.

## Run locally

Requirements: Python 3.9+.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn backend.app:app --reload --port 8000
```

Open `http://localhost:8000`. Sign in with username `admin` and the `ADMIN_PASSWORD` from `.env`.

## M-Pesa setup

Set `MPESA_CONSUMER_KEY`, `MPESA_CONSUMER_SECRET`, `MPESA_SHORTCODE`, `MPESA_PASSKEY`, and a public HTTPS `MPESA_CALLBACK_URL`. Use the Safaricom sandbox base URL while testing, then change `MPESA_BASE_URL` to the production endpoint.

The callback URL must be reachable from Safaricom. The server records callback results and marks the matching rent charge paid.

## Deployment

The included Dockerfile and Compose file provide a deployable container. Use a managed persistent disk or database for production. Before publishing:

- Set `ADMIN_PASSWORD` to the initial admin password and `SESSION_SECRET` to a strong random value.
- Set `DATABASE_URL` to a persistent PostgreSQL or SQLite file path.
- Configure M-Pesa credentials and a public HTTPS callback.
- Put the application behind HTTPS.
- Back up the database and monitor the service.

Admin accounts use 8-hour bearer sessions. The primary admin can add other administrators and change the primary password from the Admin settings tab.
