"""Use frame timestamps on each episode's own clock."""

import numpy as np

from .sound import runs


def endpoint(frame, other):
    """Compare visible structure, without treating two blank frames as evidence."""
    if abs(frame.astype(np.int16) - other).mean() >= 14:
        return "different"
    if min(frame.std(), other.std()) < 9:
        return "uncertain"
    return "similar"


def boundaries(left, right, match, lag, bounds):
    """Check both ends independently of the longest stable picture run."""

    def sample(data, t):
        pts, pixels = data
        index = np.argmin(abs(pts - t))
        return pixels[index] if abs(pts[index] - t) <= 0.085 else None

    def inside(data, span, end):
        # end is exclusive. Recover the original PTS from the rounded milliseconds.
        pts, pixels = data
        index = np.searchsorted(pts, span[end] - 0.0005) - end
        return pixels[index] if 0 <= index < len(pts) else None

    results = {}
    for end, name in enumerate(("start", "end")):
        pairs = []
        # Anchor these samples to the sound. Trimming to matching pictures alone
        # can hide a changed shot over the beginning or end of the same theme.
        for offset in (0.25, 0.50, 0.75):
            t = match.duration - offset if end else offset
            pairs.append((sample(left, match.left + t), sample(right, match.right + lag + t)))
        if bounds:
            pairs.append((inside(left, bounds[0], end), inside(right, bounds[1], end)))
        votes = [
            endpoint(a, b) if a is not None and b is not None else "uncertain" for a, b in pairs
        ]
        results[name] = (
            "different"
            if "different" in votes
            else "uncertain"
            if "uncertain" in votes
            else "similar"
        )
    return results


def edges(src, ref, delay, start, end, duration):
    pts, pixels = src
    other_pts, other = ref
    # Allow a small sampling difference (e.g. 23.976 vs 24 fps).
    aligned = pts + delay
    right = np.searchsorted(other_pts, aligned)
    diff = np.full(len(pts), np.inf)
    for index in (right - 1, right):
        pos = np.clip(index, 0, len(other_pts) - 1)
        d = np.abs(pixels.astype(np.int16) - other[pos]).mean(axis=1)
        diff = np.minimum(diff, np.where(abs(other_pts[pos] - aligned) <= 0.085, d, np.inf))
    hits = (diff < 14) & (pixels.std(axis=1) >= 9)
    stable = [
        (x, y)
        for x, y in runs(hits)
        if y - x >= 3 and pts[y - 1] >= start - 2 and pts[x] <= end + 2
    ]
    if not stable:
        return None, "different_video"
    first, last = stable[0][0], stable[-1][1]
    begin = pts[first]
    finish = pts[last] if last < len(pts) else duration
    if abs(begin - start) > 2 or abs(finish - end) > 2:
        return None, "unclear_boundary"
    if (first < 2 and begin > 0.1) or (last + 2 > len(pts) and duration - pts[-1] > 0.25):
        return None, "unclear_boundary"
    gaps = ~hits[first:last]
    if np.mean(gaps) > 0.07 or any(pts[first + y] - pts[first + x] >= 0.6 for x, y in runs(gaps)):
        return None, "different_video"
    sample = pixels[first : last : max(1, round((last - first) / (finish - begin) / 4))]
    changes = np.abs(np.diff(sample.astype(np.int16), axis=0)).mean(axis=1)
    if np.count_nonzero(changes > 3) < (finish - begin) * 0.3:
        return None, "static_video"
    return (round(float(begin), 3), round(float(finish), 3)), None


def verify(left, right, match, lag, durations):
    delay = match.right + lag - match.left
    a, reason = edges(left, right, delay, match.left, match.left + match.duration, durations[0])
    if reason:
        return None, reason
    b, reason = edges(right, left, -delay, match.right, match.right + match.duration, durations[1])
    if reason:
        return None, reason
    if max(abs(y - x - delay) for x, y in zip(a, b)) > 0.2:
        return None, "unclear_boundary"
    return (a, b), None
