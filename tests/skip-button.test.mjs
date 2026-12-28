import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { approvedCues, bindSkip } from "../examples/skip-button.mjs";

const demo = JSON.parse(readFileSync(new URL("../docs/example.json", import.meta.url)));
const videoKey = { edition: "demo", id: "E01" };
const approval = { ...videoKey, part: "opening", start: 8, end: 48 };

test("only the reviewed video, edition, part and exact cut are eligible", () => {
  assert.deepEqual(approvedCues(demo, videoKey), []);
  for (const wrong of [{ start: 9 }, { edition: "dub" }, { id: "E02" }, { part: "ending" }]) {
    assert.deepEqual(approvedCues(demo, videoKey, [{ ...approval, ...wrong }]), []);
  }
  for (const state of ["review", "no_match"]) {
    const report = structuredClone(demo);
    report.episodes[0].opening.state = state;
    assert.deepEqual(approvedCues(report, videoKey, [approval]), []);
  }
  assert.deepEqual(approvedCues({ ...demo, unit: "ms" }, videoKey, [approval]), []);
  assert.deepEqual(approvedCues(demo, videoKey, [approval]), [{ part: "opening", start: 8, end: 48 }]);
});

test("seeking across starts, exclusive ends, click to skip and teardown", () => {
  const video = Object.assign(new EventTarget(), { currentTime: 8, duration: NaN,
    seekable: { length: 1, start: () => 0, end: () => 0 } });
  const button = new EventTarget();
  const cues = approvedCues(demo, videoKey, [approval,
    { ...videoKey, part: "ending", start: 126, end: 168 }]);
  const detach = bindSkip(video, button, cues, { ending: "跳過片尾" });
  assert.equal(button.hidden, true);
  video.duration = 180;
  video.dispatchEvent(new Event("loadedmetadata"));
  assert.equal(button.hidden, true);
  video.seekable.end = () => 180;
  video.dispatchEvent(new Event("progress"));
  assert.equal(button.hidden, false);
  assert.equal(button.textContent, "Skip intro");
  assert.equal(video.currentTime, 8);
  button.dispatchEvent(new Event("click"));
  assert.equal(video.currentTime, 48);
  assert.equal(button.hidden, true);
  video.currentTime = 126;
  video.dispatchEvent(new Event("seeking"));
  assert.equal(button.textContent, "跳過片尾");
  assert.equal(button.hidden, false);
  detach();
  video.dispatchEvent(new Event("timeupdate"));
  button.dispatchEvent(new Event("click"));
  assert.equal(button.hidden, true);
  assert.equal(video.currentTime, 126);
});
