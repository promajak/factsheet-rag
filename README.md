# factsheet-rag

> A personal investing research agent that reads fund factsheets and answers questions **with citations** — so you never have to dig through dense PDFs to compare funds again.

**Status:** 🚧 Work in progress (started Sep 2026)

## The problem
Beginner investors choose between dozens of near-identical funds whose real differences — expense ratio, hedged vs unhedged, dividend vs accumulation, share class, and which index they *actually* track — are buried in dense factsheet PDFs and scattered across fee pages. The data is public but fragmented and jargon-heavy, so people routinely end up in a costlier, locked, or mis-tracking fund without realizing it (e.g. a fund labeled "S&P 500" that's secretly a momentum fund). No accessible tool reads the primary documents and answers plain-language questions with verifiable citations — and refuses to invent numbers it can't find.

## What it does
Ingests public fund documents into a RAG pipeline and answers plain-language questions, citing the source document for every factual claim:
- Compare two funds side by side
- Find the lowest expense ratio
- Is a fund hedged or unhedged?
- Dividend or accumulation class?
- Flag index mismatches (e.g. momentum vs plain index)

An agent layer handles multi-step queries (retrieve two funds → extract fees / hedging / dividend policy → compare) and can take a simple profile (age, horizon, goal) to explain suitable fund *types* educationally.

## Success criteria
1. **Faithful & cited** — on a ~30-question test set, ≥90% of answers cite the correct source doc, every number matches the factsheet, and it says "not in my sources" instead of guessing.
2. **Covers real questions** — handles compare-two-funds, lowest-fee, hedged/unhedged, dividend/accumulation, and index-mismatch flagging across ≥10 real funds.
3. **Self-running eval** — one script runs the full test set and prints a scorecard (accuracy, citation rate, hallucination rate), re-runnable after each change.

## Data sources (all public)
- Thai fund factsheets, English editions (SCBAM, Krungsri) — PDF
- US ETF data via `yfinance` (M2)
- SEC Thailand fund data; Thai-language factsheets (Asset Plus, Finnomena)

## Tech stack
- Python
- LlamaIndex (RAG + agent)
- Chroma (vector DB)
- Ollama (local LLM, e.g. `llama3.2`)
- Ragas (RAG evaluation)

## Roadmap
- [ ] **M1** — Basic RAG over ~10 factsheets → answer one question type with a citation
- [ ] **M2** — Agent layer + `yfinance` data; multi-step fund comparison
- [ ] **M3** — Test-generation + eval harness (citation accuracy, numeric correctness, hallucination rate)
- [ ] **M4** — Ship: unit tests, docs, design write-up
- [ ] **M5** — Polish: architecture diagram, demo video, write-up

## Setup
_Coming soon._
```bash
git clone https://github.com/promajak/factsheet-rag.git
cd factsheet-rag
python -m venv .venv
.venv\Scripts\activate        # Windows (macOS/Linux: source .venv/bin/activate)
pip install ollama
ollama pull llama3.2
```

## Disclaimer
This is an educational research tool, not licensed financial advice.
