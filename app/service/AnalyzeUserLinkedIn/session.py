from __future__ import annotations
import asyncio
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, TypeVar
from playwright.async_api import Browser, BrowserContext, Page, Playwright, async_playwright
from app.service.AnalyzeUserLinkedIn.safety import LinkedinHumanDelay

logger = logging.getLogger(__name__)

SESSION_DIR = Path(".cache/linkedin_playwright")
STORAGE_STATE_PATH = SESSION_DIR / "storage_state.json"

T = TypeVar("T")
_RUN_LOCK = asyncio.Lock()


class LinkedInPlaywrightSession:

    def __init__(self, headless: bool = True) -> None:
        self.headless = headless
        self.safety = LinkedinHumanDelay()
        self.page: Page | None = None
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None

    async def start(self) -> None:
        SESSION_DIR.mkdir(parents=True, exist_ok=True)
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=self.headless)

        context_kwargs: dict[str, Any] = {
            "viewport": {"width": 1280, "height": 900},
            "locale": "en-US",
        }
        if STORAGE_STATE_PATH.exists():
            context_kwargs["storage_state"] = str(STORAGE_STATE_PATH)

        self._context = await self._browser.new_context(**context_kwargs)
        self.page = await self._context.new_page()
        self.page.set_default_timeout(45_000)

    async def navigate(self, url: str, purpose: str = "") -> bool:
        if self.page is None:
            raise RuntimeError("Session not started")
        try:
            logger.info("linkedin_navigate purpose=%s url=%s", purpose or "-", url)
            await self.page.goto(url, wait_until="domcontentloaded", timeout=60_000)
            await self.page.wait_for_timeout(1200)
            current = (self.page.url or "").lower()
            if any(token in current for token in ("/login", "authwall", "/checkpoint/")):
                logger.warning("linkedin_navigate blocked by auth wall url=%s", self.page.url)
                return False
            return True
        except Exception:
            logger.exception("linkedin_navigate_failed url=%s", url)
            return False

    async def close(self, save_session: bool = True) -> None:
        try:
            if save_session and self._context is not None:
                SESSION_DIR.mkdir(parents=True, exist_ok=True)
                await self._context.storage_state(path=str(STORAGE_STATE_PATH))
        except Exception:
            logger.exception("linkedin_session_save_failed")
        finally:
            if self._context is not None:
                await self._context.close()
            if self._browser is not None:
                await self._browser.close()
            if self._playwright is not None:
                await self._playwright.stop()
            self.page = None
            self._context = None
            self._browser = None
            self._playwright = None


async def run_linkedin_playwright(fn: Callable[[], Awaitable[T]]) -> T:
    async with _RUN_LOCK:
        return await fn()


RunLinkedinPlaywright = run_linkedin_playwright
