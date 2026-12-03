"""Score persisted vectors one at a time, keeping a bounded number for each fund."""

import heapq
import json
import re
import sqlite3
from array import array
from dataclasses import dataclass

from .evidence import direct_score, intent
from .sources import Source

STOP = {
    "what",
    "which",
    "the",
    "and",
    "a",
    "an",
    "of",
    "is",
    "are",
    "does",
    "do",
    "how",
    "in",
    "on",
    "for",
    "to",
    "tell",
    "me",
    "about",
    "compare",
    "differences",
    "between",
    "with",
    "versus",
    "vs",
    "fund",
    "funds",
    "etf",
    "etfs",
}


@dataclass
class Hit:
    source: Source
    page: int
    text: str
    score: float


def terms(text):
    return set(re.findall(r"[a-z0-9]+", text.lower())) - STOP


def query_terms(question, tickers):
    words = terms(question) - {t.lower() for t in tickers}
    if (
        not words
        or words <= {"difference", "different"}
        or "objectives" in words
        or "objective" in words
    ):
        return words | {"investment", "objective", "seeks", "track", "benchmark"}
    if words & {"fees", "fee", "cost", "costs"}:
        words.update(("expense", "ratio"))
    return words


def retrieve(config, model, question, tickers=(), provider=None, doc_type=None):
    if not config.db.is_file():
        raise ValueError("No index yet. Run fetch and index first.")
    conn = sqlite3.connect(config.db.as_uri() + "?mode=ro", uri=True)
    try:
        indexed_model, digest, dims = conn.execute("SELECT * FROM meta").fetchone()
        if model.digest(config.embed_model) != digest:
            raise ValueError(
                f"Embedding model differs from the index ({indexed_model}). Rebuild with index."
            )
        catalog = {r[0] for r in conn.execute("SELECT DISTINCT ticker FROM sources")}
        mentioned = [
            t
            for t in sorted(catalog)
            if re.search(r"(?<!\w)" + re.escape(t) + r"(?!\w)", question, re.IGNORECASE)
        ]
        mentioned.sort(
            key=lambda ticker: re.search(
                r"(?<!\w)" + re.escape(ticker) + r"(?!\w)", question, re.IGNORECASE
            ).start()
        )
        filters_tickers = list(dict.fromkeys(t.upper() for t in tickers))
        if filters_tickers and set(mentioned) - set(filters_tickers):
            raise ValueError(
                "Question names a fund outside the explicit ticker filter."
            )
        # Treat cashtags and uppercase symbols in comparisons as requested entities.
        symbols = re.findall(r"\$([A-Z][A-Z0-9.-]{0,8})\b", question)
        if re.search(r"compar|difference|versus|\bvs\b", question, re.IGNORECASE):
            acronyms = {
                "ETF",
                "ETFS",
                "US",
                "USA",
                "USD",
                "NAV",
                "AUM",
                "SEC",
                "ESG",
                "YTD",
                "P",
                "S",
            }
            symbols.extend(
                s for s in re.findall(r"\b[A-Z]{2,5}\b", question) if s not in acronyms
            )
        wanted = filters_tickers or list(dict.fromkeys([*mentioned, *symbols]))
        if len(wanted) > 4:
            raise ValueError(
                "Select up to four funds per question on the laptop profile."
            )
        purpose = intent(question, catalog)
        words = query_terms(question, catalog)
        focused = question
        if wanted and (
            not terms(question) - {t.lower() for t in wanted}
            or re.search(r"compar|difference", question, re.IGNORECASE)
        ):
            focused += " investment objective, market exposure and benchmark index"
        (vector,) = model.embed([focused], release=True)
        if len(vector) != dims:
            raise ValueError(
                "Unexpected query embedding dimensions. Rebuild the index."
            )
        filters, args = [], []
        if wanted:
            filters.append("s.ticker IN (" + ",".join("?" for _ in wanted) + ")")
            args.extend(wanted)
        for col, value in (("provider", provider), ("document_type", doc_type)):
            if value:
                filters.append(f"s.{col} = ? COLLATE NOCASE")
                args.append(value)
        where = " WHERE " + " AND ".join(filters) if filters else ""
        sql = (
            """SELECT c.id,c.page,c.text,c.vector,s.ticker,s.details FROM chunks c
                 JOIN sources s ON s.id=c.source_id"""
            + where
        )
        heaps = {}
        for n, page, text, blob, ticker, details in conn.execute(sql, args):
            cosine = sum(a * b for a, b in zip(vector, array("f", blob), strict=True))
            overlap = len(words & terms(text)) / max(1, len(words))
            score = cosine + 0.32 * overlap + direct_score(text, purpose)
            key = ticker if wanted else "*"
            heap = heaps.setdefault(key, [])
            item = (score, n, page, text, details)
            limit = 4 if len(wanted) <= 1 else 3
            if len(heap) < limit:
                heapq.heappush(heap, item)
            elif item > heap[0]:
                heapq.heapreplace(heap, item)
        hits = []
        for key in wanted or ["*"]:
            for score, _, page, text, details in sorted(
                heaps.get(key, []), reverse=True
            ):
                hits.append(Hit(Source(**json.loads(details)), page, text, score))
        return hits, wanted
    finally:
        conn.close()
