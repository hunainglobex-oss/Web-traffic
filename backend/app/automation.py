import asyncio
import ipaddress
import os
import socket
from urllib.parse import urlparse

import httpx
from playwright.async_api import async_playwright

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


def ensure_public_host(hostname: str) -> None:
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(hostname, None)}
    except socket.gaierror as exc:
        raise ValueError("Website address could not be found.") from exc
    if not addresses:
        raise ValueError("Website address could not be found.")
    for address in addresses:
        if not ipaddress.ip_address(address).is_global:
            raise ValueError("Local and private network addresses are not allowed.")


def host_matches(candidate: str, target: str) -> bool:
    candidate_host = (urlparse(candidate).hostname or "").lower().removeprefix("www.")
    target_host = (urlparse(target).hostname or "").lower().removeprefix("www.")
    return candidate_host == target_host


async def find_google_result(website_url: str) -> str | None:
    if not GEMINI_API_KEY:
        raise RuntimeError("Google Search is not configured. Add GEMINI_API_KEY to the backend environment.")
    hostname = urlparse(website_url).hostname
    query = f'Search Google for the exact website domain {hostname}. Determine whether a result from this exact domain appears. Use Google Search grounding and identify a URL from that exact domain if present.'
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent"
    payload = {"contents": [{"parts": [{"text": query}]}], "tools": [{"google_search": {}}], "generationConfig": {"temperature": 0}}
    async with httpx.AsyncClient(timeout=35) as client:
        response = await client.post(endpoint, params={"key": GEMINI_API_KEY}, json=payload)
        if response.status_code >= 400:
            raise RuntimeError(f"Google Search service returned error {response.status_code}. Check API key and Google AI Studio access.")
        data = response.json()
    candidates = data.get("candidates", [])
    if not candidates:
        return None
    chunks = candidates[0].get("groundingMetadata", {}).get("groundingChunks", [])
    for chunk in chunks:
        uri = chunk.get("web", {}).get("uri", "")
        if uri.startswith(("https://", "http://")) and host_matches(uri, website_url):
            return uri
    return None


async def open_google_result(result_url: str) -> dict:
    parsed = urlparse(result_url)
    if not parsed.hostname or parsed.scheme not in {"http", "https"}:
        return {"status": "failed", "message": "Google returned an invalid result URL."}
    ensure_public_host(parsed.hostname)
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        context = await browser.new_context(accept_downloads=False, service_workers="block")
        page = await context.new_page()
        async def guard_request(route):
            request_url = urlparse(route.request.url)
            if request_url.scheme not in {"http", "https"} or not request_url.hostname:
                await route.abort()
                return
            try:
                await asyncio.to_thread(ensure_public_host, request_url.hostname)
            except ValueError:
                await route.abort()
                return
            await route.continue_()
        await page.route("**/*", guard_request)
        try:
            response = await page.goto(result_url, wait_until="domcontentloaded", timeout=20000)
            if response is None:
                return {"status": "found_failed", "message": "Google result found, but no response was received."}
            if response.status >= 400:
                return {"status": "found_failed", "message": f"Google result found, but website returned HTTP {response.status}."}
            return {"status": "found_opened", "message": "Google result found and website opened successfully."}
        except Exception as exc:
            return {"status": "found_failed", "message": f"Google result found, but website could not be opened: {str(exc).splitlines()[0][:140]}"}
        finally:
            await context.close()
            await browser.close()


async def check_google_access(website_url: str) -> dict:
    parsed = urlparse(website_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return {"status": "failed", "message": "Invalid website URL."}
    if parsed.username or parsed.password:
        return {"status": "failed", "message": "URLs containing login credentials are not allowed."}
    ensure_public_host(parsed.hostname)
    result_url = await find_google_result(website_url)
    if not result_url:
        return {"status": "not_found", "message": "No matching result from this exact domain was found in the Google-grounded search."}
    return await open_google_result(result_url)
