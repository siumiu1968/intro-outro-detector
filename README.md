<p align="right"><a href="README.zh-Hant.md">繁體中文</a></p>

<img src="docs/intro-outro-en.svg" width="100%" alt="Intro / Outro Detector. The same opening runs from 00:08 to 00:48 in one video and 00:14 to 00:54 in the next.">

# Intro / Outro Detector

Find **skip intro** and **end credits** timestamps in TV series, documentaries, recorded courses, web shows, anime OP/ED and other long-form video. Give the detector two or more videos with a recurring sequence. It locates repeated audio, checks the first and last pictures separately, and gives each video its own times.

[Try the demo](#try-it-with-two-generated-episodes) · [Connect a player](#connect-a-web-player) · [How it works](docs/detection.md) · [Example JSON](docs/example.json) · [Download ZIP](https://github.com/siumiu1968/intro-outro-detector/archive/refs/heads/main.zip)

[![Tests](https://github.com/siumiu1968/intro-outro-detector/actions/workflows/test.yml/badge.svg)](https://github.com/siumiu1968/intro-outro-detector/actions/workflows/test.yml)
[![License](https://img.shields.io/badge/license-MIT-70dfff)](LICENSE)

## Try it with two generated episodes

Install **Python 3.10+** and a recent **FFmpeg** with `ffprobe` on your PATH. Use FFmpeg 6 or later with `libx264` and AAC for the demo. NumPy installs with the package. No API key, GPU or model download is required.

With [uv](https://docs.astral.sh/uv/) and Git, run the local app in an isolated environment.

```sh
uvx --from git+https://github.com/siumiu1968/intro-outro-detector intro-outro ui
```

Or [download the source](https://github.com/siumiu1968/intro-outro-detector/archive/refs/heads/main.zip), extract it and run these commands **inside the extracted folder** in a Python virtual environment.

```sh
python -m pip install .
intro-outro ui
```

Choose **Try a demo** to generate two short landscape clips with filtered noise. The coral and blue regions mark the opening and credits. **Compare all** lines up the same four frames across videos. Switch between **Inside the cut** and **Outside the cut** to check the adjacent frames. **Export JSON** saves the report. Stop the server with Ctrl+C.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/review.png">
  <img src="docs/demo-en.webp" width="100%" alt="Local demo comparing two videos, with coral intros, blue credits and four boundary frames per video.">
</picture>

[Open a still of the review screen](docs/review.png)

| Synthetic episode | Opening | End credits |
|---|---|---|
| E01 | 00:08–00:48 | 02:06–02:48 |
| E02 | 00:14–00:54 | 02:11–02:53 |

These are known cuts in generated fixtures. Real shows need review, particularly when the same theme continues under dialogue.

## Scan your videos

Choose **2–12 different videos** with a shared sequence, a consistent edit and the same audio track. Start with adjacent episodes or a few recordings from the same series. Group different opening themes separately. Run broadcast and streaming editions separately, even if their titles match. The edition label identifies the batch. It cannot verify the cut for you.

| Input | How to use it |
|---|---|
| MP4, MOV, MKV, WebM, TS | Drag files into the local app. It orders names numerically. Use the CLI for large files to avoid a temporary copy. |
| HTTP(S) video or HLS VOD | Paste one trusted media URL per line. Prefer a fixed rendition with consistent audio. A watch page or live channel has no usable episode boundaries. |
| Python or a media library | Pass your own episode IDs. Compare editions separately and keep proposed cuts separate from approved markers. |

### Command line

```sh
intro-outro demo
intro-outro scan --edition S01-web ep01.mkv ep02.mkv ep03.mkv -o cuts.json
intro-outro scan --manifest season.json -o stream-cuts.json
```

Without `-o`, JSON goes to stdout and progress goes to stderr. Output files must be new. Use `python -m intro_outro` in place of `intro-outro` if your scripts directory is outside PATH.

A [manifest](docs/season.example.json) contains one edition. Replace the example URLs with your own media. Local paths resolve relative to the manifest.

```json
{
  "edition": "S01-web",
  "episodes": [
    {"id": "S01E01", "source": "https://media.example.org/01/index.m3u8"},
    {"id": "S01E02", "source": "https://media.example.org/02/index.m3u8"}
  ]
}
```

### Python

```python
from intro_outro import Episode, scan

report = scan([Episode("E01", "01.mp4"), Episode("E02", "02.mp4")], edition="S01-web")
for episode in report["episodes"]:
    for part in ("opening", "ending"):
        cue = episode[part]
        if cue["state"] == "proposed":
            print(episode["id"], part, cue["start"], cue["end"])
```

## Connect a web player

Run the CLI or Python library in your own backend with trusted media. The JSON field `episodes[].id` can hold any short video ID. Use a unique `edition` for each collection, cut and audio track. A local app, streaming site or media server can consume the same [report](docs/example.json) without an account or a site-specific plugin.

The [HTML video example](examples/skip-button.mjs) needs no framework. Copy it into your project, set the video source to the corresponding file, and load the JavaScript as a module. This example approves **only** the known 8–48 s opening in the generated fixture.

```html
<video id="player" controls></video>
<button id="skip" type="button" hidden>Skip intro</button>
```

```js
import { approvedCues, bindSkip } from "./examples/skip-button.mjs";

const report = await (await fetch("./docs/example.json")).json();
const key = { edition: "demo", id: "E01" };
const approvals = [{ ...key, part: "opening", start: 8, end: 48 }];
const video = document.querySelector("#player");
const button = document.querySelector("#skip");
const detach = bindSkip(video, button, approvedCues(report, key, approvals));
```

For your site, supply your own report and a separate list of human approvals. Keep the IDs and version tied to the media. A changed time, a different edition, an unseekable target or a `review` row keeps the button hidden. Playback moves only on click. Call `detach()` before switching videos, then bind the next video's cues. Other player APIs can use `approvedCues` alone. See [the integration tests](tests/skip-button.test.mjs).

## What counts as a match?

1. Compare audio fingerprints near the beginning and end. Find stretches that repeat despite a different amount of story before them.
2. Align the waveforms and look for changes in the mix. A different voice or soundtrack can break a match.
3. Check the video across the candidate, including the first and last frames and samples near each audio boundary. Review an opening if even one peer is missing or disagrees. End credits get an independent decision.
4. Return timestamps on each video's clock. The first frame at `start` is inside the cut. The first frame at `end` is where viewing resumes. The preview shows adjacent decoded frames. The timeline shows measured audio levels in the scanned windows and collapses the middle of long videos.

| Result | What a player or editor should do |
|---|---|
| `proposed` | Show a suggestion for human approval. Only these entries have top-level `start` and `end` values in seconds. |
| `review` | Inspect the reason and evidence. The striped timeline shows an audio estimate. Avoid skipping from this estimate. |
| `no_match` | Leave the timeline unchanged. There may still be an intro or credits. |

[Read the algorithm, thresholds, JSON contract and failure cases](docs/detection.md). The tool never edits videos, writes to a player database or starts a background scanner.

## Where it can miss

- Each video needs a known duration of at least one minute and must support seeking. Each search covers up to seven minutes or 45% of the episode at either end. Very late openings, new theme songs and very short idents can be missed.
- Repeated recaps, sponsor clips and identical dialogue can look like an intro. Different names in rolling credits, subtitles, frame-rate changes or audio edits can cause a real match to be withheld.
- The audio check measures differences in the mix. It cannot identify every spoken word. Review special episodes and post-credit scenes before enabling a skip button.
- Only the first video and audio streams are analyzed. Live/DVR, DRM, login flows and adaptive sources that change cuts during analysis are outside the supported workflow.

## Privacy and operation

Use media you have permission to analyze. The browser server listens on `127.0.0.1`. Keep it local and single-user. File uploads use a temporary directory on your machine with a 12 GiB batch limit. During normal operation that copy is removed when analysis finishes or fails. The browser keeps preview images until you start over or close it. The CLI reads files in place.

Use **trusted streams only**. FFmpeg connects to media hosts, redirects and nested playlist targets, potentially multiple times per episode. It can reach hosts accessible to your computer. Do not put this UI behind a public proxy or accept untrusted URLs. Keep signed URLs out of shell history and Git. A private manifest avoids command history, though FFmpeg arguments may still be visible to local system tools. Reports contain labels and timing evidence, without source paths, URLs or image data.

## Contribute

Run `python -m unittest discover -s tests -v` from the checkout after installation. Tests generate their own clips, including a 12-second title sequence, 165-second credits, changed pictures and an extra layer of sound. A loopback HTTP server exercises HLS. No episode downloads are needed. To test the optional player adapter, run `node --test tests/skip-button.test.mjs` with Node.js 20+.

For a [bug report](https://github.com/siumiu1968/intro-outro-detector/issues/new), include the OS, Python and FFmpeg versions, input format, expected boundaries and redacted results. Please keep private URLs, account data and copyrighted clips out of issues.

[MIT license](LICENSE). FFmpeg is a separate installation. For a player-integrated alternative, see [Intro Skipper for Jellyfin](https://github.com/intro-skipper/intro-skipper).
