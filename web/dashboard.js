const roleSuggestions = ["产品经理", "产品运营", "新媒体运营", "电商运营", "前端开发", "后端开发", "Java 开发", "Python 开发", "测试工程师", "数据分析", "UI 设计", "项目经理"];
const citySuggestions = ["北京", "上海", "广州", "深圳", "杭州", "成都", "武汉", "南京", "西安", "苏州", "重庆", "天津", "长沙", "郑州", "哈尔滨"];
const splitTerms = text => [...new Set(text.split(/[,，、;；\n]/).map(v => v.trim()).filter(Boolean))];
let analytics = false;
let draft;

function icon(path) {
  return `<svg width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.7" viewBox="0 0 24 24" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${path}"/></svg>`;
}
function dashboardHeader(p) {
  if (!draft) {
    const last = S.batches.search?.query;
    draft = last || {keywords: splitTerms(p.keyword), cities: splitTerms(p.city), sites: ["boss"], limit: 10};
  }
  const picker = (key, name, placeholder) => `<div class="multi" data-key="${key}">
    <label for="${key}">${name} <small>可多选</small></label>
    <div class="tokens"><div class="tags"></div><input id="${key}" type="text" autocomplete="off" maxlength="100" placeholder="${placeholder}" aria-expanded="false" aria-controls="${key}-menu">
    <button type="button" class="chevron" aria-label="展开${name}">${icon("M6 9l6 6 6-6")}</button></div>
    <div id="${key}-menu" class="menu" hidden></div></div>`;
  return `<header class="hero"><div class="row"><div class="symbol">${icon(icons["岗位工作台"])}</div>
    <div><h1>岗位工作台</h1><p>${p.text ? "已保存本地简历，提交前请核对站内简历。" : "可先搜索岗位，或在「简历与偏好」中导入简历。"}</p></div></div>
    <div class="row">${file("jobs","导入岗位",".csv,.xlsx,.db,.sqlite")}${btn("add","＋ 添加岗位","primary")}</div></header>
    <div class="switcher">${btn("mode:search","平台配置",!analytics?"active":"")}${btn("mode:analysis","投递分析",analytics?"active":"")}</div>
    ${analytics ? "" : `<form id="search" class="panel">
      <div class="bar"><h2>${icon("M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0ZM15 15l6 6")}搜索配置</h2>
      <small id="scope"></small></div>
      ${internshipControls()}
      <div class="search">${picker("keywords","目标岗位","选择或输入岗位")}${picker("cities","工作城市","不限城市")}
      ${field("limit","每站上限",draft.limit,"number",'min="1" max="50" required')}<button type="submit" class="primary">搜索岗位</button></div>
      <div class="row choices"><b>招聘平台</b>${Object.entries(S.sites).slice(0,5).map(([key,name])=>`<label><input type="checkbox" name="sites" value="${key}" ${draft.sites.includes(key)?"checked":""}>${name}</label>`).join("")}
      ${btn("all-sites","全选","link")}${btn("no-sites","清空","link")}</div>
      <small>回车添加自定义选项，多个词可用逗号分隔。搜索仅采集岗位，投递需单独确认。</small></form>`}
    <div id="activity"></div>${analytics?'<section id="analysis"></section>':""}`;
}

function updateScope() {
  if (!$("#search")) return;
  draft.sites = $$('#search input[name="sites"]:checked').map(el => el.value);
  const combinations = (draft.keywords.length || (draft.kind?.endsWith("实习") ? 1 : 0)) * (draft.cities.length || 1);
  const count = draft.sites.length;
  const limit = Number($("#search [name=limit]").value);
  if (limit >= 1 && limit <= 50) draft.limit = limit;
  $("#scope").textContent = !combinations ? `已选 ${count} 个平台 · 每站共用一个上限` :
    `${count} 个平台 · ${combinations} 组条件 / 站 · 最多新增 ${count * draft.limit} 个岗位` +
    (combinations > limit ? "（达到上限后跳过剩余组合）" : "");
}

function setupPicker(box) {
  const key = box.dataset.key, input = box.querySelector("input"), menu = box.querySelector(".menu");
  const presets = key === "keywords" ? roleSuggestions : citySuggestions;
  const selected = () => draft[key];
  function draw() {
    box.querySelector(".tags").innerHTML = selected().map((v,i) =>
      `<button type="button" data-remove="${i}" aria-label="移除${html(v)}">${html(v)} ×</button>`).join("");
    input.placeholder = selected().length ? "继续添加" : key === "cities" ? "不限城市" : "选择或输入岗位";
    const q = input.value.trim();
    const choices = [...new Set([...selected(), ...presets])].filter(v=>v.toLowerCase().includes(q.toLowerCase()));
    menu.innerHTML = `<div class="bar"><small>已选 ${selected().length} 项</small><button type="button" data-clear class="link">清空</button><button type="button" data-done class="link">完成</button></div>` +
      (q && !choices.includes(q) ? `<button type="button" class="add-term">＋ 添加 ${html(q)}</button>` : "") +
      choices.map(v=>`<label><input type="checkbox" value="${html(v)}" ${selected().includes(v)?"checked":""}>${html(v)}</label>`).join("");
    updateScope();
  }
  function open(show) {
    menu.hidden = !show;
    input.setAttribute("aria-expanded", String(show));
  }
  function set(values) {
    const cleaned = key === "cities" ? values.filter(v=>!["不限","全国"].includes(v)) : values;
    if (cleaned.length>30 || cleaned.some(v=>v.length>100)) {
      notify("每项最多 100 字，每栏最多选择 30 项");
      draw();
      return false;
    }
    draft[key] = cleaned;
    input.value = "";
    draw();
    return true;
  }
  function commit() {
    return !input.value.trim() || set([...new Set([...selected(), ...splitTerms(input.value)])]);
  }
  input.onfocus = input.onclick = () => open(true);
  input.oninput = () => {draw();open(true)};
  input.onpaste = e => {
    const text = e.clipboardData.getData("text");
    if (!/[,，、;；\n]/.test(text)) return;
    e.preventDefault();
    set([...new Set([...selected(), ...splitTerms(input.value + text)])]);
  };
  input.onkeydown = e => {
    if (e.isComposing) return;
    if (["Enter",",","，","、",";","；"].includes(e.key)) {
      e.preventDefault();
      commit();
    } else if (e.key==="Escape") open(false);
    else if (e.key==="Backspace" && !input.value) set(selected().slice(0,-1));
  };
  box.querySelector(".chevron").onclick = () => {
    if (menu.hidden) {input.focus();open(true)} else open(false);
  };
  box.onclick = e => {
    const remove = e.target.closest("[data-remove]");
    if (remove) set(selected().filter((_,i)=>i!==Number(remove.dataset.remove)));
    if (e.target.hasAttribute("data-clear")) set([]);
    if (e.target.hasAttribute("data-done")) box.finish();
    if (e.target.matches(".add-term")) commit();
  };
  menu.onchange = e => {
    const el = e.target;
    const y = menu.scrollTop;
    set(el.checked ? [...selected(),el.value] : selected().filter(v=>v!==el.value));
    menu.scrollTop=y;
    input.focus({preventScroll:true});
  };
  box.finish = () => {open(false); return commit()};
  box.addEventListener("focusout",()=>setTimeout(()=>{
    if (box.isConnected && !box.contains(document.activeElement)) box.finish();
  },0));
  draw();
}
document.addEventListener("pointerdown",e=>{
  $$(".multi").forEach(box=>{if(!box.contains(e.target))box.finish()});
});
function setupSearch() {
  if (!$("#search")) return;
  $$(".multi").forEach(setupPicker);
  bindInternships();
  $("#search").addEventListener("input",updateScope);
  updateScope();
}

const outcomeText = {
  queued:"排队中", login:"等待登录", searching:"搜索中", done:"已搜索", capped:"已达上限",
  no_login:"登录未完成", not_run:"未执行", sending:"执行中", uncertain:"结果待核实",
  submitted:"已执行", already:"此前已处理", skipped:"已跳过", partial:"部分完成",
  limit:"平台限额", needs_login:"需要登录", failed:"执行失败"
};
const runText = {running:"进行中", completed:"已完成", partial:"部分完成", interrupted:"已中断", stopped:"已停止"};
function activityCard(kind, batch) {
  const sending = kind==="delivery";
  const title = sending?"投递进度":"搜索进度";
  const symbol = icon(sending?"M3 11 21 3l-8 18-3-7-7-3Zm7 3L21 3":"M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0ZM15 15l6 6");
  if (!batch) {
    const ready = S.jobs.filter(eligible).length;
    return `<section class="activity idle"><div class="bar"><h2>${symbol}${title}</h2><span>${ready} 个岗位待确认</span></div>
    <p>尚未开始投递。将岗位存为「待确认」，在清单中勾选后点击「核对投递」。</p></section>`;
  }
  const items = batch.items, total = items.length;
  const count = (...states) => items.filter(i=>states.includes(i.status)).length;
  const done = total-count("queued","login","sending","searching","not_run","uncertain");
  const pct = Math.floor(done/total*100);
  const live = batch.status==="running";
  const active = live && items.find(i=>["login","sending","searching"].includes(i.status));
  const job = active && S.jobs.find(j=>j.id===active.id);
  const current = job ? [S.sites[active.site],job.company,job.title,active.step||outcomeText[active.status]].filter(Boolean).join(" · ") : batch.message;
  const stats = sending ? [
    ["已执行",count("submitted")],["此前已处理",count("already")],
    ...(count("partial")?[["部分完成",count("partial")]]:[]),
    ["异常或跳过",count("failed","skipped","limit","needs_login","no_login")],
    ["中断待核实",count("uncertain")],[live?"排队中":"未执行",count("not_run","queued")]
  ] : [["新增岗位",items.reduce((sum,i)=>sum+i.added,0)],["已搜索",count("done")],["未搜索",count("no_login","capped","not_run","failed")]];
  const opened = $("#details-"+kind)?.open ?? (analytics && sending);
  const details = items.map(item=>{
    const j = sending ? byId(item.id) : null;
    const name = j ? [asksInternship(item.action)&&contactModes[item.action],j.title,j.company].filter(Boolean).join(" · ") : [item.keyword,item.city||"不限城市"].join(" · ");
    const result = j ? (item.result || "") : item.error || (item.status==="done"?("新增 "+item.added+" 个岗位"):"");
    return `<div class="batch-row"><span>${html(S.sites[item.site])}</span><div>${html(name)}<small>${html(result)}</small></div><span>${html(outcomeText[item.status])}</span>${j?btn("open:"+j.id,j.stage,"link"):""}</div>`;
  }).join("");
  return `<section class="activity">
    <div class="bar"><h2>${symbol}${title}<small class="phase ${live?"live":""}">${runText[batch.status]}</small></h2>
    <div class="row"><span>已处理 ${done} / ${total} ${sending?"个岗位":"组条件"}</span><strong>${pct}%</strong>
    ${live?btn("stop","停止任务","stop"):""}</div></div>
    <progress max="${total}" value="${done}" aria-label="${title}"></progress>
    <div class="row counts">${stats.map(([label,n])=>`<span>${label} <b>${n}</b></span>`).join("")}</div>
    <p role="status">${html(current)}</p>
    <details id="details-${kind}" ${opened?"open":""}><summary>${sending?"逐岗结果":"组合明细"} · ${html(batch.started.replace("T"," "))}</summary>${details}</details>
    </section>`;
}
function updateActivity() {
  const runs = S.batches || {};
  const live=Object.values(runs).find(r=>r.status==="running");
  $("#task").innerHTML = live && tab!=="岗位工作台" ? `<div class="bar"><span>${html(live.message)}</span>${btn("stop","停止任务")}</div>`:"";
  if (!$("#activity")) return;
  if ($("#search")) $("#search button[type=submit]").disabled=S.busy;
  const delivery=activityCard("delivery",runs.delivery);
  const search=runs.search?activityCard("search",runs.search):"";
  $("#activity").innerHTML = runs.search?.status==="running" ? search+delivery : delivery+search;
  if (!$("#analysis")) return;
  const stages=["待确认","待核实","已沟通","已投递","已回复","面试","Offer"];
  $("#analysis").innerHTML = `<h2>${icon("M4 20V9m7 11V4m7 16v-7")}各平台投递情况</h2><p>按岗位清单当前阶段统计，每个岗位只计一次。</p>
    <div class="table-scroll"><table><thead><tr><th>平台</th>${stages.map(a=>`<th>${a}</th>`).join("")}</tr></thead><tbody>`+
    Object.entries(S.sites).filter(([k],i)=>i<5||S.jobs.some(j=>j.site===k)).map(([k,name])=>
    `<tr><th>${name}</th>${stages.map(a=>`<td>${S.jobs.filter(j=>j.site===k&&j.stage===a).length}</td>`).join("")}</tr>`).join("")+"</tbody></table></div>";
}
