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
        page.locator('[data-do="availability"]').click()
        page.fill('[name="days"]', "4")
        page.fill('[name="months"]', "6")
        page.locator('[name="conversion"]').check()
        page.get_by_text("保存实习偏好", exact=True).click()
        page.get_by_text("每周 4 天", exact=False).first.wait_for()
        page.locator('[name=kind][value="实习"]').check()
        assert page.locator('[name=contact][value=inquire]').is_checked()
        page.locator("#keywords").click()
        page.locator('#keywords-menu [value="产品经理"]').check()
        page.locator('#keywords-menu [value="产品运营"]').check()
        page.locator("#keywords").fill("设计、运营，运营")
        page.locator("#keywords").press("Enter")
        page.get_by_role("button", name="移除设计", exact=True).click()
        page.locator("#cities").click()
        page.locator('#cities-menu [value="上海"]').check()
        page.locator('#cities-menu [value="杭州"]').check()
        page.locator('#cities-menu [data-done]').click()
        page.locator('[data-do="all-sites"]').click()
        assert page.locator("[name=sites]:checked").count() == 5
        page.locator('[data-do="no-sites"]').click()
        assert page.locator("[name=sites]:checked").count() == 0
        page.locator('[name=sites][value=boss]').check()
        page.locator('[name=sites][value=liepin]').check()
        requests = []
        def intercept(route):
            requests.append(route.request.post_data_json)
            route.fulfill(json={})
        page.route("**/api/search", intercept)
        page.get_by_text("搜索岗位", exact=True).click()
        page.wait_for_timeout(350)
        assert requests == [{"sites": ["boss", "liepin"], "keywords": ["产品经理", "产品运营", "运营"],
                             "cities": ["上海", "杭州"], "limit": 10,
                             "kind": "实习", "action": "inquire"}], requests
        page.locator('[name=contact][value=inquire_apply]').check()
        page.locator('[name=kind][value="暑期实习"]').check()
        page.get_by_text("搜索岗位", exact=True).click()
        page.wait_for_timeout(350)
        assert requests[-1]["action"] == "inquire_apply" and requests[-1]["kind"] == "暑期实习"
        page.get_by_text("投递分析", exact=True).click()
        page.get_by_text("各平台投递情况", exact=True).wait_for()
        page.get_by_text("平台配置", exact=True).click()
        assert page.locator(".tags button").count() == 5
        for width in [1440, 960, 390]:
            page.set_viewport_size({"width": width, "height": 840})
            page.screenshot(path=f".local/check-{width}.png", full_page=True)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.get_by_text("手动添加", exact=True).click()
        page.fill('[name=title]', "后端开发")
        page.fill('[name=url]', "https://www.zhipin.com/job_detail/sample.html")
        page.get_by_text("保存岗位").click()
        page.get_by_text("问实习", exact=True).click()
        assert page.locator('#edit [name=action]').input_value()=="inquire"
        text=page.locator('[name=inquiry_text]').input_value()
        assert "也招实习生吗" in text and "每周可到岗4天" in text and "转正" in text
        page.locator("#review-inquiry").click()
        page.get_by_text("确认发送实习问句", exact=True).wait_for()
        page.locator("#modal").screenshot(path=".local/intern-preview.png")
        page.get_by_text("关闭", exact=True).click()
        page.get_by_text("问实习", exact=True).click()
        page.select_option("#edit [name=action]", "inquire_apply")
        page.get_by_text("核对问句与简历", exact=True).click()
        page.get_by_text("确认询问并投简历", exact=True).wait_for()
        assert "站内简历" in page.locator("#modal pre").inner_text()
        assert text in page.locator("#modal pre").inner_text()
        page.locator("#modal").screenshot(path=".local/combined-preview.png")
        page.get_by_text("关闭", exact=True).click()
        page.get_by_text("查看", exact=True).click()
        page.select_option("#edit [name=action]", "apply")
        page.select_option("[name=stage]", label="待确认")
        page.get_by_text("保存进度").click()
        page.locator("[data-pick]").check()
        page.locator("#review").click()
        page.locator("[data-do=send]").wait_for()
        page.get_by_text("关闭", exact=True).click()
        # Render a delivery in progress from synthetic state only.
        page.evaluate("""() => {
          const j=S.jobs[0];
          S.jobs=[{...j,stage:"待核实",attempted:true},{...j,id:'second',title:'数据分析',stage:'待核实',attempted:true},{...j,id:'third',title:'产品经理'}];
          picked.clear();
          S.busy=true;
          S.batches.delivery={status:'running',started:'2026-12-13T10:00:00',items:[
            {id:j.id,site:'boss',action:'inquire_apply',status:'partial',result:'已尝试询问 · 简历待对方同意'},
            {id:'second',site:'boss',status:'sending',step:'2/2 正在投递站内简历'},{id:'third',site:'boss',status:'queued'}]};
          updateActivity();list();
          S.busy=false;
        }""")
        assert page.locator('progress[aria-label="投递进度"]').get_attribute("value") == "1"
        page.locator("#details-delivery summary").click()
        page.get_by_text("已尝试询问 · 简历待对方同意", exact=True).wait_for()
        page.get_by_text("2/2 正在投递站内简历", exact=False).first.wait_for()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.set_viewport_size({"width": 1440, "height": 960})
        page.evaluate("window.scrollTo(0,0)")
        page.screenshot(path=".local/demo-progress.png")
        page.reload()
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


