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
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.core.node_parser import SentenceSplitter, SemanticSplitterNodeParser

# Initialize LLM and Embedding
llm = Ollama(model="llama3.1:8b", request_timeout=2400.0, generate_kwargs={"temperature": 0.0})
Settings.llm = llm
embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-m3")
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

from rich.markdown import Markdown
from rich.console import Console
from rich.text import Text

def format_custom_notice(text: str) -> str:
    """
    Formats the given text in a user-friendly way using rich Markdown and returns it as a string.
    
    Args:
        text (str): The text to be formatted.
        
    Returns:
        str: The formatted text as a string.
    """
    console = Console()
    md = Markdown(text)
    with console.capture() as capture:
        console.print(md)
    return capture.get()

import re

def check_personal_words(input_text):
    # Normalize input
    cleaned_input = re.sub(r'[^a-zA-Z\s]', '', input_text).lower().strip()
    
    phrases = [
        "who are you", "who made you", "who is your creater", "which model", "who create you",
        "who is your developers", "who build you", "what model", "who develop you", "who developed you",
        "who is your developer", "who design you", "name your developer", "name you model",
        "who make you", "who is your founder", "what is your name", "what is your nationality", "are you"
    ]

    return any(phrase in cleaned_input for phrase in phrases)
    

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

    def _direct_llm_query(self, query_text: str) -> str:
        prompt = f"""
        Please provide a helpful and informative response to the following query:

        Query: {query_text}

        Note: mention information in a Html tags with proper heading and highlight the important words.
        """
        try:
            response = llm.complete(prompt)
            return getattr(response, "text", str(response)) or "I'm unable to generate a response at the moment."
        except Exception as e:
            return f"Error processing direct query: {e}"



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

    

    def query(self, query_text: str) -> str:
        try:
            if check_personal_words(query_text):
                return "I am Dubai custom chatbot"
            if self.documents_loaded:
                response = str(self.index.as_query_engine(vector_store_query_mode="hybrid",
                similarity_top_k=10,
                alpha=0.75,
                enable_bm25=True).query(clean_text(query_text)))
                #return response 
                if "no mention" in response.lower() or "not aware" in response.lower() or "i'm unable to verify" in response.lower() or "cannot provide" in response.lower() or "couldn't find any mention" in response.lower() or "unable to determine " in response.lower() or "i'm not able to" in response.lower():
                    return self._direct_llm_query(query_text)
                return response
            return "No documents uploaded yet."
        except Exception as e:
            return f" Error processing query: {e}"


# import os
# import re
# import io
# import fitz  # pymupdf
# import numpy as np
# import cv2
# import pytesseract
# from PIL import Image
# from docx import Document as DocxDocument
# from llama_index.embeddings.huggingface import HuggingFaceEmbedding
# from llama_index.core import (
#     SimpleDirectoryReader, Settings, VectorStoreIndex, StorageContext, Document, load_index_from_storage
# )
# from llama_index.llms.ollama import Ollama
# from llama_index.vector_stores.qdrant import QdrantVectorStore
# from qdrant_client import QdrantClient
# from llama_index.core.node_parser import SemanticSplitterNodeParser
# from langdetect import detect

# # === Set Global Models ===
# llm = Ollama(model="llama3.1:8b", request_timeout=2400.0, generate_kwargs={"temperature": 0.0})
# Settings.llm = llm
# embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-m3")
# Settings.embed_model = embed_model
# splitter = SemanticSplitterNodeParser(buffer_size=1, breakpoint_percentile_threshold=95, embed_model=embed_model)

# # === File Type Detection ===
# def get_file_type(path):
#     ext = path.lower().split('.')[-1]
#     if ext in ['jpg', 'jpeg', 'png']:
#         return 'image'
#     elif ext == 'pdf':
#         return 'pdf'
#     elif ext == 'docx':
#         return 'docx'
#     return 'unknown'

# def check_personal_words(input_text):
#     # Normalize input
#     cleaned_input = re.sub(r'[^a-zA-Z\s]', '', input_text).lower().strip()
    
#     phrases = [
#         "who are you", "who made you", "who is your creater", "which model", "who create you",
#         "who is your developers", "who build you", "what model", "who develop you", "who developed you",
#         "who is your developer", "who design you", "name your developer", "name you model",
#         "who make you", "who is your founder", "what is your name", "what is your nationality", "are you"
#     ]

#     return any(phrase in cleaned_input for phrase in phrases)

# # === OCR Extraction Logic ===
# def extract_texts_from_image(pil_img):
#     image = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
#     gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
#     blur = cv2.GaussianBlur(gray, (5, 5), 0)
#     thresh = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#                                    cv2.THRESH_BINARY_INV, 31, 8)
#     processed = cv2.bitwise_not(thresh)

#     custom_config = r'--oem 3 --psm 6'
#     full_text = pytesseract.image_to_string(Image.fromarray(processed), lang='ara+eng', config=custom_config).strip()

#     arabic_lines, english_lines = [], []
#     for line in full_text.splitlines():
#         if not line.strip():
#             continue
#         try:
#             lang = detect(line)
#             if lang == 'ar':
#                 arabic_lines.append(line)
#             elif lang == 'en':
#                 english_lines.append(line)
#         except:
#             continue

#     arabic_text = '\n'.join(arabic_lines)
#     english_text = '\n'.join(english_lines)
#     return arabic_text + "\n" + english_text

# # === PDF/DOCX Image Extraction ===
# def extract_images_from_pdf(pdf_path):
#     doc = fitz.open(pdf_path)
#     image_list = []
#     for i in range(len(doc)):
#         pix = doc[i].get_pixmap(dpi=300)
#         img_data = pix.tobytes("png")
#         image_list.append(Image.open(io.BytesIO(img_data)))
#     return image_list

# def extract_images_from_docx(docx_path):
#     doc = DocxDocument(docx_path)
#     image_list = []
#     for rel in doc.part._rels:
#         rel_obj = doc.part._rels[rel]
#         if "image" in rel_obj.target_ref:
#             img_data = rel_obj.target_part.blob
#             image_list.append(Image.open(io.BytesIO(img_data)))
#     return image_list

# # === Clean Text ===
# def clean_text(text):
#     text = re.sub(r'[\/\\\(\)\{\}\[\]\-\:]', ' ', text)
#     return re.sub(r'\s+', ' ', text).strip()

# # === Processor Class ===
# class CustomsDocumentProcessor:
#     def __init__(self, rag_id, storage_dir="/home/ubuntu/vaishali-work-dir/hybrid_rag/data_new"):
#         self.rag_id = rag_id
#         self.storage_dir = os.path.join(storage_dir, rag_id)
#         os.makedirs(self.storage_dir, exist_ok=True)

#         self.qdrant_client = QdrantClient(url="http://localhost:6333")
#         self.vector_store = QdrantVectorStore(
#             client=self.qdrant_client,
#             collection_name=f"paper_{self.rag_id}",
#             enable_hybrid=True,
#             batch_size=20,
#         )

#         self.index = None
#         self.documents_loaded = False
#         self._load_existing_index()

#     def _load_existing_index(self):
#         try:
#             self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store,
#                                                            persist_dir=self.storage_dir)
#             self.index = load_index_from_storage(self.storage_context)
#             self.documents_loaded = True
#         except FileNotFoundError:
#             self.documents_loaded = False
#         except Exception as e:
#             print(f"❌ Error loading index for {self.rag_id}: {e}")
#             self.documents_loaded = False

#     def upload_documents(self, file_path: str) -> bool:
#         try:
#             file_type = get_file_type(file_path)
#             images = []
#             if file_type == 'image':
#                 images = [Image.open(file_path)]
#             elif file_type == 'pdf':
#                 images = extract_images_from_pdf(file_path)
#             elif file_type == 'docx':
#                 images = extract_images_from_docx(file_path)
#             else:
#                 print("❌ Unsupported file format.")
#                 return False

#             combined_text = ""
#             for img in images:
#                 combined_text += extract_texts_from_image(img) + "\n"

#             cleaned = clean_text(combined_text)
#             final_doc = Document(text=cleaned)

#             if self.documents_loaded:
#                 self.index.insert(final_doc)
#             else:
#                 self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store)
#                 self.index = VectorStoreIndex.from_documents([final_doc], storage_context=self.storage_context)
#             self.documents_loaded = True
#             self.storage_context.persist(persist_dir=self.storage_dir)
#             print("✅ OCR content indexed successfully.")
#             return True
#         except Exception as e:
#             print(f"❌ Failed to process and upload document: {e}")
#             return False


#     def _direct_llm_query(self, query_text: str) -> str:
#         prompt = f"""
#         Please provide a helpful and informative response to the following query:

#         Query: {query_text}

#         Note: mention information in a Html tags with proper heading and highlight the important words.
#         """
#         try:
#             response = llm.complete(prompt)
#             return getattr(response, "text", str(response)) or "I'm unable to generate a response at the moment."
#         except Exception as e:
#             return f"Error processing direct query: {e}"

#     # def query(self, query_text: str) -> str:
#     #     try:
#     #         if self.documents_loaded:
#     #             engine = self.index.as_query_engine(vector_store_query_mode="hybrid",
#     #                                                similarity_top_k=10,
#     #                                                alpha=0.75,
#     #                                                enable_bm25=True)
#     #             response = engine.query(clean_text(query_text))
#     #             result = str(response)
#     #             if any(keyword in result.lower() for keyword in ["no mention", "not aware", "unable to"]):
#     #                 return self._direct_llm_query(query_text)
#     #             return result
#     #         return "No documents uploaded yet."
#     #     except Exception as e:
#     #         return f"Error processing query: {e}"


#     def query(self, query_text: str) -> str:
#         try:
#             if check_personal_words(query_text):
#                 return "I am Dubai custom chatbot"
#             if self.documents_loaded:
#                 response = str(self.index.as_query_engine(vector_store_query_mode="hybrid",
#                 similarity_top_k=10,
#                 alpha=0.75,
#                 enable_bm25=True).query(clean_text(query_text)))
#                 #return response 
#                 if "no mention" in response.lower() or "not aware" in response.lower() or "I'm unable to verify that information" in response.lower():
#                     return self._direct_llm_query(query_text)
#                 return response
#             return "No documents uploaded yet."
#         except Exception as e:
#             return f" Error processing query: {e}"

#     def _direct_llm_query(self, query_text: str) -> str:
#         prompt = f"""
#         Please provide a helpful and informative response to the following query:

#         Query: {query_text}

#         Note: mention information in a Html tags with proper heading and highlight the important words.
#         """
#         try:
#             response = llm.complete(prompt)
#             return getattr(response, "text", str(response)) or "I'm unable to generate a response at the moment."
#         except Exception as e:
#             return f"Error processing direct query: {e}"
        

#######################oldcode##############        
# import os
# import re
# import io
# import cv2
# from langdetect import detect
# from docx import Document
# import numpy as np
# import fitz 
# from PIL import Image
# import aspose.words as aw  # 📌 For converting DOCX to PDF
# from pdf2image import convert_from_path  # 📌 Convert PDF pages to images
# import pytesseract 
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
# from llama_index.core.memory import ChatMemoryBuffer  # **Added for chat memory support**
# from qdrant_client import QdrantClient
# from llama_index.embeddings.ollama import OllamaEmbedding
# from llama_index.core.node_parser import SentenceSplitter, SemanticSplitterNodeParser
# import ollama

# # Initialize LLM and Embedding (global for use in index and similarity checks)
# llm = Ollama(model="llama3.1:8b", request_timeout=2400.0, generate_kwargs={"temperature": 0.0})
# Settings.llm = llm
# # embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-large-en-v1.5")
# embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-m3")
# Settings.embed_model = embed_model
# splitter = SemanticSplitterNodeParser(buffer_size=1, breakpoint_percentile_threshold=95, embed_model=embed_model)

# # 📑 Determine file type
# def get_file_type(path):
#     ext = path.lower().split('.')[-1]
#     if ext in ['jpg', 'jpeg', 'png']:
#         return 'image'
#     elif ext == 'pdf':
#         return 'pdf'
#     elif ext == 'docx':
#         return 'docx'
#     return 'unknown'

# # 📄 Extract images from PDF
# def extract_images_from_pdf(pdf_path):
#     doc = fitz.open(pdf_path)
#     image_list = []
#     for i in range(len(doc)):
#         pix = doc[i].get_pixmap(dpi=300)
#         img_data = pix.tobytes("png")
#         image_list.append(Image.open(io.BytesIO(img_data)))
#     return image_list

# # 📄 Extract images from DOCX
# def extract_images_from_docx(docx_path):
#     doc = Document(docx_path)
#     image_list = []
#     for rel in doc.part._rels:
#         rel_obj = doc.part._rels[rel]
#         if "image" in rel_obj.target_ref:
#             img_data = rel_obj.target_part.blob
#             image_list.append(Image.open(io.BytesIO(img_data)))
#     return image_list

# # 🧠 OCR Logic
# def extract_texts_from_image(pil_img):
#     image = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
#     gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
#     blur = cv2.GaussianBlur(gray, (5, 5), 0)
#     thresh = cv2.adaptiveThreshold(blur, 255,
#                                    cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#                                    cv2.THRESH_BINARY_INV, 31, 8)
#     processed = cv2.bitwise_not(thresh)

#     custom_config = r'--oem 3 --psm 6'
#     full_text = pytesseract.image_to_string(Image.fromarray(processed), lang='ara+eng', config=custom_config).strip()

#     arabic_lines, english_lines = [], []
#     for line in full_text.splitlines():
#         if not line.strip():
#             continue
#         try:
#             lang = detect(line)
#             if lang == 'ar':
#                 arabic_lines.append(line)
#             elif lang == 'en':
#                 english_lines.append(line)
#         except:
#             continue

#     arabic_text = clean_text('\n'.join(arabic_lines))
#     english_text = clean_text('\n'.join(english_lines))
#     total_chars = len([c for c in full_text if c.strip()])
#     h, w = processed.shape
#     density = total_chars / (h * w)
#     accuracy = min(round(density * 1_500_000, 2), 100.0)

#     return arabic_text, english_text, accuracy

# # 📌 Function to Process PDFs and Extract Cleaned Text
# def process_folder(folder_path):
#     import traceback
    
#     files = os.listdir(folder_path)
    
#     arabic_text_list = []
#     english_text_list = []

#     for file_name in files:
#         full_path = os.path.join(folder_path, file_name)

#         if not os.path.isfile(full_path):
#             continue

#         try:
#             file_type = get_file_type(full_path)
#             if file_type == 'unknown':
#                 # print(f"❌ Unsupported file format: {full_path}")
#                 continue

#             if file_type == 'image':
#                 images = [Image.open(full_path)]
#             elif file_type == 'pdf':
#                 images = extract_images_from_pdf(full_path)
#             elif file_type == 'docx':
#                 images = extract_images_from_docx(full_path)
#             else:
#                 continue  # Just in case

#             # print(f"\n📂 File: {os.path.basename(full_path)}")
#             for i, img in enumerate(images):
#                 # print(f"\n🖼️ Processing Image {i+1}...\n")
#                 arabic_text, english_text, accuracy = extract_texts_from_image(img)

#                 if arabic_text:
#                     arabic_text_list.append(arabic_text)
#                 if english_text:
#                     english_text_list.append(english_text)

#         except Exception as e:
#             print(f"⚠️ Error processing file {full_path}: {e}")
#             traceback.print_exc()

#     # 📌 Merge Arabic and English for embedding
#     combined_texts = arabic_text_list + english_text_list
#     documents = [Document(text=text) for text in combined_texts]

#     # 📌 Semantic chunking
#     nodes = splitter.get_nodes_from_documents(documents)
#     final_chunks = [node.get_text() for node in nodes]

#     # 📌 Return cleaned chunks as documents
#     return [Document(text=clean_text(chunk)) for chunk in final_chunks]





# def clean_text(text: str) -> str:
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

#         # Initialize Qdrant vector store for this RAG instance
#         self.qdrant_client = QdrantClient(url="http://localhost:6333")
#         self.vector_store = QdrantVectorStore(
#             client=self.qdrant_client,
#             collection_name=f"paper_{self.rag_id}",
#             enable_hybrid=True,
#             batch_size=20,
#         )

#         # Load existing index if present
#         self._load_existing_index()

#     def _load_existing_index(self):
#         try:
#             self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store,
#                                                                  persist_dir=self.storage_dir)
#             self.index = load_index_from_storage(self.storage_context)
#             self.documents_loaded = True
#             print(f"Index loaded for user {self.rag_id}.")
#         except FileNotFoundError:
#             print(f"No existing index for user {self.rag_id}. A new index will be created.")
#             self.documents_loaded = False
#         except Exception as e:
#             print(f"Error loading index for {self.rag_id}: {e}")
#             self.documents_loaded = False

#     def upload_documents(self, folder_path: str, update_global=True) -> bool:
#         try:
#             final_docs = process_folder(folder_path)       

#             # 📌 Append new nodes instead of recreating the index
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



#     def query(self, query_text: str, memory_buffer: ChatMemoryBuffer = None) -> str:
#         """
#         Query the knowledge base. If a memory buffer is provided, use it to maintain conversation context.
#         For follow-up queries, the last interactions in memory_buffer (up to its token limit) are included.
#         """
#         try:
#             if not self.documents_loaded:
#                 return "No documents uploaded yet."

#             # Clean the input query text
#             cleaned_query = clean_text(query_text)
#             if memory_buffer:
#                 # Use chat engine with conversation memory for contextual query
#                 chat_engine = self.index.as_chat_engine(
#                     llm=Settings.llm,
#                     memory=memory_buffer,
#                     chat_mode="condense_question"  # condense conversation + latest question for retrieval
#                 )
#                 response = chat_engine.chat(cleaned_query)
#                 # Convert response to string if it's an object (ChatResponse)
#                 answer_text = str(response) if response is not None else ""
#             else:
#                 # Single-turn query (no memory) using the query engine
#                 query_engine = self.index.as_query_engine(
#                     vector_store_query_mode="hybrid",
#                     similarity_top_k=5,
#                     alpha=0.75,
#                     enable_bm25=True
#                 )
#                 answer_text = str(query_engine.query(cleaned_query))
#             return answer_text if answer_text else "No relevant documents found."
#         except Exception as e:
#             return f"Error processing query: {e}"




