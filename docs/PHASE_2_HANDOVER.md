# Investing Research Agent · Phase 2 handover

**Release date** 25 November 2026
**Branch** `phase-1-functional-rag` · **Baseline** `baa2f9a` · **Laptop work preserved in** `db2a5cd`

The local CLI collects, indexes and answers questions over 11 original documents for 10 U.S.-listed products. Each accepted factual excerpt carries its issuer, fund, document type, document date, physical page, URL and snapshot identifier. The release archive includes Git history, the first corpus and the Thai archive. The branch is committed locally. Automatic approval review blocked the push because the remote and the permitted archived data had not been explicitly confirmed. GitHub authentication is also pending.

## Repository review and decisions

| At intake | Verification | Phase 1 change |
| --- | --- | --- |
| `ingest.py` and 10 Thai PDFs | Recreated the uploaded environment's LlamaIndex core 0.14.25, file reader 0.7.0 and pypdf 6.20.1. The original script produced 30 pages and 82 chunks. It printed examples and inspected the chunk after its first “expense” match, which could cross a document boundary. | Retained physical-page provenance and overlap. Replaced the inspection loop with a streaming index builder. The old entry point still launches indexing. |
| Standalone `hello_llm.py` | Its chat call had no retrieval or document context. With proxy interference removed, the initial test reached the expected missing-local-server error. | Preserved the laptop version in Git and adapted the model probe under `examples/`. |
| Thai `data/sources.csv`, PDFs and personal notes | Matched the ten PDFs and register against the upload byte for byte after archiving. Only the register had been tracked by Git. | Moved the Thai sources to `data/archive/thai-2026-08/`. Preserved edits to `NOTES.md` in a baseline commit before implementation. |
| Dependency setup and earlier roadmap | No dependency manifest, persistent vectors, integrated retrieval/generation or tests. Chroma appeared in the old README as a planned component. | Pin one Python package, use Ollama over HTTP and store vectors in SQLite. The new README describes runnable features. |
| PDF extraction quality | pypdf's default text extraction split words in the SCHD benchmark; its layout mode joined columns on other funds. Checked the objective and expense rows against the PDFs. | PDFium kept the important labels and values together on the tested pages. Explicit page text and numbered evidence also let the small model select short rows without retyping them. |

## Architecture and file responsibilities

| File or directory | Responsibility |
| --- | --- |
| `rag/__main__.py` | CLI commands `inspect`, `fetch`, `index`, `search` and `ask`, logging and exit status |
| `rag/config.py` | Paths, model tags, context size, chunk and batch defaults |
| `data/sources.csv`, `rag/sources.py` | Source register, metadata validation, collection, fingerprint checks and local snapshot resolution |
| `rag/documents.py` | Open each PDF, normalize page text, split into overlapping windows near line breaks |
| `rag/index.py` | Batch embeddings, write source metadata, physical pages and normalized float32 vectors, then replace the index after a successful build |
| `rag/retrieve.py` | Detect or filter entities, apply SQL metadata filters, score vectors with cosine similarity and promote direct supporting statements |
| `rag/evidence.py` | Recognize labelled fee rows, investment objectives and benchmark sentences. Produce extractive options for other questions. |
| `rag/answer.py` | Handle scope and missing evidence, build a separate context per named fund, validate model selections and format citations |
| `rag/ollama.py` | Local embeddings, model fingerprint lookup, structured generation and model unloading |
| `tests/test_smoke.py` | Model-independent tests for ingestion, retrieval, failure recovery, metadata and citations |
| `tests/test_corpus.py` | Eight example questions with real models. Reopen the exact source PDF and check the quotation on its cited physical page. |
| `.rag/pdf/`, `.rag/index.sqlite3` | Local immutable PDF snapshots and reproducible index. The release includes the PDF seed. |
| `examples/`, `NOTES.md`, `data/archive/` | Standalone model probe, original learning notes and historical sources |

For “What is the expense ratio of VOO?”, the query vector is compared with VOO chunks on disk. Labelled fee rows get extra weight. Qwen receives short numbered choices and generates a structured selection. The renderer uses that selection to quote the stored text and attaches the source metadata itself. A model-generated ID outside the supplied context is discarded. For comparisons, each named fund receives its own context. If only one fund supplies evidence, the output identifies the missing side.

## Verified configuration

| Component | Tested configuration |
| --- | --- |
| Host | Linux x86-64, CPU inference, no GPU, 9.7 GiB guest RAM |
| Python | 3.12.14 in a fresh venv with only `pypdfium2==5.13.0` installed as an application dependency |
| Model service | Ollama 0.11.10, one resident model, one request at a time |
| Embeddings | `all-minilm:latest`, 384 dimensions, model digest prefix `1b226e2802db` |
| Generation | `qwen2.5:1.5b`, digest prefix `65ec06548149`, 2,048-token context, temperature zero |
| Index | 11 documents, 27 physical pages, 344 chunks, approximately 1.09 MiB SQLite file |
| Memory and model storage | One full index-and-question run peaked at 1.62 GiB sampled aggregate proportional memory for client, server and runners. Sampling interval was 0.35 seconds on Linux. Weights and model metadata occupied 1.03 GB on disk. |

## Verification record

A fresh network collection accepted all 11 documents. VanEck generated different bytes on repeated requests. Only SMH opts into checking both normalized text and a grayscale rendering of every page; the actual raw PDF remains content-addressed and its own hash appears in citations. A changed edition fails collection until the register is reviewed.

Nine offline smoke tests passed. The opt-in acceptance test passed all eight question cases using real Ollama inference, the disk index, and a fresh Python installation. The test suite completed in about 39 seconds after indexing on the test host. The financial anchors below were also checked using an independent PDF text extractor on physical page 1.

| Question | Observed result |
| --- | --- |
| VOO expense ratio | 0.03% in Vanguard's 30 September 2026 factsheet, p. 1 |
| QQQ benchmark | Nasdaq-100 Index in the Invesco overview, p. 1 |
| Compare VOO and IVV | Both supplied S&P 500 evidence and a 0.03% expense ratio in their respective September factsheets, p. 1 of each |
| Compare VTI and VT | VTI named the Morningstar US Total Market Index. VT named the FTSE Global All Cap Index and described worldwide exposure including the U.S. Both September factsheets, p. 1. |
| SCHD and QQQ investment objectives | Schwab named the Dow Jones U.S. Dividend 100 Index. Invesco's summary prospectus named the Nasdaq-100 Index. Each citation pointed to its own p. 1. |
| Missing information | Explained that dated issuer documents cannot establish live prices, subsequent events or future returns |
| VOO live price | Indicated that a live market feed is required |
| VOO manager's favorite breakfast | Returned insufficient evidence |

The case set establishes those behaviors on these document editions. A larger evaluation set is still needed to measure overall retrieval accuracy.

## Known limitations and technical debt

- Native Windows and Dai's exact 8 GB laptop remain unmeasured. The defaults minimize resident models and working memory. Windows setup, server settings and upgrade controls are in the README.
- Outputs are extractive. Exact-source checks establish provenance; a small model can still select a true quotation that only partly answers a question. Specific multi-part questions, historical period comparisons, qualifier-heavy questions and synonyms need further evaluation. Search output exposes the evidence for diagnosis.
- Text PDFs are supported. Scanned pages require OCR and complex tables, graphics, superscripts and multi-column layouts still merit comparison with the original page. Numerical answers inferred from unlabeled chart geometry are outside the tested workflow.
- The embedder can truncate long token sequences in dense numeric tables even with 76-word chunks. Full page-bound chunk text remains available for lexical ranking and citation. Inspect retrieval on such pages before changing window sizes.
- SQLite scans filtered vectors exactly. A full rebuild suits this corpus. Indexing cost and query latency should be measured on a larger corpus before adding incremental indexing or a dedicated vector database.
- The URLs can roll to a later reporting period. The release PDF seed preserves the tested edition. Keep distinct editions in the register when past answers need to remain reproducible. The SMH rendering signature checks only the supported text and rendered appearance at the configured resolution.
- Publication is pending confirmation of the destination and payload. The configured remote is `promajak/factsheet-rag`; tracked changes include code, tests, notes, documentation, and the active and archived source registers. The 21 PDFs are excluded from Git.

**Phase 2 starting exercise.** Run `search` for the VOO fee, open the cited PDF page, then follow the same chunk through `retrieve.py`, `answer.py` and `test_corpus.py`. This traces one verified answer from the document to the terminal.
