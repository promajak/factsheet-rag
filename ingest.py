"""Backwards-compatible entry point for building the local document index."""

from rag.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main(["index"]))
