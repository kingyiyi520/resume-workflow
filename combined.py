"""Resume-only second step for a user-confirmed internship inquiry."""
import re
from urllib.parse import urlsplit

from playwright.async_api import Error, TimeoutError
from findjobs.models import Platform
from findjobs.platforms import ApplyOutcome, ApplyResult, lagou, liepin
from integrations import platform

DIRECT = {Platform.LIEPIN: liepin.SEL_APPLY_BTN, Platform.LAGOU: lagou.SEL_APPLY_BTN}
CHAT = ".chat-conversation, .chat-window, .chat-wrap, .chat-container, .chat-dialog, .chat-box, [role=dialog]"
MESSAGES = ".chat-message-list, .chat-content, .im-message-item, .message-item, .message-list, .chat-history, .message-content"
DIALOG = "[role=dialog], .dialog-container, .dialog-wrap, .ant-modal-content, .modal-content, .el-dialog"
WAITING = re.compile(r"等待对方同意|对方同意后才能发送|已发送.*简历请求|已申请发送.*简历|等待对方确认|对方同意后.*简历")
BLOCKED = re.compile(r"安全验证|请完成验证|请先登录|投递次数已达上限|今日投递已达上限")
SENT = re.compile(r"^(?:(?:你|您)?已(?:向对方)?(?:发送|投递)了?(?:附件|在线)?简历|(?:附件|在线)?简历(?:已发送|发送成功|投递成功)|投递成功|已投递|已应聘|已申请)[。！!]?$")


def skip(message):
    return ApplyResult(outcome=ApplyOutcome.SKIPPED, message=message)


async def click_resume(page, button, job):
    # Only act on one explicit control. Never fall back to a second greeting.
    in_chat = job.platform == Platform.BOSS
    sent = page.get_by_text(SENT).filter(visible=True)
    waiting = page.get_by_text(WAITING).filter(visible=True)
    blocked = page.get_by_text(BLOCKED).filter(visible=True)
    dialog = page.locator(DIALOG).filter(has_text=re.compile("简历|投递"), visible=True)
    if await blocked.count():
        return ApplyResult(outcome=ApplyOutcome.LIMIT_REACHED, message="平台要求验证或已达限额，未投简历")
    if await waiting.count():
        return skip("简历待对方同意，请到原站跟进")
    if await sent.count() or await dialog.count():
        return skip("已有投递标记或弹窗，未重复操作，请核实简历")
    if await button.count() != 1 or not await button.is_enabled():
        return skip("未找到唯一可用的简历入口，请在原站手动发送")
    if platform(page.url) != job.platform.value or (
            not in_chat and urlsplit(page.url)[:3] != urlsplit(job.url)[:3]):
        return skip("岗位链接已跳转，未投简历")
    await button.click(timeout=4000)
    for attempt in range(2):
        signal = sent.or_(waiting).or_(blocked)
        if not attempt:
            signal = signal.or_(dialog)
        try:
            await signal.first.wait_for(state="visible", timeout=4500)
        except TimeoutError:
            break
        if await blocked.count():
            return ApplyResult(outcome=ApplyOutcome.LIMIT_REACHED, message="遇到验证或限额，请核实简历状态")
        if await waiting.count():
            return skip("简历待对方同意，请到原站跟进")
        if await sent.count() and platform(page.url) == job.platform.value:
            return ApplyResult(outcome=ApplyOutcome.SUBMITTED, confirmed=True, message="平台提示简历已发送或投递，请核实")
        if attempt or await dialog.count() != 1 or platform(page.url) != job.platform.value:
            break
        choice = dialog.locator("select, input[type=file], input[type=radio], [role=radio], [role=combobox], .resume-item")
        if await choice.count() or re.search("选择.*简历|上传简历|更换简历", await dialog.inner_text()):
            return skip("需要选择简历，请在原站手动完成")
        label = r"^(确认发送|发送简历|发送)$" if in_chat else r"^(确认投递|投递简历|投递)$"
        confirm = dialog.get_by_role("button", name=re.compile(label)).filter(visible=True)
        if await confirm.count() != 1:
            break
        await confirm.click(timeout=4000)
    return skip("未看到简历发送成功提示，请核实后再操作")


async def submit_resume(page, job, question):
    try:
        if platform(page.url) != job.platform.value:
            return skip("会话已跳转，未投简历")
        # A click on 'send' alone does not establish that the question appeared.
        history = page.locator(MESSAGES)
        exact = page.get_by_text(question, exact=True)
        bubble = history.get_by_text(question, exact=True).or_(history.and_(exact)).filter(visible=True)
        try:
            await bubble.first.wait_for(state="visible", timeout=3000)
        except TimeoutError:
            return skip("未在聊天记录中找到问句，未投简历")
        if await bubble.count() != 1 or await page.get_by_text(re.compile("消息发送失败|发送失败|请重新发送")).filter(visible=True).count():
            return skip("问句状态不明确，未投简历")
        if job.platform == Platform.BOSS:
            panel = page.locator(CHAT).filter(has=bubble)
            button = panel.locator("button, a, [role=button], .chat-op li, .chat-op span, .btn-resume").filter(
                has_text=re.compile(r"^\s*发(?:送)?(?:附件|在线)?简历\s*$"), visible=True)
            return await click_resume(page, button, job)
        if job.platform not in DIRECT:
            return skip("该平台需要手动投递简历")
        # Reload the approved job, without the chat overlay or chat fallback.
        detail = await page.context.new_page()
        try:
            await detail.goto(job.url, wait_until="domcontentloaded")
            if urlsplit(detail.url)[:3] != urlsplit(job.url)[:3]:
                return skip("岗位链接已跳转，未投简历")
            button = detail.locator(DIRECT[job.platform]).filter(
                has_text=re.compile(r"^\s*(投递简历|立即投递|申请职位)\s*$"), visible=True)
            try:
                await button.first.wait_for(state="visible", timeout=3500)
            except TimeoutError:
                pass
            return await click_resume(detail, button, job)
        finally:
            await detail.close()
    except (Error, ValueError):
        return ApplyResult(outcome=ApplyOutcome.FAILED, message="页面异常，简历发送结果待核实")
