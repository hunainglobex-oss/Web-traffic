# Web Traffic Campaign Manager

A zero-budget MVP for creating and managing website-promotion campaigns, tracking legitimate referral activity, and monitoring website performance. This project does not automate Google searches, manufacture search visits, or attempt to manipulate organic traffic metrics.

## MVP scope
- Campaign creation using a website URL, target visitor goal, campaign duration, and notes.
- Campaign listing and status management.
- Legitimate, clearly disclosed promotional placement records.
- Basic campaign reporting structure.
- Website/referral traffic measurement through approved analytics sources when configured.

## Technology
- Frontend: React + Vite
- Backend: Python + FastAPI
- Database: SQLite for local MVP
- Testing: Pytest and Playwright for permitted UI and website-functionality tests

## Development

### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
uvicorn app.main:app --reload
```
API docs: http://127.0.0.1:8000/docs

### Website automation API
- `POST /api/website-tests` with `{ "website_url": "https://your-site.example" }` to queue a read-only website check.
- `GET /api/website-tests` to list recent checks.
- `GET /api/website-tests/{id}` to view a check report.

The crawler checks up to 8 public pages on the submitted host, records HTTP status/title/internal links, and blocks local/private IP targets and off-site navigation. Run it only on websites you own or are authorized to test.

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Policy and measurement boundary
Google Search should not be automated to generate artificial visits or manipulate organic traffic. Search Console organic performance is not something this application can manufacture or guarantee. Any future traffic delivery should come from legitimate promotion to real audiences, with accurate source attribution.

## Status
Initial project scaffold.