"""Single-user loopback UI. Uploads and sample frames live only for one request."""

import base64
import json
import re
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock

import numpy as np

from . import demo, media, scan

ASSETS = Path(__file__).with_name("static")
TYPES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/dusk.webp": ("dusk.webp", "image/webp"),
}
MAX_BYTES = 12 * 1024**3


def receive(headers, stream, directory, size):
    layout = json.loads(headers.get("X-Episodes", "[]"))
    if not isinstance(layout, list) or not 2 <= len(layout) <= 12:
        raise media.MediaError("Choose 2 to 12 files.")
    for spec in layout:
        if (
            not isinstance(spec, list)
            or len(spec) != 2
            or not isinstance(spec[0], str)
            or spec[0] not in media.LOCAL
            or type(spec[1]) is not int
            or spec[1] <= 0
        ):
            raise media.MediaError("Unsupported file. Choose MP4, MOV, MKV, WebM or TS.")
    if sum(n for _, n in layout) != size:
        raise media.MediaError("Incomplete file list.")
    batch = []
    for i, (ext, remaining) in enumerate(layout, 1):
        file = directory / f"{i}{ext}"
        with file.open("xb") as dest:
            while remaining:
                chunk = stream.read(min(remaining, 1024**2))
                if not chunk:
                    raise media.MediaError("Upload interrupted.")
                remaining -= len(chunk)
                dest.write(chunk)
        batch.append(media.Episode(f"E{i:02d}", str(file)))
    return batch


def waveform(window):
    """Lightweight preview envelope. Only the two scanned windows have samples."""
    samples = window.pcm
    width = max(1, len(samples) // 1024)
    blocks = samples[: len(samples) // width * width].reshape(-1, width)
    rms = np.sqrt(np.mean(blocks * blocks, axis=1))
    return {
        "start": window.start,
        "duration": blocks.size / media.RATE,
        "levels": np.rint(np.minimum(rms, 1) * 65535).astype(int).tolist(),
    }


def preview(report, episodes):
    images = {}
    for row, ep in zip(report["episodes"], episodes):
        images[ep.id] = {}
        for part in ("opening", "ending"):
            result = row[part]
            if not result["checks"]:
                continue
            start, end = result.get("start"), result.get("end")
            if start is None:
                start, end = result["checks"][0]["audio"]
            frames = []
            for t, before in [(start, False), (end, True), (start, True), (end, False)]:
                if (before and t <= 0) or (not before and t >= row["duration"]):
                    frames.append(None)
                    continue
                try:
                    image = media.thumbnail(ep.source, t, before=before)
                    frames.append(base64.b64encode(image).decode("ascii") if image else None)
                except media.MediaError:
                    frames.append(None)
            images[ep.id][part] = frames
    return images


class LocalServer(ThreadingHTTPServer):
    # Let the active request leave its temporary directory on a normal Ctrl+C.
    daemon_threads = False

    def __init__(self, port=0):
        super().__init__(("127.0.0.1", port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.busy = Lock()
        self.status = ""

    def progress(self, text):
        self.status = text


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(120)

    def reply(self, code, data, kind="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, allow_nan=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host:
            return self.reply(403, {})
        if self.path == "/status":
            return self.reply(200, {"progress": self.server.status})
        if self.path not in TYPES:
            return self.reply(404, {})
        filename, kind = TYPES[self.path]
        self.reply(200, (ASSETS / filename).read_bytes(), kind)

    def do_POST(self):
        if (
            self.headers.get("Host") != self.server.host
            or self.headers.get("Origin") != "http://" + self.server.host
            or self.headers.get("X-Scan") != "1"
            or self.headers.get("Transfer-Encoding")
        ):
            return self.reply(403, {})
        if self.path not in ("/scan", "/demo", "/streams"):
            return self.reply(404, {})
        if not self.server.busy.acquire(False):
            return self.reply(409, {"error": "Another scan is running."})
        try:
            size = int(self.headers.get("Content-Length", "-1"))
            if not 0 <= size <= (MAX_BYTES if self.path == "/scan" else 65536):
                return self.reply(
                    413, {"error": "File batch exceeds 12 GiB or URL list exceeds 64 KiB."}
                )
            with TemporaryDirectory() as tmp:
                if self.path == "/demo":
                    self.server.progress("Generating examples")
                    batch = demo.generate(tmp)
                elif self.path == "/streams":
                    urls = json.loads(self.rfile.read(size))
                    if not isinstance(urls, list) or not all(
                        isinstance(u, str) and re.match(r"(?i)^https?://", u) for u in urls
                    ):
                        raise media.MediaError("Enter trusted HTTP(S) addresses only.")
                    batch = [media.Episode(f"E{i:02d}", u) for i, u in enumerate(urls, 1)]
                else:
                    self.server.progress("Reading files")
                    batch = receive(self.headers, self.rfile, Path(tmp), size)
                edition = (
                    "demo" if self.path == "/demo" else self.headers.get("X-Edition", "default")
                )
                waves = {}

                def collect(video, part, window):
                    waves.setdefault(video, {})[part] = waveform(window)

                report = scan(batch, edition, self.server.progress, on_window=collect)
                self.server.progress("Preparing previews")
                images = preview(report, batch)
            self.reply(200, {"report": report, "images": images, "waves": waves})
        except media.MediaError as e:
            self.reply(400, {"error": str(e)})
        except (ValueError, OSError, OverflowError, RecursionError):
            self.reply(
                400,
                {"error": "Could not read the input. Check the files and available disk space."},
            )
        finally:
            self.server.progress("")
            self.server.busy.release()


def serve(port=0, auto_open=True):
    if not 0 <= port <= 65535:
        raise media.MediaError("Invalid port.")
    with LocalServer(port) as server:
        url = f"http://{server.host}/"
        print(f"Intro / Outro   {url}   •   Ctrl+C to exit", flush=True)
        if auto_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
