const $ = id => document.getElementById(id);
const en = {
  title: "Find intros and end credits",
  guidance: "Compare 2–12 videos with the same edition and audio track.",
  files: "Video files", urls: "Stream URLs", one: "One trusted HTTP(S) video or HLS VOD URL per line",
  drop: "Choose files or drop them here", change: "Choose different files",
  hint: "Files stay on this computer. Up to 12 GiB per batch.",
  trust: "FFmpeg contacts the listed servers and any hosts referenced by their playlists.",
  edition: "Edition", scan: "Compare videos", demo: "Try a demo", input: "Video source", videos: "Videos", frames: "Preview frames",
  pause: "Pause motion", play: "Resume motion", compare: "Compare all", single: "Single video",
  similar: "similar", different: "different", uncertain: "unclear", unchecked: "unverified",
  boundary_mismatch: "The audio matches but a boundary shot changes.",
  working: "Comparing videos", review: "Review cuts", save: "Export JSON", restart: "New scan",
  inside: "Inside the cut", outside: "Outside the cut",
  opening: "Opening", ending: "End credits", start: "Start", end: "End",
  proposed: "Proposed", no_match: "No shared sequence", reviewState: "Needs review",
  caption: "First and last frames in each cut. Playback resumes at the end time.",
  outer: "Last frame before the cut and first frame after it. Times still mark the cut.",
  warn: "Times marked for review come from audio only.",
  changed_mix: "Audio differs. Check for dialogue or another mix.",
  different_video: "The pictures differ. Check for story scenes.",
  unclear_boundary: "The frames do not show a clear cut.", static_video: "Too little movement to confirm a cut.",
  duration: "The repeated section falls outside the supported duration.",
  insufficient_peers: "Some videos have no matching audio.",
  video_unavailable: "Could not verify the video frames.", conflicting_times: "Episodes disagree on the cut.",
  window_edge: "The sequence reaches the scan limit.", error: "Scan failed. Check the local service and inputs.",
  range: "Choose 2–12 videos.", label: "Use letters, numbers, periods, dashes or underscores.",
  "Reading files": "Reading files", "Preparing previews": "Preparing previews",
  "Generating examples": "Generating examples", missing: "Preview unavailable"
};
const zh = {
  title: "找出片頭與片尾", guidance: "選擇 2 至 12 條剪輯版本及聲軌一致的影片。",
  files: "本機影片", urls: "串流網址", one: "每行一個可信的 HTTP(S) 影片或 HLS 隨選串流網址",
  drop: "選擇影片或拖放至此", change: "重新選擇影片", hint: "影片留在這部電腦，每次最多 12 GiB。",
  trust: "FFmpeg 會連接指定伺服器及播放清單引用的主機。",
  edition: "版本", scan: "比對影片", demo: "試用示範", input: "影片來源", videos: "影片", frames: "分界預覽",
  pause: "暫停動效", play: "繼續動效", compare: "並排比對", single: "單條影片",
  similar: "相似", different: "不同", uncertain: "未能確認", unchecked: "未比對",
  boundary_mismatch: "聲音相符，但分界畫面有差異。",
  working: "正在比對影片", review: "核對時間點", save: "匯出 JSON", restart: "重新分析",
  inside: "片段內", outside: "片段外", opening: "片頭", ending: "片尾", start: "開始", end: "結束",
  proposed: "建議時間", no_match: "未找到重複片段", reviewState: "需人手覆核",
  caption: "顯示片段的第一格及最後一格。跳過後會由結束時間繼續播放。",
  outer: "顯示開始前一格及結束後的第一格，時間仍是原來的分界。", warn: "待覆核的時間只根據音訊估算。",
  changed_mix: "聲音有差異，請檢查是否有對白或混音改動。", different_video: "畫面不同，請檢查是否包含劇情。",
  unclear_boundary: "畫面分界不清晰。", static_video: "畫面變化不足，無法確認分界。",
  duration: "重複片段長度超出支援範圍。", insufficient_peers: "部分影片未找到相符的聲音。",
  video_unavailable: "未能核對影片畫面。", conflicting_times: "各集比對結果不一致。", window_edge: "片段延伸至分析範圍邊緣。",
  error: "分析失敗，請檢查本機服務及輸入。", range: "請選擇 2 至 12 條影片。", label: "版本只可使用英文字母、數字、點、連字號或底線。",
  "Reading files": "正在讀取影片", "Preparing previews": "正在準備預覽", "Generating examples": "正在產生示範影片",
  missing: "暫無預覽"
};
let chinese = navigator.language.startsWith("zh"), remote = false, outside = false;
let compareAll = false;
const reduced = matchMedia("(prefers-reduced-motion: reduce)");
let paused = reduced.matches;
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
function motion() {
  document.documentElement.classList.toggle("still", paused);
  document.documentElement.classList.toggle("motion", !paused);
  $("motion").title = t(paused ? "play" : "pause");
  $("motion").setAttribute("aria-label", $("motion").title);
}
$("motion").onclick = () => { paused = !paused; motion(); };
reduced.onchange = e => { paused = e.matches; motion(); };
function language() {
  document.documentElement.lang = chinese ? "zh-Hant" : "en";
  $("lang").textContent = chinese ? "English" : "繁體中文";
  $("lang").lang = chinese ? "en" : "zh-Hant";
  document.querySelectorAll("[data-t]").forEach(el => el.textContent = t(el.dataset.t));
  document.querySelectorAll("[data-label]").forEach(el => el.setAttribute("aria-label", t(el.dataset.label)));
  chooseMode(remote);
  motion();
  if (result) showReview();
}
function files(list) {
  selection = Array.from(list).sort((a,b) => a.name.localeCompare(b.name,undefined,{numeric:true}));
  $("filelist").replaceChildren(...selection.map(f => node("li", f.name)));
  chooseMode(false);
}
function panel(id) {
  document.body.dataset.panel = id;
  window.scrollTo(0, 0);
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
    outside = compareAll = false;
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
  const hours = Math.floor(ms / 3600000);
  return (hours ? hours + ":" : "") + pad(Math.floor(ms / 60000) % 60) + ":" + pad(Math.floor(ms / 1000) % 60)
    + (precise ? "." + String(ms % 1000).padStart(3,"0") : "");
};
const parts = ["opening","ending"];
function range(part) {
  if (part.state === "proposed") return [part.start, part.end];
  return part.checks[0]?.audio;
}
// Only draw sound where the decoder actually sampled the video.
function timeline(row, label) {
  const bar = node("canvas");
  bar.setAttribute("aria-hidden", "true");
  const w = bar.width = 2160, h = bar.height = 84;
  const ctx = bar.getContext("2d");
  const waves = result.waves[row.id];
  // Collapse only the unscanned middle of long videos. Mark the break explicitly.
  const split = waves.opening.duration / row.duration < .35;
  const scale = split ? w * .45 / waves.opening.duration : w / row.duration;
  ctx.fillStyle = "#596786";
  if (split) {
    ctx.fillRect(0,h/2 - 1,w*.45,2);
    ctx.fillRect(w*.55,h/2 - 1,w*.45,2);
    ctx.fillStyle = "#a1b2d2";
    ctx.font = "48px monospace";
    ctx.textAlign = "center";
    ctx.fillText("· · ·",w/2,54,162);
  } else ctx.fillRect(0,h/2 - 1,w,2);
  const peak = Math.max(1, ...parts.map(key => Math.max(...waves[key].levels)));
  for (const key of parts) {
    const part = row[key], bounds = range(part);
    const {start, duration, levels} = waves[key];
    const color = key === "opening" ? "#ff96a5" : "#70ecff";
    const length = duration * scale;
    const left = split && key === "ending" ? w-length : start*scale;
    if (bounds) {
      const x = left + (bounds[0]-start)*scale, width = (bounds[1] - bounds[0]) * scale;
      ctx.fillStyle = color + "33";
      ctx.fillRect(x, 3, width, h-6);
      ctx.fillStyle = color;
      ctx.fillRect(x, 3, 4, h-6);
      ctx.fillRect(x + width - 4, 3, 4, h-6);
      if (part.state === "review") {
        for (let j=6; j<width-4; j+=16) ctx.fillRect(x+j, 4, 4, h-8);
      }
      label.push(t(key), stamp(bounds[0]), stamp(bounds[1]),
                 t(part.state === "review" ? "reviewState" : "proposed"));
    }
    for (let x=0; x<length; x+=7) {
      const index = Math.floor(x / length * levels.length);
      const stop = Math.ceil(Math.min(1, (x+7) / length) * levels.length);
      const value = Math.max(...levels.slice(index, stop));
      const at = start + x / scale;
      const height = value / peak * (h-18);
      ctx.fillStyle = bounds && at >= bounds[0] && at < bounds[1] ? color : "#7885a4";
      ctx.fillRect(left + x, (h-height)/2, Math.min(4,length-x), height);
    }
  }
  return bar;
}
function track(row, i) {
  const el = node("button", "", "track");
  pressed(el, i===current);
  const label = [row.id, names[i] || ""];
  const lane = node("span", "", "lane");
  lane.append(timeline(row,label));
  el.setAttribute("aria-label",label.join(" "));
  el.append(node("span",row.id,"name"),lane,node("time",stamp(row.duration,false)));
  el.onclick = () => {
    current = i;
    compareAll = false;
    document.querySelectorAll(".track").forEach((b,j) => pressed(b,i===j));
    inspect();
  };
  return el;
}
function status(part, edge, id) {
  const peers = result.report.episodes.filter(ep => ep.id !== id);
  const votes = peers.map(peer => {
    const found = part.checks.find(check => check.peer === peer.id);
    return found?.boundaries?.[edge] || "unchecked";
  });
  const similar = votes.filter(v => v === "similar").length;
  const outcome = ["different", "uncertain", "unchecked", "similar"].find(v => votes.includes(v));
  const text = (outcome === "similar" ? similar + "/" + peers.length + " " : "") + t(outcome);
  const indicator = node("span", text, "vote " + outcome);
  indicator.title = peers.map((peer,i) => peer.id + " " + t(votes[i])).join(" · ");
  indicator.setAttribute("aria-label",indicator.title);
  return indicator;
}
function pair(row, key) {
  const part = row[key], bounds = range(part), check = part.state === "review";
  const block = node("section","", "video" + (check ? " check" : ""));
  const head = node("div","","part");
  head.append(node("h3",compareAll ? row.id : t(key)),node("span",t(check ? "reviewState" : part.state),"state"));
  block.append(head);
  if (bounds) {
    const shots = node("div","","shots");
    for (const [i,edge] of ["start","end"].entries()) {
      const figure = node("figure");
      const src = result.images[row.id][key][i + (outside ? 2 : 0)];
      if (src) {
        const image = node("img");
        image.src = "data:image/jpeg;base64,"+src;
        image.alt = row.id + " " + t(key) + " " + t(edge) + " · " + t(outside ? "outside":"inside");
        figure.append(image);
      } else figure.append(node("span",t("missing"),"missing"));
      const caption = node("figcaption");
      const info = node("span",t(edge),"edge");
      if (!outside) info.append(status(part,edge,row.id));
      caption.append(info, node("time",stamp(bounds[i])));
      figure.append(caption);
      shots.append(figure);
    }
    block.append(shots);
  }
  if (check) block.append(node("p",part.reasons.map(t).join(" "),"note"));
  return block;
}
function inspect() {
  pressed($("inside"),!outside);
  pressed($("outside"),outside);
  pressed($("compare"),compareAll);
  $("compare").textContent = t(compareAll ? "single" : "compare");
  const {episodes, edition} = result.report;
  const row = episodes[current];
  const rows = compareAll ? episodes : [row];
  $("current").textContent = compareAll ? edition + " · " + (chinese ? rows.length + " 條影片" : rows.length + " videos")
    : names[current] ? row.id+"  "+names[current] : edition+" / "+row.id;
  $("current").title = $("current").textContent;
  $("cuts").replaceChildren();
  for (const key of parts) {
    const card = node("div","", "cut "+key);
    if (compareAll) card.append(node("h3", t(key)));
    for (const video of rows) card.append(pair(video,key));
    $("cuts").append(card);
  }
  const review = rows.some(video => parts.some(k=>video[k].state === "review"));
  const hasCuts = rows.some(video => parts.some(k=>range(video[k])));
  $("caption").textContent = hasCuts ? t(outside ? "outer":"caption")+(review ? " "+t("warn"):"") : "";
}
$("compare").onclick = () => { compareAll = !compareAll; inspect(); };
for (let i=0; i<41; i++) {
  const line = node("i");
  line.style.setProperty("--phase",(-i * .12)+"s");
  line.style.setProperty("--amplitude",.2 + .8 * Math.abs(Math.sin(i*.9)));
  document.querySelector(".analyzer").append(line);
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
