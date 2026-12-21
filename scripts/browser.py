"""DotPilot browser adapter.
Adapted from NVIDIA NOCA v0.0.1 controllers/browser_controller/services/browser_controller.py.
Copyright (c) 2026 NVIDIA CORPORATION & AFFILIATES. Apache-2.0, see notices.
Modified for direct, single-use local browsing with no server or model runtime.
"""

import asyncio
import contextlib
import json
import os
import re
import sys
import tempfile
from urllib.parse import urljoin, urlsplit

os.environ.update(ANONYMIZED_TELEMETRY="false", DO_NOT_TRACK="1", BROWSER_USE_LOG_LEVEL="error")
from browser_use import Browser, BrowserProfile
from browser_use.browser.events import ClickElementEvent, NavigateToUrlEvent
from bs4 import BeautifulSoup
from cleantext import clean


def valid(url):
    u = urlsplit(url)
    return u.scheme == "https" and bool(u.hostname) and u.username is None


async def browse(url, link, td):
    profile = BrowserProfile(
        headless=True,
        chromium_sandbox=True,
        disable_security=False,
        bypass_csp=False,
        enable_default_extensions=False,
        keep_alive=False,
        executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        user_data_dir=td + "/profile",
        downloads_path=td + "/downloads",
        # This disposable public-only profile has no use for the Mac login keychain.
        args=["--disable-background-networking", "--disable-sync", "--use-mock-keychain"],
    )
    browser = Browser(browser_profile=profile)

    async def dispatch(event):
        await browser.event_bus.dispatch(event)
        await event.event_result(raise_if_any=True, raise_if_none=False)

    async def read():
        for _ in range(45):
            try:
                page = await browser.get_current_page()
                if (
                    page
                    and await page.evaluate(
                        "() => document.body && location.protocol==='https:' && document.readyState==='complete' ? 'ready' : 'wait'"
                    )
                    == "ready"
                ):
                    break
            except Exception:
                # Navigation can invalidate the document during readiness polling.
                pass
            await asyncio.sleep(0.2)
        else:
            raise ValueError("Incomplete document")
        state = await browser.get_browser_state_summary(include_screenshot=False)
        if not valid(state.url):
            raise ValueError("Unexpected destination")
        return state, state.dom_state.llm_representation()

    try:
        await browser.start()
        await dispatch(NavigateToUrlEvent(url=url))
        state, dom = await read()
        if link:
            rows = dom.splitlines()
            found = []
            for i, line in enumerate(rows):
                match = re.search(r"\[(\d+)\]\s*<a\b", line)
                if match and (
                    link == line.split(">", 1)[-1].strip()
                    or i + 1 < len(rows)
                    and link == rows[i + 1].strip()
                ):
                    found.append(int(match[1]))
            if len(found) != 1:
                raise ValueError("Expected one exact link")
            el = await browser.get_dom_element_by_index(found[0])
            if not el or el.node_name.lower() != "a":
                raise ValueError("Stale link")
            attrs = el.attributes or {}
            if (
                not attrs.get("href")
                or "download" in attrs
                or not valid(urljoin(state.url, attrs["href"]))
            ):
                raise ValueError("Not a navigation link")
            await dispatch(ClickElementEvent(node=el))
            await asyncio.sleep(0.6)
            state, dom = await read()
        content = BeautifulSoup(clean(dom, to_ascii=False, lower=False), "lxml").text
        links = []
        page = await browser.get_current_page()
        if not page:
            raise ValueError("No current page")
        if page:
            raw = await page.evaluate(
                """() => ({
                 url: location.href,
                 links: Array.from(document.links)
                   .filter(a => a.getClientRects().length &&
                     getComputedStyle(a).visibility === 'visible' &&
                     !a.hasAttribute('download'))
                   .slice(0, 40)
                   .map(a => [
                     (a.innerText || a.getAttribute('aria-label') || '').trim().slice(0, 150),
                     a.href.slice(0, 2049)
                   ])
               })"""
            )
            data = json.loads(raw)
            if data["url"] != state.url:
                raise ValueError("Page changed")
            for label, href in data["links"]:
                if label and len(href) <= 2048 and valid(href):
                    links.append(dict(label=label, href=href))
        return dict(
            links=links,
            visible_https_links_returned=len(links),
            title=state.title,
            url=state.url,
            content=content[:9500],
            elements=dom[:6500],
            tabs=len(state.tabs),
        )
    finally:
        await browser.stop()


def session(url, link=None):
    if not valid(url):
        raise ValueError("HTTPS only")
    with tempfile.TemporaryDirectory(prefix="dotpilot-browser-") as td:
        return asyncio.run(browse(url, link, td))


if __name__ == "__main__":
    req = json.load(sys.stdin)
    with contextlib.redirect_stdout(sys.stderr):
        result = session(req["url"], req.get("link"))
    print(json.dumps(result, ensure_ascii=False))
