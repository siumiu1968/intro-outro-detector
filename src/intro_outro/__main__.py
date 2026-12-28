"""Command line and local browser entry points."""

import argparse
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from . import demo, media, scan


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="intro-outro", description="Compare openings and endings across episodes."
    )
    commands = parser.add_subparsers(dest="action", required=True)
    run = commands.add_parser("scan", help="compare 2–12 episodes")
    run.add_argument("videos", nargs="*", help="local files or trusted HTTP(S) VOD URLs")
    run.add_argument("--edition", help="a label for a single cut and audio track")
    run.add_argument("--manifest", type=Path, help="JSON with edition and episodes")
    trial = commands.add_parser("demo", help="generate and scan two synthetic episodes")
    for cmd in (run, trial):
        cmd.add_argument(
            "-o", "--output", type=Path, help="write a new JSON file instead of stdout"
        )
    ui = commands.add_parser("ui", help="launch the local review tool")
    ui.add_argument(
        "--port", type=int, default=0, help="loopback port (default: choose a free one)"
    )
    ui.add_argument(
        "--no-open", action="store_true", help="print the address without opening a browser"
    )
    args = parser.parse_args(argv)
    try:
        if args.action == "ui":
            from .web import serve

            return serve(args.port, not args.no_open)
        if args.output and args.output.exists():
            parser.error("Output already exists. Choose a new path.")
        with TemporaryDirectory() as tmp:
            if args.action == "demo":
                episodes, edition = demo.generate(tmp), "demo"
            elif args.manifest:
                if args.videos or args.edition:
                    parser.error("Choose either --manifest or positional sources and --edition.")
                episodes, edition = media.manifest(args.manifest)
            else:
                edition = args.edition or "default"
                episodes = [
                    media.Episode(f"E{i:02d}", video) for i, video in enumerate(args.videos, 1)
                ]
            result = scan(episodes, edition, lambda msg: print(msg, file=sys.stderr))
        body = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        if args.output:
            with args.output.open("x", encoding="utf-8") as f:
                f.write(body)
        else:
            sys.stdout.write(body)
    except media.MediaError as error:
        print(error, file=sys.stderr)
        return 2
    except OSError:
        print("Could not read or write a local file or bind the requested port.", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
