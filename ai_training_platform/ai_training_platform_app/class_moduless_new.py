import os
import re
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core import (
    SimpleDirectoryReader,
    Settings,
    VectorStoreIndex,
    StorageContext,
    Document,
    load_index_from_storage
    SimpleDirectoryReader,
    Settings,
    VectorStoreIndex,
    StorageContext,
    Document,
    load_index_from_storage
)
from llama_index.llms.ollama import Ollama
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.core.node_parser import SentenceSplitter, SemanticSplitterNodeParser

# Initialize LLM and Embedding
# Initialize LLM and Embedding
llm = Ollama(model="llama3.1:8b", request_timeout=2400.0, generate_kwargs={"temperature": 0.0})
Settings.llm = llm
embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-large-en-v1.5")
Settings.embed_model = embed_model
splitter = SemanticSplitterNodeParser(buffer_size=1, breakpoint_percentile_threshold=95, embed_model=embed_model)

def clean_text(text):
    # Remove specified special characters and replace them with a space
    cleaned_text = re.sub(r'[\/\\\(\)\{\}\[\]\-\:]', ' ', text)
    
    # Replace multiple spaces/tabs/newlines with a single space
    cleaned_text = re.sub(r'\s+', ' ', cleaned_text)  
    
    # Remove leading and trailing spaces
    cleaned_text = cleaned_text.strip()
    
    return cleaned_text

class CustomsDocumentProcessor:
    def __init__(self, rag_id, storage_dir="/home/ubuntu/vaishali-work-dir/hybrid_rag/data_new"):
        self.rag_id = rag_id
        self.storage_dir = os.path.join(storage_dir, rag_id)
        os.makedirs(self.storage_dir, exist_ok=True)

        self.vector_store = None
        self.index = None
        self.documents_loaded = False
        self.storage_context = None

        # Initialize Qdrant
        self.qdrant_client = QdrantClient(url="http://localhost:6333") 
        self.vector_store = None
        self.index = None
        self.documents_loaded = False
        self.storage_context = None

        # Initialize Qdrant
        self.qdrant_client = QdrantClient(url="http://localhost:6333") 
        self.vector_store = QdrantVectorStore(
            client=self.qdrant_client,
            collection_name=f"paper_{self.rag_id}",
            enable_hybrid=True,
            batch_size=20,
        )

        # Load existing index
        # Load existing index
        self._load_existing_index()

    def _load_existing_index(self):
        try:
            self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store,
                                                           persist_dir=self.storage_dir)
            self.index = load_index_from_storage(self.storage_context)
            
            
            self.documents_loaded = True
            print(f"✅ Index loaded for user {self.rag_id}.")
        except FileNotFoundError:
            print(f"⚠️ No existing index for user {self.rag_id}. A new index will be created.")
            self.documents_loaded = False
        except Exception as e:
            print(f"Error loading index for {self.rag_id}: {e}")
            self.documents_loaded = False

    def upload_documents(self, directory_path: str, update_global=True) -> bool:
        try:
            documents = SimpleDirectoryReader(directory_path).load_data()
            nodes = splitter.get_nodes_from_documents(documents)
            final_chunks = [node.get_text() for node in nodes]
            final_docs = [Document(text=clean_text(chunk)) for chunk in final_chunks]

            # Append new nodes instead of recreating the index
            if self.documents_loaded:
                for i in range(0, len(final_docs)):
                    self.index.insert(final_docs[i])
                print(f"✅ New documents appended to existing index for {self.rag_id}.")
            else:
                self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store)
                self.index = VectorStoreIndex.from_documents(final_docs, storage_context=self.storage_context)
                print(f"🆕 New index created for {self.rag_id}.")
            self.documents_loaded = True
            self.storage_context.persist(persist_dir=self.storage_dir)

            return True
        except Exception as e:
            print(f"❌ Error uploading documents for {self.rag_id}: {e}")
            return False

    def query(self, query_text: str) -> str:
        try:
            if self.documents_loaded:
                response = str(self.index.as_query_engine(vector_store_query_mode="hybrid",
                similarity_top_k=10,
                alpha=0.75,
                enable_bm25=True).query(clean_text(query_text)))
                return response if response else "No relevant documents found."
            return "No documents uploaded yet."
        except Exception as e:
            return f"❌ Error processing query: {e}"

