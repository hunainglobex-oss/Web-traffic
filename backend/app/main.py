import asyncio
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, HttpUrl

from .automation import check_website_access

app = FastAPI(title="Website Access Bot", version="0.3.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

class WebsiteAccessRequest(BaseModel):
    website_url: HttpUrl

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "website-access-bot"}

@app.post("/api/check-access")
async def check_access(payload: WebsiteAccessRequest):
    try:
        return await check_website_access(str(payload.website_url))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        return {"status": "failed", "message": "Website could not be accessed."}
