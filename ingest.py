from llama_index.core import SimpleDirectoryReader
from llama_index.core.node_parser import SentenceSplitter

# 1. Load: one Document per PDF page
docs = SimpleDirectoryReader("data/factsheets").load_data()
print(f"Loaded {len(docs)} pages")

# 2. Chunk
splitter = SentenceSplitter(chunk_size=512, chunk_overlap=50)
nodes = splitter.get_nodes_from_documents(docs)
print(f"Split into {len(nodes)} chunks")

# 3. Inspect
for node in nodes[:3]:
    print("\n---", node.metadata["file_name"], "| page", node.metadata.get("page_label"))
    print(node.text[:400])

for i, node in enumerate(nodes):
    if "expense" in node.text.lower():
        print("\n=== MATCH:", node.metadata["file_name"], "| page", node.metadata.get("page_label"))
        print(node.text)
        print("\n=== NEXT CHUNK:")
        print(nodes[i + 1].text[:600])
        break