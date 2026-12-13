from unittest.mock import AsyncMock
import json

import pytest

import batches
import server
from findjobs.models import Job, Platform
from findjobs.platforms import ApplyResult, ApplyOutcome


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(server, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(server, "state", {"jobs": {}, "events": [], "profile": {}, "practice": []})


def test_legacy_and_multiselect():
    q = server.Search(sites=["boss", "boss"], keyword="测试，产品、测试", city="上海;北京")
    assert q.keywords == ["测试", "产品"]
    assert len(batches.search_items(q)) == 4
    assert batches.search_items(server.Search(sites=["liepin"], keyword="运营"))[0]["city"] == ""
    assert server.Search(sites=["boss"], keywords=["测试", "测试"], cities=["不限"]).cities == []


@pytest.mark.asyncio
async def test_quota_and_all_combinations(monkeypatch):
    calls = []
    class Adapter:
        async def ensure_login(self, page):
            return True

        async def search(self, page, word, city, max_pages):
            calls.append((word, city))
            for i in range(10):
                key = f"{len(calls)}-{i}"
                yield Job(platform=Platform.BOSS, external_id=key, title=word, description="示例",
                          url=f"https://www.zhipin.com/job_detail/{key}.html")

    monkeypatch.setitem(server.REGISTRY, Platform.BOSS, lambda *_: Adapter())
    q = server.Search(sites=["boss"], keywords=["运营", "设计"], cities=["上海", "北京"], limit=6)
    run = batches.begin(server.state, "search", batches.search_items(q))
    await server.collect(AsyncMock(), q)
    assert calls == [("运营", "上海"), ("运营", "北京"), ("设计", "上海"), ("设计", "北京")]
    assert [item["added"] for item in run["items"]] == [2, 2, 1, 1]
    assert len(server.state["jobs"]) == 6
    assert run["status"] == "completed"


@pytest.mark.asyncio
async def test_each_site_has_own_limit(monkeypatch):
    def adapter(site):
        async def jobs(*args, **kwargs):
            for i in range(3):
                yield Job(platform=site, external_id=str(i), title="岗位", description="详情",
                          url=f"https://www.{server.SITES[site.value][1]}/jobs/{i}")
        engine = AsyncMock()
        engine.ensure_login.return_value = True
        engine.search = jobs
        return lambda *_: engine

    for site in [Platform.BOSS, Platform.LIEPIN]:
        monkeypatch.setitem(server.REGISTRY, site, adapter(site))
    q = server.Search(sites=["boss","liepin"], keywords=["运营","开发"], limit=1)
    run = batches.begin(server.state, "search", batches.search_items(q))
    await server.collect(AsyncMock(), q)
    assert [item["status"] for item in run["items"]] == ["done","capped","done","capped"]
    assert len(server.state["jobs"]) == 2


@pytest.mark.asyncio
async def test_delivery_stops_at_failure(monkeypatch):
    for i in range(3):
        server.insert(dict(title="岗位", company="示例", description="", city="", salary="",
                           url=f"https://www.zhipin.com/job_detail/{i}", stage="待确认"))
    choices = {key: server.view(j)["approval"] for key, j in server.state["jobs"].items()}
    engine = AsyncMock()
    engine.ensure_login.return_value = True
    engine.apply.side_effect = [ApplyResult(outcome=ApplyOutcome.SUBMITTED),
                                ApplyResult(outcome=ApplyOutcome.LIMIT_REACHED, message="达到限额")]
    monkeypatch.setitem(server.REGISTRY, Platform.BOSS, lambda *a, **kw: engine)
    monkeypatch.setattr(server.asyncio, "sleep", AsyncMock())
    await server.deliver(AsyncMock(), choices)
    batch = json.loads(server.STATE.read_text(encoding="utf8"))["batches"]["delivery"]
    assert batch["status"] == "stopped"
    assert [item["status"] for item in batch["items"]] == ["submitted","limit","not_run"]
    assert engine.apply.await_count == 2


def test_recover_interrupted_batch():
    data = {}
    run = batches.begin(data, "delivery", [{"status":s} for s in ("submitted","sending","queued")])
    assert batches.recover(data)
    assert not batches.recover(data)
    assert run["status"] == "interrupted"
    assert [item["status"] for item in run["items"]] == ["submitted","uncertain","not_run"]
