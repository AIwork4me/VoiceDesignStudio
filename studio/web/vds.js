const $ = (s) => document.querySelector(s),
  $$ = (s) => [...document.querySelectorAll(s)];
let data,
  p,
  busy = false,
  library = false,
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
function generationInfo(r) {
  const parts = r.parts || [r];
  const labels = parts.map(({ trace }, i) => {
    const q = trace?.qtt;
    if (!q) return "";
    const prefix = parts.length > 1 ? `第 ${i + 1} 段 · ` : "";
    if (
      q.actual === "full_graph" &&
      ["860m-f4-v1", "860m-f4-v2"].includes(q.profile) &&
      Number.isInteger(q.frame_checks) &&
      q.frame_checks > 0 &&
      q.replays >= q.frame_checks &&
      !q.fallbacks?.length
    )
      return (
        prefix +
        "F4 全图加速 · 首帧校验通过" +
        (q.frame_checks > 1 ? ` · 扩容校验通过 ${q.frame_checks - 1} 次` : "") +
        (q.profile === "860m-f4-v2" && q.immediate_convs > 0
          ? " · 波形解码加速" +
            (Number.isInteger(q.target_convs) && Number.isInteger(q.immediate_convs) && q.immediate_convs < q.target_convs
              ? `（部分卷积 ${q.immediate_convs}/${q.target_convs}）`
              : "")
          : "")
      );
    if (q.actual === "pred_graph" && q.frame_checks === 1 && q.replays > 0 && !q.fallbacks?.length)
      return prefix + "预测器图加速 · 首帧校验通过（F2）";
    if (q.actual === "official")
      return prefix + (q.fallbacks?.length ? "已回退到官方 GPU 路径" : "官方 GPU 路径");
    return "";
  });
  const info = labels.filter(Boolean);
  if (!info.length) return "";
  if (Number.isFinite(r.elapsed)) info.push(`合成耗时 ${r.elapsed.toFixed(2)} 秒`);
  const match = r.trace?.original_match;
  if (match) {
    const index = p.candidates.findIndex((x) => x.id === r.compare_to?.id);
    const base = index >= 0 ? "候选 " + (index + 1) : "上次录音";
    info.push(
      match === "identical"
        ? `与${base}的原音逐样本一致`
        : match === "different"
          ? `与${base}的原音有差异，请对比试听`
          : "原音不可用，未能对比",
    );
  }
  return `<p class="generation">${info.join("<br>")}</p>`;
}
function showInference() {
  const box = $("#inference");
  box.hidden = typeof data.acceleration !== "boolean";
  if (box.hidden) return;
  const on = busy ? data.job.accelerate : data.acceleration;
  const local860 = data.hardware?.arch?.split(":")[0] === "gfx1152";
  const hint = !on
    ? "使用官方 GPU 路径。复现候选时沿用原文和种子。"
    : local860
      ? "选角优先使用 F2，新稿优先使用 F4。条件不符时回退到官方路径。"
      : "按设备选择可用加速，实际路径以录音记录为准。";
  box.innerHTML =
    '<div class="switch" role="group" aria-label="合成模式">' +
    ["自动加速", "官方对照"].map((label, i) =>
      `<button data-action="acceleration" data-value="${i}" aria-pressed="${on === (i === 0)}" ${busy ? "disabled" : ""}>${label}</button>`
    ).join("") +
    '</div><small aria-live="polite">' + hint + "</small>";
}
const area = (k, v, rows = 4) =>
  `<textarea id="${k}" aria-label="${k}" rows="${rows}">${esc(v)}</textarea>`;
const audio = (id, listen = false) =>
  `<audio controls preload="metadata" src="/audio/${id}?listen=${listen}"></audio>`;
const row = (s) => `<div class="row line">${s}</div>`;
const field = (k, t, v) =>
  `<label>${esc(t)} <input id="${k}" value="${esc(v)}"></label>`;
const check = (k, t, v) =>
  `<label><input type="checkbox" id="${k}" ${v ? "checked" : ""}> ${esc(t)}</label>`;
const select = (k, opts, v) =>
  `<select id="${k}" aria-label="${k}">${opts.map((t, i) => `<option value="${i}" ${i === v ? "selected" : ""}>${esc(t)}</option>`).join("")}</select>`;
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
        await post({ action: "edit", fields });
        await read();
        if ($("#preview")) $("#preview").textContent = data.preview;
        if ($("#savehint")) $("#savehint").textContent = "草稿已保存";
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
  $("#job").innerHTML = busy
    ? row(
        `<b>${esc(j.message)} · 完成 ${j.done}/${j.keys.length} · ${Math.floor(j.elapsed)} 秒</b>` +
          btn("cancel", "安全取消"),
      ) + "<small>当前合成结束后停止。已完成的声音可以试听。</small>"
    : j.state === "FAILED" || j.state === "CANCELLED"
      ? row(esc(j.message) + btn("retry", "重试下一项")) +
        "<small>已保留完成的录音。请检查模型和 GPU 可用内存后重试。</small>" +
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
  "你希望听到怎样的声音？",
  "哪一个声音最打动你？",
  "让这位讲解者陪伴你更久。",
  "换一段文字，还是熟悉的声音吗？",
  "你的声音候选已经保存，还需要完成以下验证。",
];
const hints = [
  "描述讲解者的年龄感、音色、语言和表达风格。我们将使用同一段文案，为你创造多个候选声音。",
  "先听完每个候选，再选择你最愿意长期听的那一位。试听副本只调整响度，固化时使用原音。",
  "我们将使用你选定的声音作为参考，让她以后也能够朗读新的内容。",
  "先对比原音和新稿，听完再评价。遇到错读时，展开术语清单即可修正。",
  "确认名称、用途和听审记录。你随时可以保存草稿，稍后再回来。",
];
function footer(a, t, disabled = false) {
  return `<footer>${p.step > 1 ? btn("step", "← 上一步", "", p.step - 1) : ""}${btn("save", "保存草稿", "link")}<small id="savehint"></small>${btn(a, t, "primary end", "", busy || disabled)}</footer>`;
}
function prepare(k) {
  if (data.runtime_error)
    return `<div class="notice warning">${esc(data.runtime_error)}</div>`;
  return data.models[k]
    ? ""
    : `<div class="notice warning">${k} 尚未准备。${k === "Base" ? "前两步可继续。" : ""}需约 4.6 GB，剩余 ${(data.free / 1e9).toFixed(1)} GB。${btn("prepare", "准备模型", "", k)}${detail("模型位置", pre(data.cache))}</div>`;
}
function setup() {
  const c = p.params;
  const num = (k) =>
    `<input type="number" aria-label="${k}" step="any" id="${k}" value="${c[k]}">`;
  return (
    prepare("VoiceDesign") +
    `<small>从描述到可复用声音，共五步。你只需要描述、试听、确认。其他操作由工具完成。</small>
 ${row("<strong>声音描述 · Voice Description</strong><div>" + btn("example", "使用 F01 示例", "link") + btn("file", "导入文本", "link", "description") + btn("clear", "清空", "link") + "</div>")}
 ${area("description", p.description, 5)}
 ${row("<strong>试听文案 · Text</strong>" + btn("file", "导入文本", "link", "text"))}
 ${area("text", p.text, 3)}
 <div class="cols"><div><b>Temperature · 变化程度</b>
 ${row('<input aria-label="变化程度" id="range" type="range" min=".05" max="2" step=".01" value="' + c.temperature + '">' + num("temperature") + btn("reset", "恢复默认", "link"))}
 <small>较高通常带来更多变化，较低通常更集中，不能保证固定音色。</small></div>
 <div><b>Seed · 随机种子</b>${row(select("mode", ["自动生成（推荐）", "指定 Seed"], p.seed === null ? 0 : 1) + `<input type="number" aria-label="Seed" id="seed" value="${p.seed ?? 0}" ${p.seed === null ? "hidden" : ""}>`)}
 <small id="seeds"></small><small>有助于复现相同条件下的实验，不能保证换稿后仍是同一位讲解者。</small></div></div>
 ${row("发音词典 · " + esc(p.dictionary.version || "自定义") + btn("file", "导入已确认词典", "link", "dictionary"))}
 ${detail("预览实际朗读文本", '<pre id="preview">' + esc(data.preview) + "</pre>")}
 ${detail(
   "高级设置与运行详情",
   `<div class="grid"><label>候选数 ${select("count", [1, 2, 3, 4, 5], p.count - 1)}</label><label>Language <select id="language">${["Auto", "Chinese", "English", "Japanese", "Korean", "French", "Spanish", "German", "Italian", "Portuguese", "Russian"].map((x) => `<option ${x === c.language ? "selected" : ""}>${x}</option>`).join("")}</select></label>
 ${check("do_sample", "Talker Sampling", c.do_sample)}${check("subtalker_dosample", "SubTalker Sampling", c.subtalker_dosample)}
 ${["top_k", "top_p", "repetition_penalty", "subtalker_top_k", "subtalker_top_p", "subtalker_temperature"].map((k) => `<label>${k} ${num(k)}</label>`).join("")}</div>` +
     pre({ models: data.revs, gpu: data.hardware, defaults: data.defaults }) +
     pre(data.job.log || ""),
 )}
 ${footer("design", "生成 " + p.count + " 个候选声音", !!data.runtime_error || !data.models.VoiceDesign)}`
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
  $("[data-action=design]").textContent = "生成 " + n + " 个候选声音";
}
function cast() {
  return (
    row(
      "<b>" +
        p.candidates.length +
        " 个候选</b>" +
        btn(
          "raw",
          raw ? "当前为原音 · 切换等响度" : "当前为等响度 · 切换原音",
          "link",
        ),
    ) +
    p.candidates
      .map(
        (
          r,
          i,
        ) => `<section class="card ${choice === r.id ? "selected" : ""}"><div class="row"><b class="letter">${i < 26 ? String.fromCharCode(65 + i) : i + 1}</b><strong>候选 ${i + 1}<small>${r.seconds.toFixed(2)} 秒</small></strong></div>
 ${audio(r.id, !raw && !!r.listen)}${btn("pick", choice === r.id ? "已选择 ✓" : "我喜欢这个声音", "", "" + r.id)}
 ${r.listen ? "" : "未生成等响度副本，播放原音"}${generationInfo(r)}${detail("反馈与生成详情", field("note" + i, "简短反馈", p.feedback[r.id]) + btn("repeat", "复现此候选", "", r.id) + pre(r))}</section>`,
      )
      .join("") +
    `<div class="buttons">${btn("more", "生成更多候选") + btn("step", "调整描述", "link", 1)}</div>` +
    footer("choose", "选定并继续", !choice)
  );
}
function render() {
  const s = p.step;
  $("#alert").textContent = "";
  $("nav").innerHTML = [
    "描述声音",
    "试听选角",
    "固定身份",
    "新稿验证",
    "保存声音",
  ]
    .map(
      (t, i) =>
        `<button data-action="step" ${i + 1 === s && !library ? 'aria-current="step"' : ""} data-value="${i + 1}" class="${i + 1 === s && !library ? "active" : ""}" ${(i > 0 && !p.candidates.length) || (i > 1 && !p.selected) || (i > 2 && !p.identity) ? "disabled" : ""}><b>${i + 1}</b>${t}</button>`,
    )
    .join("");
  showInference();
  showJob();
  if (!p.candidates.some((v) => v.id === choice)) choice = p.selected;
  $("article").innerHTML = library
    ? voices()
    : `<div class="eyebrow">第 ${s} 步 / 共 5 步</div><h1>${s === 5 && data.ready ? "你的专属讲解者已经准备好了。" : titles[s - 1]}</h1><p>${hints[s - 1]}</p>` +
      [setup, cast, fix, review, finish][s - 1]();
  if (p.status === "APPROVED")
    $$("nav button").forEach((x) => (x.disabled = true));
  if (s === 1 && !library) seeds();
  if (s === 4 && !library) repairPanel();
  if (busy)
    $$(
      "article button,article input,article textarea,article select,nav button,#library",
    ).forEach((el) => (el.disabled = true));
}
document.addEventListener(
  "error",
  (e) => {
    if (e.target instanceof HTMLAudioElement && e.target.error)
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
  if (k === "transcript") {
    $$("#confirm0,#confirm1,#confirm2").forEach((x) => (x.checked = false));
    const b = $("[data-action=resume]");
    if (b) {
      b.dataset.action = "fix";
      b.textContent = "重新固化声音";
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
      edit({ [k]: v });
      await flush();
    } catch (e) {
      error(e);
    }
  };
  f.click();
}
let sending = false;
$("#library").onclick = async () => {
  try {
    await flush();
    library = !library;
    render();
  } catch (e) {
    error(e);
  }
};
document.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-action]");
  if (!b || sending) return;
  const a = b.dataset.action,
    v = b.dataset.value;
  sending = true;
  try {
    $("#alert").textContent = "";
    if (a === "reset") {
      $("#temperature").value = data.defaults.temperature;
      return $("#temperature").dispatchEvent(
        new Event("input", { bubbles: true }),
      );
    }
    if (a === "example" || a === "clear") {
      $("#description").value = a === "example" ? data.example.description : "";
      edit({ description: $("#description").value });
      return;
    }
    await flush();
    if (a === "acceleration") {
      await post({ action: a, enabled: v === "0" });
      await read();
      showInference();
      return;
    }
    if (a === "file") return file(v);
    if (a === "save" && p.step >= 4) {
      render();
      $("#savehint").textContent = "草稿已保存";
      return;
    }
    if (a === "save") {
      $("#savehint").textContent = "草稿已保存";
      return;
    }
    if (a === "pick") {
      choice = v;
      return render();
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
    if (a === "choose" && !confirm("已完整试听并选择这段声音？")) return;
    let q = { action: a, id: a === "choose" ? choice : v, step: +v, kind: v };
    if (p.step >= 3 || library) q = await extraAction(q, v);
    if (!q) return;
    await post(q);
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
  return (
    prepare("Base") +
    "<b>原创合成参考 · 原始 WAV</b>" +
    audio(p.selected) +
    field("name", "声音名称", p.name) +
    '<label for="transcript">实际参考朗读文本 · 仅按听到的内容校正转录</label>' +
    area("transcript", p.transcript, 4) +
    "<small>有漏读或读音错误时，请返回重选。固化后会自动生成第一篇新稿，供你对照试听。</small>" +
    [
      "我喜欢这个声音",
      "参考音频清晰、完整，没有明显发音问题",
      "参考文本与实际听到的内容一致",
    ]
      .map((s, i) => check("confirm" + i, s, !!p.confirmed))
      .join("") +
    footer(p.identity ? "resume" : "fix", p.identity ? "继续验证" : "固化声音")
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
      items += `<div class="row line"><b>${esc(t)} · 第 ${pos + 1} 字</b><span data-term="${key}">${select("term" + i, ["未试听", "正确", "读错"], x)}</span></div>`;

      i++;
    }
  }
  return `<div id="rating">${["听起来还是同一位讲解者吗？", "声音自然、舒服，愿意继续听吗？", "专业术语与停顿都正确吗？"].map((t, i) => row(t + select("answer" + i, ["未试听", "满意", "需要优化"], v.answers?.[i] || 0))).join("")}
 ${check("pause", "已核对语义停顿", v.pause)}
 ${check("complete", "全文听完，无漏读、重复、截断、音色突变等未解决问题", v.complete)}
 ${field("issue", "问题时间与说明", v.issue || "")}
 ${detail("逐次核对术语与停顿 · " + i + " 处", btn("batch", "已逐处听过，确认本篇未标错项", "link") + items + '<div id="repair"></div>')}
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
      return `<div class="box">${esc(t)} → ${esc(d.replacements?.[t] || d.verified_prosody_rules?.[t] || d[t] || t)}${field("try" + parseInt(k), "候选读法", "")}${btn("repair", "生成同句 A/B", "", k)}</div>`;
    })
    .join("");
}
function review() {
  const r = p.results[tab],
    rep = p.repairs,
    done = Object.keys(p.results).length;
  return (
    prepare("Base") +
    "<strong>参考 · " +
    esc(p.name) +
    "</strong>" +
    audio(p.selected) +
    '<div class="buttons">' +
    ["A 短篇科普", "B 技术讲解", "C 全量长稿"]
      .map((t, i) =>
        btn(
          "tab",
          t +
            (p.results[i]
              ? " · " + p.results[i].seconds.toFixed(1) + " 秒"
              : ""),
          tab === i ? "on" : "",
          i,
        ),
      )
      .join("") +
    "</div>" +
    (r
      ? audio(r.id) +
        detail(
          "实际朗读文本 · " + (r.mode || "单次合成"),
          pre(r.spoken_text) + generationInfo(r) + pre(r.trace || r.parts),
        ) +
        ratings()
      : '<div class="notice">本篇待生成。可按顺序生成剩余篇目，也可以只生成本篇。</div>') +
    detail(
      "编辑测试文案与单篇重试",
      area("testtext", p.tests[tab], 6) +
        "<small>修改后仅本篇需要重审。长稿先尝试单次合成。失败或漏读时，可按自然段重试。</small>" +
        btn("test", r ? "重新生成本篇" : "生成本篇") +
        (tab === 2 ? btn("segment", "按段重试") : ""),
    ) +
    (rep.before && rep.after
      ? `<section class="box"><b>${esc(rep.term)} · 原读法与 ${esc(rep.value)}</b>A ${audio(rep.before.id)}B ${audio(rep.after.id)}<small>候选 B 听起来如何？仅选择最优时才更新词典。</small>${btn("resolve", "正确", "", "correct") + btn("resolve", "错误", "", "wrong") + btn("resolve", "最优，更新词典", "", "best")} ${esc(rep.decision)}</section>`
      : "") +
    `<small>已覆盖 ${data.covered}/32 项，已核对 ${data.passed} 项（31 个术语和 1 项停顿）。未试听不会通过。</small>` +
    detail(
      "高级评分（选填）" +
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
    (done < 3 ? btn("next", "先查看保存条件", "link") : "") +
    footer(
      done < 3 ? "remaining" : "next",
      done < 3 ? "生成剩余新稿" : "查看保存条件",
    )
  );
}
function finish() {
  const locked = p.status === "APPROVED";
  return (
    audio(p.selected) +
    (locked
      ? "<h2>" + esc(p.name) + " · 已批准</h2>" + esc(p.purpose)
      : field("name", "声音名称", p.name) +
        field("purpose", "用途", p.purpose) +
        field("notes", "备注", p.notes)) +
    `<div class="box">版本 v${p.revision}　发音词典 ${esc(p.dictionary.version || "自定义")}　已核对 ${data.passed}/32 项
 <p>${esc(data.todo.join(" · ") || "参考、新稿与术语听审已完成")}</p>
 <small>保存位置 · ${esc(data.root)}\\${esc(p.folder || "workspace.json")}</small></div>` +
    detail("模型与审阅历史", pre(data.revs) + pre(p.history)) +
    '<div class="buttons">' +
    btn("folder", "打开资产目录") +
    btn("export", "导出声音身份包", "", "identity") +
    btn("export", "导出设计规格", "", "spec") +
    "</div><small>设计规格只复用描述和发音，不能保证固定人物声音。身份包仅供本工具使用，视频工作台尚未接入 Base。</small>" +
    (locked
      ? btn("copy", "创建新版本", "primary")
      : footer("approve", "保存正式声音", !data.ready))
  );
}
function voices() {
  return (
    '<h1>我的声音</h1><div class="buttons">' +
    btn("new", "创建新声音", "primary") +
    btn("file", "导入身份包", "", "identity") +
    btn("back", "返回向导") +
    '<input id="search" placeholder="搜索名称"></div>' +
    data.lib
      .slice()
      .reverse()
      .map(
        (
          x,
        ) => `<section class="box library"><strong>${esc(x.name)} · v${x.revision}</strong>　${x.archived ? "已归档 · " : ""}${x.status === "APPROVED" ? "人工批准" : "草稿 · 待听审"} · 第 ${x.step} 步
 ${x.selected ? audio(x.selected) : ""}<div class="buttons">${btn("open", "打开", "", x.id) + btn("duplicate", "创建新版本", "link", x.id) + btn("toggle", x.archived ? "取消归档" : "归档", "link", x.id)}
 ${(x.identity ? btn("audition", "生成新试听", "", x.id) : "") + (x.selected ? btn("package", "导出身份包", "link", x.id) : "")}</div></section>`,
      )
      .join("") +
    (p.extras || [])
      .slice()
      .reverse()
      .map(
        (x) =>
          "<h2>新试听 · " +
          esc(p.name) +
          "</h2>" +
          pre(x.display_text) +
          audio(x.id),
      )
      .join("")
  );
}
function reviewInput(el) {
  if (el.id === "testtext") {
    const t = p.tests.slice();
    t[tab] = el.value;
    edit({ tests: t });
    if ($("#rating")) {
      $("#rating").hidden = true;
      $$("article audio")[1].pause();
      $$("article audio")[1].hidden = true;
    }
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
async function extraAction(q, v) {
  const a = q.action;
  if (a === "back") {
    library = false;
    render();
    return;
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
      confirm: [0, 1, 2].map((i) => $("#confirm" + i).checked),
    };
  if (a === "resume" || a === "next")
    return { action: "step", step: a === "next" ? 5 : 4 };
  if (a === "test" || a === "segment")
    return { action: "test", key: String(tab), segment: a === "segment" };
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
    await post({ action: "open", id: v });
    await read();
    if (a === "audition") {
      const text = prompt(
        "输入一段与参考录音不同的新文案。正式声音会另建草稿，保留原版。",
        p.custom || "",
      );
      if (!text) {
        render();
        return;
      }
      return { action: "audition", text };
    }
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
refresh().catch(error);
