# Website Access Bot

A minimal tool that accepts a website URL, opens it in a real browser using Playwright, and returns only one result: **Accessed** or **Failed**.

## What it does
- Accepts one website URL.
- Opens the submitted website.
- Returns a simple access result and short reason if access fails.
- Does not save URLs, results, browsing history, page details, or reports.

## Technology
- Frontend: React + Vite
- Backend: Python + FastAPI
- Browser automation: Playwright (Chromium)

## Run locally

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal. The backend API is available at http://127.0.0.1:8000.

## API
- `POST /api/check-access` with JSON body `{ "website_url": "https://example.com" }`
- `GET /api/health`

Only public HTTP/HTTPS websites are accepted. Local/private network destinations are blocked. The bot checks website accessibility; it does not generate artificial search traffic.
