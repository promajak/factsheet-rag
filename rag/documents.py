"""Extract one physical PDF page at a time, retaining labels and values in order."""

import re
import unicodedata
from itertools import islice

from pypdfium2 import PdfDocument


def clean(text):
    text = (
        unicodedata.normalize("NFC", text)
        .replace("ﬁ", "fi")
        .replace("ﬂ", "fl")
        .replace("\u00ad", "")
        .replace("\x00", "")
        .replace("\x02", "-")
    )
    return "\n".join(
        " ".join(line.split()) for line in text.splitlines() if line.strip()
    )


def page_chunks(text, size, overlap):
    if size <= overlap or overlap < 0:
        raise ValueError("chunk size must exceed nonnegative overlap")
    # Keep line breaks for table labels. Slice by word offsets instead of retokenizing.
    words = list(re.finditer(r"\S+", text))
    start = 0
    while start < len(words):
        end = min(start + size, len(words))
        if end < len(words):
            # Prefer a line boundary so a PDF fact row can survive as a whole.
            for cut in range(end, start + size // 2, -1):
                if "\n" in text[words[cut - 1].end() : words[cut].start()]:
                    end = cut
                    break
        yield text[words[start].start() : words[end - 1].end()]
        if end == len(words):
            break
        start = max(start + 1, end - overlap)


def extract(path, source, config):
    with PdfDocument(path) as reader:
        if len(reader) != source.pages:
            raise ValueError(
                f"{source.symbol}: PDF page count differs from the register"
            )
        for number in range(1, len(reader) + 1):
            page = reader[number - 1]
            try:
                textpage = page.get_textpage()
                text = clean(textpage.get_text_bounded())
                textpage.close()
            finally:
                page.close()
            if not text:
                raise ValueError(
                    f"{source.symbol}, page {number}: no extractable text (OCR required)"
                )
            for part in page_chunks(text, config.chunk_words, config.overlap_words):
                yield number, part


def batches(items, size):
    iterator = iter(items)
    while batch := list(islice(iterator, size)):
        yield batch
