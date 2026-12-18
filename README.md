# Amikas Hostel Management

A database-backed hostel management website for 28 single rooms. It supports tenant admission and release, room availability, rent charges, terms acceptance, and M-Pesa STK Push payment prompts.

## Live static preview

The `docs/` directory is deployed to GitHub Pages by `.github/workflows/pages.yml`. It demonstrates the admin and tenant workflows in browser storage. Configure the `ADMIN_PASSWORD` GitHub Actions secret to activate the preview admin login.

The static preview is intentionally not a production authentication boundary. For production, deploy the FastAPI backend with a secure `ADMIN_PASSWORD` environment variable and persistent database.

## Run locally

Requirements: Python 3.9+.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn backend.app:app --reload --port 8000
```

Open `http://localhost:8000`. Sign in with the `ADMIN_PASSWORD` from `.env`.

## M-Pesa setup

Set `MPESA_CONSUMER_KEY`, `MPESA_CONSUMER_SECRET`, `MPESA_SHORTCODE`, `MPESA_PASSKEY`, and a public HTTPS `MPESA_CALLBACK_URL`. Use the Safaricom sandbox base URL while testing, then change `MPESA_BASE_URL` to the production endpoint.

The callback URL must be reachable from Safaricom. The server records callback results and marks the matching rent charge paid.

## Deployment

The included Dockerfile and Compose file provide a deployable container. Use a managed persistent disk or database for production. Before publishing:

- Replace `ADMIN_PASSWORD` and `SESSION_SECRET` with strong secrets.
- Set `DATABASE_URL` to a persistent PostgreSQL or SQLite file path.
- Configure M-Pesa credentials and a public HTTPS callback.
- Put the application behind HTTPS.
- Back up the database and monitor the service.

The current admin model uses one shared admin password and 8-hour bearer sessions. For multiple staff accounts or role-based access, add identity and authorization before production use.
