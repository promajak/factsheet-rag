# Investing Research Agent

Ask questions about dated financial documents and open the PDF page behind each answer. The initial collection contains 11 issuer documents for VOO, VTI, VT, VXUS, BND, QQQ, IVV, SCHD, GLD and SMH. All model inference runs through local Ollama. The interface is a command-line application.

## Start on Windows with 8 GB RAM

Use 64-bit Python 3.11 or 3.12 and [Ollama for Windows](https://ollama.com/download/windows). The tested Python version is 3.12. Extract the project ZIP into its own folder and open PowerShell **inside the folder containing this README**. The ZIP includes the approved issuer PDF editions, the archived Thai documents and Git history. A fresh Git clone fetches the issuer PDFs from the register.

With the Ollama desktop app running, use the following commands. Calling the virtual environment's Python directly also works when PowerShell script activation is restricted.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ollama pull all-minilm:latest
ollama pull qwen2.5:1.5b
.\.venv\Scripts\python.exe -m rag fetch
.\.venv\Scripts\python.exe -m rag index
.\.venv\Scripts\python.exe -m rag ask "What is the expense ratio of VOO?"
.\.venv\Scripts\python.exe -m rag ask "Compare the investment objectives of SCHD and QQQ."
```

If Python 3.11 is installed, use `py -3.11` on the first line. Keep the index between sessions. After initial setup, asking another question needs only the last command with a new question. On macOS/Linux use `python3 -m venv .venv` and `.venv/bin/python` for the Python commands.

### Memory and model settings

| Setting | Default |
| --- | --- |
| Answer model | Qwen2.5 1.5B, quantized Ollama distribution |
| Embedding model | all-MiniLM, 384 dimensions on the tested model |
| Processing | One PDF page at a time, four chunks per embedding request |
| Answer context | 2,048 tokens, up to ten short candidate excerpts per fund |
| Retrieval | SQLite on disk, one vector scored at a time |
| Model lifetime | Release the embedder after indexing or query embedding. Release the answer model after generation. |

A CPU-only Linux run of indexing and the example questions peaked at approximately **1.62 GiB sampled application memory** for the Python client, Ollama server and model runners together. The two model downloads total about **1.03 GB** excluding Ollama itself. Windows, other applications and the graphics driver use additional memory. Native Windows peak memory and speed have yet to be measured.

For an explicit one-model server limit on your laptop, run these once in PowerShell, then **quit Ollama from its tray icon and reopen it**. These settings apply to other local Ollama clients too.

```powershell
[Environment]::SetEnvironmentVariable("OLLAMA_MAX_LOADED_MODELS", "1", "User")
[Environment]::SetEnvironmentVariable("OLLAMA_NUM_PARALLEL", "1", "User")
```

To use a larger model later, pull its tag and set `$env:RAG_CHAT_MODEL` for that terminal. Changing only the chat model reuses the index. Changing `RAG_EMBED_MODEL` requires rebuilding it. `RAG_DATA_DIR` selects the cache/index directory. `OLLAMA_HOST` selects the server (default localhost port 11434). Chunk and batch settings are in `rag/config.py`.

## Inspect an answer

```powershell
.\.venv\Scripts\python.exe -m rag search "Which index does QQQ track?" --ticker QQQ --doc-type summary_prospectus
.\.venv\Scripts\python.exe -m rag ask "What is the investment objective?" --ticker SCHD
.\.venv\Scripts\python.exe -m rag ask "What is the live price of VOO?"
```

Each evidence line gives the fund, issuer, document type, reporting or publication date, physical PDF page, snapshot fingerprint and issuer URL. The link may later serve another edition. For the exact cited copy, open the PDF whose name starts with the fingerprint in `.rag/pdf/`. Exponents and footnote markers can appear inline in PDF text. In the VOO fee row, the “1” after “Expense ratio” is a footnote marker.

Use `search` to inspect ranked chunks, including passages the model discarded. Both query commands accept repeatable `--ticker`, `--provider` and `--doc-type`. A missing-evidence response means this search and its evidence checks found insufficient support. The six original questions and two additional refusal cases are exercised by the acceptance tests.

## Add or update a document

1. Download an official PDF. Open it and confirm the instrument, listing, document type and dates. The issuer's reporting date and the publication date can differ.
2. Run `python -m rag inspect path/to/file.pdf` with the project interpreter. It prints the page count, SHA-256 and a text preview.
3. Add a row to `data/sources.csv`. Use the direct HTTPS PDF URL, verified hash and page count. Leave unknown dates empty. Use YYYY-MM-DD, or YYYY-MM if only the month is published. Multiple documents may share a ticker. A company report can use a company ticker, or an empty ticker plus an `entity_id` column with a stable identifier. The register also accepts `entity_name` in place of `fund_name`.
4. Run `fetch`, then `index`. For an existing local PDF you may copy it as `.rag/pdf/<full-sha256>.pdf` before fetching. `index` rebuilds from the active CSV. Repeat runs replace the index atomically and remove records absent from the active CSV.

A changed issuer download is reported for review. An optional edition signature supports providers that regenerate identical pages with different bytes. The shipped SMH row uses this check on all page text and grayscale page images. Clear the old signature when registering a new edition. Keep the prior CSV row and PDF if you need its citation history. The original Thai register and ten laptop PDFs are in `data/archive/thai-2026-08/` in the release ZIP. Downloaded PDFs and database files are excluded by Git.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
$env:RAG_LIVE_TESTS = "1"
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The first command runs offline smoke tests using a generated PDF and a model test double. The second run also checks the starter corpus against real Ollama models and reopens the cited pages. For a new terminal on Windows, Ollama can be checked with `ollama list`. If a model tag changes, re-run the live tests. If an embedding digest changes, rebuild first.

[Phase 2 handover, architecture, verification and technical debt](docs/PHASE_2_HANDOVER.md)
