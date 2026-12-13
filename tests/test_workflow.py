import io
import sqlite3
from unittest.mock import AsyncMock

import openpyxl
import pytest
from fastapi.testclient import TestClient

import server
from integrations import rows, normalize
from findjobs.platforms import ApplyOutcome, ApplyResult


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(server, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(server, "state", {"jobs": {}, "events": [], "profile": {}, "practice": []})
    return TestClient(server.app, base_url=f"http://127.0.0.1:{server.PORT}", headers={"X-Workflow": "local"})


def test_origin_and_scheme(client):
    assert client.get("/api/state", headers={"origin": "https://example.org"}).status_code == 403
    assert client.get("/api/state", headers={"host": "example.org"}).status_code == 403
    assert client.post("/api/jobs", json={"title": "测试", "url": "javascript:alert(1)"}).status_code == 400


def test_filters_and_approval(client):
    body = dict(title="开发", company="示例", description="Python", salary="10-18K", url="https://www.zhipin.com/job_detail/1.html")
    assert client.post("/api/jobs", json=body).is_success
    assert client.post("/api/jobs", json=body).status_code == 409
    client.post("/api/profile", json={"skills": "Python,Go", "minimum": 20})
    j = client.get("/api/state").json()["jobs"][0]
    assert j["score"] == 50 and j["reason"]
    assert client.post("/api/jobs/" + j["id"], json={"stage": "待确认"}).is_success
    code = client.get("/api/state").json()["jobs"][0]["approval"]
    send = {"approvals": {j["id"]: code}, "confirm": True}
    assert client.post("/api/send", json=send).status_code == 409
    client.post("/api/profile", json={"minimum": 5})
    assert client.post("/api/send", json=send).status_code == 409
    assert client.post("/api/send", json=dict(send, confirm=False)).status_code == 400


def test_exports(client):
    text = "平台,岗位名称,公司,岗位链接,状态,投递时间\n猎聘,=123,测试,https://liepin.com/j?a=secret,已发送,2026"
    assert client.post("/api/import/jobs", files={"file": ("jobs.csv", text.encode())}).json()["count"] == 1
    assert client.get("/api/state").json()["jobs"][0]["stage"] == "待核实"
    export = client.get("/api/export").text
    assert "secret" not in export and "'=123" in export
    book = openpyxl.Workbook()
    book.active.append(["标题", "公司", "链接", "当前阶段"])
    book.active.append(["开发", "某公司", "https://nowcoder.com/1", "面试"])
    buf = io.BytesIO()
    book.save(buf)
    assert normalize(next(rows(buf.getvalue(), ".xlsx")))["stage"] == "面试"


def test_get_jobs(tmp_path):
    path = tmp_path / "test.db"
    c = sqlite3.connect(path)
    c.executescript("CREATE TABLE boss_data(job_name,company_name); INSERT INTO boss_data VALUES ('开发','示例');"
                    "CREATE TABLE cookie(cookie_value); INSERT INTO cookie VALUES ('secret');")
    c.close()
    jobs = list(rows(path.read_bytes(), ".db"))
    assert len(jobs) == 1 and "secret" not in str(jobs)
    assert normalize(jobs[0])["site"] == "boss"


@pytest.mark.asyncio
async def test_mock_delivery(monkeypatch, client):
    fake = AsyncMock()
    fake.ensure_login.return_value = True
    fake.apply.return_value = ApplyResult(outcome=ApplyOutcome.SUBMITTED, message="模拟发送")
    monkeypatch.setitem(server.REGISTRY, server.Platform.BOSS, lambda *a, **kw: fake)
    monkeypatch.setattr(server.asyncio, "sleep", AsyncMock())
    server.insert(dict(site="boss", title="测试", company="测试", description="", salary="", city="",
                       stage="待确认", url="https://www.zhipin.com/job_detail/example.html"))
    j = next(iter(server.state["jobs"].values()))
    codes = {j["id"]: server.view(j)["approval"]}
    await server.deliver(AsyncMock(), codes)
    await server.deliver(AsyncMock(), codes)
    assert fake.apply.await_count == 1 and j["stage"] == "待核实"


@pytest.mark.asyncio
async def test_generic_upload_fails_closed(monkeypatch):
    from findjobs.platforms.generic_web import GenericWebPlatform
    from findjobs.models import Job, Resume, Platform
    page = AsyncMock()
    page.url = "https://example.org/job"
    job = Job(platform=Platform.GENERIC, external_id="1", url=page.url)
    adapter = GenericWebPlatform(Resume(resume_file="demo.pdf"), dry_run=False, allow_resume_upload=True)
    monkeypatch.setattr(adapter, "_open_form", AsyncMock())
    monkeypatch.setattr(adapter, "_upload_resume", AsyncMock(return_value=False))
    result = await adapter.apply(page, job, "")
    assert result.outcome == ApplyOutcome.SKIPPED
    assert "附件" in result.message


def test_resume_and_practice(client):
    result = client.post("/api/import/resume", files={"file": ("sample.md", "# 示例简历".encode())})
    assert result.json()["text"] == "# 示例简历"
    assert not client.get("/api/state").json()["profile"]["text"]
    assert client.post("/api/practice", json={"answer": "练习", "text": "问题"}).is_success
    assert client.get("/api/state").json()["practice"][0]["answer"] == "练习"

