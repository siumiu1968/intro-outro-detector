"""Match changing spectral patterns first, then compare the aligned waveform."""

from dataclasses import dataclass

import numpy as np

from .media import RATE

HOP = RATE // 10
MAX_DURATION = 300
MIN_DURATION = 8


@dataclass
class Window:
    start: float
    pcm: np.ndarray
    features: np.ndarray


@dataclass(frozen=True)
class Match:
    left: float
    right: float
    duration: float
    similarity: float


def unit(rows):
    return rows / np.maximum(np.linalg.norm(rows, axis=1, keepdims=True), 1e-7)


def fingerprint(pcm):
    """Gain-insensitive 32-band spectral shape and short-term changes, every 100 ms."""
    n = 2 * HOP
    frames = np.lib.stride_tricks.sliding_window_view(pcm, n)[::HOP]
    power = np.abs(np.fft.rfft(frames * np.hanning(n).astype("f"), axis=1)) ** 2
    # Sum adjacent bins so small codec or timing differences matter less.
    edges = np.round(np.geomspace(12, n // 2, 33)).astype(int)
    spectrum = np.log(1e-7 + np.add.reduceat(power[:, : n // 2], edges[:-1], axis=1))
    shape = spectrum - spectrum.mean(axis=1, keepdims=True)
    delta = shape - np.roll(shape, 3, axis=0)
    delta[:3] = 0  # The start of a window has no earlier context.
    features = unit(np.column_stack((unit(shape), 0.85 * unit(delta))))
    features[np.mean(frames * frames, axis=1) < 1e-8] = 0
    return features.astype("f")


def runs(mask):
    ends = np.diff(np.r_[0, mask.astype(int), 0])
    return zip(np.flatnonzero(ends == 1), np.flatnonzero(ends == -1))


def offsets(a, b):
    # Each row votes for its best position in the other episode. Work in small
    # blocks so the full time-by-time matrix never has to be kept in memory.
    votes = np.zeros(len(a) + len(b), dtype=int)
    for row in range(0, len(a), 512):
        pos = np.arange(row, min(row + 512, len(a)), 4)
        # Direct pairwise dot products avoid launching a BLAS thread pool per tile.
        matrix = np.einsum("ik,jk->ij", a[pos], b, optimize=False)
        target = matrix.argmax(axis=1)
        strong = matrix[np.arange(len(pos)), target] > 0.65
        np.add.at(votes, pos[strong] - target[strong] + len(b), 1)
    for index in np.argsort(-votes)[:8]:
        if votes[index] >= 6:
            yield int(index) - len(b)


def locate(a, b):
    best = None
    for shift in offsets(a.features, b.features):
        i, j = max(0, shift), max(0, -shift)
        n = min(len(a.features) - i, len(b.features) - j)
        if n < (MIN_DURATION - 2) * 10:
            continue
        score = np.sum(a.features[i : i + n] * b.features[j : j + n], axis=1)
        smooth = np.convolve(score, np.ones(11) / 11, mode="same")
        strong = smooth > 0.62
        # Retain short interruptions for review instead of trimming around dialogue.
        for x, y in runs(~strong):
            if x and y < n and y - x <= 50:
                strong[x:y] = True
        for x, y in runs(strong):
            if y - x < (MIN_DURATION - 2) * 10:
                continue
            quality = float(np.mean(score[x:y]))
            if quality < 0.63:
                continue
            candidate = Match(
                a.start + (i + x + 1) / 10,
                b.start + (j + x + 1) / 10,
                (y - x) / 10,
                round(quality, 3),
            )
            if best is None or quality * candidate.duration > best.similarity * best.duration:
                best = candidate
    return best


def aligned_mix(a, b, match):
    """Fit one constant sample lag to the whole region. Never re-align a changed scene."""
    i = round((match.left - a.start) * RATE)
    j = round((match.right - b.start) * RATE)
    count = round(match.duration * RATE)
    x = a.pcm[i : i + count].astype(float)
    y = b.pcm[j : j + count].astype(float)
    if min(len(x), len(y)) != count:
        return None
    size = 1 << (count * 2 - 1).bit_length()
    xcorr = np.fft.irfft(np.fft.rfft(x, size).conj() * np.fft.rfft(y, size), size)
    search = np.arange(-RATE // 5, RATE // 5 + 1)
    lag = int(search[np.abs(xcorr[search]).argmax()])
    block = RATE // 4
    # Exclude imprecise fingerprint boundaries and inspect every interior quarter second.
    length = (count - 4 * block) // block * block
    x = x[2 * block : 2 * block + length].reshape(-1, block)
    y = y[2 * block + lag : 2 * block + lag + length].reshape(-1, block)
    similarity = np.abs(np.sum(unit(x) * unit(y), axis=1))
    if np.mean(similarity < 0.86) > 0.035 or any(y - x >= 3 for x, y in runs(similarity < 0.86)):
        return None
    return lag / RATE
