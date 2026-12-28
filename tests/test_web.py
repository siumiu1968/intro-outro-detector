import json
from http.client import HTTPConnection
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from intro_outro import web
from intro_outro.sound import Window


class BrowserTests(TestCase):
    def setUp(self):
        self.server = web.LocalServer()
        Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.headers = {"Origin": "http://" + self.server.host, "X-Scan": "1"}

    def request(self, method, path, data=None, **extra):
        conn = HTTPConnection(self.server.host, timeout=5)
        try:
            conn.request(method, path, data, {**self.headers, **extra})
            response = conn.getresponse()
            return response.status, response.read()
        finally:
            conn.close()

    def test_ui_assets_and_origin(self):
        for name in ("/", "/style.css", "/app.js", "/dusk.webp"):
            self.assertEqual(self.request("GET", name)[0], 200)
        self.assertEqual(self.request("GET", "/../LICENSE")[0], 404)
        self.assertEqual(self.request("GET", "/", Host="another.example")[0], 403)
        self.assertEqual(self.request("POST", "/demo", Origin="https://another.example")[0], 403)
        self.assertEqual(self.request("POST", "/streams", b'["/local/path"]')[0], 400)
        self.assertEqual(
            self.request("POST", "/scan", b"123", **{"X-Episodes": '[[".ts",2],[".ts",5]]'})[0], 400
        )
        self.assertEqual(
            self.request("POST", "/scan", b"123", **{"X-Episodes": '[["../x",2],[".ts",1]]'})[0],
            400,
        )

    def test_preview_at_media_edges(self):
        cues = {"start": 0, "end": 60, "checks": [{"audio": [0, 60]}]}
        row = {"opening": cues, "ending": {"checks": []}, "duration": 60}
        with patch.object(web.media, "thumbnail", return_value=b"frame") as thumbnail:
            images = web.preview({"episodes": [row]}, [web.media.Episode("a", "clip.mp4")])
        self.assertEqual(thumbnail.call_count, 2)
        self.assertEqual(images["a"]["opening"][2:], [None, None])
        self.assertEqual(thumbnail.call_args.kwargs, {"before": True})

    def test_uploaded_files_are_discarded(self):
        captured = []

        def inspect(episodes, edition, callback, *, on_window):
            captured.extend(Path(ep.source) for ep in episodes)
            self.assertEqual([p.read_bytes() for p in captured], [b"ab", b"cde"])
            on_window("E01", "ending", Window(91, np.full(4000, 0.5), None))
            return {"edition": edition, "episodes": []}

        with patch.object(web, "scan", side_effect=inspect):
            code, data = self.request(
                "POST",
                "/scan",
                b"abcde",
                **{"X-Episodes": '[[".mp4",2],[".mkv",3]]', "X-Edition": "S02"},
            )
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(data)["report"]["edition"], "S02")
        wave = json.loads(data)["waves"]["E01"]["ending"]
        self.assertEqual(wave["start"], 91)
        self.assertEqual(set(wave["levels"]), {32768})
        self.assertNotIn("waves", json.loads(data)["report"])
        self.assertTrue(all(not p.exists() for p in captured))

    def test_upload_truncation(self):
        with TemporaryDirectory() as tmp, self.assertRaises(web.media.MediaError):
            web.receive({"X-Episodes": '[[".mp4",2],[".mp4",3]]'}, BytesIO(b"abc"), Path(tmp), 5)
