import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from intro_outro import Episode, demo, media, scan, sound, vision
from intro_outro.detector import compare, decide


class Checks(TestCase):
    def test_long_videos_and_unknown_duration(self):
        for duration in ("7500.032", "nan", "inf", "59"):
            meta = {
                "format": {"duration": duration},
                "streams": [{"codec_type": "audio"}, {"codec_type": "video"}],
            }
            with patch.object(media, "command", return_value=(json.dumps(meta), b"")):
                if duration == "7500.032":
                    self.assertEqual(media.probe("https://media.example/a"), 7500.032)
                else:
                    with self.assertRaises(media.MediaError):
                        media.probe("https://media.example/a")

    def test_changed_start_or_end_over_matching_audio(self):
        # A changed shot at either edge can leave a plausible, shorter matching run.
        pts = np.arange(0, 16, 0.05)
        frames = np.random.default_rng(7).integers(0, 255, (len(pts), 576), dtype=np.uint8)
        match = sound.Match(3, 6.5, 10, 0.99)
        eps = [Episode("talk-one", "a.mp4"), Episode("talk-two", "b.mp4")]
        window = sound.Window(0, np.zeros(22 * media.RATE), np.array([]))
        for key, changed in [("start", slice(60, 80)), ("end", slice(240, 260))]:
            other = frames.copy()
            other[:60] = other[260:] = 0
            other[changed] = 255 - frames[changed]
            with (
                self.subTest(key=key),
                patch.object(sound, "locate", return_value=match),
                patch.object(sound, "aligned_mix", return_value=0),
                patch.object(media, "video", side_effect=[(pts, frames), (pts + 3.5, other)]),
            ):
                pair = compare(window, window, *eps, (22, 22), "opening")
                for check in pair:
                    self.assertEqual(check["reason"], "boundary_mismatch")
                    expected = {"start": "similar", "end": "similar"}
                    expected[key] = "different"
                    self.assertEqual(check["boundaries"], expected)
                    self.assertEqual(decide([check], 1)["state"], "review")
                    self.assertNotIn("start", decide([check], 1))

    def test_low_contrast_is_not_proof_of_a_match(self):
        pts = np.arange(0, 16, 0.05)
        frames = np.random.default_rng(8).integers(0, 255, (len(pts), 576), dtype=np.uint8)
        frames[60:80] = 0
        match = sound.Match(3, 6.5, 10, 0.99)
        observed = vision.boundaries((pts, frames), (pts + 3.5, frames), match, 0, None)
        self.assertEqual(observed, {"start": "uncertain", "end": "similar"})

    def test_independent_sources(self):
        a = Episode("A", "https://example.org/video?id=1")
        for episodes in ([a], [a, a], [a, Episode("B", a.source)], [a, Episode("B", "ftp://x")]):
            with self.assertRaises(media.MediaError):
                scan(episodes)
        for uri in ("file:///etc/input.ts", "https://user:secret@example.org/file", "rtsp://host"):
            with self.assertRaises(media.MediaError):
                media.inputs(uri)

    def test_silence_and_unrelated_audio(self):
        def window(samples):
            return sound.Window(0, samples, sound.fingerprint(samples))

        a = window(demo.noise(11, 40)[::2])
        self.assertIsNone(sound.locate(a, window(np.zeros(160000))))
        self.assertIsNone(sound.locate(a, window(demo.noise(42, 40)[::2])))

    def test_fractional_lag_inverted_polarity_and_gain(self):
        a = demo.noise(22, 36)[::2]
        b = np.r_[np.zeros(5391), -a * 0.4]
        u = sound.Window(0, a, sound.fingerprint(a))
        v = sound.Window(0, b, sound.fingerprint(b))
        m = sound.locate(u, v)
        self.assertIsNotNone(m)
        self.assertAlmostEqual(m.right - m.left + sound.aligned_mix(u, v, m), 5391 / 4000, places=3)

    def test_consensus(self):
        good = {"frames": [2.5, 45.5]}
        self.assertEqual(decide([], 1)["state"], "no_match")
        self.assertEqual(decide([good, good], 3)["reasons"], ["insufficient_peers"])
        for rows in ([good], [good, {"frames": [1, 44]}], [good, {"reason": "changed_mix"}]):
            result = decide(rows, 2)
            self.assertEqual(result["state"], "review")
            self.assertNotIn("start", result)

    def test_static_and_interrupted_video(self):
        rng = np.random.default_rng(19)
        pts = np.arange(0, 14, 0.05)
        still = np.tile(rng.integers(0, 255, 576, dtype=np.uint8), (len(pts), 1))
        shots = rng.integers(0, 255, (len(pts), 576), dtype=np.uint8)
        for data, reason in [(still, "static_video"), (shots, "different_video")]:
            other = data.copy()
            other[:40] = 0
            other[240:] = 0
            if data is shots:
                other[108:130] = 0
            self.assertEqual(vision.edges((pts, data), (pts, other), 0, 2, 12, 14)[1], reason)

    def test_manifest(self):
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "series.json"
            f.write_text(
                '{"edition":"cut-A","episodes":[{"id":"a","source":"file.mp4","edition":"other"}]}'
            )
            with self.assertRaises(media.MediaError):
                media.manifest(f)
            (Path(tmp) / "file.mp4").touch()
            f.write_text(
                '{"edition":"cut-A","episodes":[{"id":"a","source":"file.mp4"},{"id":"b","source":"https://example.org/stream.m3u8"}]}'
            )
            eps, name = media.manifest(f)
            self.assertEqual(name, "cut-A")
            self.assertEqual(Path(eps[0].source), f.parent / "file.mp4")


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


class EndToEnd(TestCase):
    @classmethod
    def setUpClass(cls):
        d = TemporaryDirectory()
        cls.addClassCleanup(d.cleanup)
        cls.path = Path(d.name)
        cls.eps = demo.generate(cls.path, 3)

    def assert_cuts(self, report, tolerance, series=False):
        for i, row in enumerate(report["episodes"]):
            for kind, start, length in [
                ("opening", demo.INTRO[i], 12 if series else 40),
                ("ending", demo.OUTRO[i] + (175 if series else 0), 165 if series else 42),
            ]:
                result = row[kind]
                self.assertEqual(result["state"], "proposed", result)
                for check in result["checks"]:
                    self.assertEqual(check["boundaries"], {"start": "similar", "end": "similar"})
                self.assertAlmostEqual(result["start"], start, delta=tolerance)
                self.assertAlmostEqual(result["end"], start + length, delta=tolerance)

    def test_three_episodes(self):
        result = scan(self.eps, "cut-A")
        self.assert_cuts(result, 0.085)
        self.assertNotIn(str(self.path), json.dumps(result))
        self.assertEqual(len(result["episodes"][0]["opening"]["checks"]), 2)

    def test_review_missing_video(self):
        with patch.object(media, "video", side_effect=media.MediaError("missing")):
            result = scan(self.eps[:2])
        self.assertEqual(result["episodes"][0]["opening"]["reasons"], ["video_unavailable"])

    def test_episode_boundaries(self):
        with TemporaryDirectory() as tmp:
            report = scan(demo.generate(tmp, variant="edges"))
            for row in report["episodes"]:
                self.assertAlmostEqual(row["opening"]["start"], 0, delta=0.085)
                self.assertAlmostEqual(row["ending"]["end"], row["duration"], delta=0.085)

    def test_adjacent_frames_are_on_opposite_sides_of_the_cut(self):
        source = self.eps[0].source
        story = media.thumbnail(source, 2)
        self.assertEqual(media.thumbnail(source, 8, before=True), story)
        self.assertNotEqual(media.thumbnail(source, 8), story)
        self.assertNotEqual(media.thumbnail(source, 48, before=True), story)
        self.assertEqual(media.thumbnail(source, 48), story)
        self.assertTrue(media.thumbnail(source, 180, before=True))

    def test_tv_short_titles_long_credits(self):
        with TemporaryDirectory() as tmp:
            self.assert_cuts(scan(demo.generate(tmp, variant="series")), 0.085, True)

    def test_review_changed_picture_or_mix(self):
        for variant, reason in [("visual", "different_video"), ("mix", "changed_mix")]:
            with self.subTest(variant=variant), TemporaryDirectory() as tmp:
                report = scan(demo.generate(tmp, variant=variant))
                for row in report["episodes"]:
                    self.assertEqual(row["opening"]["reasons"], [reason])
                    self.assertNotIn("start", row["opening"])
                    self.assertEqual(row["ending"]["state"], "proposed")

    def test_http_hls(self):
        for ep in self.eps[:2]:
            media.command(
                "ffmpeg",
                [
                    "-v",
                    "error",
                    "-i",
                    ep.source,
                    "-c",
                    "copy",
                    "-hls_time",
                    "4",
                    "-hls_playlist_type",
                    "vod",
                    "-f",
                    "hls",
                    str(self.path / (ep.id + ".m3u8")),
                ],
            )
        handler = partial(Quiet, directory=str(self.path))
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                urls = [
                    Episode(
                        ep.id, f"http://127.0.0.1:{server.server_port}/{ep.id}.m3u8?private=test"
                    )
                    for ep in self.eps[:2]
                ]
                report = scan(urls)
                self.assert_cuts(report, 0.085)
                self.assertTrue(media.thumbnail(urls[0].source, 8.25).startswith(b"\xff\xd8"))
                self.assertNotIn("private", json.dumps(report))
            finally:
                server.shutdown()
