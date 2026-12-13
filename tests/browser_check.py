"""Run against a temporary database only. No external actions."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from playwright.sync_api import sync_playwright

with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    env = dict(os.environ, WORKFLOW_PORT="18764", WORKFLOW_DATA=tmp)
    proc = subprocess.Popen([sys.executable, "server.py"], env=env)
    try:
        browser = pw.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page()
        page.set_default_timeout(4500)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        for _ in range(20):
            try:
                page.goto("http://127.0.0.1:18764/")
                break
            except Exception:
                time.sleep(.3)
        page.locator("#search").wait_for()
        for width in [1440, 960, 390]:
            page.set_viewport_size({"width": width, "height": 840})
            page.screenshot(path=f".local/check-{width}.png", full_page=True)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.get_by_text("手动添加", exact=True).click()
        page.fill('[name=title]', "后端开发")
        page.fill('[name=url]', "https://www.zhipin.com/job_detail/sample.html")
        page.get_by_text("保存岗位").click()
        page.get_by_text("查看", exact=True).click()
        page.select_option("[name=stage]", label="待确认")
        page.get_by_text("保存进度").click()
        page.locator("[data-pick]").check()
        page.locator("#review").click()
        page.locator("[data-do=send]").wait_for()
        page.get_by_text("关闭", exact=True).click()
        page.get_by_text("简历与偏好", exact=True).click()
        page.fill("[name=text]", "示例简历")
        page.get_by_text("保存简历与偏好").click()
        page.get_by_text("简历与偏好已保存").wait_for()
        page.get_by_text("面试练习", exact=True).click()
        if Path(".local/data/bank.json").exists():
            page.get_by_text("抽一道题").click()
            page.locator("#answer").fill("示例回答")
            page.get_by_text("保存回答").click()
            page.get_by_text("已保存回答").wait_for()
        page.get_by_text("数据与工具").click()
        page.get_by_text("导入与导出").wait_for()
        assert not errors, errors
        print("browser checks passed")
        browser.close()
    finally:
        proc.terminate()
        proc.wait()


