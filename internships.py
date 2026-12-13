"""Local internship search, availability and inquiry helpers."""
import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

CHAT_SITES = {"boss", "liepin", "lagou"}
JOB_TYPES = ("不限", "实习", "日常实习", "暑期实习", "寒假实习", "全职")
REPLIES = ("未询问", "待核实", "等待回复", "可以实习", "暂不招收", "稍后联系")
Action = Literal["apply", "inquire", "inquire_apply"]
INQUIRIES = {"inquire": "只问实习", "inquire_apply": "问实习并投简历"}
NO_INTERNS = re.compile(r"(?:不(?:接受|招收?|考虑|提供|支持|要)|谢绝|非|拒绝)(?:在校生|学生|短期|任何)?实习|实习生?勿扰|仅招全职")
INTERN = re.compile(r"实习|(?<![a-z])intern(?:ship)?s?(?![a-z])", re.I)
SEASONS = {"暑期实习": r"暑期|暑假|夏季|summer", "寒假实习": r"寒假|寒期|冬季|winter", "日常实习": r"日常|长期实习"}


class Availability(BaseModel):
    start: date | None = None
    days: int | None = Field(None, ge=1, le=7)
    months: int | None = Field(None, ge=1, le=36)
    conversion: bool = False
    minimum_day: int | None = Field(None, ge=0)


def search_words(terms, kind):
    if kind in ("不限", "全职"):
        return terms
    def expand(term):
        if kind == "实习" and INTERN.search(term):
            return term
        if kind in SEASONS and re.search(SEASONS[kind], term, re.I) and INTERN.search(term):
            return term
        base = re.sub(r"(?:日常|暑期|寒假)?实习生?$", "", term).strip()
        return f"{base} {kind}".strip()
    return list(dict.fromkeys(expand(word) for word in terms))


def classify(title, description):
    text = re.sub(r"\s+", "", title + " " + description)
    if NO_INTERNS.search(text):
        return "不招实习"
    if INTERN.search(title) or re.search(
            r"招聘实习|招募实习|实习岗位|接受实习|实习(?:生(?!经验|经历)|时间|周期|时长|补贴|工资|薪资)|(?:日常|暑期|暑假|寒假)实习|实习至少", text):
        return next((name for name, pat in SEASONS.items() if re.search(pat, text, re.I)), "实习")
    if "兼职" in title:
        return "兼职"
    return "全职" if "全职" in text else "未注明"


def matches(kind, label):
    if kind == "不限":
        return True
    if kind == "全职":
        return label in ("全职", "未注明", "不招实习")
    return label.endswith("实习") and label != "不招实习" if kind == "实习" else label == kind


def question(title, prefs):
    facts = []
    if prefs.start:
        facts.append(f"我可以从{prefs.start.year}年{prefs.start.month}月{prefs.start.day}日开始实习")
    if prefs.days:
        facts.append(f"每周可到岗{prefs.days}天")
    if prefs.months:
        facts.append(f"可连续实习{prefs.months}个月")
    details = ("，".join(facts) + "。") if facts else ""
    extra = "另外，实习结束后有转正机会吗？" if prefs.conversion else ""
    if title and INTERN.search(title):
        opening = f"您好，请问「{title}」目前还在招实习生吗？"
    elif title:
        opening = f"您好，我对「{title}」很感兴趣，请问这个岗位也招实习生吗？"
    else:
        opening = "您好，请问这个岗位也招实习生吗？"
    return opening + details + extra + "谢谢！"


def daily_range(salary):
    match = re.search(r"(?<![\d.])(\d{2,4})(?:[-~至—](\d{2,4}))?元?/(?:天|日)", re.sub(r"\s+", "", salary))
    if match:
        return int(match[1]), int(match[2] or match[1])
    return None


def clues(description, prefs):
    text = re.sub(r"\s+", "", description).translate(str.maketrans("一二三四五六七八九", "123456789"))
    days = re.search(r"(?:每周|一周|1周)(?:至少|最低|能|可|需|到岗|出勤|实习|保证|工作)*([1-7])天", text)
    months = re.search(r"实习(?:周期|时长|时间|期|至少|不少于|最低|连续|要求|为|[:：])*(\d{1,2})个?月", text)
    result = []
    for match, limit, unit in ((days, prefs.days, "天/周"), (months, prefs.months, "个月")):
        if match:
            result.append(match[1] + unit + ("（超过可用时间）" if limit and int(match[1]) > limit else ""))
    if re.search(r"(?:不可|不提供|没有|无|不能|不支持)转正", text):
        result.append("无转正机会")
    elif "转正" in text:
        result.append("提及转正")
    return result
