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
)
from llama_index.llms.ollama import Ollama
from llama_index.vector_stores.qdrant import QdrantVectorStore
from qdrant_client import QdrantClient
from llama_index.core.node_parser import SentenceSplitter, SemanticSplitterNodeParser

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
        self.chat_history = []  # New: track (question, answer) for interlinked queries

        # Initialize Qdrant
        self.qdrant_client = QdrantClient(url="http://localhost:6333")
        self.vector_store = QdrantVectorStore(
            client=self.qdrant_client,
            collection_name=f"paper_{self.rag_id}",
            enable_hybrid=True,
            batch_size=20,
        )

        # Load existing index
        self._load_existing_index()

    def _load_existing_index(self):
        try:
            self.storage_context = StorageContext.from_defaults(
                vector_store=self.vector_store,
                persist_dir=self.storage_dir
            )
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
        try:
            documents = SimpleDirectoryReader(directory_path).load_data()
            nodes = splitter.get_nodes_from_documents(documents)
            final_chunks = [node.get_text() for node in nodes]
            final_docs = [Document(text=clean_text(chunk)) for chunk in final_chunks]

            if self.documents_loaded:
                for doc in final_docs:
                    self.index.insert(doc)
                print(f"New documents appended to existing index for {self.rag_id}.")
            else:
                self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store)
                self.index = VectorStoreIndex.from_documents(final_docs, storage_context=self.storage_context)
                print(f"New index created for {self.rag_id}.")
            self.documents_loaded = True
            self.storage_context.persist(persist_dir=self.storage_dir)
            return True
        except Exception as e:
            print(f"Error uploading documents for {self.rag_id}: {e}")
            return False

    # def query(self, query_text: str) -> str:
    #     try:
    #         if self.documents_loaded:
    #             enhanced_prompt = (
    #                 "You are a customs document assistant. Always answer in a clear and concise "
    #                 "POINT-WISE format. Highlight important information using **bold text**.\n\n"
    #                 "Based ONLY on the uploaded documents, answer the following query:\n"
    #                 f"{clean_text(query_text)}"
    #             )

    #             response = str(
    #                 self.index.as_query_engine(
    #                     vector_store_query_mode="hybrid",
    #                     similarity_top_k=10,
    #                     alpha=0.75,
    #                     enable_bm25=True
    #                 ).query(enhanced_prompt)
    #             )

    #             return response if response else "No relevant documents found."
    #         return "No documents uploaded yet."
    #     except Exception as e:
    #         return f"Error processing query: {e}"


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
            return f" Error processing query: {e}"



    # def query(self, query_text: str) -> str:
    #     try:
    #         if not self.documents_loaded:
    #             return "No documents uploaded yet."

    #         # Build conversation context using the last 3 Q&A pairs
    #         history_context = ""
    #         for q, a in self.chat_history[-3:]:  # Customize the number based on token budget
    #             history_context += f"User: {q}\nBot: {a}\n"

    #         # Create contextual query
    #         contextual_query = f"{history_context}User: {query_text}\nBot:"

    #         # Perform the hybrid query
    #         response = self.index.as_query_engine(
    #             vector_store_query_mode="hybrid",
    #             similarity_top_k=10,
    #             alpha=0.75,
    #             enable_bm25=True
    #         ).query(clean_text(contextual_query))

    #         # Save current exchange
    #         self.chat_history.append((query_text, str(response)))

    #         return str(response) if response else "No relevant documents found."

    #     except Exception as e:
    #         return f"Error processing query: {e}"


# import os
# import re
# from llama_index.embeddings.huggingface import HuggingFaceEmbedding
# from llama_index.core import (
#     SimpleDirectoryReader,
#     Settings,
#     VectorStoreIndex,
#     StorageContext,
#     Document,
#     load_index_from_storage
# )
# from llama_index.llms.ollama import Ollama
# from llama_index.vector_stores.qdrant import QdrantVectorStore
# from qdrant_client import QdrantClient
# from llama_index.embeddings.ollama import OllamaEmbedding
# from llama_index.core.node_parser import SentenceSplitter, SemanticSplitterNodeParser

# # Initialize LLM and Embedding
# llm = Ollama(model="llama3.1:8b", request_timeout=2400.0, generate_kwargs={"temperature": 0.0})
# Settings.llm = llm
# embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-large-en-v1.5")
# Settings.embed_model = embed_model
# splitter = SemanticSplitterNodeParser(buffer_size=1, breakpoint_percentile_threshold=95, embed_model=embed_model)


# def get_final_query(prev_question: str, current_question: str) -> str:
#     """
#     Determines if the current question depends on the previous one.
#     If related, rewrites the question to make it self-contained.

#     Returns:
#         str: The final standalone query.
#     """
    
#     # Improved relation detection prompt
#     relation_prompt = f"""
#     You are an AI system that determines whether a follow-up question is contextually dependent on a previous one.

#     ### Instructions:
#     - A question is **related** if it requires information from the previous question to be understood.
#     - A question is **unrelated** if it is completely independent.

#     ### Examples:
#     1️⃣ Previous: "What are the import duties on cigarettes in Dubai?"
#        Current: "What about alcohol?"
#        ✅ Answer: "Yes" (because "What about alcohol?" lacks context)

#     2️⃣ Previous: "Who is the current President of the US?"
#        Current: "Where does he live?"
#        ✅ Answer: "Yes" (because "he" refers to the President)

#     3️⃣ Previous: "What is quantum computing?"
#        Current: "Who won the last FIFA World Cup?"
#        ❌ Answer: "No" (completely different topics)

#     ### Task:
#     Previous Question: "{prev_question}"
#     Current Question: "{current_question}"

#     📌 Answer **only** "Yes" or "No" and nothing else.
#     """

#     # Get response from LLM
#     response = llm.complete(relation_prompt)
#     response_text = response.text.strip().lower()  # Normalize response

#     # Check if the response indicates a dependency
#     if "yes" in response_text:
#         # Stronger rewriting prompt
#         rewrite_prompt = f"""
#         You are an AI assistant that rewrites follow-up questions to make them self-contained.

#         Previous Question: "{prev_question}"
#         Current Question: "{current_question}"

#         Rewrite the current question so that it includes necessary context and can be understood independently. 
#         Ensure the meaning stays the same.

#         Return only the rewritten question.
#         """

#         # Get the rewritten question from LLM
#         rewrite_response = llm.complete(rewrite_prompt)
#         merged_question = rewrite_response.text.strip()
#     else:
#         # Use the current question as-is if unrelated
#         merged_question = current_question

#     return merged_question



# def clean_text(text):
#     # Remove specified special characters and replace them with a space
#     cleaned_text = re.sub(r'[\/\\\(\)\{\}\[\]\-\:]', ' ', text)
    
#     # Replace multiple spaces/tabs/newlines with a single space
#     cleaned_text = re.sub(r'\s+', ' ', cleaned_text)  
    
#     # Remove leading and trailing spaces
#     cleaned_text = cleaned_text.strip()
    
#     return cleaned_text

# class CustomsDocumentProcessor:
#     def __init__(self, rag_id, storage_dir="/home/ubuntu/vaishali-work-dir/hybrid_rag/data_new"):
#         self.rag_id = rag_id
#         self.storage_dir = os.path.join(storage_dir, rag_id)
#         os.makedirs(self.storage_dir, exist_ok=True)

#         self.vector_store = None
#         self.index = None
#         self.documents_loaded = False
#         self.storage_context = None

#         # Initialize Qdrant
#         self.qdrant_client = QdrantClient(url="http://localhost:6333") 
#         self.vector_store = QdrantVectorStore(
#             client=self.qdrant_client,
#             collection_name=f"paper_{self.rag_id}",
#             enable_hybrid=True,
#             batch_size=20,
#         )

#         # Load existing index
#         self._load_existing_index()

#     def _load_existing_index(self):
#         try:
#             self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store,
#                                                            persist_dir=self.storage_dir)
#             self.index = load_index_from_storage(self.storage_context)
            
#             self.documents_loaded = True
#             print(f"Index loaded for user {self.rag_id}.")
#         except FileNotFoundError:
#             print(f"No existing index for user {self.rag_id}. A new index will be created.")
#             self.documents_loaded = False
#         except Exception as e:
#             print(f"Error loading index for {self.rag_id}: {e}")
#             self.documents_loaded = False

#     def upload_documents(self, directory_path: str, update_global=True) -> bool:
#         try:
#             documents = SimpleDirectoryReader(directory_path).load_data()
#             nodes = splitter.get_nodes_from_documents(documents)
#             final_chunks = [node.get_text() for node in nodes]
#             final_docs = [Document(text=clean_text(chunk)) for chunk in final_chunks]

#             # Append new nodes instead of recreating the index
#             if self.documents_loaded:
#                 for i in range(0, len(final_docs)):
#                     self.index.insert(final_docs[i])
#                 print(f"New documents appended to existing index for {self.rag_id}.")
#             else:
#                 self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store)
#                 self.index = VectorStoreIndex.from_documents(final_docs, storage_context=self.storage_context)
#                 print(f"New index created for {self.rag_id}.")
#             self.documents_loaded = True
#             self.storage_context.persist(persist_dir=self.storage_dir)

#             return True
#         except Exception as e:
#             print(f"Error uploading documents for {self.rag_id}: {e}")
#             return False

#     def query(self, query_text: str) -> str:
#         try:
#             if self.documents_loaded:
#                 response = str(self.index.as_query_engine(vector_store_query_mode="hybrid",
#                 similarity_top_k=10,
#                 alpha=0.75,
#                 enable_bm25=True).query(clean_text(query_text)))
#                 return response if response else "No relevant documents found."
#             return "No documents uploaded yet."
#         except Exception as e:
#             return f" Error processing query: {e}"



# import os
# import re
# from llama_index.embeddings.huggingface import HuggingFaceEmbedding
# from llama_index.core import (
#     SimpleDirectoryReader,
#     Settings,
#     VectorStoreIndex,
#     StorageContext,
#     Document,
#     load_index_from_storage
# )
# from llama_index.llms.ollama import Ollama
# from llama_index.vector_stores.qdrant import QdrantVectorStore
# from qdrant_client import QdrantClient
# from llama_index.embeddings.ollama import OllamaEmbedding
# from llama_index.core.node_parser import SentenceSplitter, SemanticSplitterNodeParser

# # Initialize LLM and Embedding
# llm = Ollama(model="llama3.1:8b", request_timeout=2400.0, generate_kwargs={"temperature": 0.0})
# Settings.llm = llm
# embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-large-en-v1.5")
# Settings.embed_model = embed_model
# splitter = SemanticSplitterNodeParser(buffer_size=1, breakpoint_percentile_threshold=95, embed_model=embed_model)

# def clean_text(text):
#     # Remove specified special characters and replace them with a space
#     cleaned_text = re.sub(r'[\/\\\(\)\{\}\[\]\-\:]', ' ', text)
    
#     # Replace multiple spaces/tabs/newlines with a single space
#     cleaned_text = re.sub(r'\s+', ' ', cleaned_text)  
    
#     # Remove leading and trailing spaces
#     cleaned_text = cleaned_text.strip()
    
#     return cleaned_text

# class CustomsDocumentProcessor:
#     def __init__(self, rag_id, storage_dir="/home/ubuntu/vaishali-work-dir/hybrid_rag/data_new", buffer_size=3):
#         self.rag_id = rag_id
#         self.storage_dir = os.path.join(storage_dir, rag_id)
#         os.makedirs(self.storage_dir, exist_ok=True)

#         self.vector_store = None
#         self.index = None
#         self.documents_loaded = False
#         self.storage_context = None
#         self.buffer_size = buffer_size
#         self.query_buffer = []  # Buffer to store previous interactions

#         # Initialize Qdrant
#         self.qdrant_client = QdrantClient(url="http://localhost:6333") 
#         self.vector_store = QdrantVectorStore(
#             client=self.qdrant_client,
#             collection_name=f"paper_{self.rag_id}",
#             enable_hybrid=True,
#             batch_size=20,
#         )

#         # Load existing index
#         self._load_existing_index()

#     def _load_existing_index(self):
#         try:
#             self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store,
#                                                            persist_dir=self.storage_dir)
#             self.index = load_index_from_storage(self.storage_context)
            
#             self.documents_loaded = True
#             print(f"Index loaded for user {self.rag_id}.")
#         except FileNotFoundError:
#             print(f"No existing index for user {self.rag_id}. A new index will be created.")
#             self.documents_loaded = False
#         except Exception as e:
#             print(f"Error loading index for {self.rag_id}: {e}")
#             self.documents_loaded = False

#     def _update_buffer(self, user_query, model_response):
#         """Maintains a rolling buffer of past queries and responses."""
#         if len(self.query_buffer) >= self.buffer_size:
#             self.query_buffer.pop(0)  # Remove oldest interaction
#         self.query_buffer.append({"query": user_query, "response": model_response})

#     def _get_buffered_query(self, current_query):
#         """Formats the current query to include past interactions for better context."""
#         context = "\n".join([f"User: {q['query']}\nBot: {q['response']}" for q in self.query_buffer])
#         return f"Context:\n{context}\nUser: {current_query}" if context else current_query

#     def upload_documents(self, directory_path: str, update_global=True) -> bool:
#         try:
#             documents = SimpleDirectoryReader(directory_path).load_data()
#             nodes = splitter.get_nodes_from_documents(documents)
#             final_chunks = [node.get_text() for node in nodes]
#             final_docs = [Document(text=clean_text(chunk)) for chunk in final_chunks]

#             # Append new nodes instead of recreating the index
#             if self.documents_loaded:
#                 for i in range(0, len(final_docs)):
#                     self.index.insert(final_docs[i])
#                 print(f"New documents appended to existing index for {self.rag_id}.")
#             else:
#                 self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store)
#                 self.index = VectorStoreIndex.from_documents(final_docs, storage_context=self.storage_context)
#                 print(f"New index created for {self.rag_id}.")
#             self.documents_loaded = True
#             self.storage_context.persist(persist_dir=self.storage_dir)

#             return True
#         except Exception as e:
#             print(f"Error uploading documents for {self.rag_id}: {e}")
#             return False

#     def query(self, query_text: str) -> str:
#         try:
#             if self.documents_loaded:
#                 # Format query with conversation history
#                 buffered_query = self._get_buffered_query(query_text)

#                 response = str(self.index.as_query_engine(
#                     vector_store_query_mode="hybrid",
#                     similarity_top_k=10,
#                     alpha=0.75,
#                     enable_bm25=True
#                 ).query(clean_text(buffered_query)))

#                 # Update buffer with new interaction
#                 self._update_buffer(query_text, response)

#                 return response if response else "No relevant documents found."
#             return "No documents uploaded yet."
#         except Exception as e:
#             return f"Error processing query: {e}"
