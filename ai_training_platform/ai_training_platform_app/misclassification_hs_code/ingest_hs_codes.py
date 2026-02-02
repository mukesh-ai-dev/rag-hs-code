from qdrant_client import QdrantClient
from llama_index.vector_stores.qdrant import QdrantVectorStore
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core import VectorStoreIndex, Document, StorageContext

# 1. Qdrant server
qdrant_client = QdrantClient(url="http://localhost:6335")
vector_store = QdrantVectorStore(
    client=qdrant_client,
    collection_name="hs_codes_1"#"hs_codes"
)

# 2. Embedding model
embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-m3")

# 3. Load data
from table_rows_to_text import documents_final
documents = documents_final()
print(f"Loaded {len(documents)} documents")


docs = [Document(text=t) for t in documents]

# 4. Create storage context with vector store
storage_context = StorageContext.from_defaults(vector_store=vector_store)

# 5. Build index (this creates collection + embeddings)
print("Creating index...")
index = VectorStoreIndex.from_documents(
    docs,
    embed_model=embed_model,
    storage_context=storage_context,
    show_progress=True
)
print("Index created!")

# Verify collection was created
collections = qdrant_client.get_collections()
print(f"Collections in Qdrant: {collections}")

# persist llamaindex metadata
storage_context.persist(persist_dir="hs_codes_index_1")

print("HS codes ingested and persisted")
