import asyncio, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from apify import Actor
from src import main as M, walmart as W

ND = W.next_data((pathlib.Path(__file__).parent / "fixtures" / "search_air_fryer.html").read_text(encoding="utf-8"))

def test_listing_flow_dedup_and_cap(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []
    async def fake_fetch(self, url):
        calls.append(url); return ND  # same page every time -> tests dedup + stop
    monkeypatch.setattr(M.Scraper, "fetch", fake_fetch)
    async def run():
        async with Actor(exit_process=False):
            sc = M.Scraper(None, 3)
            await sc.listing(W.search_url("air fryer"), "search:air fryer", 30, False)
            return sc
    sc = asyncio.run(run())
    assert sc.stats["items"] == 30 and len(calls) == 1
