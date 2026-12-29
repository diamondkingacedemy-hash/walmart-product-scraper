"""Walmart Product Scraper: keywords, search/category URLs, product URLs or item IDs -> clean product rows."""
from __future__ import annotations

import asyncio
import random
import uuid

from apify import Actor
from curl_cffi.requests import AsyncSession

from . import walmart as W

MAX_ATTEMPTS = 6
EVENT = "product"  # pay-per-event names set in the Apify console
EVENT_DETAILS = "product-details"


class Scraper:
    def __init__(self, proxy_cfg, concurrency: int):
        self.proxy_cfg = proxy_cfg
        self.sem = asyncio.Semaphore(concurrency)
        self.stop = False
        self.stats = {"pages": 0, "blocked": 0, "failed": 0, "items": 0}

    async def fetch(self, url: str) -> dict | None:
        """GET a page; on a block page retry with a fresh browser session and a fresh proxy IP."""
        async with self.sem:
            for attempt in range(1, MAX_ATTEMPTS + 1):
                proxy = await self.proxy_cfg.new_url(session_id=uuid.uuid4().hex[:12]) if self.proxy_cfg else None
                try:
                    async with AsyncSession(impersonate=random.choice(["chrome", "safari"]),
                                            proxy=proxy, timeout=45) as s:
                        r = await s.get(url, headers={"Accept-Language": "en-US,en;q=0.9"})
                    if r.status_code == 200 and not W.is_blocked(str(r.url), r.text):
                        self.stats["pages"] += 1
                        return W.next_data(r.text)
                    self.stats["blocked"] += 1
                    Actor.log.debug(f"Blocked ({r.status_code}) attempt {attempt}: {url}")
                except Exception as e:  # network/proxy errors -> retry
                    Actor.log.debug(f"Error attempt {attempt} on {url}: {e}")
                await asyncio.sleep(min(2 ** attempt, 20) * random.uniform(0.5, 1.0))
            self.stats["failed"] += 1
            Actor.log.warning(f"Gave up after {MAX_ATTEMPTS} attempts: {url}")
            return None

    async def emit(self, item: dict, event: str = EVENT) -> None:
        if self.stop:
            return
        res = await Actor.push_data(item, charged_event_name=event)
        self.stats["items"] += 1
        if res and res.event_charge_limit_reached:
            Actor.log.info("The run's spending limit is reached; stopping.")
            self.stop = True

    async def product(self, url: str, source: str, fallback: dict | None = None) -> None:
        nd = await self.fetch(url)
        row = W.normalize_product_page(nd, source=source) if nd else None
        if row:
            await self.emit(row, EVENT_DETAILS)
        elif fallback:  # detail page blocked: keep the search-result row, charged at the basic rate
            await self.emit({**fallback, "detailsUnavailable": True})

    async def listing(self, first_url: str, source: str, max_items: int, details: bool) -> None:
        seen: set[str] = set()
        page, max_page = 1, 1
        while not self.stop and len(seen) < max_items and page <= max_page:
            nd = await self.fetch(W.with_page(first_url, page))
            if not nd:
                break
            meta = W.listing_meta(nd)
            max_page = min(meta["maxPage"], 25)
            products = W.listing_products(nd)
            if not products:
                break
            rows = []
            for p in products:
                if p["usItemId"] in seen or len(seen) >= max_items:
                    continue
                seen.add(p["usItemId"])
                rows.append(W.normalize_listing_item(p, source=source, position=len(seen)))
            if details:
                await asyncio.gather(*(self.product(r["url"], source, r) for r in rows))
            else:
                for r in rows:
                    await self.emit(r)
            page += 1
        Actor.log.info(f"{source}: {len(seen)} products")


async def main() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}
        queries = [q.strip() for q in inp.get("searchQueries") or [] if q and q.strip()]
        urls = [(u.get("url") if isinstance(u, dict) else u) for u in inp.get("startUrls") or []]
        ids = [str(i).strip() for i in inp.get("itemIds") or [] if str(i).strip()]
        if not (queries or urls or ids):
            await Actor.fail(status_message="Add at least one search keyword, Walmart URL or item ID.")
            return
        max_items = int(inp.get("maxItemsPerSearch") or 100)
        details = bool(inp.get("includeDetails"))
        proxy_cfg = await Actor.create_proxy_configuration(
            actor_proxy_input=inp.get("proxyConfiguration") or {"useApifyProxy": True,
                                                               "apifyProxyGroups": ["RESIDENTIAL"],
                                                               "apifyProxyCountry": "US"})
        sc = Scraper(proxy_cfg, concurrency=int(inp.get("maxConcurrency") or 5))

        jobs = []
        for q in queries:
            first = W.search_url(q, sort=inp.get("sort") or "best_match",
                                 min_price=inp.get("minPrice"), max_price=inp.get("maxPrice"))
            jobs.append(sc.listing(first, f"search:{q}", max_items, details))
        for u in urls:
            if not u:
                continue
            if W.url_kind(u) == "product":
                jobs.append(sc.product(u, f"url:{u}"))
            else:
                jobs.append(sc.listing(u, f"url:{u}", max_items, details))
        for i in ids:
            jobs.append(sc.product(f"{W.BASE}/ip/{i}", f"itemId:{i}"))

        await asyncio.gather(*jobs)
        Actor.log.info(f"Done: {sc.stats}")
        await Actor.set_status_message(
            f"{sc.stats['items']} products, {sc.stats['pages']} pages, {sc.stats['failed']} pages failed")
