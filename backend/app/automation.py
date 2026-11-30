import asyncio
import ipaddress
import socket
from urllib.parse import urlparse

from playwright.async_api import async_playwright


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


async def check_website_access(website_url: str) -> dict:
    parsed = urlparse(website_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return {"status": "failed", "message": "Invalid website URL."}
    if parsed.username or parsed.password:
        return {"status": "failed", "message": "URLs containing login credentials are not allowed."}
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
            response = await page.goto(website_url, wait_until="domcontentloaded", timeout=20000)
            if response is None:
                return {"status": "failed", "message": "Website did not return a response."}
            if response.status >= 400:
                return {"status": "failed", "message": f"Website returned HTTP {response.status}."}
            return {"status": "accessed", "message": "Website accessed successfully."}
        except Exception as exc:
            return {"status": "failed", "message": str(exc).splitlines()[0][:180] or "Website could not be accessed."}
        finally:
            await context.close()
            await browser.close()
