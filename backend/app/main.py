import os
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, HttpUrl

from .automation import check_google_access

app = FastAPI(title="Google Search Website Checker", version="0.4.0")
allowed_origins = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173,http://127.0.0.1:5173").split(",")
app.add_middleware(CORSMiddleware, allow_origins=[origin.strip() for origin in allowed_origins if origin.strip()], allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

class WebsiteCheckRequest(BaseModel):
    website_url: HttpUrl

@app.get("/", include_in_schema=False)
def home():
    return FileResponse("/app/static/index.html")

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "google-search-website-checker"}

@app.post("/api/check-access")
async def check_access(payload: WebsiteCheckRequest):
    try:
        return await check_google_access(str(payload.website_url))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception:
        return {"status": "failed", "message": "Google search or website access check failed."}
