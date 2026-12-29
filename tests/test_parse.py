import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from src import walmart as W

HTML = (pathlib.Path(__file__).parent / "fixtures" / "search_air_fryer.html").read_text(encoding="utf-8")

def test_search_page_parses():
    nd = W.next_data(HTML)
    assert nd and not W.is_blocked("https://www.walmart.com/search?q=air+fryer", HTML)
    rows = [W.normalize_listing_item(p, source="t", position=i + 1) for i, p in enumerate(W.listing_products(nd))]
    assert len(rows) >= 10
    for r in rows:
        assert r["itemId"] and r["name"] and r["url"].startswith("https://www.walmart.com/ip/")
    priced = [r for r in rows if r["price"]]
    assert len(priced) >= 0.8 * len(rows)
    assert W.listing_meta(nd)["maxPage"] >= 1

def test_block_page_detected():
    assert W.is_blocked("https://www.walmart.com/blocked?url=x", "<html>Robot or human?</html>")

def test_urls():
    assert W.url_kind("https://www.walmart.com/ip/Ninja/14323955177") == "product"
    assert W.item_id_from_url("https://www.walmart.com/ip/Ninja-Air/14323955177?x=1") == "14323955177"
    assert W.with_page("https://www.walmart.com/browse/home/4044?page=3&x=1", 2) == "https://www.walmart.com/browse/home/4044?x=1&page=2"
    assert "sort=price_low" in W.search_url("lego", sort="price_low")
