"""Read only the columns needed for the local job list."""
import csv
import io
import re
import sqlite3
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlsplit
from internships import INQUIRIES, REPLIES

SITES = {
    "boss": ("BOSS 直聘", "zhipin.com"),
    "liepin": ("猎聘", "liepin.com"),
    "zhilian": ("智联招聘", "zhaopin.com"),
    "job51": ("前程无忧", "51job.com"),
    "lagou": ("拉勾", "lagou.com"),
    "shixi": ("实习僧", "shixiseng.com"),
    "nowcoder": ("牛客", "nowcoder.com"),
    "generic": ("企业官网", ""),
}
STAGES = ["待筛选", "待确认", "待核实", "已沟通", "已投递", "已回复", "面试", "Offer", "已归档"]


def platform(url, label=""):
    parsed = urlsplit(url)
    if url and (parsed.scheme != "https" or not parsed.hostname or parsed.username or
                "\\" in url or any(c.isspace() for c in url)):
        raise ValueError("请使用完整的 HTTPS 岗位链接")
    host = parsed.hostname or ""
    for key, (name, domain) in SITES.items():
        if domain and (host == domain or host.endswith("." + domain)):
            return key
    for key, (name, _) in SITES.items():
        if key in label.lower() or name.replace(" ", "") in label.replace(" ", ""):
            return key
    return "generic"


def validate_archive(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(f.file_size for f in z.infolist()) > 64_000_000:
            raise ValueError("文档解压后超过 64 MB")


def resume_text(raw, suffix):
    if suffix == ".pdf":
        from pypdf import PdfReader
        text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(raw)).pages[:40])
    elif suffix == ".docx":
        from docx import Document
        validate_archive(raw)
        doc = Document(io.BytesIO(raw))
        text = "\n".join([p.text for p in doc.paragraphs] +
                         [c.text for t in doc.tables for row in t.rows for c in row.cells])
    elif suffix in (".md", ".txt"):
        text = raw.decode("utf-8-sig")
    else:
        raise ValueError("仅支持 PDF、DOCX、MD 或 TXT")
    if not text.strip():
        raise ValueError("没有读到文字，扫描件请先转为文本")
    return text.strip()[:50000]


def get_jobs(raw):
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "import.db"
        db.write_bytes(raw)
        c = sqlite3.connect(db.as_uri() + "?mode=ro&immutable=1", uri=True)
        try:
            c.execute("pragma trusted_schema=off")
            tables = {r[0] for r in c.execute("select name from sqlite_master where type='table'")}
            for site in ("boss", "liepin", "job51", "zhilian"):
                table = site + "_data"
                if table not in tables:
                    continue
                fields = [r[1] for r in c.execute(f"pragma table_info({table})") if r[1] in {
                    "company_name", "comp_name", "job_name", "job_title", "salary",
                    "job_salary_text", "location", "job_area", "job_url", "job_link",
                    "job_description", "delivery_status", "delivered"}]
                if fields:
                    for row in c.execute(f"select {','.join(fields)} from {table} limit 3000"):
                        yield dict(zip(fields, row), source=site)
        finally:
            c.close()


def rows(raw, suffix):
    if suffix in {".sqlite", ".db"}:
        yield from get_jobs(raw)
    elif suffix == ".csv":
        yield from csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    elif suffix == ".xlsx":
        import openpyxl
        validate_archive(raw)
        book = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
        try:
            values = book.active.iter_rows(values_only=True, max_col=50)
            names = next(values, [])
            for row in values:
                yield dict(zip(names, row))
        finally:
            book.close()
    else:
        raise ValueError("岗位支持 CSV、XLSX 或 Get Jobs 数据库")


def normalize(row):
    def pick(*names):
        return next((str(row[n]).strip() for n in names if row.get(n)), "")
    url = pick("岗位链接", "链接", "job_url", "job_link", "url")
    if url.startswith("http://"):
        url = "https://" + url[7:]
    site = platform(url, pick("来源平台", "平台", "source"))
    status = pick("当前阶段", "状态", "delivery_status", "delivered")
    if status not in STAGES:
        status = "待核实" if pick("投递时间") or status not in ("", "0", "未投递", "待处理") else "待筛选"
    reply = pick("实习回复")
    return dict(title=pick("岗位名称", "标题", "job_name", "job_title", "title"),
                action=next((k for k, label in INQUIRIES.items() if pick("沟通方式") == label), "apply"),
                reply=reply if reply in REPLIES else "未询问", interview=pick("面试时间"),
                company=pick("公司", "company_name", "comp_name", "company"),
                city=pick("城市", "Base地", "location", "job_area"),
                salary=pick("薪资", "薪资带", "salary", "job_salary_text"),
                description=pick("岗位描述", "job_description", "description"),
                notes=pick("备注"), site=site, url=url, stage=status)


def keywords(text):
    return list(dict.fromkeys(x.strip() for x in re.split("[,，、\\n;；]", text) if x.strip()))

