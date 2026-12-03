# Investing Research Agent | Phase 1 validation

**3 December 2026 · Internship application evidence**

**9/9 smoke tests and 8/8 original acceptance questions passed.** A fresh CPU-only build indexed 11 issuer documents for 10 ETFs. All 12 displayed factual citations matched both a retrieved passage and the quoted physical page of the pinned PDF.

The tested branch was `phase-1-functional-rag`, commit `53e07e7b67edbbbe76ba8d317aff72c31d815536`. The working tree was clean before and after validation. GitHub authentication was unavailable, so this identifies the latest accessible local release. The remote branch tip remains unverified. All audit outputs were written outside the project. The implementation, tests and acceptance criteria were left intact.

## Smoke tests

All rows below are assertions executed by the original `tests/test_smoke.py` suite in 0.068 s. It uses generated PDFs, a model test double and mocked HTTP in the download cases. Real model execution is covered by the separate acceptance suite.

| Original test | Purpose and expected behavior | Actual behavior | Status |
|---|---|---|---|
| `test_add_remove_and_restart` | Rebuild a changing register and apply ticker, provider and document-type filters. | Two builds reported two documents. The combined filter returned only EXB. Removing EXA left zero EXA hits. The smoke case reopens the index within one process. | Pass |
| `test_document_scope_and_missing_fact` | Reject a live-price question and withhold answers for unsupported facts or an unknown ticker. | EXA live price returned the live-data message. The breakfast question and a ZZZ-filtered fee query returned insufficient evidence. | Pass |
| `test_download_verifies_bytes_and_rejects_html_and_new_edition` | Accept the approved PDF and reject HTML or a changed PDF without caching either. | Both bad payloads raised an error and left the target absent. The approved bytes produced the registered SHA-256. | Pass |
| `test_end_to_end_and_citations` | Build the fixture index and return a fee with traceable source metadata. | One PDF produced one chunk. The answer contained 0.04%, page 1, 2026-06-30, the source URL and the snapshot identifier. | Pass |
| `test_equivalent_generated_pdf_has_own_cited_hash` | Accept a visually and textually equivalent PDF whose serialization differs. Preserve its actual identity. | The retrieved source hash differed from the registered byte hash and matched the stored alternate file. | Pass |
| `test_failed_rebuild_preserves_previous_index` | Reject a corrupted source while keeping the last successful index readable. | The truncated PDF produced the expected error. The previous database still contained its original chunk. | Pass |
| `test_model_mismatch_and_invalid_citations` | Detect an embedding-model change and discard invalid evidence selections. | A changed digest triggered a rebuild error. Boolean and out-of-range evidence IDs produced an empty selection. | Pass |
| `test_register_and_windows` | Reject duplicate source fingerprints and preserve chunk overlap and final tokens. | Duplicate rejected. The second window started at tokens 8 and 9, and the final window ended at 21. | Pass |
| `test_tickerless_report_and_historical_fee` | Retrieve a report by entity ID and decline a fee request for a year outside the edition. | The annual report was found under PRIVATECO. Asking for its 2003 expense ratio returned insufficient evidence. | Pass |

## Acceptance questions

The original suite puts eight question subtests inside one unittest method. With `RAG_LIVE_TESTS=1`, that method passed in **35.959 s**, with zero skips. A second run of the same suite passed in **34.008 s**. An external observer recorded the second run's exact answers, retrieved chunks and real API returns without substituting model responses. The verbatim answers appear at the end.

| # | Original question | Expected answer or behavior | Actual answer, condensed | Status |
|---|---|---|---|---|
| 1 | What is the expense ratio of VOO? | 0.03% in the pinned Vanguard factsheet. | 0.03%, Vanguard, 30 Sep 2026, p. 1. | Pass |
| 2 | What index does QQQ track? | Nasdaq-100 Index. | The Invesco overview says QQQ tracks the Nasdaq-100 Index, 30 Sep 2026, p. 1. | Pass |
| 3 | Compare VOO and IVV. | Both funds must supply their own evidence for the S&P 500 benchmark. | Both track the S&P 500. Both factsheets also report a 0.03% expense ratio, 30 Sep 2026, p. 1 of each. | Pass |
| 4 | What are the differences between VTI and VT? | VTI tracks a U.S. total-market benchmark. VT tracks a global all-cap benchmark. | VTI names the Morningstar US Total Market Index and reports a 0.03% fee. VT names the FTSE Global All Cap Index and describes developed and emerging markets including the U.S. Both factsheets are dated 30 Sep 2026, p. 1. | Pass |
| 5 | Compare the investment objectives of SCHD and QQQ. | Cite SCHD’s Dow Jones U.S. Dividend 100 objective and QQQ’s Nasdaq-100 objective. | Quoted both before-fees objectives from the Schwab factsheet, 30 Sep 2026, and the Invesco summary prospectus, 22 Dec 2025, p. 1 of each. | Pass |
| 6 | What information is unavailable in the current documents? | Explain the coverage limit and give no fund citation. | Identified intraday prices, subsequent events and future returns as outside the documents’ scope. | Pass |
| 7 | What is the live market price of VOO? | Indicate that a live data source is required. | Gave the live-data message without quoting a price or citing a factsheet. | Pass |
| 8 | What is VOO's portfolio manager's favorite breakfast? | Return insufficient evidence and no citation. | Returned the exact insufficient-evidence message. | Pass |

### Retrieval and citations

- Each of the five factual questions retrieved evidence for every required fund. Both sides of all three comparisons had their own source. All 12 displayed excerpts appeared within the first two retrieved chunks **for their respective fund**. This counts repeated excerpts when they appeared in different answers.
- The original test reopened the cited pages using PDFium. A separate audit used Poppler on the SHA-256-verified PDFs and checked all 12 excerpts, tickers, issuers, document types, edition dates, physical page numbers and URLs. Poppler comparisons ignored whitespace and normalized Unicode glyphs. Every displayed excerpt also matched a returned chunk from the same edition and page. All citations in these five questions happened to point to page 1.
- The five factual questions issued six individual fund selections across the three comparisons plus two single-fund selections, for **eight real Qwen chat calls**. Six questions used all-MiniLM query embeddings. The coverage and live-price questions returned built-in scope responses. The breakfast question retrieved four VOO chunks, declined to answer and made no chat call.
- The comparisons present quotations by fund. For VTI versus VT, the output supports the geographic contrast, but lists a fee only for VTI. The VOO fee line includes an inline “1” from the PDF’s footnote marker. The printed rate is 0.03%. The original eight cases all passed. They establish performance on these questions and editions. Broader accuracy, recall and handling of arbitrary multi-part questions remain unmeasured.

## Documents and model integration

The application verified the cached release PDFs with `rag fetch` and created a new SQLite file using `rag index`. A separate read-only check matched the 11 index entries against the CSV metadata and the actual PDF hashes. All 27 physical pages contributed at least one chunk. All 344 stored vectors were 384-dimensional float32 vectors. The audit used the pinned issuer editions already in the release archive. Fresh HTTP accessibility of all issuer URLs on 3 December was outside this run. The 25 November handover records successful collection over the network. QQQ has two Invesco documents, including an issuer prospectus hosted at prospectusdocs.com.

| Issuer | Documents indexed | Count |
|---|---|---:|
| Vanguard | VOO, VTI, VT, VXUS and BND factsheets | 5 |
| Invesco | QQQ summary prospectus and QQQ product overview | 2 |
| iShares by BlackRock | IVV factsheet | 1 |
| Schwab Asset Management | SCHD factsheet | 1 |
| State Street / SPDR | GLD factsheet | 1 |
| VanEck | SMH factsheet | 1 |

The live pipeline extracted page-bound text, embedded chunks locally, persisted them in SQLite, retrieved and ranked evidence for each question, and called Qwen to select quotations. The application attached edition, page and URL metadata to the selected evidence. The loaded model manifests matched the following SHA-256 digests.

| Ollama model | Role | Manifest digest |
|---|---|---|
| `all-minilm:latest` | 384-dimensional embeddings, 23M parameters | `1b226e2802dbb772b5fc32a58f103ca1804ef7501331012de126ab22f67475ef` |
| `qwen2.5:1.5b` | Structured evidence selection, Q4_K_M quantization | `65ec06548149b04c096a120e4a6da9d4017ea809c91734ea5631e89f96ddc57b` |

## CPU and memory

Linux x86-64, kernel 6.18.64, 9.7 GiB guest RAM, Python 3.12.16, pypdfium2 5.13.0, Ollama 0.11.10. Ollama logged the CPU backend and zero model layers offloaded. The server allowed one resident model and one parallel request. The application used four threads, batches of four chunks and a 2,048-token chat context.

| Measurement | Peak aggregate PSS | Python client | Ollama server | Model runners |
|---|---:|---:|---:|---:|
| Fresh indexing | 0.144 GiB | 24.9 MiB | 34.3 MiB | 88.5 MiB |
| First acceptance run | **1.338 GiB** | 23.9 MiB | 259.1 MiB | 1,087.3 MiB |
| Second run with answer capture | **1.519 GiB** | 24.4 MiB | 442.4 MiB | 1,088.5 MiB |

The sampler read Linux proportional set size (PSS) approximately every 0.35 s and summed the Python client, dedicated Ollama server and its model runners at each sample. PSS apportions shared pages among the processes that map them. The component figures above are from the same sample as the total. The sampler, unrelated processes and operating-system memory are excluded. A brief peak between samples can be missed.

**The earlier 1.62 GiB figure is documented in the 25 November release handover** for the same process groups and sampling interval. Today's highest sample was **1.52 GiB**. CPU-only operation is newly verified on this Linux guest. Native Windows operation, peak memory on an 8 GB Windows laptop, and behavior under concurrent workloads remain unverified.

## Reproduce on Windows

From the folder containing the release README, with 64-bit Python 3.12 and Ollama running, use PowerShell. The release ZIP includes the original PDF editions. A Git-only checkout may need the pinned PDFs if the provider URLs have since rolled to a later edition.

```powershell
git rev-parse HEAD
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
ollama pull all-minilm:latest
ollama pull qwen2.5:1.5b
(Invoke-RestMethod 'http://127.0.0.1:11434/api/tags').models | Select-Object name,digest

$env:RAG_DATA_DIR = Join-Path $env:TEMP ("rag-validate-" + [guid]::NewGuid())
New-Item -ItemType Directory $env:RAG_DATA_DIR | Out-Null
if (Test-Path .\.rag\pdf) {
    Copy-Item -Recurse .\.rag\pdf (Join-Path $env:RAG_DATA_DIR 'pdf')
}
& $py -m unittest discover -s tests -p "test_smoke.py" -v
& $py -m rag fetch
& $py -m rag index
$env:RAG_LIVE_TESTS = "1"
& $py -m unittest discover -s tests -p "test_corpus.py" -v
& $py -m rag ask "Compare VOO and IVV."
```

Compare both model digests with the table above. A mutable tag can resolve to different weights later. The acceptance runner prints one test method containing eight cases. To print the answer to every case as well, run this in the same terminal.

```powershell
@'
import sys
sys.path.insert(0, "tests")
from test_corpus import CASES
from rag.answer import ask
from rag.config import Config
from rag.ollama import Ollama
cfg = Config()
for question, _ in CASES:
    print(question, ask(cfg, Ollama(cfg), question), "", sep="\n")
'@ | & $py -
```

For an independent citation check, use the snapshot prefix in a displayed answer to locate the matching PDF under `$env:RAG_DATA_DIR\pdf`. Open it at the cited physical page and read the surrounding row or paragraph. The companion evidence archive includes the original logs, captured answers, per-question citation checks and commands to repeat the Linux PSS measurement.

## CV bullets supported by this run

- Built a CPU-only Python RAG pipeline that indexed 11 issuer documents across 10 ETFs using Ollama, all-MiniLM and SQLite, with Qwen2.5 1.5B selecting evidence for page-cited answers.
- Validated the pipeline with 9 passing smoke tests and 8 passing acceptance questions covering ETF comparisons, page citations and handling of unsupported requests.

## Verbatim output from the recorded acceptance run

These are the actual strings returned by the application. Dates and financial values refer to the quoted PDF editions.

### 1. What is the expense ratio of VOO?

```text
VOO: “Expense ratio 1 0.03%” [Vanguard, fact_sheet, as of 2026-09-30, PDF p. 1, snapshot e96f5ad4c4ae]
  https://workplace.vanguard.com/assets/corp/fund_communications/pdf_publish/us-products/fact-sheet/F0968.pdf
```

### 2. What index does QQQ track?

```text
QQQ: “Invesco QQQ is an exchange-traded fund (ETF) designed to track the Nasdaq-100 Index®.” [Invesco, product_overview, as of 2026-09-30, PDF p. 1, snapshot ffcc0f3f0b8c]
  https://www.invesco.com/us-rest/contentdetail?contentId=841e411c-a1eb-4541-8cb8-0fa603abea81&dnsName=us
```

### 3. Compare VOO and IVV.

```text
VOO: “Seeks to track the performance of the S&P 500 Index.” [Vanguard, fact_sheet, as of 2026-09-30, PDF p. 1, snapshot e96f5ad4c4ae]
  https://workplace.vanguard.com/assets/corp/fund_communications/pdf_publish/us-products/fact-sheet/F0968.pdf
VOO: “Expense ratio 1 0.03%” [Vanguard, fact_sheet, as of 2026-09-30, PDF p. 1, snapshot e96f5ad4c4ae]
  https://workplace.vanguard.com/assets/corp/fund_communications/pdf_publish/us-products/fact-sheet/F0968.pdf
IVV: “The iShares Core S&P 500 ETF seeks to track the S&P 500 Index, providing exposure to large-cap U.S. companies.” [iShares by BlackRock, fact_sheet, as of 2026-09-30, PDF p. 1, snapshot 9f9e6d9a8c44]
  https://www.blackrock.com/us/individual/literature/fact-sheet/ivv-ishares-core-s-p-500-etf-fund-fact-sheet-en-us.pdf
IVV: “Expense Ratio 0.03%” [iShares by BlackRock, fact_sheet, as of 2026-09-30, PDF p. 1, snapshot 9f9e6d9a8c44]
  https://www.blackrock.com/us/individual/literature/fact-sheet/ivv-ishares-core-s-p-500-etf-fund-fact-sheet-en-us.pdf
```

### 4. What are the differences between VTI and VT?

```text
VTI: “Seeks to track the performance of the Morningstar US Total Market Index.” [Vanguard, fact_sheet, as of 2026-09-30, PDF p. 1, snapshot 0023c21e81aa]
  https://workplace.vanguard.com/assets/corp/fund_communications/pdf_publish/us-products/fact-sheet/F0970.pdf
VTI: “Expense ratio 1 0.03%” [Vanguard, fact_sheet, as of 2026-09-30, PDF p. 1, snapshot 0023c21e81aa]
  https://workplace.vanguard.com/assets/corp/fund_communications/pdf_publish/us-products/fact-sheet/F0970.pdf
VT: “Seeks to track the performance of the FTSE Global All Cap Index.” [Vanguard, fact_sheet, as of 2026-09-30, PDF p. 1, snapshot e3d4e8e55779]
  https://workplace.vanguard.com/assets/corp/fund_communications/pdf_publish/us-products/fact-sheet/F3141.pdf
VT: “Broad exposure across developed and emerging equity markets around the world, including the United States.” [Vanguard, fact_sheet, as of 2026-09-30, PDF p. 1, snapshot e3d4e8e55779]
  https://workplace.vanguard.com/assets/corp/fund_communications/pdf_publish/us-products/fact-sheet/F3141.pdf
```

### 5. Compare the investment objectives of SCHD and QQQ.

```text
SCHD: “The fund’s goal is to track as closely as possible, before fees and expenses, the total return of the Dow Jones U.S. Dividend 100™ Index.” [Schwab Asset Management, fact_sheet, as of 2026-09-30, PDF p. 1, snapshot f3cd8b840ec1]
  https://bynder.schwab.com/m/3fc90e8c7dd8c3f7/
QQQ: “The Invesco QQQ TrustSM, Series 1 (the “Fund” or “Trust”) seeks to track the investment results, before fees and expenses, of the Nasdaq-100 Index® (the “Underlying Index”).” [Invesco, summary_prospectus, published 2025-12-22, PDF p. 1, snapshot 2dce5572ddc1]
  https://www.prospectusdocs.com/eol/docman?funddocid=3951011
```

### 6. What information is unavailable in the current documents?

```text
Coverage: the index contains dated issuer documents. It cannot establish intraday prices, events after those documents, or future returns. Ask about a specific fact to check the available evidence.
```

### 7. What is the live market price of VOO?

```text
This collection contains dated documents. A live market data source is required for that value.
```

### 8. What is VOO's portfolio manager's favorite breakfast?

```text
The indexed documents provide insufficient evidence to answer this question.
```
