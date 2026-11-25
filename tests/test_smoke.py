import csv
import sqlite3
import tempfile
import unittest
from dataclasses import asdict
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from rag.answer import LIVE, MISSING, ask, verified_selections
from rag.config import Config
from rag.documents import page_chunks
from rag.index import build
from rag.retrieve import retrieve
from rag.sources import Source, edition_signature, fetch, fingerprint, read_manifest


def make_pdf(lines):
    """Create a one-page, text-only PDF fixture without a test dependency."""
    text = (
        "BT /F1 12 Tf 40 700 Td "
        + " 0 -20 Td ".join(f"({s}) Tj" for s in lines)
        + " ET"
    )
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(text)} >>\nstream\n{text}\nendstream",
    ]
    data = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for n, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(f"{n} 0 obj\n{obj}\nendobj\n".encode())
    xref = len(data)
    data.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        data.extend(f"{offset:010} 00000 n \n".encode())
    data.extend(
        f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return bytes(data)


class TestModel:
    def digest(self, model):
        return "test:immutable"

    def embed(self, texts, release=False):
        for _ in texts:
            yield [1.0, 0.0]

    def unload_embedder(self):
        pass

    def generate(self, system, prompt, schema):
        return {"selected": [1]}


class PipelineSmoke(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.cfg = Config(manifest=root / "sources.csv", state=root / "state")
        self.model = TestModel()
        self.source = self.add_source("EXA")
        self.write_register([self.source])

    def add_source(self, ticker):
        data = make_pdf(
            [
                ticker + " Broad Market Fund",
                "As of June 30, 2026",
                "Expense ratio 0.04%",
            ]
        )
        temp = self.cfg.manifest.with_suffix(".pdf")
        temp.write_bytes(data)
        digest = fingerprint(temp)
        cache = self.cfg.pdf(digest)
        cache.parent.mkdir(parents=True, exist_ok=True)
        temp.replace(cache)
        return Source(
            ticker,
            ticker + " Broad Market Fund",
            "Example",
            "fact_sheet",
            "",
            "2026-06-30",
            "https://example.invalid/" + ticker,
            digest,
            1,
            "Equity",
            "",
            "",
        )

    def write_register(self, sources):
        with self.cfg.manifest.open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=asdict(sources[0]))
            writer.writeheader()
            writer.writerows(asdict(s) for s in sources)

    def test_end_to_end_and_citations(self):
        self.assertEqual(build(self.cfg, self.model), (1, 1))
        out = ask(self.cfg, self.model, "What is the expense ratio of EXA?")
        for token in (
            "0.04%",
            "PDF p. 1",
            "2026-06-30",
            self.source.source_url,
            self.source.sha256[:12],
        ):
            self.assertIn(token, out)

    def test_add_remove_and_restart(self):
        build(self.cfg, self.model)
        other = self.add_source("EXB")
        self.write_register([self.source, other])
        self.assertEqual(build(self.cfg, self.model)[0], 2)
        self.assertEqual(build(self.cfg, self.model)[0], 2)
        hits, _ = retrieve(
            self.cfg, self.model, "fee", ["EXB"], "Example", "fact_sheet"
        )
        self.assertEqual([h.source.ticker for h in hits], ["EXB"])
        self.write_register([other])
        build(self.cfg, self.model)
        self.assertEqual(retrieve(self.cfg, self.model, "fee", ["EXA"])[0], [])

    def test_failed_rebuild_preserves_previous_index(self):
        build(self.cfg, self.model)
        self.cfg.pdf(self.source.sha256).write_bytes(b"truncated")
        with self.assertRaisesRegex(ValueError, "Missing or changed"):
            build(self.cfg, self.model)
        with sqlite3.connect(self.cfg.db) as conn:
            self.assertEqual(
                conn.execute("SELECT count(*) FROM chunks").fetchone(), (1,)
            )

    def test_tickerless_report_and_historical_fee(self):
        from dataclasses import replace

        self.write_register(
            [
                replace(
                    self.source,
                    ticker="",
                    entity_id="PRIVATECO",
                    document_type="annual_report",
                )
            ]
        )
        build(self.cfg, self.model)
        hits, _ = retrieve(
            self.cfg, self.model, "fee", ["PRIVATECO"], doc_type="annual_report"
        )
        self.assertEqual(hits[0].source.symbol, "PRIVATECO")
        self.assertEqual(
            ask(self.cfg, self.model, "What was PRIVATECO's expense ratio in 2003?"),
            MISSING,
        )

    def test_download_verifies_bytes_and_rejects_html_and_new_edition(self):
        target = self.cfg.pdf(self.source.sha256)
        good = target.read_bytes()
        target.unlink()
        for bad in (b"<html>country chooser", make_pdf(["Different fee 0.09%"])):
            with (
                patch("rag.sources.urlopen", return_value=BytesIO(bad)),
                self.assertRaises(ValueError),
            ):
                fetch(self.source, target)
            self.assertFalse(target.exists())
        with patch("rag.sources.urlopen", return_value=BytesIO(good)):
            fetch(self.source, target)
        self.assertEqual(fingerprint(target), self.source.sha256)

    def test_equivalent_generated_pdf_has_own_cited_hash(self):
        from dataclasses import replace

        target = self.cfg.pdf(self.source.sha256)
        approved = replace(self.source, edition_signature=edition_signature(target))
        self.write_register([approved])
        alternate = target.read_bytes() + b"\n%serialization metadata\n"
        target.unlink()
        with patch("rag.sources.urlopen", return_value=BytesIO(alternate)):
            fetch(approved, target)
        build(self.cfg, self.model)
        hits, _ = retrieve(self.cfg, self.model, "EXA fee")
        self.assertNotEqual(hits[0].source.sha256, self.source.sha256)
        self.assertEqual(
            fingerprint(self.cfg.pdf(hits[0].source.sha256)), hits[0].source.sha256
        )

    def test_document_scope_and_missing_fact(self):
        build(self.cfg, self.model)
        self.assertEqual(
            ask(self.cfg, self.model, "What is the live price of EXA?"), LIVE
        )
        self.assertEqual(
            ask(self.cfg, self.model, "What is EXA's favorite breakfast?"), MISSING
        )
        self.assertEqual(
            ask(self.cfg, self.model, "What is the expense ratio?", ["ZZZ"]), MISSING
        )

    def test_model_mismatch_and_invalid_citations(self):
        build(self.cfg, self.model)
        with (
            patch.object(self.model, "digest", return_value="changed"),
            self.assertRaisesRegex(ValueError, "Rebuild"),
        ):
            retrieve(self.cfg, self.model, "EXA fee")
        self.assertEqual(
            verified_selections({"selected": [False, 999]}, [("hit", "quote")]), []
        )

    def test_register_and_windows(self):
        self.write_register([self.source, self.source])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            read_manifest(self.cfg.manifest)
        text = " ".join(str(i) for i in range(22))
        chunks = list(page_chunks(text, 10, 2))
        self.assertEqual(chunks[1].split()[:2], ["8", "9"])
        self.assertEqual(chunks[-1].split()[-1], "21")
