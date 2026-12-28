const $ = id => document.getElementById(id);
const en = {
  title: "Find intros and end credits",
  guidance: "Choose 2–12 episodes from one season, cut and audio track.",
  files: "Video files", urls: "Stream URLs", one: "One trusted HTTP(S) video or HLS VOD URL per line",
  drop: "Choose files or drop them here", change: "Choose different files",
  hint: "Files stay on this computer. Up to 12 GiB per batch.",
  trust: "FFmpeg contacts the listed servers and any hosts referenced by their playlists.",
  edition: "Edition", scan: "Compare episodes", demo: "Try a demo", sample: "Two generated episodes, no downloads",
  working: "Comparing episodes", review: "Review timestamps", save: "Export JSON", restart: "New scan",
  inside: "Inside the cut", outside: "Outside the cut",
  opening: "Opening", ending: "End credits", start: "Start", end: "End",
  proposed: "Proposed", no_match: "No shared sequence", reviewState: "Needs review",
  audio: "Audio estimate", caption: "Frames show 0.25 s inside each boundary. Times mark the boundaries.",
  outer: "Frames are sampled 0.25 s before the start and after the end. The cut times stay the same.",
  warn: "Times marked for review come from audio only.",
  changed_mix: "Audio differs. Check for dialogue or another mix.",
  different_video: "The pictures differ. Check for story scenes.",
  unclear_boundary: "The frames do not show a clear cut.", static_video: "Too little movement to confirm a cut.",
  duration: "The repeated section falls outside the supported duration.",
  insufficient_peers: "Only one other episode supports this match.",
  video_unavailable: "Could not verify the video frames.", conflicting_times: "Episodes disagree on the cut.",
  window_edge: "The sequence reaches the scan limit.", error: "Scan failed. Check the local service and inputs.",
  range: "Choose 2–12 episodes.", label: "Use letters, numbers, periods, dashes or underscores.",
  "Reading files": "Reading files", "Preparing previews": "Preparing previews",
  "Generating examples": "Generating examples", missing: "Preview unavailable"
};
const zh = {
  title: "找出片頭與片尾", guidance: "選擇同一季、同一剪輯版本及同一聲軌的 2 至 12 集影片。",
  files: "本機影片", urls: "串流網址", one: "每行一個可信的 HTTP(S) 影片或 HLS 隨選串流網址",
  drop: "選擇影片或拖放至此", change: "重新選擇影片", hint: "影片留在這部電腦，每次最多 12 GiB。",
  trust: "FFmpeg 會連接指定伺服器及播放清單引用的主機。",
  edition: "版本", scan: "比對集數", demo: "試用示範", sample: "在本機產生兩集測試影片，無需下載",
  working: "正在比對集數", review: "核對時間點", save: "匯出 JSON", restart: "重新分析",
  inside: "片段內", outside: "片段外", opening: "片頭", ending: "片尾", start: "開始", end: "結束",
  proposed: "建議時間", no_match: "未找到重複片段", reviewState: "需人手覆核", audio: "音訊估算",
  caption: "畫面取自開始後及結束前 0.25 秒，時間顯示分界點。",
  outer: "畫面取自開始前及結束後 0.25 秒，分界時間維持不變。", warn: "待覆核的時間只根據音訊估算。",
  changed_mix: "聲音有差異，請檢查是否有對白或混音改動。", different_video: "畫面不同，請檢查是否包含劇情。",
  unclear_boundary: "畫面分界不清晰。", static_video: "畫面變化不足，無法確認分界。",
  duration: "重複片段長度超出支援範圍。", insufficient_peers: "只有另一集支持這個結果。",
  video_unavailable: "未能核對影片畫面。", conflicting_times: "各集比對結果不一致。", window_edge: "片段延伸至分析範圍邊緣。",
  error: "分析失敗，請檢查本機服務及輸入。", range: "請選擇 2 至 12 集。", label: "版本只可使用英文字母、數字、點、連字號或底線。",
  "Reading files": "正在讀取影片", "Preparing previews": "正在準備預覽", "Generating examples": "正在產生示範影片",
  missing: "暫無預覽"
};
let chinese = navigator.language.startsWith("zh"), remote = false, outside = false;
let selection = [], result = null, current = 0, names = [];
const t = key => (chinese ? zh : en)[key] || key;
const node = (tag, text, cls) => {
  const el = document.createElement(tag);
  if (text) el.textContent = text;
  if (cls) el.className = cls;
  return el;
};
const urls = () => $("addresses").value.split(/\r?\n/).map(x => x.trim()).filter(Boolean);
const pressed = (el, value) => el.setAttribute("aria-pressed", String(value));
function chooseMode(value) {
  remote = value;
  $("remote").hidden = !remote;
  $("local").hidden = remote;
  pressed($("files"), !remote);
  pressed($("urls"), remote);
  $("hint").textContent = t(remote ? "trust" : "hint");
  $("chosen").textContent = t(selection.length ? "change" : "drop");
  const n = remote ? urls().length : selection.length;
  $("scan").disabled = n < 2 || n > 12;
  $("error").textContent = n && $("scan").disabled ? t("range") : "";
}
function language() {
  document.documentElement.lang = chinese ? "zh-Hant" : "en";
  $("lang").textContent = chinese ? "English" : "繁體中文";
  $("lang").lang = chinese ? "en" : "zh-Hant";
  document.querySelectorAll("[data-t]").forEach(el => el.textContent = t(el.dataset.t));
  chooseMode(remote);
  if (result) showReview();
}
function files(list) {
  selection = Array.from(list).sort((a,b) => a.name.localeCompare(b.name,undefined,{numeric:true}));
  $("filelist").replaceChildren(...selection.map(f => node("li", f.name)));
  chooseMode(false);
}
function panel(id) {
  for (const page of ["entry","busy","review"]) $(page).hidden = id !== page;
}
async function run(trial) {
  if (!$("busy").hidden) return;
  const edition = $("edition").value.trim();
  if (!trial && !/^[A-Za-z0-9_.-]{1,64}$/.test(edition)) {
    $("error").textContent = t("label");
    return;
  }
  const headers = {"X-Scan":"1", "X-Edition":trial ? "demo" : edition};
  const path = trial ? "/demo" : remote ? "/streams" : "/scan";
  let body;
  if (!trial && !remote) {
    headers["X-Episodes"] = JSON.stringify(selection.map(f => [f.name.toLowerCase().match(/\.[a-z0-9]{2,5}$/)?.[0] || "", f.size]));
    body = new Blob(selection);
  } else if (!trial) body = JSON.stringify(urls());
  panel("busy");
  $("phase").textContent = "";
  const timer = setInterval(async () => {
    try {
      const {progress} = await (await fetch("/status")).json();
      $("phase").textContent = chinese
        ? t(progress).replace("Audio ", "音訊 ").replace("Comparing ", "正在比對 ").replace(" and ", " 及 ")
        : progress;
    } catch { /* The scan request reports a disconnected service. */ }
  }, 700);
  try {
    const res = await fetch(path, {method:"POST",headers,body});
    const data = await res.json();
    if (!res.ok) {
      $("error").textContent = data.error || t("error");
      panel("entry");
      return;
    }
    names = !trial && !remote ? selection.map(f => f.name) : [];
    result = data;
    current = 0;
    outside = false;
    selection = [];
    $("filelist").replaceChildren();
    $("picker").value = $("addresses").value = "";
    panel("review");
    showReview();
  } catch {
    $("error").textContent = t("error");
    panel("entry");
  } finally { clearInterval(timer); }
}
const stamp = (seconds, precise = true) => {
  const ms = Math.round(seconds * 1000), pad = n => String(n).padStart(2,"0");
  return pad(Math.floor(ms / 60000)) + ":" + pad(Math.floor(ms / 1000) % 60)
    + (precise ? "." + String(ms % 1000).padStart(3,"0") : "");
};
const parts = ["opening","ending"];
function range(part) {
  if (part.state === "proposed") return [part.start, part.end];
  return part.checks[0]?.audio;
}
function track(row, i) {
  const el = node("button", "", "track");
  pressed(el, i===current);
  const name = node("span",row.id,"name");
  const bar = node("canvas");
  bar.width = 1600;
  bar.height = 48;
  const ctx = bar.getContext("2d");
  ctx.fillStyle = "#494f60";
  ctx.fillRect(0,20,1600,8);
  const label = [row.id];
  for (const key of parts) {
    const part = row[key], bounds = range(part);
    if (!bounds) continue;
    const [start,end] = bounds;
    const x = start/row.duration*1600, w = Math.max(4,(end-start)/row.duration*1600);
    ctx.fillStyle = key === "opening" ? "#ff986a" : "#6fe1cc";
    ctx.fillRect(x,8,w,32);
    if (part.state === "review") {
      ctx.fillStyle = "#141723";
      for (let j=0; j<w; j+=15) ctx.fillRect(x+j,8,6,32);
    }
    label.push(t(key),stamp(start),stamp(end),t(part.state === "review" ? "reviewState":"proposed"));
  }
  el.setAttribute("aria-label",label.join(" "));
  el.append(name,bar,node("time",stamp(row.duration,false)));
  el.onclick = () => {
    current = i;
    document.querySelectorAll(".track").forEach((b,j) => pressed(b,i===j));
    inspect();
  };
  return el;
}
function inspect() {
  pressed($("inside"),!outside);
  pressed($("outside"),outside);
  const row = result.report.episodes[current];
  $("current").textContent = names[current] ? row.id+"  "+names[current] : result.report.edition+" / "+row.id;
  $("current").title = $("current").textContent;
  $("cuts").replaceChildren();
  let review = false;
  for (const key of parts) {
    const part = row[key], bounds = range(part), check = part.state === "review";
    review ||= check;
    const card = node("section","", "cut "+key+(check ? " check" : ""));
    const head = node("div","","part");
    head.append(node("h3",t(key)),node("span",t(check ? "reviewState" : part.state),"state"));
    card.append(head);
    if (bounds) {
      const shots = node("div","","shots");
      for (let i=0;i<2;i++) {
        const figure = node("figure");
        const src = result.images[row.id][key][i + (outside ? 2 : 0)];
        if (src) {
          const image = node("img");
          image.src = "data:image/jpeg;base64,"+src;
          image.alt = t(key)+" "+t(i ? "end" : "start");
          figure.append(image);
        } else figure.append(node("span",t("missing"),"missing"));
        const caption = node("figcaption",(check ? t("audio")+" / " : "")+t(i ? "end" : "start"));
        caption.append(node("time",stamp(bounds[i])));
        figure.append(caption);
        shots.append(figure);
      }
      card.append(shots);
    }
    if (check) card.append(node("p",part.reasons.map(t).join(" "),"note"));
    $("cuts").append(card);
  }
  $("caption").textContent = parts.some(k=>range(row[k])) ? t(outside ? "outer":"caption")+(review ? " "+t("warn"):"") : "";
}
function showReview() {
  $("tracks").replaceChildren(...result.report.episodes.map(track));
  inspect();
}
$("inside").onclick = () => { outside = false; inspect(); };
$("outside").onclick = () => { outside = true; inspect(); };
$("back").onclick = () => {
  result = null;
  names = [];
  $("tracks").replaceChildren();
  $("cuts").replaceChildren();
  $("current").textContent = "";
  panel("entry");
  chooseMode(remote);
};
$("lang").onclick = () => { chinese = !chinese; language(); };
$("files").onclick = () => chooseMode(false);
$("urls").onclick = () => chooseMode(true);
$("addresses").oninput = () => chooseMode(true);
$("drop").onclick = () => $("picker").click();
$("picker").onchange = e => files(e.target.files);
$("drop").ondragover = e => { e.preventDefault(); $("drop").classList.add("over"); };
$("drop").ondragleave = () => $("drop").classList.remove("over");
$("drop").ondrop = e => { e.preventDefault(); $("drop").classList.remove("over"); files(e.dataTransfer.files); };
$("scan").onclick = () => run(false);
$("demo").onclick = () => run(true);
$("save").onclick = () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(result.report,null,2)+"\n"],{type:"application/json"}));
  const link = node("a");
  link.href = url;
  link.download = result.report.edition+"-timestamps.json";
  link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
};
for (const group of document.querySelectorAll('[role="group"]')) {
  group.onkeydown = e => {
    if (!["ArrowLeft","ArrowRight","ArrowDown","ArrowUp"].includes(e.key)) return;
    const buttons = Array.from(group.querySelectorAll("button"));
    const step = ["ArrowLeft","ArrowUp"].includes(e.key) ? -1 : 1;
    const target = buttons[(buttons.indexOf(e.target)+step+buttons.length)%buttons.length];
    e.preventDefault();
    target.focus();
    target.click();
  };
}
language();
