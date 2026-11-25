"""Read the source register and fetch exact document editions into a local cache."""

import csv
import hashlib
import logging
import os
import re
import struct
import tempfile
from dataclasses import dataclass, fields
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from pypdfium2 import PdfDocument

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Source:
    ticker: str
    fund_name: str
    provider: str
    document_type: str
    publication_date: str
    as_of_date: str
    source_url: str
    sha256: str
    pages: int
    asset_class: str
    strategy: str
    verified_on: str
    edition_signature: str = ""
    entity_id: str = ""

    @property
    def symbol(self):
        return self.ticker or self.entity_id

    @property
    def date_label(self):
        if self.as_of_date:
            return "as of " + self.as_of_date
        if self.publication_date:
            return "published " + self.publication_date
        return "document date unavailable"


def read_manifest(path):
    sources = []
    seen = set()
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        keys = [f.name for f in fields(Source)]
        required = set(keys) - {"edition_signature", "entity_id"}
        if "entity_name" in (reader.fieldnames or []):
            required.discard("fund_name")
        if required - set(reader.fieldnames or []):
            raise ValueError(
                f"{path}: missing columns {sorted(required - set(reader.fieldnames or []))}"
            )
        for line, row in enumerate(reader, 2):
            try:
                data = {key: (row.get(key) or "").strip() for key in keys}
                data["fund_name"] = (
                    data["fund_name"] or (row.get("entity_name") or "").strip()
                )
                if not (data["ticker"] or data["entity_id"]):
                    raise ValueError("provide a ticker or stable entity_id")
                for key in ("fund_name", "provider", "document_type"):
                    if not data[key]:
                        raise ValueError(f"missing {key}")
                if (
                    urlsplit(data["source_url"]).scheme != "https"
                    or not urlsplit(data["source_url"]).netloc
                ):
                    raise ValueError("expected HTTPS document URL")
                if (
                    not re.fullmatch(r"[a-f0-9]{64}", data["sha256"])
                    or data["sha256"] in seen
                ):
                    raise ValueError("invalid or duplicate document fingerprint")
                if data["edition_signature"] and not re.fullmatch(
                    r"[a-f0-9]{64}", data["edition_signature"]
                ):
                    raise ValueError("invalid edition signature")
                for key in ("as_of_date", "publication_date", "verified_on"):
                    value = data[key]
                    if value:
                        if not re.fullmatch(r"\d{4}-\d{2}(-\d{2})?", value):
                            raise ValueError(f"invalid {key}")
                        date.fromisoformat(value if len(value) == 10 else value + "-01")
                data["ticker"] = data["ticker"].upper()
                data["entity_id"] = data["entity_id"].upper()
                data["pages"] = int(data["pages"])
                if data["pages"] < 1:
                    raise ValueError("expected a positive page count")
                sources.append(Source(**data))
                seen.add(data["sha256"])
            except (TypeError, ValueError) as e:
                raise ValueError(f"{path}, row {line}: {e}") from e
    if not sources:
        raise ValueError("Empty source register")
    return sources


def fingerprint(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def edition_signature(path):
    """Fingerprint page boundaries, searchable text and visible pages for regenerated PDFs."""
    digest = hashlib.sha256()
    with PdfDocument(path) as pdf:
        for page in pdf:
            try:
                textpage = page.get_textpage()
                text = " ".join(textpage.get_text_bounded().split()).encode("utf-8")
                textpage.close()
                bitmap = page.render(scale=1, grayscale=True)
                digest.update(
                    struct.pack(">III", bitmap.width, bitmap.height, len(text))
                )
                digest.update(text)
                digest.update(bytes(bitmap.buffer))
                bitmap.close()
            finally:
                page.close()
    return digest.hexdigest()


def cached_pdf(source, target):
    if target.is_file() and fingerprint(target) == source.sha256:
        return target
    pointer = target.with_suffix(".ref")
    if source.edition_signature and pointer.is_file():
        digest = pointer.read_text(encoding="ascii").strip()
        if re.fullmatch(r"[a-f0-9]{64}", digest):
            variant = target.with_name(digest + ".pdf")
            if (
                variant.is_file()
                and fingerprint(variant) == digest
                and edition_signature(variant) == source.edition_signature
            ):
                return variant
    return None


def fetch(source, target):
    """Refuse a rolling URL's new edition until a human reviews its metadata."""
    if cached_pdf(source, target):
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = pointer_tmp = None
    try:
        request = Request(
            source.source_url, headers={"User-Agent": "FactsheetResearch/1.0"}
        )
        with (
            urlopen(request, timeout=60) as reply,
            tempfile.NamedTemporaryFile(
                dir=target.parent, suffix=".part", delete=False
            ) as out,
        ):
            tmp = Path(out.name)
            head = reply.read(5)
            if head != b"%PDF-":
                raise ValueError("URL returned a non-PDF response")
            out.write(head)
            while block := reply.read(65536):
                out.write(block)
                if out.tell() > 64 * 1024 * 1024:
                    raise ValueError("document exceeds the 64 MiB collection limit")
        actual = fingerprint(tmp)
        if (
            actual != source.sha256
            and source.edition_signature
            and edition_signature(tmp) == source.edition_signature
        ):
            variant = target.with_name(actual + ".pdf")
            os.replace(tmp, variant)
            with tempfile.NamedTemporaryFile(
                dir=target.parent, delete=False, mode="w", encoding="ascii"
            ) as out:
                pointer_tmp = Path(out.name)
                out.write(actual)
            os.replace(pointer_tmp, target.with_suffix(".ref"))
            logger.info(
                "Verified equivalent rendered pages and text for %s; cached %s",
                source.symbol,
                actual,
            )
            return
        if actual != source.sha256:
            raise ValueError(
                f"document changed (SHA-256 {actual}). Review the PDF and dates before updating the register"
            )
        os.replace(tmp, target)
        logger.info("Downloaded %s %s", source.symbol, source.document_type)
    finally:
        if pointer_tmp:
            pointer_tmp.unlink(missing_ok=True)
        if tmp:
            tmp.unlink(missing_ok=True)
