"""Command-line entry point. Run python -m rag --help from the project directory."""

import argparse
import logging
import sqlite3
import sys
from dataclasses import replace
from pathlib import Path

from pypdfium2 import PdfDocument, PdfiumError

from .answer import ask
from .config import Config
from .index import build
from .ollama import Ollama
from .retrieve import retrieve
from .sources import fetch, fingerprint, read_manifest

logger = logging.getLogger(__name__)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Research dated financial documents with page citations"
    )
    parser.add_argument("--manifest", type=Path, default=Config().manifest)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("fetch", help="download or verify pinned PDFs")
    inspect = sub.add_parser(
        "inspect", help="preview a local PDF before adding it to the register"
    )
    inspect.add_argument("file", type=Path)
    sub.add_parser("index", help="build a fresh persistent vector index")
    for name in ("search", "ask"):
        query = sub.add_parser(name)
        query.add_argument("question")
        query.add_argument(
            "--ticker", action="append", default=[], help="repeat to compare funds"
        )
        query.add_argument("--provider")
        query.add_argument("--doc-type")
    args = parser.parse_args(argv)
    config = replace(Config(), manifest=args.manifest)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        if args.command == "inspect":
            with PdfDocument(args.file) as doc:
                print(f"Pages: {len(doc)}\nSHA-256: {fingerprint(args.file)}")
                print(doc[0].get_textpage().get_text_bounded()[:800])
            return 0
        if args.command == "fetch":
            sources = read_manifest(config.manifest)
            failed = 0
            for source in sources:
                try:
                    fetch(source, config.pdf(source.sha256))
                except (OSError, ValueError, PdfiumError) as e:
                    logger.error("%s %s: %s", source.symbol, source.document_type, e)
                    failed += 1
            print(f"{len(sources) - failed}/{len(sources)} documents verified")
            return int(bool(failed))
        model = Ollama(config)
        if args.command == "index":
            docs, chunks = build(config, model)
            print(f"Indexed {docs} documents, {chunks} chunks in {config.db}")
        elif args.command == "ask":
            print(
                ask(
                    config,
                    model,
                    args.question,
                    args.ticker,
                    args.provider,
                    args.doc_type,
                )
            )
        else:
            hits, _ = retrieve(
                config, model, args.question, args.ticker, args.provider, args.doc_type
            )
            for h in hits:
                print(
                    f"{h.source.symbol} | {h.source.document_type} | {h.source.date_label} | "
                    f"PDF p. {h.page} | {h.score:.3f}\n{h.text}\n{h.source.source_url}\n"
                )
            if not hits:
                print("No matching passages.")
    except (OSError, ValueError, RuntimeError, sqlite3.Error, PdfiumError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
