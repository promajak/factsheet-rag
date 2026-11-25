# Personal Notes

## M1 - Load + chunk the PDFs
- SimpleDirectoryReader(...).load_data() - reads every PDF into text, one Document per page
- SentenceSplitter(chunk_size=512, chunk_overlap=50) - cuts text into ~512-token pieces at sentence boundaries, 50 tokens overlap
- get_nodes_from_documents(docs) - applies the splitter, returns chunks ("nodes")
- node.metadata["file_name"] - each chunk remembers its file and page, used for citations

**Why 512 / 50:** factsheets are dense; 512 keeps a fee table in one chunk without mixing in unrelated sections. Overlap stops sentences being lost at boundaries.

**Results:** __ pages → __ chunks.  

**Observations:**
- First run loaded 10 "pages": 3925 chunks of binary junk, page = None.  
Cause: llama-index-core doesn't include the PDF reader, so SimpleDirectoryReader fell back to reading PDFs as plain text.  
Fix: pip instal llama-index-readers-file  
Lesson: always inspect a few chunks. The script worked, but the output was garbage.
- After fix: 30 pages → 82 chunks. Fee table stays within one chunk.
- "Expense ratio" isn't a term in the KSAM factsheet; it's the "Total / Actual" row
  (KFNDQ-A: 1.0057%). "Not over" = legal max, NOT the real fee → good test case.
- Statistics block: values and labels extracted in separate lists, so pairing is by
  position only. Risk of wrong answers; revisit extraction if eval shows errors here.
- KFNDQ-A: policy = dynamic hedging (p.1), actual = 88.09% hedged as of Aug 2026 (p.2).
  Good test: answer should give both policy and current ratio.


  ** when chunking, make sure to not exclude the transitioning words e.g. normally, usually etc 

  semantics