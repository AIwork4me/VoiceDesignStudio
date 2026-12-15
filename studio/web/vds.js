const $ = (s) => document.querySelector(s),
  $$ = (s) => [...document.querySelectorAll(s)];
let data,
  p,
  busy = false,
  library = location.hash === "#library",
  saving = Promise.resolve(),
  dirty = {},
  timer,
  choice,
  raw = false,
  tab = 0;
const esc = (s) =>
  String(s ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll('"', "&quot;")
    .replaceAll(">", "&gt;");
const btn = (a, t, cls = "", val = "", disable = false) =>
  `<button data-action="${a}" data-value="${esc(val)}" class="${cls}" ${disable ? "disabled" : ""}>${esc(t)}</button>`;
const detail = (title, body) =>
  `<details><summary>${esc(title)}</summary>${body}</details>`;
const pre = (x) =>
  `<pre>${esc(typeof x === "string" ? x : JSON.stringify(x, null, 2))}</pre>`;
const voiceLabel = (i) => (i < 26 ? String.fromCharCode(65 + i) : i + 1);
function generationInfo(r) {
  const parts = r.parts || [r];
  const labels = parts.map(({ trace }, i) => {
    const q = trace?.qtt;
    if (!q) return "";
    const prefix = parts.length > 1 ? `第 ${i + 1} 段 · ` : "";
    const checked =
      (q.actual === "full_graph" &&
        ["860m-f4-v1", "860m-f4-v2"].includes(q.profile) &&
        Number.isInteger(q.frame_checks) &&
        q.frame_checks > 0) ||
      (q.actual === "pred_graph" && q.frame_checks === 1);
    if (checked && q.replays >= q.frame_checks && !q.fallbacks?.length)
      return prefix + "已加速";
    if (q.actual === "official")
      return (
        prefix + (q.fallbacks?.length ? "已自动切换到标准生成" : "标准生成")
      );
    return "";
  });
  const info = labels.filter(Boolean);
  if (!info.length) return "";
  if (Number.isFinite(r.elapsed)) info.push(`用时 ${r.elapsed.toFixed(1)} 秒`);
  const match = r.trace?.original_match;
  if (match) {
    const index = p.candidates.findIndex((x) => x.id === r.compare_to?.id);
    const base = index >= 0 ? "声音 " + voiceLabel(index) : "上次录音";
    info.push(
      match === "identical"
        ? `与${base}的原音完全相同`
        : match === "different"
          ? `与${base}的原音有差异，可以对比试听`
          : "原音不可用，未能对比",
    );
  }
  return `<small class="generation">${info.join(" · ")}</small>`;
}
function showInference() {
  const box = $("#inference");
  box.hidden = typeof data.acceleration !== "boolean";
  if (box.hidden) return;
  const on = data.acceleration;
  box.querySelector("summary").textContent = on ? "自动加速" : "标准生成";
  box.classList.toggle("enabled", on);
  box.querySelector(".switch").innerHTML = ["自动加速", "标准生成"]
    .map(
      (label, i) =>
        `<button data-action="acceleration" data-value="${i}" aria-pressed="${on === (i === 0)}" ${busy ? "disabled" : ""}>${label}</button>`,
    )
    .join("");
}
const area = (k, v, rows = 4) =>
  `<textarea id="${k}" rows="${rows}">${esc(v)}</textarea>`;
const audio = (id, listen = false) =>
  `<audio controls preload="metadata" src="/audio/${id}?listen=${listen}"></audio>`;
function listeningTools(r, listen = false) {
  return `<details class="listening" data-source="${esc(r.id)}" data-listen="${listen}" data-seconds="${r.seconds}">
    <summary>调节节奏与空间感</summary>
    <div class="listening-body">
      <small>先听上面的录音，再勾选一项对比。只调整试听和下载副本，做样音时仍用原音。</small>
      <div class="row">
        <label><input type="checkbox" name="pace"> 收紧长停顿</label>
        <label><input type="checkbox" name="room"> 轻微空间感</label>
      </div>
      <small>只缩短偏长的安静段，语调和说话速度保持原样。空间感会加入轻微的房间反射声。</small>
      <div class="adjusted"></div>
    </div>
  </details>`;
}
document.addEventListener("change", (e) => {
  const panel = e.target.closest(".listening");
  if (!panel) return;
  const pace = panel.querySelector("[name=pace]").checked;
  const room = panel.querySelector("[name=room]").checked;
  const { source, listen, seconds } = panel.dataset;
  const output = panel.querySelector(".adjusted");
  output.querySelector("audio")?.pause();
  output.replaceChildren();
  if (!pace && !room) return;
  const url =
    `/listening/${source}?` + new URLSearchParams({ pace, room, listen });
  const player = document.createElement("audio");
  player.controls = true;
  player.setAttribute("aria-label", "调整后试听");
  const status = document.createElement("small");
  status.setAttribute("role", "status");
  status.textContent = "正在准备试听副本…";
  output.append(player, status);
  player.onloadedmetadata = () => {
    if (!player.isConnected) return;
    const saved = +seconds - player.duration;
    status.textContent =
      `调整后 ${player.duration.toFixed(2)} 秒` +
      (pace
        ? saved > 0.01
          ? ` · 缩短 ${saved.toFixed(2)} 秒`
          : " · 没有适合缩短的长停顿"
        : "");
    const link = document.createElement("a");
    link.href = url;
    link.download = `${source}${pace ? "-pace" : ""}${room ? "-room" : ""}${listen === "true" ? "-listen" : ""}.wav`;
    link.textContent = "下载调整版 WAV";
    output.querySelector("a")?.remove();
    output.append(link);
  };
  player.onerror = () => {
    status.textContent =
      "调整版暂时无法播放，请检查录音和本机音频组件。上方可以继续试听。";
  };
  player.src = url;
});
document.addEventListener(
  "toggle",
  (e) => {
    if (e.target.matches?.(".listening:not([open])"))
      e.target.querySelector("audio")?.pause();
  },
  true,
);
const row = (s) => `<div class="row line">${s}</div>`;
const field = (k, t, v) =>
  `<label>${esc(t)} <input id="${k}" value="${esc(v)}"></label>`;
const check = (k, t, v) =>
  `<label><input type="checkbox" id="${k}" ${v ? "checked" : ""}> ${esc(t)}</label>`;
const select = (k, opts, v, title) =>
  `<select id="${k}" ${title ? `aria-label="${esc(title)}"` : ""}>${opts.map((t, i) => `<option value="${i}" ${i === v ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
function error(e) {
  $("#alert").textContent = e.message || e;
}
async function post(q, url = "/do") {
  const r = await fetch(url, {
    method: "POST",
    headers: { "x-vds": "1" },
    body: url === "/do" ? JSON.stringify({ ...q, voice: p.id }) : q,
  });
  const v = await r.json();
  if (!r.ok) throw Error(v.error || "操作失败");
  return v;
}
function flush() {
  clearTimeout(timer);
  if (Object.keys(dirty).length) {
    const fields = dirty;
    dirty = {};
    saving = saving
      .catch(() => {})
      .then(async () => {
        const before = p.id;
        await post({ action: "edit", fields });
        await read();
        if (p.id !== before && $("#revisionHint")) {
          $("#revisionHint").textContent =
            "已另存新草稿。原录音可以在「我的声音」中打开。";
          $$("nav [data-value]:not(.active)").forEach(
            (el) => (el.disabled = true),
          );
        }
        if ($("#preview")) $("#preview").textContent = data.preview;
        if ($("#savehint") && !Object.keys(dirty).length)
          $("#savehint").textContent = "草稿已保存";
        if ($("#remainingChecks")) updateChecks();
      });
  }
  return saving;
}
window.addEventListener("pagehide", () => {
  const fields = { ...dirty };
  if (Object.keys(fields).length)
    fetch("/do", {
      method: "POST",
      headers: { "x-vds": "1" },
      body: JSON.stringify({ action: "edit", fields, voice: p.id }),
      keepalive: true,
    });
});
function edit(fields) {
  if ($("#savehint")) $("#savehint").textContent = "正在保存…";
  Object.assign(dirty, fields);
  clearTimeout(timer);
  timer = setTimeout(() => flush().catch(error), 300);
}
async function read() {
  const r = await fetch("/state");
  data = await r.json();
  p = data.p;
  busy = data.job.state === "RUNNING";
}
async function refresh() {
  await read();
  render();
}
function showJob() {
  const j = data.job;
  const secs = Math.floor(j.elapsed || 0);
  const elapsed =
    secs < 60 ? secs + " 秒" : `${Math.floor(secs / 60)} 分 ${secs % 60} 秒`;
  $("#job").innerHTML = busy
    ? row(
        `<b>${esc(j.message)} · 已用 ${elapsed}</b>` +
          btn("cancel", j.keys.length ? "停止生成" : "停止下载"),
      ) +
      (j.keys.length
        ? `<progress aria-label="完成进度" value="${j.done}" max="${j.keys.length}"></progress><small>已完成 ${j.done} / ${j.keys.length} 条，可以先听。停止后会等当前这条完成，保留已生成的录音。</small>`
        : "")
    : j.state === "FAILED" || j.state === "CANCELLED"
      ? row(esc(j.message) + btn("retry", "重试下一项")) +
        "<small>已保留完成的录音。若加速不可用，可以切换到标准生成后重新发起任务。</small>" +
        detail("技术日志", pre(j.log))
      : "";
}
setInterval(async () => {
  if (!busy) return;
  try {
    const n = data.job.done;
    await read();
    if (!busy || n !== data.job.done) {
      const current = $$("audio").find((x) => !x.paused);
      const pos = current?.currentTime;
      render();
      if (current) {
        const el = $$("audio").find((x) => x.src === current.src);
        if (el) {
          el.currentTime = pos;
          el.play().catch(() => {});
        }
      }
    } else showJob();
  } catch (e) {
    error(e);
  }
}, 1200);
const titles = [
  "你希望谁来讲？",
  "挑一个你愿意一直听的声音",
  "用这条录音做样音",
  "换一篇稿子，听听声音是否一致",
  "保存前再检查一下",
];
const hints = [
  "可以直接用下面的设置试听。想换风格，就改一改声音描述，或换成你自己的文稿。",
  "先闭眼听一句，像有人在跟你讲吗？再听整段，留意换气、重音和术语。喜欢音色但觉得拖，可以试试「收紧长停顿」。",
  "以后读新稿时，工作室会参考这条原音。跟着录音核对下方文字，听到漏读或错读就回去换一条。",
  "先听样音，再逐篇听新稿。三篇都核对完，才能保存为正式声音。想试自己的文稿，去「我的声音」点「读新文稿」。",
  "草稿已保存在本机。保存正式版后仍可用它读新文稿，想改声音时可以创建新版本。",
];
function footer(a, t, disabled = false) {
  return `<footer>${p.step > 1 ? btn("step", "← 上一步", "", p.step - 1) : ""}${btn("save", "保存草稿", "link")}<small id="savehint" role="status">自动保存到本机</small>${btn(a, t, "primary end", "", busy || disabled)}</footer>`;
}
function prepare(k) {
  if (data.runtime_error)
    return `<div class="notice warning">暂时无法生成声音。已有录音仍可试听。${detail("查看原因", pre(data.runtime_error))}</div>`;
  return data.models[k]
    ? ""
    : `<div class="notice warning">首次使用需要下载${k === "Base" ? "试读新稿" : "设计声音"}模型，约 4.6 GB。本机剩余 ${(data.free / 1e9).toFixed(1)} GB。${btn("prepare", "下载模型", "", k)}${detail("存放位置", pre(data.cache))}</div>`;
}
const languages = {
  Auto: "自动识别",
  Chinese: "中文",
  English: "英语",
  Japanese: "日语",
  Korean: "韩语",
  French: "法语",
  Spanish: "西班牙语",
  German: "德语",
  Italian: "意大利语",
  Portuguese: "葡萄牙语",
  Russian: "俄语",
};
const fineSettings = {
  top_k: "主音候选范围",
  top_p: "主音概率范围",
  repetition_penalty: "重复惩罚",
  subtalker_top_k: "细节候选范围",
  subtalker_top_p: "细节概率范围",
  subtalker_temperature: "细节变化程度",
};
function setup() {
  const c = p.params;
  const num = (k) =>
    `<input type="number" aria-label="${fineSettings[k] || "变化程度数值"}" step="any" id="${k}" value="${c[k]}">`;
  const advanced = `<div class="cols"><div><b>声音变化程度</b>
    ${row('<input aria-label="变化程度" id="range" type="range" min=".05" max="2" step=".01" value="' + c.temperature + '">' + num("temperature") + btn("reset", "恢复默认", "link"))}
    <small>想多听几种风格可以调高，想减少变化可以调低。</small></div>
    <div><label for="mode">随机编号</label>${row(select("mode", ["自动分配", "自己指定"], p.seed === null ? 0 : 1) + `<input type="number" aria-label="起始编号" id="seed" value="${p.seed ?? 0}" ${p.seed === null ? "hidden" : ""}>`)}
    <small id="seeds"></small><small>相同编号适合对照试听。换稿想保持音色，请先确认样音。</small></div></div>
    ${row(
      '<label>朗读语言 <select id="language">' +
        Object.entries(languages)
          .map(
            ([k, t]) =>
              `<option value="${k}" ${k === c.language ? "selected" : ""}>${t}</option>`,
          )
          .join("") +
        "</select></label>" +
        btn("file", "导入发音词典", "link", "dictionary"),
    )}
    ${detail("查看发音词典处理后的文稿", '<pre id="preview">' + esc(data.preview) + "</pre>")}
    ${detail(
      "专业参数与诊断",
      `<div class="grid">
    ${check("do_sample", "主音随机采样", c.do_sample)}${check("subtalker_dosample", "细节随机采样", c.subtalker_dosample)}
    ${Object.entries(fineSettings)
      .map(([k, t]) => `<label>${t} ${num(k)}</label>`)
      .join("")}</div>` +
        pre({
          models: data.revs,
          gpu: data.hardware,
          defaults: data.defaults,
        }) +
        pre(data.job.log || ""),
    )}`;
  return (
    (data.engineer && !p.candidates.length ? row("<b>第一次来？先听听「像同事聊天」的女工程师。</b>" + btn("listenDemo", "听开场和 90 秒讲解", "link")) : "") +
    prepare("VoiceDesign") +
    (p.candidates.length
      ? '<div class="notice" id="revisionHint">改动声音描述、文稿或发音设置会另存一版。已有录音保留在「我的声音」。</div>'
      : "") +
    row(
      '<label for="description"><strong>声音描述</strong></label><div>' +
        btn("defaultVoice", "恢复女工程师", "link") +
        btn("file", "导入描述", "link", "description") +
        btn("clear", "清空", "link") +
        "</div>",
    ) +
    area("description", p.description, 4) +
    '<div class="row tones"><small>试着补充一句</small>' +
    Object.keys(tones)
      .map((k) => btn("tone", k, "", k))
      .join("") +
    btn("example", "换用纪录片女声", "link") +
    "</div>" +
    row(
      '<label for="text"><strong>试听文稿</strong></label>' +
        btn("file", "导入文稿", "link", "text"),
    ) +
    area("text", p.text, 3) +
    row(
      "<label>一次生成 " +
        select("count", [1, 2, 3, 4, 5], p.count - 1) +
        " 个声音</label><small>每个声音读同一段文稿，方便比较。</small>",
    ) +
    detail("更多设置（可选）", advanced) +
    '<small id="setupHint" role="status"></small>' +
    footer("design", "生成 " + p.count + " 个声音")
  );
}
const tones = {
  更流畅: "一个意思连着讲完，轻轻带过连接词，转折时再停一下。",
  慢一点: "讲完一个步骤，停一下再继续。遇到数字时放慢语速。",
  更有热情: "讲到意想不到的结果时，语气里透出发现新事物的兴奋。",
  更像聊天: "像坐在同事旁边，一起弄懂这个问题，少一点播音腔。",
};
function checkSetup() {
  const hint = !$("#description").value.trim()
    ? "请填写声音描述，或点「恢复女工程师」。"
    : !$("#text").value.trim()
      ? "请写一段用来试听的文稿。"
      : "";
  $("#setupHint").textContent = hint;
  $("[data-action=design]").disabled = !!(
    busy ||
    hint ||
    data.runtime_error ||
    !data.models.VoiceDesign
  );
}
function seeds() {
  $("#seed").hidden = $("#mode").value === "0";
  const n = +$("#count").value + 1;
  $("#seeds").textContent = $("#seed").hidden
    ? ""
    : Array.from(
        { length: n },
        (_, i) => (+$("#seed").value + i) % 4294967296,
      ).join(" / ");
  $("[data-action=design]").textContent = "生成 " + n + " 个声音";
  checkSetup();
}
function cast() {
  return (
    row(
      `<b>${p.candidates.length} 个声音</b>` +
        btn(
          "raw",
          raw ? "正在听原音 · 统一音量" : "已统一音量 · 听原音",
          "link",
        ),
    ) +
    detail(
      "查看声音描述和试听文稿",
      "<p>" + esc(p.description) + "</p>" + esc(p.text),
    ) +
    p.candidates
      .map((r, i) => {
        const label = voiceLabel(i);
        const picked = choice === r.id;
        return `<section class="card ${picked ? "selected" : ""}">
        <div class="voice-title"><b class="letter" aria-hidden="true">${label}</b>
        <div><strong>声音 ${label}</strong><small>${r.seconds.toFixed(1)} 秒</small></div></div>
        ${audio(r.id, !raw && !!r.listen)}
        ${btn("pick", picked ? "已选择 ✓" : "选这个声音", "", r.id)}
        <div class="card-bottom">${generationInfo(r)}
        ${r.listen || raw ? "" : "<small>此条播放原音</small>"}
        ${listeningTools(r, !raw && !!r.listen)}
        ${detail(
          "写听感 / 再生成",
          field("note" + i, "听感备注", p.feedback[r.id]) +
            (r.type === "engineer-v1"
              ? "<small>这是剪辑定版。直接用作样音即可保留原来的开场。</small>"
              : btn("repeat", "按相同设置再生成一条", "link", r.id)) +
            detail("技术详情", pre(r)),
        )}</div></section>`;
      })
      .join("") +
    `<div class="buttons">${btn("more", `再生成 ${p.count} 个声音`) + btn("step", "调整声音描述", "link", 1)}</div>` +
    footer("choose", "用选中的声音做样音", !choice)
  );
}
function markChoice() {
  const buttons = $$('[data-action="pick"]');
  for (const el of buttons) {
    const selected = el.dataset.value === choice;
    el.setAttribute("aria-pressed", selected);
    el.closest(".card").classList.toggle("selected", selected);
    el.textContent = selected ? "已选择 ✓" : "选这个声音";
  }
  const i = buttons.findIndex((x) => x.dataset.value === choice);
  const next = $("[data-action=choose]");
  next.disabled = busy || i < 0;
  next.textContent =
    i < 0 ? "请先选一个声音" : `用声音 ${voiceLabel(i)} 做样音`;
}
function render() {
  const s = p.step;
  if (!library && location.hash === "#library")
    history.replaceState(null, "", location.pathname + location.search);
  $("#alert").textContent = "";
  $("nav").innerHTML = [
    "描述声音",
    "挑选声音",
    "确认样音",
    "试读新稿",
    "保存声音",
  ]
    .map(
      (t, i) =>
        `<button data-action="step" ${i + 1 === s && !library ? 'aria-current="step"' : ""} data-value="${i + 1}" class="${i + 1 === s && !library ? "active" : ""}" ${(i > 0 && !p.candidates.length) || (i > 1 && !p.selected) || (i > 2 && !p.identity) ? "disabled" : ""}><b>${i + 1}</b>${t}</button>`,
    )
    .join("");
  $("#library").disabled = $("#newVoice").disabled = busy;
  $("#library").textContent = library ? "返回制作" : "我的声音";
  $("#compare").hidden = !data.comparison;
  if (data.comparison)
    $("#compare").textContent = "对比试听 · " + data.comparison.title + "  →";
  $("nav").hidden = library;
  showInference();
  showJob();
  if (!p.candidates.some((v) => v.id === choice)) choice = p.selected;
  $("article").innerHTML = library
    ? voices()
    : `<div class="eyebrow">第 ${s} 步 / 共 5 步</div><h1>${s === 5 && p.status === "APPROVED" ? "声音已保存" : s === 5 && data.ready ? "可以保存正式声音了" : titles[s - 1]}</h1><p>${s === 5 && p.status === "APPROVED" ? "到「我的声音」点「读新文稿」，就能继续配音。" : hints[s - 1]}</p>` +
      [setup, cast, fix, review, finish][s - 1]();
  if (s === 5 && !library) updateChecks();
  if (p.status === "APPROVED")
    $$("nav button").forEach((x) => (x.disabled = true));
  if (s === 1 && !library) seeds();
  if (s === 2 && !library) markChoice();
  if (s === 4 && !library) {
    repairPanel();
    updateReviewStatus();
  }
  if (busy)
    $$(
      "article button,article input,article textarea,article select,nav button,#library,#newVoice",
    ).forEach((el) => (el.disabled = true));
}
document.addEventListener(
  "error",
  (e) => {
    if (
      e.target instanceof HTMLAudioElement &&
      e.target.error &&
      !e.target.closest(".adjusted") &&
      e.target.isConnected
    )
      error("音频缺失、损坏或无法解码，请恢复备份或重新生成。");
  },
  true,
);
document.addEventListener(
  "play",
  (e) =>
    $$("audio").forEach((x) => {
      if (x !== e.target) x.pause();
    }),
  true,
);
document.addEventListener("input", (e) => {
  const el = e.target,
    k = el.id;
  if (
    [
      "description",
      "text",
      "name",
      "transcript",
      "purpose",
      "notes",
      "custom",
    ].includes(k)
  )
    edit({ [k]: el.value });
  if (k === "description" || k === "text") checkSetup();
  if (k === "firstScript") {
    edit({ tests: [el.value, ...p.tests.slice(1)] });
  }
  if (k === "transcript") {
    $$("#confirm0,#confirm1,#confirm2").forEach((x) => (x.checked = false));
    const b = $("[data-action=resume]");
    if (b) {
      b.dataset.action = "fix";
      b.textContent = "重新确认并试读";
    }
  }
  if (k.startsWith("note") && k !== "notes") {
    p.feedback[p.candidates[+k.slice(4)].id] = el.value;
    edit({ feedback: p.feedback });
  }
  if (k === "range") $("#temperature").value = el.value;
  if (k === "temperature") $("#range").value = el.value;
  if (k === "range" || k in p.params || ["mode", "seed", "count"].includes(k)) {
    seeds();
    const params = { ...p.params };
    for (const key of Object.keys(params)) {
      const x = $("#" + key);
      if (x)
        params[key] =
          x.type === "checkbox"
            ? x.checked
            : x.type === "number"
              ? +x.value
              : x.value;
    }
    edit({
      params,
      count: +$("#count").value + 1,
      seed: $("#seed").hidden ? null : +$("#seed").value,
    });
  }
  if (p.step >= 4) reviewInput(el);
});
function file(k) {
  const f = document.createElement("input");
  f.type = "file";
  f.accept =
    k === "identity" ? ".zip" : k === "dictionary" ? ".json" : ".txt,.md";
  f.onchange = async () => {
    try {
      const bytes = await f.files[0].arrayBuffer();
      if (k === "identity") {
        if (
          !confirm(
            "请仅导入自己或可信来源用本工具生成的原创合成声音，禁止真人录音。导入后须重新试听。",
          )
        )
          return;
        await post(bytes, "/import");
        library = false;
        return refresh();
      }
      const v = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
      if (k === "dictionary") {
        await post({ action: "dictionary", raw: v });
        return refresh();
      }
      $("#" + k).value = v;
      $("#" + k).dispatchEvent(new Event("input", { bubbles: true }));
      await flush();
    } catch (e) {
      error(e);
    }
  };
  f.click();
}
let sending = false;
$("#howto").onclick = () => $("#guide").showModal();
document.addEventListener("click", (e) => {
  if (!e.target.closest("#inference")) $("#inference").open = false;
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") $("#inference").open = false;
});
$("#library").onclick = async () => {
  if (!data || sending) return;
  try {
    await flush();
    library = !library;
    render();
    window.scrollTo(0, 0);
  } catch (e) {
    error(e);
  }
};
document.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-action]");
  if (!b || !data || sending) return;
  const a = b.dataset.action,
    v = b.dataset.value;
  sending = true;
  try {
    $("#alert").textContent = "";
    if (a === "listenDemo") {
      await flush();
      library = true;
      render();
      window.scrollTo(0, 0);
      return;
    }
    if (a === "reset") {
      $("#temperature").value = data.defaults.temperature;
      return $("#temperature").dispatchEvent(
        new Event("input", { bubbles: true }),
      );
    }
    if (["example", "clear", "defaultVoice", "tone"].includes(a)) {
      const el = $("#description");
      const original = el.value.trimEnd();
      if (a === "tone") {
        if (original.includes(tones[v])) return;
        el.value = [original, tones[v]].filter(Boolean).join("\n");
      } else {
        el.value =
          a === "clear"
            ? ""
            : a === "defaultVoice"
              ? data.default_voice.description
              : data.example.description;
      }
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.focus();
      el.setSelectionRange(el.value.length, el.value.length);
      return;
    }
    await flush();
    if (a === "acceleration") {
      await post({ action: a, enabled: v === "0" });
      await read();
      showInference();
      $("#inference").open = false;
      $("#inference summary").focus();
      return;
    }
    if (a === "file") return file(v);
    if (a === "save") {
      $("#savehint").textContent = "草稿已保存";
      return;
    }
    if (a === "pick") {
      choice = v;
      return markChoice();
    }
    if (a === "raw") {
      raw = !raw;
      return render();
    }
    if (
      a === "prepare" &&
      !confirm("从 Hugging Face 下载约 4.6 GB 的模型文件？")
    )
      return;
    if (
      a === "choose" &&
      !confirm(
        p.identity && p.selected !== choice
          ? "改用这条样音后，新稿需要重新生成和试听。确认换声音？"
          : "已听完这条录音，选它作为样音？",
      )
    )
      return;
    let q = { action: a, id: a === "choose" ? choice : v, step: +v, kind: v };
    if (p.step >= 3 || library) q = await extraAction(q, v);
    if (!q) return;
    await post(q);
    if (["new", "open", "duplicate", "engineer", "engineerDemo"].includes(a)) {
      tab = 0;
      raw = false;
      choice = null;
    }
    library = ["archive", "extra", "audition"].includes(a);
    await refresh();
    window.scrollTo(0, 0);
  } catch (e) {
    error(e);
  } finally {
    sending = false;
  }
});

function fix() {
  const fixed = p.candidates.find((r) => r.id === p.selected)?.type === "engineer-v1";
  return (
    prepare("Base") +
    (fixed ? "<b>定版样音 · 像同事聊天</b>" : "<b>所选样音 · 原始录音</b>") +
    audio(p.selected) +
    field("name", "声音名称", p.name) +
    '<label for="transcript">样音文字 · 只修改与录音不一致的地方</label>' +
    area("transcript", p.transcript, 4) +
    "<small>英文术语可能按读音写出。确认下方三项后，将自动试读第一篇新稿。</small>" +
    (fixed && !p.identity
      ? '<label for="firstScript">第一篇新稿 · 可换成自己的文稿</label>' +
        area("firstScript", p.tests[0], p.tests[0].length > 165 ? 9 : 4) +
        check("splitFirst", "分段讲解 · 推荐，每讲完一个意思就换行", true) +
        "<small>只填开场后的正文。长段会按标点拆开，每段都用同一条样音。可单独下载正文或连同开场一起下载。</small>"
      : "") +
    [
      "我喜欢这个声音",
      "样音清晰、完整，没有明显发音问题",
      "样音文字与实际听到的内容一致",
    ]
      .map((s, i) => check("confirm" + i, s, !!p.confirmed))
      .join("") +
    footer(
      p.identity ? "resume" : "fix",
      p.identity ? "继续试听新稿" : "确认并试读第一篇",
      !p.identity && (!!data.runtime_error || !data.models.Base),
    )
  );
}
function ratings() {
  const v = p.reviews[tab] || {},
    r = p.results[tab];
  if (!r) return "";
  let i = 0,
    items = "";
  for (const [t, positions] of Object.entries(data.hits[tab])) {
    for (const pos of positions) {
      const key = pos + "-" + t,
        x = v.terms?.[key] || 0;
      items += `<div class="row line"><b>${esc(t)} · 第 ${pos + 1} 字</b><span data-term="${key}">${select("term" + i, ["未试听", "正确", "读错"], x, t + " 第 " + (pos + 1) + " 字")}</span></div>`;

      i++;
    }
  }
  return `<div id="rating"><h2>听完后，给这篇做个记录</h2>${["听起来还是同一位讲解者吗？", "听起来自然，愿意继续听吗？", "术语读音和停顿都合适吗？"].map((t, i) => row(t + select("answer" + i, ["未评价", "满意", "需要调整"], v.answers?.[i] || 0, t))).join("")}
 ${check("pause", "已确认停顿符合句意", v.pause)}
 ${check("complete", "已听完整篇，没有漏读、重复、截断或突然变声", v.complete)}
 ${field("issue", "问题记录（可选，例如 0:12 语速太快）", v.issue || "")}
 ${i ? detail("核对读音 · 共 " + i + " 处", "<small>逐处对照录音。听到错读，选「读错」后在清单下方试试其他读法。</small>" + btn("batch", "已逐处听过，确认其余读音正确", "link") + items + '<div id="repair"></div>') : ""}
 </div>`;
}
function repairPanel() {
  const target = $("#repair");
  if (!target) return;
  target.innerHTML = $$("[data-term]")
    .filter((x) => x.firstChild.value === "2")
    .map((x) => {
      const k = x.dataset.term,
        t = k.split("-")[1],
        d = p.dictionary;
      return `<div class="box">${esc(t)} → ${esc(d.replacements?.[t] || d.verified_prosody_rules?.[t] || d[t] || t)}${field("try" + parseInt(k), "试试这样读", "")}${btn("repair", "用两种读法读这句话", "", k)}</div>`;
    })
    .join("");
}
const scripts = ["A 短篇科普", "B 技术讲解", "C 长篇讲解"];
function updateReviewStatus() {
  for (const [i, b] of $$('[data-action="tab"]').entries()) {
    b.textContent = scripts[i] + " · " + data.review_status[i];
    b.setAttribute("aria-pressed", i === tab);
  }
  const count = $$("[data-term] select").filter(
    (el) => el.value !== "1",
  ).length;
  const summary = $("#rating summary");
  if (summary)
    summary.textContent = count
      ? `核对读音 · 还有 ${count} 处要确认`
      : "核对读音 · 本篇已全部确认";
  $("#progressText").textContent =
    `三篇合计已核对 ${data.passed} / ${data.terms.length} 项术语和停顿。重复出现的术语，每一处都要听。`;
}
function review() {
  const r = p.results[tab],
    rep = p.repairs,
    done = Object.keys(p.results).length;
  const editText =
    '<label for="testtext">新稿 ' +
    "ABC"[tab] +
    "</label>" +
    area("testtext", p.tests[tab], 6) +
    check("splitRetry", "分段讲解 · 推荐，按意思换行，长段按标点拆开", true) +
    '<div class="buttons">' + btn("test", r ? "重新生成本篇" : "只生成本篇") + "</div>";
  return (
    prepare("Base") +
    "<strong>样音 · " +
    esc(p.name) +
    "</strong>" +
    audio(p.selected) +
    '<div class="buttons">' +
    scripts.map((t, i) => btn("tab", t, tab === i ? "on" : "", i)).join("") +
    "</div>" +
    (r
      ? '<section id="reading">' +
        audio(r.id) +
        generationInfo(r) +
        narrationLinks(r) +
        listeningTools(r) +
        '<p class="script">' +
        esc(r.display_text) +
        "</p>" +
        detail(
          "查看实际读法",
          pre(r.spoken_text) + detail("技术详情", pre(r.trace || r.parts)),
        ) +
        "</section>" +
        detail("修改文稿或重新生成", editText) +
        ratings()
      : editText) +
    (rep.before && rep.after && rep.key === String(tab)
      ? `<section class="box"><b>${esc(rep.term)} · 听听哪种读法更好</b><p>原读法</p>${audio(rep.before.id)}<p>新读法 · ${esc(rep.value)}</p>${audio(rep.after.id)}<small>只有选「采用新读法」才会更新词典。</small>${btn("resolve", "读对了", "", "correct") + btn("resolve", "仍然不对", "", "wrong") + btn("resolve", "采用新读法", "", "best")} ${{ correct: "已记录为正确", wrong: "已记录为错误", best: "已采用" }[rep.decision] || ""}</section>`
      : "") +
    '<small id="progressText" role="status"></small>' +
    detail(
      "详细评分（选填，每项 0 到 100 分）" +
        (data.score === null ? "" : " · " + data.score.toFixed(1) + " / 100"),
      [
        "真人自然度 20%",
        "知性 15%",
        "沉浸 20%",
        "中英切换 10%",
        "节奏 10%",
        "音色一致性 15%",
        "感染力 10%",
      ]
        .map((t, i) => field("score" + i, t, p.scores[i] ?? ""))
        .join("") +
        btn("score", "保存七项评分") +
        field("notes", "复审说明", p.notes) +
        btn("recheck", "我已再次复审"),
    ) +
    (done < 3 ? btn("next", "先看还缺什么", "link") : "") +
    footer(
      done < 3 ? "remaining" : "next",
      done < 3 ? `生成剩下的 ${3 - done} 篇` : "检查并保存",
    )
  );
}
function updateChecks() {
  const locked = p.status === "APPROVED";
  const checks = $("#remainingChecks");
  if (!checks) return;
  const pending = Object.entries(data.review_status).filter(
    ([, s]) => s !== "已核对",
  );
  checks.innerHTML =
    `<b>${data.ready ? "已完成听审" : "待完成"} · 已核对 ${data.passed} / ${data.terms.length} 项术语和停顿</b>` +
    (data.todo.length
      ? "<ul>" +
        data.todo.map((x) => "<li>" + esc(x) + "</li>").join("") +
        "</ul>"
      : "") +
    (locked
      ? ""
      : pending
          .map(([k, s]) =>
            btn("gotoReview", "新稿 " + "ABC"[k] + " · " + s, "link", k),
          )
          .join(""));
  const approve = $("[data-action=approve]");
  if (approve) approve.disabled = busy || !data.ready;
}
function finish() {
  const locked = p.status === "APPROVED";
  return (
    audio(p.selected) +
    (locked
      ? "<h2>" + esc(p.name) + " · 正式版</h2>" + esc(p.purpose)
      : field("name", "声音名称", p.name) +
        field("purpose", "用途", p.purpose) +
        field("notes", "备注", p.notes)) +
    '<div id="remainingChecks" class="box" role="status"></div>' +
    detail(
      "导出与备份",
      '<div class="buttons">' +
        btn("folder", "打开保存文件夹") +
        btn("export", "导出声音包", "", "identity") +
        btn("export", "导出设计说明", "", "spec") +
        "</div><small>在另一台电脑继续配音，用声音包保留样音。设计说明只包含生成设置、描述和读音等信息，重新生成的声音会有变化。</small>" +
        detail("版本与听审记录", pre(data.revs) + pre(p.history)),
    ) +
    (locked
      ? '<div class="buttons">' +
        btn("audition", "读新文稿", "primary", p.id) +
        btn("copy", "创建新版本") +
        "</div>"
      : footer("approve", "保存正式声音", !data.ready))
  );
}
function narrationLinks(r) {
  if (!/^[a-f0-9]{24}$/.test(r.id)) return "";
  const links = [`<a href="/audio/${r.id}" download="body.wav">下载正文 WAV</a>`];
  if (r.host?.ref_sha === data.opening_sha && data.opening_sha)
    links.push(`<a href="/narration/${r.id}" download="narration.wav">下载开场＋正文 WAV</a>`);
  for (const [i, part] of (r.parts || []).entries())
    if (/^[a-f0-9]{24}$/.test(part.id)) links.push(`<a href="/audio/${part.id}" download="part-${i + 1}.wav">第 ${i + 1} 段</a>`);
  return '<div class="buttons downloads">' + links.join("") + "</div>";
}

function showcase() {
  if (!data.engineer) return "";
  return `<section class="box library showcase">
    <div class="eyebrow">推荐声音 · 女工程师</div>
    <h2>像同事聊天</h2>
    <p>一个真实的人，坐在你身边，兴致勃勃地分享她的发现。</p>
    <div class="demos">
      <section>
        <strong>定版开场 · 14.48 秒</strong>
        <small>放轻“你有没有”，稍微展开“想过”。</small>
        <audio controls preload="metadata" src="/engineer.wav" aria-label="女工程师定版样音"></audio>
        <div class="buttons">${btn("engineer", "用这条样音新建试读", "primary")}
          <a href="/engineer.wav" download="opening-conversation.wav">下载开场 WAV</a></div>
      </section>
      ${data.long_sample ? `<section>
        <strong>分段讲解 · 89.86 秒 · 推荐</strong>
        <small>一张照片里的两种并行计算。听听第 58 秒的转折。</small>
        <audio controls preload="metadata" src="/engineer-90s.wav" aria-label="分段讲解成片"></audio>
        <div class="buttons">${btn("engineerDemo", "用三段示例试读", "primary")}
          <a href="/engineer-90s.wav" download="engineer-90s.wav">下载成片 WAV</a></div>
      </section>` : ""}
    </div>
    <small>原创合成声音。示例试读只生成正文，每段都参考同一条开场。实测加开场约 81 秒，成片另含术语补录和剪辑。</small>
  </section>`;
}

function voices() {
  return (
    "<h1>我的声音</h1><p>打开草稿继续上次的工作。确认样音并生成第一篇新稿后，就能用这个声音读自己的文稿。</p>" +
    '<div class="buttons">' +
    btn("file", "导入声音包", "", "identity") +
    '<input id="search" type="search" aria-label="搜索名称" placeholder="搜索名称"></div>' +
    showcase() +
    readings() +
    data.lib
      .slice()
      .reverse()
      .map(
        (
          x,
        ) => `<section class="box library"><strong>${esc(x.name)} · v${x.revision}</strong>　${x.archived ? "已归档 · " : ""}${x.status === "APPROVED" ? "正式版" : "草稿 · 第 " + x.step + " 步"}${x.id === p.id ? " · 当前" : ""}
 ${x.selected ? audio(x.selected) : x.preview ? "<small>候选试听 · 尚未选为样音</small>" + audio(x.preview) : ""}<div class="buttons">${btn("open", "打开", "", x.id) + btn("duplicate", "创建新版本", "link", x.id) + btn("toggle", x.archived ? "取消归档" : "归档", "link", x.id)}
 ${(x.identity ? btn("audition", "读新文稿", "", x.id) : "") + (x.selected ? btn("package", "导出声音包", "link", x.id) : "")}</div></section>`,
      )
      .join("")
  );
}
function readings() {
  return (p.extras || [])
    .slice()
    .reverse()
    .map(
      (x) =>
        '<section class="box"><b>文稿试读 · ' +
        esc(p.name) +
        "</b>" +
        audio(x.id) +
        generationInfo(x) +
        narrationLinks(x) +
        listeningTools(x) +
        detail("查看文稿", pre(x.display_text)) +
        "</section>",
    )
    .join("");
}
function reviewInput(el) {
  if (el.id === "testtext") {
    const t = p.tests.slice();
    t[tab] = el.value;
    edit({ tests: t });
    $("#progressText").textContent = "重新生成本篇后，核对进度会随之更新。";
    if ($("#rating")) {
      $("#rating").hidden = true;
      $("#reading audio").pause();
      $("#reading").hidden = true;
    }
    const activeTab = $('[data-action="tab"].on');
    activeTab.textContent = scripts[tab] + " · 待生成";
    const next = $("footer .primary");
    next.dataset.action = "test";
    next.textContent = "生成修改后的本篇";
  }
  if (el.closest("#rating")) {
    const r = p.results[tab];
    const terms = Object.fromEntries(
      $$("[data-term]").map((x) => [x.dataset.term, +x.firstChild.value]),
    );
    const review = {
      answers: [0, 1, 2].map((i) => +$("#answer" + i).value),
      pause: $("#pause").checked,
      complete: $("#complete").checked,
      issue: $("#issue").value,
      terms,
    };
    if (el.id.startsWith("term")) repairPanel();
    saving = saving
      .catch(() => {})
      .then(async () => {
        await post({
          action: "review",
          key: String(tab),
          review,
          sha: r.sha256,
        });
        await read();
        updateReviewStatus();
      });
    saving.catch(error);
  }
}
document.addEventListener("input", (e) => {
  if (e.target.id === "search")
    $$(".library").forEach(
      (x) => (x.hidden = !x.textContent.includes(e.target.value)),
    );
});
function newScript(id) {
  const dialog = $("#readScript"),
    input = $("#scriptInput");
  const name = data.lib.find((x) => x.id === id).name;
  $("#readerName").textContent = "读新文稿 · " + name;
  input.value = id === p.id ? p.custom || "" : "";
  input.oninput = () => {
    $("#startReading").disabled = !input.value.trim();
  };
  input.oninput();
  $("#splitReading").checked = true;
  dialog.returnValue = "";
  return new Promise((resolve) => {
    dialog.onclose = () =>
      resolve(dialog.returnValue === "read" ? input.value : "");
    dialog.showModal();
  });
}
async function extraAction(q, v) {
  const a = q.action;
  if (a === "gotoReview") {
    tab = +v;
    return { action: "step", step: 4 };
  }
  if (a === "batch") {
    if (
      !$("#complete").checked ||
      !$("#pause").checked ||
      $("#answer2").value !== "1"
    )
      throw Error("请先听完整篇，并确认术语和停顿满意");
    if (!confirm("我已听到并核对本篇全部出现位置，确认未标错的读音都正确。"))
      return;
    const all = $$("[data-term] select");
    all.forEach((x) => {
      if (x.value === "0") x.value = "1";
    });
    if (all.length) reviewInput(all[0]);
    await flush();
    render();
    return;
  }
  if (a === "fix") {
    q.continuous = $("#splitFirst")?.checked === false;
    q.confirm = [0, 1, 2].map((i) => $("#confirm" + i).checked);
    tab = 0;
  }
  if (a === "tab") {
    tab = +v;
    render();
    return;
  }
  if (a === "resume" && !p.identity)
    return {
      action: "fix",
      continuous: $("#splitFirst")?.checked === false,
      confirm: [0, 1, 2].map((i) => $("#confirm" + i).checked),
    };
  if (a === "resume" || a === "next")
    return { action: "step", step: a === "next" ? 5 : 4 };
  if (a === "test")
    return { action: "test", key: String(tab), continuous: !$("#splitRetry").checked };
  if (a === "score")
    return {
      action: "edit",
      fields: {
        scores: Array.from({ length: 7 }, (_, i) =>
          Number($("#score" + i).value || "NaN"),
        ),
      },
    };
  if (a === "repair")
    return {
      action: a,
      key: String(tab),
      term: v.split("-")[1],
      pos: parseInt(v),
      value: $("#try" + parseInt(v)).value,
    };
  if (a === "resolve") {
    if (
      v === "best" &&
      !confirm("确认已试听，更新词典并重新验证受影响的文案？")
    )
      return;
    q.decision = v;
  }
  if (a === "approve") {
    if (
      !confirm("我已亲自完成所有试听，确认名称及正式保存。此版本将不可修改。")
    )
      return;
    q.confirm = true;
  }
  if (["duplicate", "toggle", "package", "audition"].includes(a)) {
    const text = a === "audition" ? await newScript(v) : "";
    if (a === "audition" && !text) return;
    if (p.id !== v) {
      await post({ action: "open", id: v });
      await read();
    }
    if (a === "audition") return { action: "audition", text, continuous: !$("#splitReading").checked };
    if (a === "duplicate") return { action: "copy" };
    if (a === "toggle") return { action: "archive" };
  }
  if (a === "export" || a === "package") {
    const r = await post({
      action: "export",
      kind: a === "package" ? "identity" : v,
    });
    window.location.href = "/download/" + r.id;
    return;
  }
  return q;
}
function compareTakes() {
  const group = data.comparison,
    dialog = $("#comparison");
  if (!group || dialog.open) return;
  $$("audio").forEach((x) => x.pause());
  $("#compareTitle").textContent = group.title;
  const player = document.createElement("audio");
  player.controls = true;
  player.preload = "metadata";
  player.setAttribute("aria-label", "版本对比");
  $("#comparePlayer").replaceChildren(player);
  let offset = 0;
  function highlight(selector, selected) {
    $$(selector + " button").forEach((button, i) => {
      button.setAttribute("aria-pressed", i === selected);
      button.classList.toggle("on", i === selected);
    });
  }
  function playFromCue() {
    player.currentTime = offset;
    player.play().catch(() => {});
  }
  function choose(index, play) {
    const take = group.takes[index];
    highlight("#takes", index);
    $("#takeNote").textContent = take.note;
    player.src = "/audio/" + take.id;
    $("#saveTake").href = player.src;
    $("#saveTake").download = take.name + ".wav";
    if (play) playFromCue();
  }
  $("#takes").replaceChildren(
    ...group.takes.map((take, i) => {
      const button = document.createElement("button");
      button.textContent = take.name;
      button.onclick = () => choose(i, true);
      return button;
    }),
  );
  const cues = group.cues || [
    [0, "从头听"],
    [3, "听衔接 · 0:03"],
    [10, "听后半段 · 0:10"],
  ];
  $("#cues").replaceChildren(
    ...cues.map(([start, label], i) => {
      const button = document.createElement("button");
      button.textContent = label;
      button.onclick = () => {
        offset = start;
        highlight("#cues", i);
        playFromCue();
      };
      return button;
    }),
  );
  player.onloadedmetadata = () => {
    $$("#cues button").forEach(
      (button, i) => (button.disabled = cues[i][0] >= player.duration),
    );
    if (offset >= player.duration) {
      offset = 0;
      highlight("#cues", 0);
      player.currentTime = 0;
    }
  };
  player.onerror = () =>
    ($("#takeNote").textContent = "这条录音暂时无法播放，请检查本机录音文件。");
  dialog.onclose = () => {
    player.pause();
    player.remove();
  };
  highlight("#cues", 0);
  choose(0, false);
  dialog.showModal();
}
$("#compare").onclick = compareTakes;
window.addEventListener("hashchange", () => {
  if (location.hash === "#library" && !library && !busy) $("#library").click();
  if (location.hash === "#compare") compareTakes();
});
refresh()
  .then(() => {
    if (location.hash === "#compare") compareTakes();
  })
  .catch(error);
