---
title: Web Traffic Website Checker
emoji: 🔎
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# Google Search Website Checker

Submit a website URL. The backend uses Google's Search grounding through the Gemini API to look for a result from the exact domain, then opens the matching result in Chromium. The UI returns only one of three outcomes: **Found & Opened**, **Found but Failed to Open**, or **Not Found**. No search history, test reports, or database records are stored.

## Configure Google Search
1. Create an API key in Google AI Studio.
2. Set `GEMINI_API_KEY` in the backend environment. Never put this key in frontend code or commit a real key to GitHub.
3. Optionally set `GEMINI_MODEL` (default: `gemini-2.5-flash`).

This uses Google's supported Search grounding interface, not automated scraping of Google Search result pages. Search grounding may not provide a complete or exhaustive index check; a missing match means no exact-domain result was returned for that query, not proof that Google has never indexed the site.

## Run locally

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
# Set GEMINI_API_KEY in your shell or backend environment
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

Open the local Vite address shown in the terminal. Backend API: http://127.0.0.1:8000.

## API
- `POST /api/check-access` with JSON body `{ "website_url": "https://example.com" }`
- `GET /api/health`

Only public HTTP/HTTPS websites are accepted. Local/private network destinations are blocked. This is a search-visibility checker, not a traffic generator.
