const $ = (s) => document.querySelector(s),
  $$ = (s) => [...document.querySelectorAll(s)];
const html = (x) =>
  String(x ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const modal = $("#modal"),
  main = $("#content");
let S,
  tab = "岗位工作台",
  timer,
  filter = "",
  word = "",
  site = "",
  picked = new Set(),
  quiz;
const icons = {
  岗位工作台: "M3 6h18v14H3zM8 6V3h8v3M3 11h18M10 11v2h4v-2",
  简历与偏好: "M5 3h10l4 4v14H5zM14 3v6h5M9 12h6M9 16h6",
  面试练习: "M3 4h18v13H9l-5 4v-4H3zM8 9h8M8 13h5",
  操作记录: "M5 5a9 9 0 1 1-2 10M5 1v5H1M12 7v6l4 2",
  数据与工具: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
};
const btn = (action, text, cls = "") =>
  `<button type="button" class="${cls}" data-do="${html(action)}">${html(text)}</button>`;
const field = (name, label, value = "", type = "text", attrs = "") =>
  `<label><span>${label}</span><input name="${name}" type="${type}" value="${html(value)}" ${attrs}></label>`;
const area = (name, label, value = "", lines = 4) =>
  `<label class="full"><span>${label}</span><textarea name="${name}" rows="${lines}">${html(value)}</textarea></label>`;
const file = (kind, label, accept) =>
  `<label class="file">${label}<input type="file" data-import="${kind}" accept="${accept}" hidden></label>`;
const options = (arr, v) =>
  arr
    .map((x) => `<option ${v === x ? "selected" : ""}>${html(x)}</option>`)
    .join("");
const head = (title, desc = "", controls = "") =>
  `<header><div><h1>${html(title)}</h1>${desc ? "<p>" + html(desc) + "</p>" : ""}</div><div class="row">${controls}</div></header>`;
function popup(title, content) {
  modal.innerHTML = head(title, "", btn("close", "关闭")) + content;
  modal.showModal();
}
function notify(message) {
  if (modal.open) {
    let p = modal.querySelector(".feedback");
    if (!p) {
      p = document.createElement("p");
      p.className = "feedback";
      modal.append(p);
    }
    p.textContent = message;
    p.scrollIntoView({ block: "nearest" });
    return;
  }
  const n = $("#notice");
  n.textContent = message;
  n.hidden = false;
  clearTimeout(timer);
  timer = setTimeout(() => (n.hidden = true), 4500);
}
async function api(path, data) {
  const headers = { "X-Workflow": "local" },
    opt = { headers };
  if (data !== undefined) {
    opt.method = "POST";
    if (data instanceof FormData) opt.body = data;
    else {
      headers["Content-Type"] = "application/json";
      opt.body = JSON.stringify(data);
    }
  }
  const res = await fetch("/api/" + path, opt);
  if (!res.ok) {
    const d = await res.json().catch(() => ({}));
    throw Error(
      typeof d.detail === "string" ? d.detail : "请检查填写内容或刷新后重试",
    );
  }
  return path === "export" ? res.blob() : res.json();
}
function download(data, name) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(data);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
async function refresh(redraw = true) {
  S = await api("state");
  if (redraw) render();
  else updateActivity();
}
function render() {
  $("#nav").innerHTML = Object.entries(icons)
    .map(
      ([name, d]) =>
        `<button data-do="tab:${name}" class="${tab === name ? "on" : ""}"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-width="1.6"><path d="${d}"/></svg>${name}</button>`,
    )
    .join("");
  const p = S.profile;
  if (tab === "岗位工作台") {
    main.innerHTML =
      dashboardHeader(p) + `
 <section class="metrics"></section>
 <section><div class="bar"><h2>岗位清单</h2><div class="row">${btn("export", "导出 CSV")}<button type="button" id="review" class="primary" data-do="review">核对投递</button></div></div>
 <div id="filters"><input id="word" type="search" aria-label="搜索清单" placeholder="查找岗位或公司" value="${html(word)}"><select aria-label="筛选平台" id="platform"><option value="">全部平台</option>${Object.entries(
   S.sites,
 )
   .map(
     ([k, n]) =>
       `<option value="${k}" ${k === site ? "selected" : ""}>${n}</option>`,
   )
   .join(
     "",
   )}</select>${internshipFilters()}<select aria-label="筛选进度" id="stage"><option value="">所有进度</option>${options([...S.stages, "已筛除"], filter)}</select></div>
 <div id="list"></div></section>`;
    setupSearch();
    $("#intern-filter").onchange=e=>{internFilter=e.target.value;list()};
    $("#word").oninput = (e) => {
      word = e.target.value;
      list();
    };
    $("#platform").onchange = (e) => {
      site = e.target.value;
      list();
    };
    $("#stage").onchange = (e) => {
      filter = e.target.value;
      list();
    };
    list();
  } else if (tab === "简历与偏好") {
    main.innerHTML =
      head(
        tab,
        "上传文件会提取正文，请检查后保存。",
        file("resume", "导入简历", ".docx,.pdf,.md,.txt") +
          btn("md", "导出 Markdown"),
      ) +
      `<form id="profile"><section class="grid">${field("name", "姓名", p.name)}${field("phone", "电话", p.phone)}${field("email", "邮箱", p.email, "email")}${field("skills", "技能关键词，用逗号分隔", p.skills)}${area("text", "简历正文", p.text, 9)}</section>
 <section class="grid">${field("keyword", "目标岗位", p.keyword)}${field("city", "期望城市", p.city)}${field("minimum", "最低月薪（千元，0 表示不限）", p.minimum, "number", 'min="0" step="0.1"')}${field("exclude", "排除词，用逗号分隔", p.exclude)}${field("blacklist", "公司黑名单，用逗号分隔", p.blacklist)}<label><input name="outsourcing" type="checkbox" ${p.outsourcing ? "checked" : ""}>过滤外包、中介和驻场</label>${area("greeting", "默认招呼语，可使用 {岗位} 和 {公司}", p.greeting, 3)}</section>
 <button class="primary">保存简历与偏好</button></form>`;
  } else if (tab === "操作记录") {
    main.innerHTML =
      head(tab, "最近 100 条本地记录", btn("refresh", "刷新")) +
      "<section>" +
      (S.events
        .map(
          ([t, e]) =>
            `<div class="line"><small>${html(t)}</small><div>${html(e)}</div></div>`,
        )
        .join("") || "还没有操作记录。") +
      "</section>";
  } else if (tab === "面试练习") {
    main.innerHTML =
      head(
        tab,
        S.bank
          ? "从本地中文面试题库抽题，参考答案未经核实。"
          : "题库尚未安装，请运行 setup.ps1。",
      ) +
      `<section><form class="row" id="quiz">${field("q", "题目关键词", "", "search", 'placeholder="例如 项目、Python"')}<button class="primary">抽一道题</button></form><div id="question"></div></section>
 <section><h2>练习记录</h2>${S.practice.map((a) => `<details><summary>${html(a.text)}</summary><pre>${html(a.answer)}</pre></details>`).join("") || "<p>完成练习后，可在这里回顾回答。</p>"}</section>`;
  } else {
    main.innerHTML =
      head(tab, "导入仅在本机处理。重复岗位将跳过。") +
      `<section><div class="bar"><h2>导入与导出</h2><div class="row">${file("jobs", "选择文件", ".csv,.xlsx,.db,.sqlite")}${btn("export", "导出岗位 CSV")}</div></div>
 <div class="row gap">${Object.keys(S.tools)
   .filter((k) => S.tools[k])
   .map((k) => btn("launch:" + k, "打开 " + k))
   .join("")}${S.tools.GetJobs ? btn("sync", "读取 Get Jobs 岗位") : ""}</div>
 <small>独立组件单独登录，使用各自的设置与数据。Get Jobs 仅限非商业用途。</small>
 <div class="line"><b>BossClaw</b><p>导入岗位明细 CSV，包含公司、岗位、城市和投递状态。面试题库已接入「面试练习」。</p></div>
 <div class="line"><b>GoodJob</b><p>导入岗位表 XLSX。简历可通过 Markdown 交换。</p></div>
 <div class="line"><b>Get Jobs</b><p>导入 getjobs.db 中的四个平台岗位，不读取 Cookie 或密钥。</p></div>
 <div class="line"><b>FindJobs</b><p>内置五个招聘平台和企业官网表单适配器。官网岗位请手动添加 HTTPS 链接。实习僧和牛客需前往原站投递。</p></div></section>
 <section><h2>模型设置</h2><p>${S.ai ? "已配置模型。" : "尚未配置模型，请按 README 设置环境变量。"}只有点击 AI 功能时，才会将简历正文和相关材料发给所配置的模型。</p><p>技能覆盖率在本地计算，按岗位描述及标题中出现的技能数占简历技能数的比例显示。</p></section>`;
  }
  updateActivity();
}
function list() {
  let base = S.jobs.filter(
    (j) =>
      matchesIntern(j) && (!site || j.site === site) &&
      (j.title + " " + j.company).toLowerCase().includes(word.toLowerCase()),
  );
  const included = (j, f) =>
    !f || (f === "已筛除" ? !!j.reason : j.stage === f);
  $(".metrics").innerHTML = ["", "待确认", "已沟通", "已投递", "面试", "Offer"]
    .map(
      (f) =>
        `<button data-do="filter:${f}" class="${filter === f ? "on" : ""}">${f || "全部岗位"}<b>${base.filter((j) => included(j, f)).length}</b></button>`,
    )
    .join("");
  const visible = base
    .filter((j) => included(j, filter))
    .sort(
      (a, b) =>
        Number(!!a.reason) - Number(!!b.reason) ||
        (b.score ?? -1) - (a.score ?? -1),
    );
  $("#review").textContent =
    "核对投递" + (picked.size ? " (" + picked.size + ")" : "");
  $("#review").disabled = !picked.size || S.busy;
  $("#list").innerHTML = visible.length
    ? `<div class="entry head"><i></i><small>岗位 / 公司</small><small>平台</small><small>城市 / 薪资</small><small class="num">技能覆盖</small><small>进度</small></div>` +
      visible
        .map(
          (j) => `<div class="entry">
 <div>${eligible(j) ? `<input type="checkbox" aria-label="选择${html(j.title)}" data-pick="${j.id}" ${picked.has(j.id) ? "checked" : ""}>` : ""}</div>
 <div class="company"><b>${html(j.title)}</b><small>${html(j.company)} ${html(j.reason)}</small>${internInfo(j)}</div><span>${S.sites[j.site]}</span><div>${html(j.city)} <small>${html(j.salary)}</small></div><div class="num blue">${j.score == null ? "—" : j.score + "%"}</div><span>${j.stage}</span><div class="job-actions">${btn("open:" + j.id, "查看")}${!j.attempted && j.reply==="未询问" && j.kind!=="不招实习" ? btn("ask:"+j.id,"问实习","link"):""}</div></div>`,
        )
        .join("")
    : `<div class="empty"><h2>${S.jobs.length ? "没有符合条件的岗位" : "还没有岗位"}</h2><p>${S.jobs.length ? "换个关键词，或清除筛选条件。" : "搜索、导入或手动添加后，岗位会显示在这里。"}</p>${S.jobs.length ? btn("clear", "清除筛选") : btn("tab:简历与偏好", "完善简历") + btn("add", "手动添加")}</div>`;
}
const eligible = (j) =>
  j.stage === "待确认" &&
  j.url &&
  !j.reason &&
  !j.attempted &&
  (!asksInternship(j.action) || (isChatSite(j) && j.reply==="未询问" && j.kind!=="不招实习")) &&
  !["shixi", "nowcoder"].includes(j.site);
const byId = (id) => S.jobs.find((j) => j.id === id);
function detail(j, ask=false) {
  popup(
    j.title,
    `<p>${html([j.company, j.city, j.salary, S.sites[j.site]].filter(Boolean).join(" · "))}</p>
 ${j.url ? `<a href="${html(j.url)}" target="_blank" rel="noreferrer">打开原岗位 ↗</a>` : ""}
 <p>${html(j.reason || "技能命中 " + (j.hits.join("、") || "暂无"))}</p>
 ${j.attempted ? "<p>此岗位已执行过，不会再次自动发送。" + html(j.result) + "</p>" : ""}
 <form id="edit" data-id="${j.id}" class="grid">
 <label><span>进度</span><select name="stage">${options(S.stages, j.stage)}</select></label>${field("interview", "面试时间", j.interview, "datetime-local")}
 ${contactEditor(j,ask)}
 <div class="full">${internInfo(j)}</div>
 ${area("description", "岗位描述", j.description, 4)}${area("notes", "跟进备注", j.notes, 2)}
 <div class="full row"><button>保存进度</button><button class="primary" id="review-inquiry" hidden>核对实习问句</button><small id="contact-tip"></small></div></form>
 <details><summary>AI 匹配、简历定制与回复草稿</summary><p>会发送已保存的简历正文、岗位和填写的消息给配置的模型。</p>
 ${area("message", "招聘方消息（可选）", "", 2)}<div class="row">${btn("ai:match:" + j.id, "匹配分析")}${btn("ai:resume:" + j.id, "定制简历")}${btn("ai:reply:" + j.id, "回复草稿")}</div>
 <pre id="output"></pre>${btn("draft", "导出草稿")}</details>`,
  );
  bindContact(j);
}

let approved;
function reviewJobs(jobs) {
      if (!jobs.length || jobs.some(j => !j || !eligible(j))) throw Error("该岗位不满足发送条件，请检查筛选原因或沟通记录");
      if (jobs.length > 20) throw Error("每批最多核对 20 个岗位");
      const onlyAsk=jobs.every(j=>j.action==="inquire");
      const combined=jobs.filter(j=>j.action==="inquire_apply").length;
      approved = Object.fromEntries(jobs.map((j) => [j.id, j.approval]));
      popup(
        "核对 " + jobs.length + " 个岗位",
        (onlyAsk?"<p>仅发送以下实习问句，不点击简历投递。若没有聊天入口则跳过。</p>":"<p>确认后将以当前浏览器账号真实发送，请核对每个岗位的操作、链接和站内默认简历。</p>") +
          (combined?`<p>问实习并投简历的 ${combined} 个岗位仅使用站内简历。${combinedHint}</p>`:"") +
          jobs
            .map(
              (j) =>
                `<div class="line"><b>${html([j.title,j.company].filter(Boolean).join(" · "))}</b><p>${S.sites[j.site]} · <a href="${html(j.url)}" target="_blank" rel="noreferrer">${html(j.url)}</a></p><pre>${html(deliveryWording(j))}</pre></div>`,
            )
            .join("") +
          (jobs.some((j) => j.site === "generic")
            ? '<label class="gap">本批所有企业官网岗位共用附件（选填，PDF ≤ 10 MB）<input type="file" id="pdf" accept=".pdf"></label>'
            : "") +
          btn("send", onlyAsk?"确认发送实习问句":combined===jobs.length?"确认询问并投简历":"确认并实际发送", "primary"),
      );
    }

document.addEventListener("click", async (e) => {
  const action = e.target.closest("[data-do]")?.dataset.do;
  if (!action) return;
  const [cmd, arg, key] = action.split(":");
  try {
    if (cmd === "tab") {
      tab = arg;
      render();
      window.scrollTo(0, 0);
    }
    if (cmd === "mode") {
      analytics = arg === "analysis";
      render();
    }
    if (cmd === "all-sites" || cmd === "no-sites") {
      $$('#search input[name="sites"]').forEach(el => el.checked = cmd === "all-sites");
      updateScope();
    }
    if (cmd === "close") modal.close();
    if (cmd === "availability") editAvailability();
    if (cmd === "ask") detail(byId(arg),true);
    if (cmd === "launch") {
      await api("launch/" + arg, {});
      notify("正在启动 " + arg + "，如有异常请查看本地日志");
    }
    if (cmd === "sync") {
      const r = await api("sync", {});
      await refresh();
      notify("新增 " + r.count + " 个岗位");
    }
    if (cmd === "refresh") await refresh();
    if (cmd === "filter") {
      filter = arg;
      $("#stage").value = arg;
      list();
    }
    if (cmd === "clear") {
      word = site = filter = internFilter = "";
      render();
    }
    if (cmd === "md")
      download(new Blob([$("#profile").elements.text.value]), "简历.md");
    if (cmd === "export") download(await api("export"), "投递簿.csv");
    if (cmd === "stop") {
      await api("stop", {});
      await refresh();
    }
    if (cmd === "open") detail(byId(arg));
    if (cmd === "add")
      popup(
        "添加岗位",
        `<form class="grid" id="add">
 ${field("title", "岗位名称", "", "text", "required")}${field("company", "公司")}${field("city", "工作城市")}${field("salary", "月薪范围，如 15-20K")}
 <div class="full">${field("url", "岗位链接，按域名识别平台", "", "url", 'placeholder="https://"')}</div>${area("description", "岗位描述")}
 <div class="full"><button class="primary">保存岗位</button></div></form>`,
      );
    if (cmd === "review") {
      reviewJobs([...picked].map(byId));
    }
    if (cmd === "send") {
      const attachment = $("#pdf")?.files[0];
      let pdf = "";
      if (attachment) {
        if (attachment.size > 10000000) throw Error("PDF 附件不能超过 10 MB");
        pdf = await new Promise((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result.split(",")[1]);
          reader.onerror = () => reject(Error("附件读取失败"));
          reader.readAsDataURL(attachment);
        });
      }
      await api("send", { confirm: true, approvals: approved, pdf });
      picked.clear();
      modal.close();
      await refresh();
      $("#activity")?.scrollIntoView({block:"start"});
    }
    if (cmd === "practice") {
      await api("practice", { text: quiz.text, answer: $("#answer").value });
      await refresh();
      notify("已保存回答");
    }
    if (cmd === "ai") {
      const out = $("#output");
      out.textContent = "正在生成…";
      try {
        out.textContent = (
          await api("ai/" + key + "/" + arg, {
            message:
              arg === "coach"
                ? quiz.text + "\n" + $("#answer").value
                : $("[name=message]").value,
          })
        ).text;
      } catch (e) {
        out.textContent = e.message;
      }
    }
    if (cmd === "draft")
      download(new Blob([$("#output").textContent]), "求职草稿.md");
  } catch (e) {
    notify(e.message);
  }
});
document.addEventListener("change", async (e) => {
  const input = e.target;
  if (input.dataset.pick) {
    if (input.checked) picked.add(input.dataset.pick);
    else picked.delete(input.dataset.pick);
    list();
  }
  if (!input.dataset.import || !input.files[0]) return;
  const data = new FormData();
  data.append("file", input.files[0]);
  try {
    const r = await api("import/" + input.dataset.import, data);
    if ("text" in r) {
      const box = $("#profile").elements.text;
      if (
        !box.value ||
        confirm("替换编辑区里的简历正文？保存后才会写入本地。")
      ) {
        box.value = r.text;
        notify("已提取正文，请核对后保存");
      }
    } else {
      tab = "岗位工作台";
      word = site = filter = "";
      await refresh();
      notify("新增 " + r.count + " 个岗位");
    }
  } catch (e) {
    notify(e.message);
  } finally {
    input.value = "";
  }
});
document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target,
    f = new FormData(form),
    data = Object.fromEntries(f);
  try {
    if (form.id === "availability") {
      data.conversion=f.has("conversion");
      for (const key of ["start","days","months","minimum_day"]) {
        if(!data[key])data[key]=null;
      }
      await api("availability",data);
      picked.clear();
      modal.close();
      notify("实习偏好已保存");
    }
    if (form.id === "quiz") {
      quiz = await api("question?q=" + encodeURIComponent(data.q));
      $("#question").innerHTML =
        `<div class="line gap"><small>匹配 ${quiz.total} 道题</small><h2>${html(quiz.text)}</h2></div><textarea id="answer" rows="5" placeholder="写下你的回答"></textarea><div class="row gap">${btn("practice", "保存回答", "primary")}${btn("ai:coach:quiz", "AI 点评")}</div><pre id="output"></pre><details><summary>查看参考答案</summary><pre>${html(quiz.answer)}</pre></details>`;
      return;
    }
    if (form.id === "search") {
      if (!$$(".multi").every(box => box.finish())) return;
      updateScope();
      const terms = !draft.keywords.length && draft.kind?.endsWith("实习") ? [draft.kind] : draft.keywords;
      if (!terms.length) throw Error("请至少选择一个目标岗位");
      if (!draft.sites.length) throw Error("请至少选择一个平台");
      await api("search", {...draft, keywords:terms});
      await refresh();
      $("#activity")?.scrollIntoView({block:"nearest"});
      return;
    }
    if (form.id === "profile") {
      data.outsourcing = f.has("outsourcing");
      await api("profile", data);
      draft = {...(draft || S.batches.search?.query || {sites:["boss"],limit:10}),
        keywords:splitTerms(data.keyword),cities:splitTerms(data.city)};
      picked.clear();
      notify("简历与偏好已保存");
    }
    if (form.id === "add") {
      await api("jobs", data);
      word = site = filter = internFilter = "";
      modal.close();
    }
    if (form.id === "edit") {
      const review=e.submitter?.id==="review-inquiry";
      const job=byId(form.dataset.id);
      if(review){
        if(!asksInternship(data.action)||!data.inquiry_text.trim())throw Error("请填写实习问句");
        data.stage="待确认";
      }
      if(!job.attempted&&data.inquiry_text===job.template)data.inquiry_text="";
      if(job.attempted)delete data.inquiry_text;
      await api("jobs/" + form.dataset.id, data);
      picked.delete(form.dataset.id);
      modal.close();
      if(review){
        await refresh();
        reviewJobs([byId(form.dataset.id)]);
        return;
      }
    }
    await refresh();
  } catch (err) {
    notify(err.message);
  }
});
refresh().catch((e) => notify(e.message));
let polling = false;
setInterval(async () => {
  if (S?.busy && !polling)
    try {
      polling = true;
      await refresh(false);
      if (tab === "岗位工作台") list();
      if (tab === "操作记录") render();
    } catch (e) {
      notify("无法连接本地服务");
    } finally {
      polling = false;
    }
}, 1000);
