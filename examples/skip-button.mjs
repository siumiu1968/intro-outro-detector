// This filter can run on the server. Keep approvals in your own review store.
export function approvedCues(report, { edition, id }, approvals = []) {
  if (report?.schema !== 1 || report.unit !== "seconds" || !edition || !id ||
      report.edition !== edition || !Array.isArray(report.episodes)) return [];
  const rows = report.episodes.filter(row => row?.id === id);
  if (rows.length !== 1 || !Number.isFinite(rows[0].duration)) return [];
  const cues = [];
  for (const part of ["opening", "ending"]) {
    const cue = rows[0][part];
    if (cue?.state !== "proposed") continue;
    const { start, end } = cue;
    if (!Number.isFinite(start) || !Number.isFinite(end) ||
        start < 0 || start >= end || end > rows[0].duration) continue;
    const approved = approvals.some(a => a.edition === edition && a.id === id &&
      a.part === part && a.start === start && a.end === end);
    if (approved) cues.push({ part, start, end });
  }
  return cues.length === 2 && cues[0].end > cues[1].start ? [] : cues;
}

// Attach after selecting the source. Detach when changing videos or views.
export function bindSkip(video, button, cues, labels = {}) {
  const text = { opening: "Skip intro", ending: "Skip credits", ...labels };
  function canSeek(end) {
    const ranges = video.seekable;
    for (let i = 0; i < ranges.length; i++) {
      if (ranges.start(i) <= end && end <= ranges.end(i)) return true;
    }
    return false;
  }
  function active() {
    return cues.find(cue => Number.isFinite(video.duration) && cue.end <= video.duration &&
      video.currentTime >= cue.start && video.currentTime < cue.end && canSeek(cue.end));
  }
  function render() {
    const cue = active();
    button.hidden = !cue;
    if (cue) button.textContent = text[cue.part];
  }
  function skip() {
    const cue = active();
    if (cue) video.currentTime = cue.end;
    render();
  }
  const events = ["loadedmetadata", "durationchange", "timeupdate", "seeking",
                  "progress", "canplay", "ended", "emptied"];
  for (const event of events) video.addEventListener(event, render);
  button.addEventListener("click", skip);
  render();
  return () => {
    for (const event of events) video.removeEventListener(event, render);
    button.removeEventListener("click", skip);
    button.hidden = true;
  };
}
