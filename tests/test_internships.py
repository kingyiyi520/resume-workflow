from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient

import batches
import internships as intern
import server
from findjobs.models import Job, Platform, Resume
from findjobs.platforms import ApplyOutcome, ApplyResult, boss, liepin, lagou


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(server, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(server, "state", {"jobs": {}, "events": [], "profile": {}, "practice": []})
    return TestClient(server.app, base_url=f"http://127.0.0.1:{server.PORT}", headers={"X-Workflow":"local"})


def test_search_terms_and_classification():
    q = server.Search(sites=["boss"], keywords=["开发", "运营实习生"], kind="实习")
    assert [item["keyword"] for item in batches.search_items(q)] == ["开发 实习", "运营实习生"]
    assert intern.classify("产品运营", "优先考虑有实习经验的同学") == "未注明"
    assert intern.classify("运营", "暂不接受实习生") == "不招实习"
    assert intern.classify("暑期实习生", "含转正机会") == "暑期实习"
    assert not intern.matches("实习", "不招实习")
    assert not intern.matches("全职", "寒假实习")
    assert intern.matches("实习", "日常实习")
    assert intern.matches("暑期实习", "暑期实习")
    assert intern.daily_range("150-200元/天") == (150, 200)
    assert intern.daily_range("10-15K") is None


def test_optional_availability_and_invalidated_approval(client):
    assert client.post("/api/jobs", json={"title":"产品运营", "url":"https://www.zhipin.com/job_detail/a"}).is_success
    read = lambda: client.get("/api/state").json()["jobs"][0]
    key = read()["id"]
    client.post("/api/jobs/"+key, json={"stage":"待确认", "action":"inquire"})
    info = read()
    assert "也招实习生吗" in info["greeting"] and "每周" not in info["greeting"]
    assert client.post("/api/availability", json={"days":8}).status_code == 422
    assert client.post("/api/availability", json={"days":3,"months":4,"conversion":True}).is_success
    assert "转正" in read()["greeting"] and "每周可到岗3天" in read()["greeting"]
    assert client.post("/api/send", json={"confirm":True,"approvals":{key:info["approval"]}}).status_code == 409
    client.post("/api/jobs/"+key, json={"stage":"待确认", "reply":"暂不招收"})
    assert not server.can_send(read())


def test_clues_and_daily_salary(client):
    client.post("/api/profile",json={"minimum":30})
    client.post("/api/availability",json={"days":3,"months":4,"minimum_day":160})
    server.insert(dict(title="设计实习生", company="示例", description="每周至少4天，实习6个月，可转正",
                       salary="150-200元/天", city="", url="https://example.org/jobs/a",
                       stage="待确认", action="inquire"))
    j = next(iter(server.state["jobs"].values()))
    assert not server.view(j)["reason"]
    assert sum("超过可用时间" in s for s in server.view(j)["clues"]) == 2
    assert not server.can_send(server.view(j))
    assert "日薪" in server.view(dict(j, salary="120元/天"))["reason"]


@pytest.mark.asyncio
@pytest.mark.parametrize("module,site", [(boss,Platform.BOSS),(liepin,Platform.LIEPIN),(lagou,Platform.LAGOU)])
async def test_inquiry_refuses_submit_only_page(monkeypatch,module,site):
    engine = server.REGISTRY[site](Resume(), dry_run=False)
    page = MagicMock()
    page.url = "https://example.org/job"
    job = Job(platform=site, url=page.url, external_id="1")
    apply_btn = AsyncMock()
    apply_btn.count.return_value = 1
    apply_btn.inner_text.return_value = "投递简历"
    missing = AsyncMock()
    missing.count.return_value = 0
    def locator(selector):
        control = MagicMock()
        control.first = apply_btn if selector == getattr(module,"SEL_APPLY_BTN",None) else missing
        return control
    page.locator.side_effect = locator
    if site == Platform.LAGOU:
        monkeypatch.setattr(engine, "_hit_verify_wall", AsyncMock(return_value=False))
    result = await engine.apply(page,job,"招实习吗？",chat_only=True)
    assert result.outcome == ApplyOutcome.SKIPPED
    apply_btn.click.assert_not_called()
    missing.click.assert_not_called()


@pytest.mark.asyncio
async def test_ask_batch_sends_only_chat_without_resume(client,monkeypatch):
    client.post("/api/profile",json={"text":"私人履历","name":"示例"})
    server.insert(dict(title="设计", company="示例", description="", salary="", city="",
                       url="https://www.zhipin.com/job_detail/a", stage="待确认", action="inquire"))
    j = next(iter(server.state["jobs"].values()))
    engine = AsyncMock()
    engine.ensure_login.return_value = True
    engine.apply.return_value = ApplyResult(outcome=ApplyOutcome.SUBMITTED)
    factory = MagicMock(return_value=engine)
    monkeypatch.setitem(server.REGISTRY, Platform.BOSS, factory)
    await server.deliver(AsyncMock(),{j["id"]:server.view(j)["approval"]})
    assert not factory.call_args.args[0].name and not factory.call_args.args[0].summary
    assert engine.apply.call_args.kwargs == {"chat_only":True}
    assert "实习生" in engine.apply.call_args.args[2]
    assert j["reply"] == "待核实" and j["stage"] == "待核实"
    assert not server.can_send(server.view(j))


@pytest.mark.asyncio
@pytest.mark.parametrize("chat,confirmed,expected", [
    (ApplyOutcome.SUBMITTED, True, "submitted"),
    (ApplyOutcome.SUBMITTED, False, "partial"),
    (ApplyOutcome.SKIPPED, False, "skipped"),
    (ApplyOutcome.ALREADY_APPLIED, False, "already"),
    (ApplyOutcome.FAILED, False, "failed"),
])
async def test_combined_delivery(client, monkeypatch, chat, confirmed, expected):
    server.insert(dict(title="设计实习生", company="示例", description="", salary="", city="",
                       url="https://www.zhipin.com/job_detail/a", stage="待确认", action="inquire"))
    j = next(iter(server.state["jobs"].values()))
    old = server.view(j)["approval"]
    assert client.post("/api/jobs/"+j["id"],json={"stage":"待确认","action":"inquire_apply"}).is_success
    assert client.post("/api/send", json={"confirm":True,"approvals":{j["id"]:old}}).status_code == 409
    info = server.view(j)
    assert not server.can_send(dict(info,site="generic",url="https://example.org/job"))
    assert not server.can_send(dict(info,reply="暂不招收"))
    assert "问实习并投简历" in client.get("/api/export").text
    engine = AsyncMock()
    engine.ensure_login.return_value = True
    engine.apply.return_value = ApplyResult(outcome=chat)
    monkeypatch.setitem(server.REGISTRY, Platform.BOSS, MagicMock(return_value=engine))
    async def resume(page, job, question):
        assert engine.apply.await_count == 1
        assert j["attempted"] and j["stage"] == "待核实"
        assert question == info["question"] and job.url == j["url"]
        assert "2/2" in server.state["batches"]["delivery"]["items"][0]["step"]
        return ApplyResult(outcome=ApplyOutcome.SUBMITTED if confirmed else ApplyOutcome.SKIPPED,
                           confirmed=confirmed, message="简历已发送" if confirmed else "简历待对方同意")
    sender = AsyncMock(side_effect=resume)
    monkeypatch.setattr(server, "submit_resume", sender)
    await server.deliver(AsyncMock(), {j["id"]:info["approval"]})
    assert engine.apply.call_args.kwargs == {"chat_only":True}
    assert sender.await_count == int(chat == ApplyOutcome.SUBMITTED)
    batch = server.state["batches"]["delivery"]
    assert batch["items"][0]["status"] == expected
    assert batch["items"][0]["result"] == j["result"]
    if expected=="partial":
        assert batch["status"]=="partial" and "待对方同意" in j["result"]
    if chat != ApplyOutcome.SUBMITTED:
        assert "未执行简历投递" in j["result"]
    assert not server.can_send(server.view(j))
