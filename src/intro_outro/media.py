"""Bounded decodes from local files and operator-supplied VOD locations."""

import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np

RATE = 4000
WIDTH, HEIGHT = 32, 18
LOCAL = {".mp4": "mov", ".mov": "mov", ".mkv": "matroska", ".webm": "matroska", ".ts": "mpegts"}
LABEL = re.compile(r"[\w.-]{1,64}")


class MediaError(ValueError):
    """A message suitable for a public report, without file paths, URLs or tool logs."""


@dataclass(frozen=True)
class Episode:
    id: str
    source: str


def inputs(source):
    if not isinstance(source, str) or not source or any(ord(c) < 32 for c in source):
        raise MediaError("Invalid source.")
    if re.match(r"(?i)^https?://", source):
        try:
            url = urlsplit(source)
            if not url.hostname or url.username is not None or url.fragment:
                raise ValueError
            _ = url.port
        except ValueError:
            raise MediaError("Use an HTTP(S) URL without user information or fragments.") from None
        return [
            "-protocol_whitelist",
            "http,https,tcp,tls",
            *(["-tls_verify", "1"] if url.scheme.lower() == "https" else []),
            "-rw_timeout",
            "15000000",
            "-format_whitelist",
            "hls,mov,matroska,webm,mpegts,aac",
            "-i",
            source,
        ]
    path = Path(source).expanduser()
    if path.suffix.lower() not in LOCAL or not path.is_file():
        raise MediaError(
            "Expected an existing MP4, MOV, MKV, WebM or TS file, or an HTTP(S) VOD URL."
        )
    return [
        "-protocol_whitelist",
        "file",
        "-f",
        LOCAL[path.suffix.lower()],
        "-i",
        str(path.resolve()),
    ]


def check_batch(episodes, edition):
    if not isinstance(edition, str) or not LABEL.fullmatch(edition):
        raise MediaError("Give this edition a short label using letters, numbers, dots, - or _.")
    if not 2 <= len(episodes) <= 12:
        raise MediaError("Choose 2 to 12 different episodes from one edition.")
    ids, sources = set(), set()
    for ep in episodes:
        if not isinstance(ep.id, str) or not LABEL.fullmatch(ep.id):
            raise MediaError("Episode IDs must be short labels without spaces or slashes.")
        source = inputs(ep.source)[-1]
        if ep.id in ids or source in sources:
            raise MediaError("Episode IDs and sources must be unique.")
        ids.add(ep.id)
        sources.add(source)


def manifest(path):
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if (
            not isinstance(doc, dict)
            or set(doc) != {"edition", "episodes"}
            or not isinstance(doc["episodes"], list)
        ):
            raise ValueError
        batch = []
        for row in doc["episodes"]:
            if (
                not isinstance(row, dict)
                or set(row) != {"id", "source"}
                or not isinstance(row["source"], str)
            ):
                raise ValueError
            src = row["source"]
            if not re.match(r"(?i)^https?://", src):
                if "://" in src:
                    raise ValueError
                src = str(path.parent / src)
            batch.append(Episode(row["id"], src))
    except (ValueError, OSError, KeyError):
        raise MediaError(
            "Expected one edition and an episodes list with id and source per entry."
        ) from None
    check_batch(batch, doc["edition"])
    return batch, doc["edition"]


def command(tool, args, data=None):
    if not shutil.which(tool):
        raise MediaError(f"Install {tool} and add it to PATH.")
    try:
        proc = subprocess.run(
            [tool, *args], input=data, capture_output=True, timeout=120, check=True
        )
    except (OSError, subprocess.SubprocessError):
        raise MediaError(
            f"{tool} could not process this source. Check its format and availability."
        ) from None
    return proc.stdout, proc.stderr


def probe(source):
    out, _ = command(
        "ffprobe",
        [
            "-v",
            "error",
            "-show_entries",
            "format=duration:stream=codec_type",
            "-of",
            "json",
            *inputs(source),
        ],
    )
    try:
        meta = json.loads(out)
        duration = float(meta["format"]["duration"])
        if not {"audio", "video"} <= {s["codec_type"] for s in meta["streams"]}:
            raise ValueError
        if not np.isfinite(duration) or duration < 60:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise MediaError(
            "Use seekable video with audio and a known duration of at least one minute."
        ) from None
    return duration


def decode(source, start, seconds, options, verbose=False):
    # Some HLS demuxers seek in transport-stream time, including a nonzero
    # initial timestamp. Seek early and trim on the rebased presentation clock.
    seek = max(0, start - 8)
    return command(
        "ffmpeg",
        [
            "-nostdin",
            "-hide_banner",
            "-loglevel",
            "info" if verbose else "error",
            "-xerror",
            "-threads",
            "1",
            "-copyts",
            "-start_at_zero",
            *(["-noaccurate_seek", "-ss", f"{seek:.6f}"] if seek > 0 else []),
            *inputs(source),
            "-t",
            f"{seconds + (0.5 if verbose else 0):.6f}",
            "-sn",
            "-dn",
            "-threads",
            "1",
            *options,
            "pipe:1",
        ],
    )


def audio(source, start, seconds):
    buf, _ = decode(
        source,
        start,
        seconds,
        [
            "-map",
            "0:a:0",
            "-af",
            f"atrim=start={start:.6f}:end={start + seconds:.6f},asetpts=PTS-{start:.6f}/TB",
            "-ac",
            "1",
            "-ar",
            str(RATE),
            "-f",
            "s16le",
        ],
    )
    samples = np.frombuffer(buf, dtype="<i2").astype(np.float32) / 32768
    if abs(samples.size / RATE - seconds) > 0.3:
        raise MediaError("Incomplete audio window. Check that this source supports seeking.")
    return samples


def video(source, start, seconds):
    # showinfo reports the decoded frame's PTS after seeking. Avoid assuming a constant FPS.
    raw, log = decode(
        source,
        start,
        seconds,
        [
            "-map",
            "0:v:0",
            "-vf",
            (
                f"trim=start={start:.6f}:end={start + seconds:.6f},setpts=PTS-{start:.6f}/TB,"
                f"scale={WIDTH}:{HEIGHT}:flags=area,format=gray,showinfo"
            ),
            "-fps_mode",
            "passthrough",
            "-frames:v",
            str(int(seconds * 90 + 1)),
            "-f",
            "rawvideo",
        ],
        True,
    )
    pts = np.array(
        [float(x) for x in re.findall(rb"\bn:\s*\d+\s+pts:\s*-?\d+\s+pts_time:([-\d.e+]+)", log)]
    )
    if (
        len(pts) < 3
        or len(raw) != len(pts) * WIDTH * HEIGHT
        or pts[0] > 0.25
        or pts[-1] < seconds - 0.3
        or np.any(np.diff(pts) <= 0)
        or np.any(np.diff(pts) > 0.25)
    ):
        raise MediaError("Incomplete video timestamps.")
    return start + pts, np.frombuffer(raw, np.uint8).reshape(len(pts), -1)


def thumbnail(source, t, *, before=False):
    # Cut times are rounded to milliseconds. Include the frame at the cut
    # on the right, and strictly exclude it when reading the preceding frame.
    edge = max(t - 0.0005, 0)
    start = max(0, edge - 0.5) if before else edge
    end = edge if before else edge + 0.5
    if end <= start:
        return b""
    raw, _ = decode(
        source,
        start,
        end - start,
        [
            "-map",
            "0:v:0",
            "-vf",
            (
                f"trim=start={start:.6f}:end={end:.6f},"
                "scale=320:180:force_original_aspect_ratio=decrease,"
                + ("reverse," if before else "")
                + "setpts=PTS-STARTPTS"
            ),
            "-frames:v",
            "1",
            "-c:v",
            "mjpeg",
            "-q:v",
            "4",
            "-f",
            "image2pipe",
        ],
    )
    return raw
