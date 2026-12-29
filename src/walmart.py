"""Pure parsing helpers for Walmart.com pages (no network). Tested offline against saved pages."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from urllib.parse import urlencode, urlparse, urlunparse

BASE = "https://www.walmart.com"
_NEXT_DATA = re.compile(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
SORTS = {"best_match": None, "price_low": "price_low", "price_high": "price_high",
         "best_seller": "best_seller", "rating_high": "rating_high", "new": "new"}


def next_data(html: str) -> dict | None:
    m = _NEXT_DATA.search(html or "")
    if not m:
        return None
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return None


def is_blocked(final_url: str, html: str) -> bool:
    return "/blocked" in (final_url or "") or "px-captcha" in (html or "") or next_data(html) is None


def search_url(query: str, page: int = 1, sort: str = "best_match",
               min_price: float | None = None, max_price: float | None = None) -> str:
    q: dict = {"q": query}
    if page > 1:
        q["page"] = page
    if SORTS.get(sort):
        q["sort"] = SORTS[sort]
    if min_price is not None:
        q["min_price"] = min_price
    if max_price is not None:
        q["max_price"] = max_price
    return f"{BASE}/search?{urlencode(q)}"


def with_page(url: str, page: int) -> str:
    """Add or replace the page parameter on a search or category URL."""
    u = urlparse(url)
    parts = [p for p in u.query.split("&") if p and not p.startswith("page=")]
    if page > 1:
        parts.append(f"page={page}")
    return urlunparse(u._replace(query="&".join(parts)))


def url_kind(url: str) -> str:
    path = urlparse(url).path
    if "/ip/" in path:
        return "product"
    return "listing"  # /search, /browse, /cp, /shop


def item_id_from_url(url: str) -> str | None:
    m = re.search(r"/ip/(?:[^/]+/)?(\d+)", urlparse(url).path)
    return m.group(1) if m else None


def _num(v) -> float | None:
    if v in (None, ""):
        return None
    try:
        return float(str(v).replace("$", "").replace(",", "").strip())
    except ValueError:
        return None


def _clean_img(u: str | None) -> str | None:
    return u.split("?")[0] if u else None


def _price_lines(p: dict) -> dict:
    out: dict = {}
    details = ((p.get("priceInfo") or {}).get("priceDetails") or {})
    for line in details.get("priceLines") or []:
        for v in line.get("values") or []:
            out.setdefault(v.get("key"), v.get("value"))
    out["_currency"] = details.get("currency")
    return out


def listing_meta(nd: dict) -> dict:
    sr = (((nd.get("props") or {}).get("pageProps") or {}).get("initialData") or {}).get("searchResult") or {}
    return {"maxPage": (sr.get("paginationV2") or {}).get("maxPage") or 1,
            "total": sr.get("aggregatedCount")}


def listing_products(nd: dict) -> list[dict]:
    sr = (((nd.get("props") or {}).get("pageProps") or {}).get("initialData") or {}).get("searchResult") or {}
    items = [i for st in sr.get("itemStacks") or [] for i in st.get("items") or []]
    return [i for i in items if i.get("__typename") == "Product" and i.get("usItemId")]


def normalize_listing_item(p: dict, *, source: str, position: int) -> dict:
    pl = _price_lines(p)
    price = _num(pl.get("PRICE")) or _num(p.get("price")) or None
    was = _num(pl.get("WAS_PRICE"))
    av = p.get("availabilityStatusV2") or {}
    url = p.get("canonicalUrl") or ""
    return {
        "itemId": p.get("usItemId"),
        "name": p.get("name"),
        "url": (BASE + url.split("?")[0]) if url else None,
        "price": price,
        "wasPrice": was,
        "discountPercent": round(100 * (was - price) / was, 1) if price and was and was > price else None,
        "lowestOptionPrice": _num(pl.get("LOW_PRICE")),
        "currency": pl.get("_currency") or "USD",
        "rating": p.get("averageRating"),
        "reviewsCount": p.get("numberOfReviews"),
        "sellerName": p.get("sellerName"),
        "soldByWalmart": (p.get("sellerName") or "").lower() == "walmart.com",
        "inStock": av.get("value") == "IN_STOCK" if av else (not p.get("isOutOfStock")),
        "availability": av.get("display") or p.get("availabilityStatusDisplayValue"),
        "sponsored": bool(p.get("isSponsoredFlag")),
        "image": _clean_img((p.get("imageInfo") or {}).get("thumbnailUrl") or p.get("image")),
        "position": position,
        "source": source,
        "scrapedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def normalize_product_page(nd: dict, *, source: str) -> dict | None:
    """Product page (/ip/...). Field paths follow Walmart's page data; missing fields come back as null."""
    data = (((nd.get("props") or {}).get("pageProps") or {}).get("initialData") or {}).get("data") or {}
    p = data.get("product") or {}
    if not p.get("usItemId"):
        return None
    pi = p.get("priceInfo") or {}
    cur = pi.get("currentPrice") or {}
    was = pi.get("wasPrice") or {}
    idml = data.get("idml") or {}
    imgs = [(i or {}).get("url") for i in (p.get("imageInfo") or {}).get("allImages") or []]
    cat = [(c or {}).get("name") for c in ((p.get("category") or {}).get("path") or [])]
    price, wasp = _num(cur.get("price")), _num(was.get("price"))
    return {
        "itemId": p.get("usItemId"),
        "name": p.get("name"),
        "url": f"{BASE}/ip/{p.get('usItemId')}",
        "price": price,
        "wasPrice": wasp,
        "discountPercent": round(100 * (wasp - price) / wasp, 1) if price and wasp and wasp > price else None,
        "currency": cur.get("currencyUnit") or "USD",
        "rating": p.get("averageRating"),
        "reviewsCount": p.get("numberOfReviews"),
        "brand": p.get("brand"),
        "model": p.get("model"),
        "upc": p.get("upc"),
        "sellerName": p.get("sellerName") or p.get("sellerDisplayName"),
        "sellerId": p.get("sellerId"),
        "soldByWalmart": (p.get("sellerName") or p.get("sellerDisplayName") or "").lower() == "walmart.com",
        "inStock": p.get("availabilityStatus") == "IN_STOCK",
        "availability": p.get("availabilityStatus"),
        "categoryPath": [c for c in cat if c],
        "shortDescription": re.sub(r"<[^>]+>", " ", p.get("shortDescription") or "").strip() or None,
        "specifications": [{"name": s.get("name"), "value": s.get("value")} for s in idml.get("specifications") or []],
        "images": [i for i in imgs if i],
        "variantsCount": len(p.get("variantsMap") or {}) or None,
        "source": source,
        "scrapedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
