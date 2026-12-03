"""Opt-in real-model acceptance cases for the shipped 11-document corpus."""

import os
import re
import unittest

from pypdfium2 import PdfDocument

from rag.answer import MISSING, ask
from rag.config import Config
from rag.documents import clean
from rag.ollama import Ollama
from rag.sources import cached_pdf, read_manifest

CASES = (
    ("What is the expense ratio of VOO?", {"VOO": ["0.03%"]}),
    ("What index does QQQ track?", {"QQQ": ["Nasdaq-100"]}),
    ("Compare VOO and IVV.", {"VOO": ["S&P 500"], "IVV": ["S&P 500"]}),
    (
        "What are the differences between VTI and VT?",
        {"VTI": ["US Total Market"], "VT": ["Global All Cap"]},
    ),
    (
        "Compare the investment objectives of SCHD and QQQ.",
        {"SCHD": ["Dow Jones U.S. Dividend 100"], "QQQ": ["Nasdaq-100"]},
    ),
    ("What information is unavailable in the current documents?", "Coverage:"),
    ("What is the live market price of VOO?", "live market data source"),
    ("What is VOO's portfolio manager's favorite breakfast?", MISSING),
)
CITATION = re.compile(
    r"^([A-Z]+): “(.*)” \[.*?PDF p\. (\d+), snapshot ([a-f0-9]{12})\]\n  (https://\S+)$",
    re.MULTILINE,
)


@unittest.skipUnless(
    os.getenv("RAG_LIVE_TESTS") == "1", "set RAG_LIVE_TESTS=1 after indexing"
)
class CorpusAcceptance(unittest.TestCase):
    def test_questions_and_printed_pages(self):
        cfg = Config()
        documents = {}
        for src in read_manifest(cfg.manifest):
            pdf = cached_pdf(src, cfg.pdf(src.sha256))
            self.assertIsNotNone(pdf)
            documents[pdf.stem[:12]] = (src, pdf)
        for question, required in CASES:
            with self.subTest(question=question):
                answer = ask(cfg, Ollama(cfg), question)
                if isinstance(required, str):
                    self.assertIn(required, answer)
                    self.assertNotRegex(answer, CITATION)
                    continue
                by_ticker = {}
                citations = CITATION.findall(answer)
                self.assertTrue(citations, answer)
                for ticker, quote, number, snapshot, url in citations:
                    src, pdf = documents[snapshot]
                    self.assertEqual((ticker, url), (src.ticker, src.source_url))
                    self.assertIn(src.date_label, answer)
                    with PdfDocument(pdf) as doc:
                        page = doc[int(number) - 1].get_textpage().get_text_bounded()
                        self.assertIn(quote, " ".join(clean(page).split()))
                    by_ticker[ticker] = by_ticker.get(ticker, "") + " " + quote
                self.assertEqual(set(by_ticker), set(required))
                for ticker, anchors in required.items():
                    for anchor in anchors:
                        self.assertIn(anchor.casefold(), by_ticker[ticker].casefold())
