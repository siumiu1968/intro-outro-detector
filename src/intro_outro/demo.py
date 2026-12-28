"""Reproducible, non-musical fixtures. All audio is filtered random noise."""

from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .media import Episode, command

LENGTH = 180
INTRO = (8, 14, 10)
OUTRO = (126, 131, 124)
SIZE = (320, 180)


def noise(seed, seconds):
    # Independent noise textures change several times per second. No songs or speech.
    rng = np.random.default_rng(seed)
    n = 1600
    buf = rng.normal(size=(seconds * 5, n))
    curve = np.exp(rng.uniform(-5, 0, size=(seconds * 5, 32)))
    bins = np.repeat(curve, 25, axis=1)
    spec = np.fft.rfft(buf)
    spec[:, :-1] *= bins
    return np.fft.irfft(spec).ravel()


def landscape(seed):
    """A short, looping illustration generated from the same geometry for each edition."""
    warm = seed == 1
    rng = np.random.default_rng(seed)
    w, h = SIZE
    y, x = np.mgrid[:h, :w]
    top = np.array([82, 42, 100] if warm else [19, 25, 72])
    bottom = np.array([255, 174, 108] if warm else [56, 201, 201])
    sky = top + np.minimum(1, y[:, :, None] / 118) * (bottom - top)
    cx = 205 if warm else 98
    sky[(x - cx) ** 2 + (y - 74) ** 2 < 30**2] = [255, 232, 176] if warm else [216, 253, 250]
    for _ in range(88):
        sky[rng.integers(60), rng.integers(w)] = [247, 231, 248]
    for i, tint in enumerate(
        [[155, 72, 99], [97, 53, 89], [36, 29, 66]]
        if warm
        else [[38, 134, 167], [31, 78, 136], [23, 36, 85]]
    ):
        ridge = np.interp(np.arange(w), np.arange(0, w + 20, 20), rng.uniform(-21, 14, 17))
        ridge += 77 + 20 * i + 18 * np.sin(np.arange(w) / 54 - seed)
        sky[y >= ridge] = tint
    sky[129:] = sky[128:77:-1] * 0.72 + [6, 6, 14]
    foreground = np.zeros((h, w), dtype=bool)
    for frame in range(96):
        pic = sky.copy()
        phase = frame * np.pi / 48
        for n in range(7):
            dx = (x - (n * 83 + frame * (1 + n % 3) * w / 96)) % w
            band = (dx < 46 + n * 9) & (abs(y - (26 + n * 9 + 2 * np.sin(phase + n))) < 1 + n % 3)
            pic[band] = pic[band] * 0.74 + [62, 51, 53]
        for row in range(129, h):
            pic[row] = np.roll(pic[row], int(np.sin(phase * 3 + row) * 6), axis=0)
            if row % 3 == 1:
                idx = cx + int(8 * np.sin(phase * 2 + row))
                pic[row, idx - 7 : idx + 10] = bottom
        pic[:129] = np.roll(pic[:129], int(25 * np.sin(phase)), axis=1)
        for i in range(28 if frame == 0 else 0):
            scale = 9 + i % 4 * 6
            tx = i * 7 if i < 11 else (w - (i - 10) * 4)
            foot = 128 + int(abs(tx - w / 2) * 0.29)
            for level in range(3):
                dy = y - foot + scale + level * 5
                foreground |= (dy > 0) & (dy < scale * 0.8) & (np.abs(x - tx) < dy * 0.42)
            foreground[foot - 6 :, tx : tx + 4] = True
        pic[np.roll(foreground, int(19 * np.sin(phase * 2)), axis=1)] = [15, 17, 43]
        pic = pic * (1 + 0.16 * np.sin(phase * 3))
        yield np.clip(pic, 0, 255).astype("u1").tobytes()


def generate(directory, count=2, variant=None):
    """Construct clips with known cuts. Used by the demo and end-to-end tests."""
    directory = Path(directory)
    with TemporaryDirectory(dir=directory) as folder:
        tmp = Path(folder)
        for kind, seed in [("op", 1), ("ed", 2)]:
            command(
                "ffmpeg",
                [
                    "-v",
                    "error",
                    "-f",
                    "rawvideo",
                    "-s",
                    "320x180",
                    "-pix_fmt",
                    "rgb24",
                    "-r",
                    "12",
                    "-i",
                    "pipe:0",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:v",
                    "ffv1",
                    str(tmp / f"{kind}.mkv"),
                ],
                b"".join(landscape(seed)),
            )
        episodes = []
        for idx in range(count):
            op, ed = INTRO[idx], OUTRO[idx]
            op_len, ed_len, length = 40, 42, LENGTH
            if variant == "edges":
                op, ed = 0, length - ed_len
            if variant == "series":
                op_len, ed_len, length = 12, 165, 480
                ed += 175
            path = directory / f"episode-{idx + 1:02d}.mp4"
            pcm = noise(idx + 30, length)
            for pos, seconds, seed in [(op, op_len, 1), (ed, ed_len, 2)]:
                pcm[pos * 8000 : (pos + seconds) * 8000] = noise(seed, seconds)
            if idx == 1 and variant == "mix":
                pcm[(op + 12) * 8000 : (op + 14) * 8000] += noise(99, 2)
            if idx == 1 and variant == "silent":
                pcm[:] = 0
            args = [
                "-v",
                "error",
                "-nostdin",
                "-f",
                "f32le",
                "-ar",
                "8000",
                "-ac",
                "1",
                "-i",
                "pipe:0",
            ]
            for kind in ["op", "ed"]:
                name = "ed" if idx == 1 and variant == "visual" else kind
                # Only decode the finite number of loops used by each overlay.
                repeat = (op_len if kind == "op" else ed_len) // 8
                args.extend(["-stream_loop", str(repeat), "-i", str(tmp / f"{name}.mkv")])
            color = ["0x39284e", "0xb76554", "0x2a7461"][idx]
            filters = (
                f"color=c={color}:s=320x180:r=12:d={length}[base];"
                f"[1:v]setpts=PTS+{op}/TB[op];[2:v]setpts=PTS+{ed}/TB[ed];"
                f"[base][op]overlay=enable='gte(t,{op})*lt(t,{op + op_len})'[pre];"
                f"[pre][ed]overlay=enable='gte(t,{ed})*lt(t,{ed + ed_len})'[v]"
            )
            command(
                "ffmpeg",
                [
                    *args,
                    "-filter_complex_threads",
                    "2",
                    "-filter_complex",
                    filters,
                    "-map",
                    "[v]",
                    "-map",
                    "0:a",
                    "-t",
                    str(length),
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "19",
                    "-g",
                    "24",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    "-ar",
                    "16000",
                    "-b:a",
                    "48k",
                    "-movflags",
                    "+faststart",
                    "-n",
                    str(path),
                ],
                (pcm * 0.22).astype("<f4").tobytes(),
            )
            episodes.append(Episode(f"E{idx + 1:02d}", str(path)))
        return episodes
