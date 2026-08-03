import asyncio
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

try:
    from playwright.async_api import async_playwright
except ImportError:  # pragma: no cover
    async_playwright = None


@dataclass
class CrawledPage:
    url: str
    title: str = ""
    content: str = ""
    links: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


class WebCrawler:
    def __init__(
        self,
        max_depth: int = 2,
        max_pages: int = 100,
        delay_ms: int = 1000,
        allowed_domains: list[str] | None = None,
    ) -> None:
        self.max_depth = max_depth
        self.max_pages = max_pages
        self.delay_ms = delay_ms
        self.allowed_domains = allowed_domains
        self.visited: set[str] = set()

    async def crawl(self, start_url: str) -> list[CrawledPage]:
        if async_playwright is None:
            return []

        results: list[CrawledPage] = []
        queue: list[tuple[str, int]] = [(start_url, 0)]

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(
                user_agent="EnterpriseRAG-Bot/1.0 (Legal Document Intelligence)"
            )

            while queue and len(results) < self.max_pages:
                url, depth = queue.pop(0)
                if url in self.visited or depth > self.max_depth:
                    continue

                if self.allowed_domains:
                    domain = urlparse(url).netloc
                    if domain not in self.allowed_domains:
                        continue

                self.visited.add(url)
                page_result = await self._fetch_page(context, url)

                if page_result:
                    results.append(page_result)
                    if depth < self.max_depth:
                        for link in page_result.links:
                            absolute = urljoin(url, link)
                            if absolute not in self.visited:
                                queue.append((absolute, depth + 1))

                if self.delay_ms > 0:
                    await asyncio.sleep(self.delay_ms / 1000)

            await browser.close()

        return results

    async def _fetch_page(self, context: Any, url: str) -> CrawledPage | None:
        try:
            page = await context.new_page()
            response = await page.goto(url, wait_until="networkidle", timeout=30000)
            if not response or response.status >= 400:
                await page.close()
                return None

            content = await page.content()
            title = await page.title()
            soup = BeautifulSoup(content, "html.parser")
            for script in soup(["script", "style", "nav", "footer"]):
                script.decompose()

            text = soup.get_text(separator="\n", strip=True)
            links = [a.get("href") for a in soup.find_all("a", href=True)]
            await page.close()

            return CrawledPage(
                url=url,
                title=title,
                content=text,
                links=links[:50],
                metadata={
                    "status_code": response.status,
                    "content_type": response.headers.get("content-type", ""),
                },
            )
        except Exception:
            return None
