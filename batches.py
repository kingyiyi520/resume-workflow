"""Persistent summaries for the latest search and delivery. No credentials or files."""
from datetime import datetime
from itertools import product
from internships import search_words


def now():
    return datetime.now().isoformat(timespec="seconds")


def search_items(query):
    return [{"site": site, "keyword": word, "city": city, "added": 0, "status": "queued"}
            for site, word, city in product(dict.fromkeys(query.sites), search_words(query.keywords, query.kind), query.cities or [""])]


def delivery_items(approvals, jobs):
    return [{"id": key, "site": jobs[key]["site"], "status": "queued",
             "action": jobs[key].get("action", "apply")} for key in approvals]


def begin(state, kind, items):
    batch = {"started": now(), "status": "running", "message": "正在启动浏览器", "items": items}
    state.setdefault("batches", {})[kind] = batch
    return batch


def finish(batch, status, message):
    for item in batch["items"]:
        if item["status"] == "sending":
            item["status"] = "uncertain"
        elif item["status"] in ("queued", "login", "searching"):
            item["status"] = "not_run"
    batch.update(status=status, message=message, finished=now())


def recover(state):
    changed = False
    for batch in state.get("batches", {}).values():
        if batch["status"] == "running":
            finish(batch, "interrupted", "上次任务被中断，请核对已执行的操作")
            changed = True
    return changed
