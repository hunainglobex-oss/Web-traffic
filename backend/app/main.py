from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
from pathlib import Path
import asyncio
import json
import sqlite3
from typing import Literal
from uuid import uuid4

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, HttpUrl

from .automation import run_website_check

DB_PATH = Path(__file__).resolve().parent.parent / "webtraffic.db"

def connect_db():
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    return db

@asynccontextmanager
async def lifespan(app: FastAPI):
    with connect_db() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS campaigns (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, website_url TEXT NOT NULL,
            target_visitors INTEGER NOT NULL, start_date TEXT, end_date TEXT,
            status TEXT NOT NULL, created_at TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS test_runs (
            id TEXT PRIMARY KEY, website_url TEXT NOT NULL, status TEXT NOT NULL,
            result_json TEXT, error TEXT, created_at TEXT NOT NULL, completed_at TEXT)""")
    yield

app = FastAPI(title="Web Traffic Campaign API", version="0.2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

class CampaignCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    website_url: HttpUrl
    target_visitors: int = Field(gt=0, le=1_000_000)
    start_date: date | None = None
    end_date: date | None = None

class CampaignStatusUpdate(BaseModel):
    status: Literal["draft", "active", "paused", "completed"]

class WebsiteTestCreate(BaseModel):
    website_url: HttpUrl

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "web-traffic-api"}

@app.get("/api/campaigns")
def list_campaigns():
    with connect_db() as db:
        rows = db.execute("SELECT * FROM campaigns ORDER BY created_at DESC").fetchall()
    return [dict(row) for row in rows]

@app.post("/api/campaigns", status_code=201)
def create_campaign(payload: CampaignCreate):
    if payload.start_date and payload.end_date and payload.end_date < payload.start_date:
        raise HTTPException(status_code=422, detail="End date must be on or after start date")
    campaign_id = str(uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    with connect_db() as db:
        db.execute("INSERT INTO campaigns VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (campaign_id, payload.name, str(payload.website_url), payload.target_visitors, payload.start_date.isoformat() if payload.start_date else None, payload.end_date.isoformat() if payload.end_date else None, "draft", created_at))
    return {"id": campaign_id, "status": "draft", "created_at": created_at}

@app.patch("/api/campaigns/{campaign_id}/status")
def update_campaign_status(campaign_id: str, payload: CampaignStatusUpdate):
    with connect_db() as db:
        cursor = db.execute("UPDATE campaigns SET status = ? WHERE id = ?", (payload.status, campaign_id))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Campaign not found")
    return {"id": campaign_id, "status": payload.status}

def execute_test_run(run_id: str, website_url: str):
    with connect_db() as db:
        db.execute("UPDATE test_runs SET status = 'running' WHERE id = ?", (run_id,))
    try:
        result = asyncio.run(run_website_check(website_url))
        with connect_db() as db:
            db.execute("UPDATE test_runs SET status = 'completed', result_json = ?, completed_at = ? WHERE id = ?", (json.dumps(result), datetime.now(timezone.utc).isoformat(), run_id))
    except Exception as exc:
        with connect_db() as db:
            db.execute("UPDATE test_runs SET status = 'failed', error = ?, completed_at = ? WHERE id = ?", (str(exc)[:500], datetime.now(timezone.utc).isoformat(), run_id))

@app.post("/api/website-tests", status_code=202)
def create_website_test(payload: WebsiteTestCreate, background_tasks: BackgroundTasks):
    run_id = str(uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    with connect_db() as db:
        db.execute("INSERT INTO test_runs (id, website_url, status, created_at) VALUES (?, ?, 'queued', ?)", (run_id, str(payload.website_url), created_at))
    background_tasks.add_task(execute_test_run, run_id, str(payload.website_url))
    return {"id": run_id, "status": "queued", "created_at": created_at}

@app.get("/api/website-tests")
def list_website_tests():
    with connect_db() as db:
        rows = db.execute("SELECT id, website_url, status, error, created_at, completed_at FROM test_runs ORDER BY created_at DESC LIMIT 50").fetchall()
    return [dict(row) for row in rows]

@app.get("/api/website-tests/{run_id}")
def get_website_test(run_id: str):
    with connect_db() as db:
        row = db.execute("SELECT * FROM test_runs WHERE id = ?", (run_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Test run not found")
    result = dict(row)
    result["result"] = json.loads(result.pop("result_json")) if result.get("result_json") else None
    return result
