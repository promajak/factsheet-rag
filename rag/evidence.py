"""Identify compact evidence spans, including labelled numeric rows, within retrieved text."""

import re

FEE = re.compile(
    r"^(?:(?:net|gross|annual|total) )?expense ratio(?=\s|\d|[:‡*%])\s*(?:\d\s+)?[:‡*%()\s]*\d*\.?\d+\s*%",
    re.IGNORECASE,
)
BENCHMARK = re.compile(
    r"^benchmark\s*:?\s+(?=[^\n]{0,40}[a-z]{2})[^\n]{2,90}$", re.IGNORECASE
)
OBJECTIVE = re.compile(
    r"(?:\bseeks? to (?:track|replicate|reflect)|\bdesigned to track|\bgoal is to track|investment objective .{0,65}? is (?:for|to))",
    re.IGNORECASE,
)


def intent(question, tickers=()):
    q = question.lower()
    if re.search(
        r"management fee|operating expenses|waive|waiver|transaction|brokerage|commissions?|cost basis|tracking error|tracking difference",
        q,
    ):
        return "general"
    if re.search(r"expense ratios?|\bfees?\b", q) and not re.search(
        r"change|why|cap on", q
    ):
        return "fee"
    if re.search(r"\b(objectives?|benchmarks?|tracks?)\b|what index|which index", q):
        return "objective"
    if re.search(r"\b(compare|differences?|versus|vs)\b", q):
        generic = {
            "compare",
            "the",
            "a",
            "an",
            "what",
            "are",
            "is",
            "between",
            "of",
            "and",
            "vs",
            "versus",
            "how",
            "do",
            "does",
            "they",
            "differ",
            "differences",
            "difference",
            "etf",
            "etfs",
            "funds",
            "fund",
            "please",
            "in",
            "terms",
        }
        content = set(re.findall(r"[a-z]+", q)) - generic - {t.lower() for t in tickers}
        if not content:
            return "compare"
    return "general"


def spans(text):
    """Emit literal contiguous spans from normalized text. Keep each citation on one page."""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        line = line.strip()
        if len(line) < 4:
            continue
        if FEE.search(line):
            yield "fee", line
            continue
        if BENCHMARK.fullmatch(line):
            yield "benchmark", line
            continue
        # Wrapped objective sentences may span several lines; end before the next sentence.
        window = " ".join(lines[i : i + 5])
        match = OBJECTIVE.search(line)
        if match:
            start = line.lstrip("• ").strip()
            window = window[window.index(start) :]
            end = re.search(r"(?<=[a-z0-9®)”])\.(?=\s|$)", window)
            if end:
                yield "objective", window[: end.end()]
            continue
        if "broad exposure" in line.lower():
            end = re.search(r"(?<=[a-z0-9)])\.(?=\s|$)", window)
            if end:
                yield "exposure", window[: end.end()].lstrip("• ")
            continue
        if len(line) >= 12:
            yield "text", line
            if i + 1 < len(lines) and len(line) > 42 and not line.endswith((".", "%")):
                yield "text", line + " " + lines[i + 1]


def direct_score(text, purpose):
    """Promote direct statements over footnotes discussing the same vocabulary."""
    if purpose == "general":
        return 0
    kinds = {kind for kind, _ in spans(text)}
    if purpose == "fee":
        return 0.8 if "fee" in kinds else 0
    if purpose == "objective":
        return 0.68 if "objective" in kinds else 0.23 if "benchmark" in kinds else 0
    return 0.64 if "objective" in kinds else 0.47 if "fee" in kinds else 0
