let internFilter = "";
function internshipControls() {
  const a = S.availability;
  const summary = [a.start && `${a.start} 起`, a.days && `每周 ${a.days} 天`,
    a.months && `实习 ${a.months} 个月`, a.minimum_day && `日薪 ≥ ${a.minimum_day} 元`,
    a.conversion && "询问转正"].filter(Boolean).join(" · ");
  return `<div class="intern-config">
    <div class="row">
      <b>岗位类型</b>
      <div class="kind-options">${S.kinds.map(kind=>`<label><input type="radio" name="kind" value="${kind}"
          ${(draft.kind||"不限")===kind?"checked":""}><span>${kind}</span></label>`).join("")}</div>
      ${btn("availability","实习偏好","link")}
    </div>
    <div class="row"><label><input type="checkbox" name="inquire" ${draft.action==="inquire"?"checked":""}>新岗位只问实习，不投简历</label>
    <small>${html(summary || "可填写到岗时间、每周出勤和实习时长")}</small></div>
    <small id="intern-hint"></small></div>`;
}

function bindInternships() {
  const form = $("#search");
  if (!form) return;
  const hint = () => {
    $("#intern-hint").textContent = form.elements.inquire.checked ?
      "只尝试在 BOSS 直聘、猎聘、拉勾发起聊天。其他平台可复制问句。想询问普通岗位，请选「不限」。" :
      "按常规流程投递。招聘网站可能会直接使用站内简历。";
  };
  form.onchange = e => {
    if(e.target.name==="kind"){
      draft.kind=e.target.value;
      if (draft.kind.endsWith("实习")) form.elements.inquire.checked=true;
      $("#keywords").placeholder=draft.keywords.length?"继续添加":draft.kind.endsWith("实习")?"留空搜索此类实习":"选择或输入岗位";
    }
    if(["kind","inquire"].includes(e.target.name)){
      draft.action=form.elements.inquire.checked?"inquire":"apply";
      hint();
      updateScope();
    }
  };
  hint();
}

function editAvailability() {
  const a=S.availability;
  popup("实习偏好",`<form id="availability" class="grid">
    ${field("start","最早到岗日期",a.start||"","date")}
    ${field("days","每周可到岗（天）",a.days||"","number",'min="1" max="7" placeholder="1 至 7"')}
    ${field("months","可连续实习（月）",a.months||"","number",'min="1" max="36" placeholder="例如 3"')}
    ${field("minimum_day","最低日薪（元）",a.minimum_day||"","number",'min="0" placeholder="不限"')}
    <label class="full"><input type="checkbox" name="conversion" ${a.conversion?"checked":""}>询问实习结束后是否有转正机会</label>
    <div class="full"><p>留空的时间不会写入问句。日薪只用于本地筛选，岗位没有标明日薪时保留。</p>
    <small>设置对新生成的问句生效，已手动修改的问句可以在岗位详情中重新生成。</small></div>
    <div class="full"><button class="primary">保存实习偏好</button></div>
  </form>`);
}

function internshipFilters() {
  return `<select id="intern-filter" aria-label="筛选实习岗位和回复">
    <option value="">全部类型与回复</option>
    ${options(["全部实习","只问实习","时间冲突","提及转正",...S.replies.slice(1)],internFilter)}
    </select>`;
}
function matchesIntern(j) {
  if(!internFilter)return true;
  if(internFilter==="全部实习")return j.kind.endsWith("实习")&&j.kind!=="不招实习";
  if(internFilter==="只问实习")return j.action==="inquire";
  if(internFilter==="时间冲突")return j.clues.some(x=>x.includes("超过可用时间"));
  if(internFilter==="提及转正")return j.clues.includes("提及转正");
  return j.reply===internFilter;
}
function internInfo(j) {
  const info=[j.kind!=="未注明"&&j.kind,j.action==="inquire"&&"只问实习",
    j.reply!=="未询问"&&"实习回复 · "+j.reply,...j.clues].filter(Boolean);
  return info.length?`<small class="intern-info">${html(info.join(" · "))}</small>`:"";
}
function isChatSite(j) {
  return S.chat_sites.includes(j.site)&&!!j.url;
}
function contactEditor(j,ask) {
  const asking = j.action==="inquire" || (ask&&!j.attempted);
  const disabled=j.attempted?"disabled":"";
  return `<div class="full inquiry">
    <div class="bar">
      <label>沟通方式 <select name="action" ${disabled}><option value="apply">常规投递</option><option value="inquire" ${asking?"selected":""}>只问是否招实习生</option></select></label>
      <label>实习回复 <select name="reply">${options(S.replies,j.reply)}</select></label>
    </div>
    <div id="apply-text">${area("greeting","沟通时使用的招呼语",j.normal,3)}</div>
    <div id="inquiry-text">
      ${area("inquiry_text","实习询问内容",j.question,3)}
      <div class="row">${btn("copy-inquiry","复制问句","link")}
        ${j.attempted?"":btn("reset-inquiry","按偏好重新生成","link")}</div>
      <small>${j.kind==="不招实习"?"岗位说明明确不招实习，不会自动发送。":isChatSite(j)?
        "只进入聊天，找不到明确的聊天入口就跳过。请在原站核实后更新实习回复。":
        "此岗位没有接入聊天。可复制问句，前往原站手动询问，不会自动投递。"}</small>
    </div></div>`;
}
function bindContact(j) {
  const form=$("#edit"), controls=form.elements;
  const draw=()=>{
    const asking=controls.action.value==="inquire";
    $("#apply-text").hidden=asking;
    $("#inquiry-text").hidden=!asking;
    controls.inquiry_text.required=asking;
    controls.inquiry_text.readOnly=!!j.attempted;
    $("#review-inquiry").hidden=!asking||j.attempted||!isChatSite(j)||j.kind==="不招实习"||
      controls.reply.value!=="未询问"||!["待筛选","待确认"].includes(controls.stage.value);
    $("#contact-tip").textContent=asking?"保存进度不会发送消息。":"存为「待确认」后，在清单中勾选并核对。";
  };
  form.onchange=draw;
  const reset=$("[data-do=reset-inquiry]");
  if(reset)reset.onclick=()=>{controls.inquiry_text.value=j.template};
  $("[data-do=copy-inquiry]").onclick=async()=>{
    try{
      await navigator.clipboard.writeText(controls.inquiry_text.value);
      notify("已复制问句");
    }catch{
      controls.inquiry_text.select();notify("请按 Ctrl + C 复制选中文字");
    }
  };
  draw();
}
function deliveryWording(j){
  if(j.action==="inquire")return "仅询问实习 · 不投简历\n"+j.greeting;
  if(j.site==="generic")return "将尝试填表提交。"+[S.profile.name,S.profile.email,S.profile.phone].join(" ");
  if(["boss","liepin","lagou"].includes(j.site))return "发起沟通或按站点流程投递。招呼语："+j.greeting;
  return "提交网站当前默认简历";
}
