import os
import re
import numpy as np
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core import (
    SimpleDirectoryReader,
    Settings,
    VectorStoreIndex,
    StorageContext,
    Document,
    load_index_from_storage
)
from llama_index.llms.ollama import Ollama
from llama_index.vector_stores.qdrant import QdrantVectorStore
from llama_index.core.memory import ChatMemoryBuffer  # **Added for chat memory support**
from qdrant_client import QdrantClient
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.core.node_parser import SentenceSplitter, SemanticSplitterNodeParser

# Initialize LLM and Embedding (global for use in index and similarity checks)
llm = Ollama(model="llama3.1:8b", request_timeout=2400.0, generate_kwargs={"temperature": 0.0})
Settings.llm = llm
embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-large-en-v1.5")
Settings.embed_model = embed_model
splitter = SemanticSplitterNodeParser(buffer_size=1, breakpoint_percentile_threshold=95, embed_model=embed_model)

def clean_text(text: str) -> str:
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

        # Initialize Qdrant vector store for this RAG instance
        self.qdrant_client = QdrantClient(url="http://localhost:6333")
        self.vector_store = QdrantVectorStore(
            client=self.qdrant_client,
            collection_name=f"paper_{self.rag_id}",
            enable_hybrid=True,
            batch_size=20,
        )

        # Load existing index if present
        self._load_existing_index()

    def _load_existing_index(self):
        try:
            self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store,
                                                                 persist_dir=self.storage_dir)
            self.index = load_index_from_storage(self.storage_context)
            self.documents_loaded = True
            print(f"Index loaded for user {self.rag_id}.")
        except FileNotFoundError:
            print(f"No existing index for user {self.rag_id}. A new index will be created.")
            self.documents_loaded = False
        except Exception as e:
            print(f"Error loading index for {self.rag_id}: {e}")
            self.documents_loaded = False

    def upload_documents(self, directory_path: str, update_global=True) -> bool:
        """
        Load documents from the given directory and update the index.
        If an index exists, new documents are appended; otherwise a new index is created.
        """
        try:
            documents = SimpleDirectoryReader(directory_path).load_data()
            nodes = splitter.get_nodes_from_documents(documents)
            final_chunks = [node.get_text() for node in nodes]
            final_docs = [Document(text=clean_text(chunk)) for chunk in final_chunks]

            # Append new nodes instead of recreating the index
            if self.documents_loaded:
                for doc in final_docs:
                    self.index.insert(doc)
                print(f"New documents appended to existing index for {self.rag_id}.")
            else:
                self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store)
                self.index = VectorStoreIndex.from_documents(final_docs, storage_context=self.storage_context)
                print(f"New index created for {self.rag_id}.")
            self.documents_loaded = True
            # Persist the updated index to disk
            self.storage_context.persist(persist_dir=self.storage_dir)
            return True
        except Exception as e:
            print(f"Error uploading documents for {self.rag_id}: {e}")
            return False


    def query(self, query_text: str, memory_buffer: ChatMemoryBuffer = None) -> str:
        """
        Query the knowledge base. If a memory buffer is provided, use it to maintain conversation context.
        For follow-up queries, the last interactions in memory_buffer (up to its token limit) are included.
        """
        try:
            if not self.documents_loaded:
                return "No documents uploaded yet."

            # Clean the input query text
            cleaned_query = clean_text(query_text)
            if memory_buffer:
                # Use chat engine with conversation memory for contextual query
                chat_engine = self.index.as_chat_engine(
                    llm=Settings.llm,
                    memory=memory_buffer,
                    chat_mode="condense_question"  # condense conversation + latest question for retrieval
                )
                response = chat_engine.chat(cleaned_query)
                # Convert response to string if it's an object (ChatResponse)
                answer_text = str(response) if response is not None else ""
            else:
                # Single-turn query (no memory) using the query engine
                query_engine = self.index.as_query_engine(
                    vector_store_query_mode="hybrid",
                    similarity_top_k=5,
                    alpha=0.75,
                    enable_bm25=True
                )
                answer_text = str(query_engine.query(cleaned_query))
            return answer_text if answer_text else "No relevant documents found."
        except Exception as e:
            return f"Error processing query: {e}"

#     def query(self, query_text: str, memory_buffer: ChatMemoryBuffer = None) -> str:
#         """
#         Query the knowledge base. If a memory buffer is provided, use it to maintain conversation context.
#         For follow-up queries, the last interactions in memory_buffer (up to its token limit) are included.
#         """
#         try:
#             if not self.documents_loaded:
#                 return "No documents uploaded yet."

#             # Clean the input query text
#             #cleaned_query = clean_text(query_text)
#             prompt = (
#                 "**Note:** Please provide the answer in a clear, pointwise format using bullet points or numbered lists.\n\n"
#                 f"Question: {clean_text(query_text)}"
# )

#             if memory_buffer:
#                 # Use chat engine with conversation memory for contextual query
#                 chat_engine = self.index.as_chat_engine(
#                     llm=Settings.llm,
#                     memory=memory_buffer,
#                     chat_mode="condense_question"  # condense conversation + latest question for retrieval
#                 )
#                 response = chat_engine.chat(prompt)
#                 # Convert response to string if it's an object (ChatResponse)
#                 answer_text = str(response) if response is not None else ""
#             else:
#                 # Single-turn query (no memory) using the query engine
#                 query_engine = self.index.as_query_engine(
#                     vector_store_query_mode="hybrid",
#                     similarity_top_k=10,
#                     alpha=0.75,
#                     enable_bm25=True
#                 )
#                 answer_text = str(query_engine.query(prompt))
#             return answer_text if answer_text else "No relevant documents found."
#         except Exception as e:
#             return f"Error processing query: {e}"



