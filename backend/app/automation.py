import asyncio
import ipaddress
import socket
from collections import deque
from urllib.parse import urldefrag, urljoin, urlparse

from playwright.async_api import async_playwright

MAX_PAGES = 8
PAGE_TIMEOUT_MS = 15000


def assert_public_host(hostname: str) -> None:
    try:
        addresses = {item[4][0] for item in socket.getaddrinfo(hostname, None)}
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve host: {hostname}") from exc
    if not addresses:
        raise ValueError("Host did not resolve to an IP address")
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if not ip.is_global:
            raise ValueError("Private, local, and reserved network addresses are not allowed")


async def run_website_check(start_url: str) -> dict:
    parsed_start = urlparse(start_url)
    if parsed_start.scheme not in {"http", "https"} or not parsed_start.hostname:
        raise ValueError("Only valid HTTP or HTTPS website URLs are supported")
    if parsed_start.username or parsed_start.password:
        raise ValueError("URLs containing credentials are not allowed")
    assert_public_host(parsed_start.hostname)
    origin_host = parsed_start.hostname.lower()
    queue = deque([start_url])
    visited: set[str] = set()
    results: list[dict] = []
    errors: list[str] = []

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        context = await browser.new_context(
            ignore_https_errors=False,
            accept_downloads=False,
            service_workers="block",
        )
        page = await context.new_page()

        async def guard_request(route):
            request_url = route.request.url
            parsed = urlparse(request_url)
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                await route.abort()
                return
            try:
                await asyncio.to_thread(assert_public_host, parsed.hostname)
            except ValueError:
                await route.abort()
                return
            await route.continue_()

        await page.route("**/*", guard_request)
        while queue and len(visited) < MAX_PAGES:
            current = queue.popleft()
            current, _ = urldefrag(current)
            if current in visited:
                continue
            visited.add(current)
            try:
                response = await page.goto(current, wait_until="domcontentloaded", timeout=PAGE_TIMEOUT_MS)
                final_url = page.url
                final_host = (urlparse(final_url).hostname or "").lower()
                if final_host != origin_host:
                    results.append({"url": current, "status": None, "title": "", "result": "blocked_redirect", "internal_links_found": 0})
                    continue
                status = response.status if response else None
                title = await page.title()
                links = await page.locator("a[href]").evaluate_all(
                    "(els) => els.map(a => a.href).filter(Boolean)"
                )
                internal = []
                for link in links:
                    absolute, _ = urldefrag(urljoin(final_url, link))
                    parsed_link = urlparse(absolute)
                    if parsed_link.scheme in {"http", "https"} and (parsed_link.hostname or "").lower() == origin_host:
                        if absolute not in visited and absolute not in queue:
                            internal.append(absolute)
                for link in internal:
                    if len(queue) + len(visited) < MAX_PAGES:
                        queue.append(link)
                results.append({
                    "url": current,
                    "status": status,
                    "title": title[:300],
                    "result": "ok" if status is not None and status < 400 else "http_error",
                    "internal_links_found": len(internal),
                })
            except Exception as exc:
                results.append({"url": current, "status": None, "title": "", "result": "error", "internal_links_found": 0})
                errors.append(f"{current}: {str(exc)[:240]}")
        await context.close()
        await browser.close()

    passed = sum(1 for item in results if item["result"] == "ok")
    failed = len(results) - passed
    return {
        "pages_checked": len(results),
        "passed": passed,
        "failed": failed,
        "pages": results,
        "errors": errors[:10],
        "scope": "Read-only public website navigation and internal-link checks; no form submissions or traffic generation.",
    }
