"""One invocation covers one edition. No marker store and no automatic skipping."""

from itertools import combinations

import numpy as np

from . import media, sound, vision

PARTS = ("opening", "ending")


def compare(a, b, left, right, durations, kind):
    match = sound.locate(a, b)
    if not match:
        return None
    result = []
    for t, peer in [(match.left, right.id), (match.right, left.id)]:
        result.append(
            {
                "peer": peer,
                "audio": [round(float(t), 3), round(float(t + match.duration), 3)],
                "similarity": match.similarity,
            }
        )

    def review(reason):
        for item in result:
            item["reason"] = reason
        return result

    if not sound.MIN_DURATION <= match.duration <= sound.MAX_DURATION:
        return review("duration")
    for window, t in [(a, match.left), (b, match.right)]:
        if (
            kind == "opening"
            and t + match.duration >= len(window.pcm) / media.RATE - 1
            or kind == "ending"
            and t <= window.start + 1
        ):
            return review("window_edge")
    lag = sound.aligned_mix(a, b, match)
    if lag is None:
        return review("changed_mix")
    frames = []
    try:
        for ep, t, duration in zip((left, right), (match.left, match.right), durations):
            start = max(0, t - 3)
            end = min(duration, t + match.duration + 3)
            frames.append(media.video(ep.source, start, end - start))
    except media.MediaError:
        return review("video_unavailable")
    bounds, reason = vision.verify(*frames, match, lag, durations)
    evidence = vision.boundaries(*frames, match, lag, bounds)
    for item in result:
        item["boundaries"] = evidence
    if reason:
        return review(reason)
    if "different" in evidence.values():
        return review("boundary_mismatch")
    if "uncertain" in evidence.values():
        return review("unclear_boundary")
    for item, pair in zip(result, bounds):
        item["frames"] = list(pair)
    return result


def decide(checks, required):
    if not checks:
        return {"state": "no_match", "checks": []}
    result = {"state": "review", "checks": checks}
    reasons = {x["reason"] for x in checks if "reason" in x}
    if len(checks) < required:
        reasons.add("insufficient_peers")
    if not reasons:
        pairs = np.array([x["frames"] for x in checks])
        if np.max(np.ptp(pairs, axis=0)) > 0.5:
            reasons.add("conflicting_times")
        else:
            # Keep an observed frame timestamp, even when the median falls between frames.
            selected = np.abs(pairs - np.median(pairs, axis=0)).sum(axis=1).argmin()
            start, end = checks[selected]["frames"]
            return {"state": "proposed", "start": start, "end": end, "checks": checks}
    result["reasons"] = sorted(reasons)
    return result


def scan(episodes, edition="default", progress=None, *, on_window=None):
    """Return JSON evidence in seconds. on_window(id, part, window) can read decoded audio."""
    media.check_batch(episodes, edition)
    notify = progress or (lambda message: None)
    durations, windows, rows = [], [], []
    for i, ep in enumerate(episodes):
        notify(f"Audio {i + 1}/{len(episodes)}")
        duration = media.probe(ep.source)
        size = min(duration * 0.45, 420)
        pair = {}
        for part, start in zip(PARTS, (0, duration - size)):
            pcm = media.audio(ep.source, start, size)
            pair[part] = sound.Window(start, pcm, sound.fingerprint(pcm))
            if on_window:
                on_window(ep.id, part, pair[part])
        for old, seconds in zip(windows, durations):
            if (
                abs(seconds - duration) < 0.1
                and all(np.array_equal(old[k].pcm, pair[k].pcm) for k in PARTS)
                and any(np.std(pair[k].pcm) > 0.001 for k in PARTS)
            ):
                raise media.MediaError("Duplicate episode audio. Choose different episodes.")
        windows.append(pair)
        durations.append(duration)
        rows.append({"id": ep.id, "duration": round(duration, 3), **{k: [] for k in PARTS}})
    for i, j in combinations(range(len(rows)), 2):
        notify(f"Comparing {episodes[i].id} and {episodes[j].id}")
        for part in PARTS:
            pair = compare(
                windows[i][part],
                windows[j][part],
                episodes[i],
                episodes[j],
                (durations[i], durations[j]),
                part,
            )
            if pair:
                rows[i][part].append(pair[0])
                rows[j][part].append(pair[1])
    for row in rows:
        for part in PARTS:
            row[part] = decide(row[part], len(rows) - 1)
    return {"schema": 1, "edition": edition, "unit": "seconds", "episodes": rows}
