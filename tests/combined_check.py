"""Exercise the resume step against synthetic, fully intercepted pages only."""
import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import Job, Platform, submit_resume


async def check():
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel="msedge", headless=True)
        ctx = await browser.new_context(service_workers="block")
        page = await ctx.new_page()
        page.set_default_timeout(4500)
        question = "请问招实习生吗？"
        history = f'<div class="message-item"><span>{question}</span></div>'
        resume = '<button onclick="document.querySelector(\'.dialog-wrap\').hidden=false">发简历</button>'
        confirm = """<div hidden class="dialog-wrap">发送附件简历
        <button onclick="document.body.innerHTML='简历发送成功'">确认发送</button></div>"""
        async def intercept(route):
            await route.fulfill(content_type="text/html; charset=utf-8", body=html)
        await ctx.route("**/*", intercept)
        html = ""
        job = Job(platform=Platform.BOSS, url="https://www.zhipin.com/job_detail/sample", external_id="1")
        await page.goto(job.url)
        for content, expect in [
            (resume+confirm, "平台提示"),
            (resume+confirm.replace("发送附件简历", "选择附件简历"), "需要选择"),
            (resume+confirm.replace("简历发送成功", "等待对方同意"), "待对方同意"),
            (resume+resume+confirm, "唯一"),
            ('<button>发送</button>', "唯一"),
            ('<button>发简历</button>消息发送失败', "状态不明确"),
        ]:
            await page.set_content(f'<div class="chat-window">{history}{content}</div><button>发简历</button>')
            result = await submit_resume(page, job, question)
            assert expect in result.message and result.confirmed == (expect=="平台提示"), result
        await page.set_content(f'<div class="chat-window"><textarea>{question}</textarea>{resume}{confirm}</div>')
        assert "未在聊天记录" in (await submit_resume(page, job, question)).message
        for site in (Platform.LIEPIN, Platform.LAGOU):
            job = Job(platform=site, url=f"https://www.{site.value}.com/job/1", external_id="1")
            html = history
            await page.goto(job.url)
            html = """<button onclick="document.body.innerHTML='错误'">立即沟通</button>
            <button onclick="this.innerText='已投递'">投递简历</button>"""
            result = await submit_resume(page, job, question)
            assert result.confirmed, result
            assert len(ctx.pages)==1
        await browser.close()
        print("combined browser checks passed")


if __name__ == "__main__":
    asyncio.run(check())
