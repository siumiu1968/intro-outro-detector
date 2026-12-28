# Intro / Outro Detector

[繁體中文](README.zh-Hant.md) · [Detection guide](docs/detection.md) · [Example JSON](docs/example.json) · [Download ZIP](https://github.com/siumiu1968/intro-outro-detector/archive/refs/heads/main.zip)

[![Tests](https://github.com/siumiu1968/intro-outro-detector/actions/workflows/test.yml/badge.svg)](https://github.com/siumiu1968/intro-outro-detector/actions/workflows/test.yml)
[![License](https://img.shields.io/badge/license-MIT-6fe1cc)](LICENSE)

Find **skip intro** and **end credits** timestamps in TV shows, anime (OP/ED), documentaries and web series. Compare two or more episodes from local video files or seekable HTTP and HLS (M3U8) streams. Review the cuts in a local browser or export JSON for a media player.

One episode might start with eight seconds of story, the next with fourteen. The detector finds the shared sequence and gives each episode its own start and end. If the theme plays over different scenes, the tool flags the mismatch for review.

![Reviewing two episodes with different opening positions, orange opening tracks, teal credits and four boundary frames](docs/review.png)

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

Choose **Try a demo**. The app generates two short landscape clips with filtered noise. Orange shows the opening. Teal shows the credits. Select an episode, then switch between **Inside the cut** and **Outside the cut** to check what a viewer would miss. **Export JSON** saves the report. Stop the server with Ctrl+C.

| Synthetic episode | Opening | End credits |
|---|---|---|
| E01 | 00:08–00:48 | 02:06–02:48 |
| E02 | 00:14–00:54 | 02:11–02:53 |

These are known cuts in generated fixtures. Real shows need review, particularly when the same theme continues under dialogue.

## Scan a season

Choose **2–12 different episodes** from one season, edit, audio track and source version. Start with three adjacent episodes. Run broadcast and streaming editions separately, even if their titles match. The edition label identifies the batch. It cannot verify the cut for you.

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

## What counts as a match?

1. Compare audio fingerprints near the beginning and end. Find stretches that repeat despite a different amount of story before them.
2. Align the waveforms and look for changes in the mix. A different voice or soundtrack can break a match.
3. Compare video frames around the candidate. Check for inserted scenes, static slates and disagreement between episodes.
4. Return timestamps on each video's own clock. Preview frames in the browser sit **0.25 seconds** to either side of the boundary. The exported time represents the cut.

| Result | What a player or editor should do |
|---|---|
| `proposed` | Show a suggestion for human approval. Only these entries have top-level `start` and `end` values in seconds. |
| `review` | Inspect the reason and evidence. The striped timeline shows an audio estimate. Avoid skipping from this estimate. |
| `no_match` | Leave the timeline unchanged. There may still be an intro or credits. |

[Read the algorithm, thresholds, JSON contract and failure cases](docs/detection.md). The tool never edits videos, writes to a player database or starts a background scanner.

## Where it can miss

- Episodes need a known duration of 1–120 minutes. Each search covers up to seven minutes or 45% of the episode at either end. Very late openings, new theme songs and very short idents can be missed.
- Repeated recaps, sponsor clips and identical dialogue can look like an intro. Different names in rolling credits, subtitles, frame-rate changes or audio edits can cause a real match to be withheld.
- The audio check measures differences in the mix. It cannot identify every spoken word. Review special episodes and post-credit scenes before enabling a skip button.
- Only the first video and audio streams are analyzed. Live/DVR, DRM, login flows and adaptive sources that change cuts during analysis are outside the supported workflow.

## Privacy and operation

Use media you have permission to analyze. The browser server listens on `127.0.0.1`. Keep it local and single-user. File uploads use a temporary directory on your machine with a 12 GiB batch limit. During normal operation that copy is removed when analysis finishes or fails. The browser keeps preview images until you start over or close it. The CLI reads files in place.

Use **trusted streams only**. FFmpeg connects to media hosts, redirects and nested playlist targets, potentially multiple times per episode. It can reach hosts accessible to your computer. Do not put this UI behind a public proxy or accept untrusted URLs. Keep signed URLs out of shell history and Git. A private manifest avoids command history, though FFmpeg arguments may still be visible to local system tools. Reports contain labels and timing evidence, without source paths, URLs or image data.

## Contribute

Run `python -m unittest discover -s tests -v` from the checkout after installation. Tests generate their own clips, including a 12-second title sequence, 165-second credits, changed pictures and an extra layer of sound. A loopback HTTP server exercises HLS. No episode downloads are needed.

For a [bug report](https://github.com/siumiu1968/intro-outro-detector/issues/new), include the OS, Python and FFmpeg versions, input format, expected boundaries and redacted results. Please keep private URLs, account data and copyrighted clips out of issues.

[MIT license](LICENSE). FFmpeg is a separate installation. For a player-integrated alternative, see [Intro Skipper for Jellyfin](https://github.com/intro-skipper/intro-skipper).
