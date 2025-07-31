############################# code with user based interlink que
import os
import re
import pytesseract
from PIL import Image
import cv2
import numpy as np
import fitz  # from pymupdf
import io
import shutil
from rich.markdown import Markdown
from rich.console import Console
from rich.text import Text
import pdfplumber

# ✅ Language detection and translation imports
from langdetect import detect
from deep_translator import GoogleTranslator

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
from llama_index.core.memory import ChatMemoryBuffer
from llama_index.core.chat_engine import CondensePlusContextChatEngine
from llama_index.core.llms import ChatMessage, MessageRole

# ✅ Initialize LLM and Embedding
llm = Ollama(model="llama3.1:8b", request_timeout=2400.0, generate_kwargs={"temperature": 0.0})
Settings.llm = llm
embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-m3")
Settings.embed_model = embed_model
splitter = SemanticSplitterNodeParser(buffer_size=1, breakpoint_percentile_threshold=95, embed_model=embed_model)

# ✅ Utility functions
def clean_text(text):
    cleaned_text = re.sub(r'[\/\\\(\)\{\}\[\]\-\:]', ' ', text)
    cleaned_text = re.sub(r'\s+', ' ', cleaned_text)
    return cleaned_text.strip()

def clean_table_text(value):
    if value is None:
        return ""
    if isinstance(value, str):
        return re.sub(r'\s+', ' ', value.replace('\n', ' ')).strip()
    return str(value)

def fix_bidi_number(text):
    if text:
        parts = text.split()
        if all(part.isdigit() for part in parts):
            return ' '.join(reversed(parts))
    return text

def sanitize_output(text: str) -> str:
    replacements = [
        r"\bmeta\s*ai\b", r"\bmeta\b", r"\bfacebook\b",
        r"\bollama\b", r"\bllama\s*\d*[bB]?\b", r"\bllama\b", r"\bllm\b"
    ]
    for pattern in replacements:
        text = re.sub(pattern, "Dubai Customs", text, flags=re.IGNORECASE)

    # Normalize casing for brand name
    text = re.sub(r"\bDubai\s+customs\b", "Dubai Customs", text, flags=re.IGNORECASE)
    return text

def format_custom_notice(text: str) -> str:
    console = Console()
    md = Markdown(text)
    with console.capture() as capture:
        console.print(md)
    return capture.get()

def check_personal_words(input_text):
    cleaned_input = re.sub(r'[^a-zA-Z\s]', '', input_text).lower().strip()
    phrases = [
        "who are you","hello","meta","llama","facebook","instagram", "who made you", "who is your creater", "which model", "who create you",
        "who is your developers", "who build you", "what model", "who develop you", "who developed you",
        "who is your developer", "who design you", "name your developer", "name you model",
        "who make you", "who is your founder", "what is your name", "what is your nationality"
    ]
    return any(phrase in cleaned_input for phrase in phrases)

def copy_directory_contents(src_dir, base_dst_dir):
    dir_name = os.path.basename(os.path.normpath(src_dir))
    dst_dir = os.path.join(base_dst_dir, dir_name)
    os.makedirs(dst_dir, exist_ok=True)
    for filename in os.listdir(src_dir):
        full_file_name = os.path.join(src_dir, filename)
        if os.path.isfile(full_file_name):
            shutil.copy2(full_file_name, dst_dir)
    return dst_dir

def process_all_files(directory_path):
    if not os.path.isdir(directory_path):
        print("❌ Invalid directory path.")
        return
    for filename in os.listdir(directory_path):
        file_path = os.path.join(directory_path, filename)
        if not os.path.isfile(file_path):
            continue
        ext = filename.lower().split('.')[-1]
        file_type = 'image' if ext in ['jpg', 'jpeg', 'png'] else 'pdf' if ext == 'pdf' else 'unknown'
        if file_type == 'unknown':
            continue
        images = []
        if file_type == 'image':
            images = [Image.open(file_path)]
        elif file_type == 'pdf':
            new_tables = []
            new_texts = []

            with pdfplumber.open(file_path) as pdf:
                for page_num, page in enumerate(pdf.pages, start=1):
                    text = page.extract_text()
                    if text and text.strip():
                        cleaned_text = re.sub(r'\s+', ' ', text.replace('\n', ' ')).strip()
                        new_texts.append(cleaned_text)

                    tables = page.extract_tables()
                    if tables:
                        for table in tables:
                            temp_table = [
                                row for row in table
                                if not (row.count(None) >= len(row) - 1 or row.count("") >= len(row) - 1)
                            ]
                            if temp_table:
                                new_tables.append(temp_table)

            doc = fitz.open(file_path)
            for i in range(len(doc)):
                pix = doc[i].get_pixmap(dpi=300)
                img_data = pix.tobytes("png")
                images.append(Image.open(io.BytesIO(img_data)))
        base_name = os.path.splitext(os.path.basename(file_path))[0]
        output_txt_path = os.path.join(directory_path, f"{base_name}.txt")
        with open(output_txt_path, "w", encoding="utf-8") as txt_file:
            txt_file.write(f"Text extracted from: {base_name}\n\n")
            for i, pil_img in enumerate(images):
                print(f"\n🖼️ Processing Image {i+1} from file: {filename}...\n")
                image = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
                gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
                blur = cv2.GaussianBlur(gray, (5, 5), 0)
                thresh = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                               cv2.THRESH_BINARY_INV, 31, 8)
                processed = cv2.bitwise_not(thresh)
                custom_config = r'--oem 3 --psm 6'
                full_text = pytesseract.image_to_string(Image.fromarray(processed), lang='ara+eng', config=custom_config).strip()
                arabic_lines, english_lines = [], []
                for line in full_text.splitlines():
                    if not line.strip():
                        continue
                    try:
                        lang = detect(line)
                        if lang == 'ar':
                            arabic_lines.append(line)
                        elif lang == 'en':
                            english_lines.append(line)
                    except:
                        continue
                arabic_text = '\n'.join(arabic_lines)
                english_text = '\n'.join(english_lines)
                total_chars = len([c for c in full_text if c.strip()])
                h, w = processed.shape
                density = total_chars / (h * w)
                accuracy = min(round(density * 1_500_000, 2), 100.0)
                txt_file.write(f"--- Image {i+1} ---\n")
                txt_file.write(arabic_text + "\n\n")
                txt_file.write(english_text + "\n\n")

                for i, data in enumerate(new_tables):
                    # Clean table
                    cleaned_table = [[clean_table_text(cell) for cell in row] for row in data]

                    headers = cleaned_table[0]
                    rows = cleaned_table[1:]

                    # Create a formatted text table string
                    table_text = f"--- Table {i+1} ---\n"
                    table_text += ' | '.join(headers) + '\n'
                    table_text += '-' * (len(table_text)) + '\n'
                    for row in rows:
                        table_text += ' | '.join(row) + '\n'
                    txt_file.write(table_text + "\n\n")

# ✅ Main Class
class CustomsDocumentProcessor:
    def __init__(self, rag_id, storage_dir="/home/ubuntu/vaishali-work-dir/hybrid_rag/data_new", use_disk_storage=True):
        self.rag_id = rag_id
        self.storage_dir = os.path.join(storage_dir, rag_id)
        os.makedirs(self.storage_dir, exist_ok=True)
        self.vector_store = None
        self.index = None
        self.documents_loaded = False
        self.storage_context = None
        self.qdrant_client = QdrantClient(url="http://localhost:6333")
        self.vector_store = QdrantVectorStore(
            client=self.qdrant_client,
            collection_name=f"paper_{self.rag_id}",
            enable_hybrid=True,
            batch_size=20,
        )
        self.user_memories = {}  # Per-user chat history
        self.use_disk_storage = use_disk_storage
        self._load_existing_index()

    def _get_user_chat_engine(self, session_id):
        if session_id not in self.user_memories:
            self.user_memories[session_id] = ChatMemoryBuffer.from_defaults(token_limit=1500)
        return CondensePlusContextChatEngine.from_defaults(
            retriever=self.index.as_retriever(),
            llm=llm,
            memory=self.user_memories[session_id]
        )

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

    def _direct_llm_query(self, query_text: str) -> str:
        try:
            query_lang = detect(query_text)
            lang_instruction = "Respond strictly in Arabic." if query_lang == "ar" else "Respond strictly in English."

            system_prompt = (
                f"You are an official AI assistant for **Dubai Customs**.\n"
                f"- Do NOT mention Meta, Facebook, LLaMA, Ollama, or any other third-party AI brand.\n"
                f"- If asked about your creator or model, respond as: 'I'm developed by Dubai Customs'.\n"
                f"- Stay in character always as a government AI assistant.\n"
                f"- {lang_instruction}"
            )

            messages = [
                ChatMessage(role=MessageRole.SYSTEM, content=system_prompt),
                ChatMessage(role=MessageRole.USER, content=query_text)
            ]

            response = llm.chat(messages)
            output_text = getattr(response, "message", str(response)) or "I'm unable to generate a response at the moment."

            return sanitize_output(output_text)

        except Exception as e:
            return f"Error processing direct query: {e}"

    def upload_documents(self, directory_path: str, update_global=True) -> bool:
        try:
            base_destination = "/home/ubuntu/vaishali-work-dir/user_1"
            copied_directory = copy_directory_contents(directory_path, base_destination)
            process_all_files(copied_directory)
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

    def query(self, query_text: str, user_id=None, session_id=None) -> dict:
        try:
            if check_personal_words(query_text):
                return {"response": "Hi, I am Dubai Customs chatbot."}

            cleaned_input = clean_text(query_text)
            query_language = detect(query_text)
            print(f"✅ Detected user query language: {query_language}")

            if self.documents_loaded:
                chat_engine = self._get_user_chat_engine(session_id or user_id or "default")
                response = chat_engine.chat(cleaned_input)
                answer = str(response.response).strip()

                print(f"🤖 Raw RAG Answer: {answer}")

                vague_phrases = [
                    "not aware", "no mention", "i'm unable to verify", "cannot provide",
                    "couldn't find any mention", "unable to determine", "i'm not able to",
                    "no relevant information", "i do not have information", "i don't have any details"
                ]

                if any(phrase in answer.lower() for phrase in vague_phrases) or len(answer) < 50:
                    print("⚠️ Vague or short answer detected, falling back to direct LLM query...")
                    llm_response = self._direct_llm_query(query_text)
                else:
                    llm_response = answer

                try:
                    answer_lang = detect(llm_response)
                    print(f"✅ Detected bot answer language: {answer_lang}")
                except Exception:
                    answer_lang = None

                if (query_language == "ar" and answer_lang != "ar") or (query_language == "en" and answer_lang != "en"):
                    print(f"🔁 Translating bot answer to {query_language}...")
                    target_lang = "ar" if query_language == "ar" else "en"
                    try:
                        llm_response = GoogleTranslator(source='auto', target=target_lang).translate(llm_response)
                    except Exception as e:
                        print(f"⚠️ Translation failed: {e}")
                        pass

                if self.rag_id == "RiskEngine":
                    risk_level = self.assess_risk(llm_response)
                    risk_factors = self.identify_risk_factors(llm_response)
                    suggested_actions = self.suggest_actions(risk_level, risk_factors)

                    return {
                        "declaration_details": json.loads(query_text),
                        "risk_assessment": {
                            "risk_level": risk_level,
                            "risk_factors": risk_factors
                        },
                        "suggested_actions": suggested_actions,
                        "response": sanitize_output(llm_response)
                    }

                return {"response": sanitize_output(llm_response)}

            return {"response": "⚠️ No documents uploaded yet."}

        except Exception as e:
            return {"response": f"❌ Error processing query: {e}"}

    def assess_risk(self, response):
        risk_keywords = ["high risk", "suspicious", "fraudulent"]
        if any(keyword in response.lower() for keyword in risk_keywords):
            return "High"
        else:
            return "Low"

    def identify_risk_factors(self, response):
        risk_factors = []
        if "suspicious" in response.lower():
            risk_factors.append("Suspicious activity detected")
        if "fraudulent" in response.lower():
            risk_factors.append("Fraudulent activity detected")
        return risk_factors

    def suggest_actions(self, risk_level, risk_factors):
        suggested_actions = []
        if risk_level == "High":
            suggested_actions.append("Verify declaration details")
            suggested_actions.append("Investigate suspicious activity")
        return suggested_actions

###################################3old code 2
# import os
# import re
# import pytesseract
# from PIL import Image
# import cv2
# import numpy as np
# import fitz  # from pymupdf
# import io
# import shutil
# from rich.markdown import Markdown
# from rich.console import Console
# from rich.text import Text

# # ✅ Language detection and translation imports
# from langdetect import detect
# from deep_translator import GoogleTranslator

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
# from llama_index.core.memory import ChatMemoryBuffer
# from llama_index.core.chat_engine import CondensePlusContextChatEngine

# # Initialize LLM and Embedding
# llm = Ollama(model="llama3.1:8b", request_timeout=2400.0, generate_kwargs={"temperature": 0.0})
# Settings.llm = llm
# embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-m3")
# Settings.embed_model = embed_model
# splitter = SemanticSplitterNodeParser(buffer_size=1, breakpoint_percentile_threshold=95, embed_model=embed_model)

# def clean_text(text):
#     cleaned_text = re.sub(r'[\/\\\(\)\{\}\[\]\-\:]', ' ', text)
#     cleaned_text = re.sub(r'\s+', ' ', cleaned_text)
#     return cleaned_text.strip()

# def format_custom_notice(text: str) -> str:
#     console = Console()
#     md = Markdown(text)
#     with console.capture() as capture:
#         console.print(md)
#     return capture.get()

# def check_personal_words(input_text):
#     cleaned_input = re.sub(r'[^a-zA-Z\s]', '', input_text).lower().strip()
#     phrases = [
#         "who are you","hello", "who made you", "who is your creater", "which model", "who create you",
#         "who is your developers", "who build you", "what model", "who develop you", "who developed you",
#         "who is your developer", "who design you", "name your developer", "name you model",
#         "who make you", "who is your founder", "what is your name", "what is your nationality"
#     ]
#     return any(phrase in cleaned_input for phrase in phrases)

# def copy_directory_contents(src_dir, base_dst_dir):
#     dir_name = os.path.basename(os.path.normpath(src_dir))
#     dst_dir = os.path.join(base_dst_dir, dir_name)
#     os.makedirs(dst_dir, exist_ok=True)
#     for filename in os.listdir(src_dir):
#         full_file_name = os.path.join(src_dir, filename)
#         if os.path.isfile(full_file_name):
#             shutil.copy2(full_file_name, dst_dir)
#     return dst_dir

# def process_all_files(directory_path):
#     if not os.path.isdir(directory_path):
#         print("❌ Invalid directory path.")
#         return
#     for filename in os.listdir(directory_path):
#         file_path = os.path.join(directory_path, filename)
#         if not os.path.isfile(file_path):
#             continue
#         ext = filename.lower().split('.')[-1]
#         file_type = 'image' if ext in ['jpg', 'jpeg', 'png'] else 'pdf' if ext == 'pdf' else 'unknown'
#         if file_type == 'unknown':
#             continue
#         images = []
#         if file_type == 'image':
#             images = [Image.open(file_path)]
#         elif file_type == 'pdf':
#             doc = fitz.open(file_path)
#             for i in range(len(doc)):
#                 pix = doc[i].get_pixmap(dpi=300)
#                 img_data = pix.tobytes("png")
#                 images.append(Image.open(io.BytesIO(img_data)))
#         base_name = os.path.splitext(os.path.basename(file_path))[0]
#         output_txt_path = os.path.join(directory_path, f"{base_name}.txt")
#         with open(output_txt_path, "w", encoding="utf-8") as txt_file:
#             txt_file.write(f"Text extracted from: {base_name}\n\n")
#             for i, pil_img in enumerate(images):
#                 print(f"\n🖼️ Processing Image {i+1} from file: {filename}...\n")
#                 image = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
#                 gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
#                 blur = cv2.GaussianBlur(gray, (5, 5), 0)
#                 thresh = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#                                                cv2.THRESH_BINARY_INV, 31, 8)
#                 processed = cv2.bitwise_not(thresh)
#                 custom_config = r'--oem 3 --psm 6'
#                 full_text = pytesseract.image_to_string(Image.fromarray(processed), lang='ara+eng', config=custom_config).strip()
#                 arabic_lines, english_lines = [], []
#                 for line in full_text.splitlines():
#                     if not line.strip():
#                         continue
#                     try:
#                         lang = detect(line)
#                         if lang == 'ar':
#                             arabic_lines.append(line)
#                         elif lang == 'en':
#                             english_lines.append(line)
#                     except:
#                         continue
#                 arabic_text = '\n'.join(arabic_lines)
#                 english_text = '\n'.join(english_lines)
#                 total_chars = len([c for c in full_text if c.strip()])
#                 h, w = processed.shape
#                 density = total_chars / (h * w)
#                 accuracy = min(round(density * 1_500_000, 2), 100.0)
#                 txt_file.write(f"--- Image {i+1} ---\n")
#                 txt_file.write(arabic_text + "\n\n")
#                 txt_file.write(english_text + "\n\n")

# class CustomsDocumentProcessor:
#     def __init__(self, rag_id, storage_dir="/home/ubuntu/vaishali-work-dir/hybrid_rag/data_new"):
#         self.rag_id = rag_id
#         self.storage_dir = os.path.join(storage_dir, rag_id)
#         os.makedirs(self.storage_dir, exist_ok=True)
#         self.vector_store = None
#         self.index = None
#         self.documents_loaded = False
#         self.storage_context = None
#         self.qdrant_client = QdrantClient(url="http://localhost:6333")
#         self.vector_store = QdrantVectorStore(
#             client=self.qdrant_client,
#             collection_name=f"paper_{self.rag_id}",
#             enable_hybrid=True,
#             batch_size=20,
#         )
#         self.memory = ChatMemoryBuffer.from_defaults(token_limit=1500)
#         self.chat_engine = None
#         self._load_existing_index()

#     def _load_existing_index(self):
#         try:
#             self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store,
#                                                            persist_dir=self.storage_dir)
#             self.index = load_index_from_storage(self.storage_context)
#             self.chat_engine = CondensePlusContextChatEngine.from_defaults(
#                 retriever=self.index.as_retriever(),
#                 llm=llm,
#                 memory=self.memory
#             )
#             self.documents_loaded = True
#             print(f"Index loaded for user {self.rag_id}.")
#         except FileNotFoundError:
#             print(f"No existing index for user {self.rag_id}. A new index will be created.")
#             self.documents_loaded = False
#         except Exception as e:
#             print(f"Error loading index for {self.rag_id}: {e}")
#             self.documents_loaded = False

#     # def _direct_llm_query(self, query_text: str) -> str:
#     #     prompt = f"""
#     #     Please provide a helpful and informative response to the following query:

#     #     Query: {query_text}

#     #     Note: Format your response properly in HTML headings and bold important words.
#     #     """
#     #     try:
#     #         response = llm.complete(prompt)
#     #         return getattr(response, "text", str(response)) or "I'm unable to generate a response at the moment."
#     #     except Exception as e:
#     #         return f"Error processing direct query: {e}"


#     def _direct_llm_query(self, query_text: str) -> str:
#         try:
#             query_lang = detect(query_text)
#             if query_lang == "ar":
#                 lang_instruction = "Answer strictly in Arabic."
#             else:
#                 lang_instruction = "Answer strictly in English."

#             prompt = f"""
#             {lang_instruction}

#             Please provide a helpful and informative response to the following query:

#             Query: {query_text}

#             Note: Format your response properly in HTML headings and bold important words.
#             """

#             response = llm.complete(prompt)
#             return getattr(response, "text", str(response)) or "I'm unable to generate a response at the moment."
#         except Exception as e:
#             return f"Error processing direct query: {e}"


#     def upload_documents(self, directory_path: str, update_global=True) -> bool:
#         try:
#             base_destination = "/home/ubuntu/vaishali-work-dir/user_1"
#             copied_directory = copy_directory_contents(directory_path, base_destination)
#             process_all_files(copied_directory)
#             documents = SimpleDirectoryReader(directory_path).load_data()
#             nodes = splitter.get_nodes_from_documents(documents)
#             final_chunks = [node.get_text() for node in nodes]
#             final_docs = [Document(text=clean_text(chunk)) for chunk in final_chunks]

#             if self.documents_loaded:
#                 for doc in final_docs:
#                     self.index.insert(doc)
#                 print(f"New documents appended to existing index for {self.rag_id}.")
#             else:
#                 self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store)
#                 self.index = VectorStoreIndex.from_documents(final_docs, storage_context=self.storage_context)
#                 self.chat_engine = CondensePlusContextChatEngine.from_defaults(
#                     retriever=self.index.as_retriever(),
#                     llm=llm,
#                     memory=self.memory
#                 )
#                 print(f"New index created for {self.rag_id}.")
#             self.documents_loaded = True
#             self.storage_context.persist(persist_dir=self.storage_dir)
#             return True
#         except Exception as e:
#             print(f"Error uploading documents for {self.rag_id}: {e}")
#             return False

   
#     def query(self, query_text: str) -> str:
#         try:
#             if check_personal_words(query_text):
#                 return "Hi, I am Dubai custom chatbot."

#             cleaned_input = clean_text(query_text)
#             query_language = detect(query_text)
#             print(f"✅ Detected user query language: {query_language}")

#             if self.documents_loaded and self.chat_engine:
#                 # Get RAG response using memory-enabled engine
#                 response = self.chat_engine.chat(cleaned_input)
#                 answer = str(response.response).strip()

#                 print(f"🤖 Raw RAG Answer: {answer}")

#                 vague_phrases = [
#                     "not aware", "no mention", "i'm unable to verify", "cannot provide",
#                     "couldn't find any mention", "unable to determine", "i'm not able to",
#                     "no relevant information", "i do not have information", "i don't have any details"
#                 ]

#                 # Fallback to direct LLM if vague or too short
#                 if any(phrase in answer.lower() for phrase in vague_phrases) or len(answer) < 50:
#                     print("⚠️ Vague or short answer detected, falling back to direct LLM query...")
#                     llm_response = self._direct_llm_query(query_text)
#                 else:
#                     llm_response = answer

#                 # Detect final answer language
#                 try:
#                     answer_lang = detect(llm_response)
#                     print(f"✅ Detected bot answer language: {answer_lang}")
#                 except Exception:
#                     answer_lang = None

#                 # Translate if needed
#                 if (query_language == "ar" and answer_lang != "ar") or (query_language == "en" and answer_lang != "en"):
#                     print(f"🔁 Translating bot answer to {query_language}...")
#                     target_lang = "ar" if query_language == "ar" else "en"
#                     try:
#                         llm_response = GoogleTranslator(source='auto', target=target_lang).translate(llm_response)
#                     except Exception as e:
#                         print(f"⚠️ Translation failed: {e}")
#                         pass

#                 return llm_response

#             return "⚠️ No documents uploaded yet."

#         except Exception as e:
#             return f"❌ Error processing query: {e}"



#########################################################################################old code 1
# import os
# import re
# import pytesseract
# from PIL import Image
# import cv2
# import numpy as np
# from langdetect import detect
# import fitz  # from pymupdf
# import io
# import shutil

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

# # ✅ Memory imports
# from llama_index.core.memory import ChatMemoryBuffer
# from llama_index.core.chat_engine import CondensePlusContextChatEngine

# # Initialize LLM and Embedding
# llm = Ollama(model="llama3.1:8b", request_timeout=2400.0, generate_kwargs={"temperature": 0.0})
# Settings.llm = llm
# embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-m3")
# Settings.embed_model = embed_model
# splitter = SemanticSplitterNodeParser(buffer_size=1, breakpoint_percentile_threshold=95, embed_model=embed_model)

# def clean_text(text):
#     cleaned_text = re.sub(r'[\/\\\(\)\{\}\[\]\-\:]', ' ', text)
#     cleaned_text = re.sub(r'\s+', ' ', cleaned_text)
#     return cleaned_text.strip()

# from rich.markdown import Markdown
# from rich.console import Console
# from rich.text import Text

# def format_custom_notice(text: str) -> str:
#     console = Console()
#     md = Markdown(text)
#     with console.capture() as capture:
#         console.print(md)
#     return capture.get()

# def check_personal_words(input_text):
#     cleaned_input = re.sub(r'[^a-zA-Z\s]', '', input_text).lower().strip()
#     phrases = [
#         "who are you","hello", "who made you", "who is your creater", "which model", "who create you",
#         "who is your developers", "who build you", "what model", "who develop you", "who developed you",
#         "who is your developer", "who design you", "name your developer", "name you model",
#         "who make you", "who is your founder", "what is your name", "what is your nationality"
#     ]
#     return any(phrase in cleaned_input for phrase in phrases)

# def copy_directory_contents(src_dir, base_dst_dir):
#     dir_name = os.path.basename(os.path.normpath(src_dir))
#     dst_dir = os.path.join(base_dst_dir, dir_name)
#     os.makedirs(dst_dir, exist_ok=True)
#     for filename in os.listdir(src_dir):
#         full_file_name = os.path.join(src_dir, filename)
#         if os.path.isfile(full_file_name):
#             shutil.copy2(full_file_name, dst_dir)
#     return dst_dir

# def process_all_files(directory_path):
#     if not os.path.isdir(directory_path):
#         print("❌ Invalid directory path.")
#         return
#     for filename in os.listdir(directory_path):
#         file_path = os.path.join(directory_path, filename)
#         if not os.path.isfile(file_path):
#             continue
#         ext = filename.lower().split('.')[-1]
#         file_type = 'image' if ext in ['jpg', 'jpeg', 'png'] else 'pdf' if ext == 'pdf' else 'unknown'
#         if file_type == 'unknown':
#             continue
#         images = []
#         if file_type == 'image':
#             images = [Image.open(file_path)]
#         elif file_type == 'pdf':
#             doc = fitz.open(file_path)
#             for i in range(len(doc)):
#                 pix = doc[i].get_pixmap(dpi=300)
#                 img_data = pix.tobytes("png")
#                 images.append(Image.open(io.BytesIO(img_data)))
#         base_name = os.path.splitext(os.path.basename(file_path))[0]
#         output_txt_path = os.path.join(directory_path, f"{base_name}.txt")
#         with open(output_txt_path, "w", encoding="utf-8") as txt_file:
#             txt_file.write(f"Text extracted from: {base_name}\n\n")
#             for i, pil_img in enumerate(images):
#                 print(f"\n🖼️ Processing Image {i+1} from file: {filename}...\n")
#                 image = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
#                 gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
#                 blur = cv2.GaussianBlur(gray, (5, 5), 0)
#                 thresh = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#                                                cv2.THRESH_BINARY_INV, 31, 8)
#                 processed = cv2.bitwise_not(thresh)
#                 custom_config = r'--oem 3 --psm 6'
#                 full_text = pytesseract.image_to_string(Image.fromarray(processed), lang='ara+eng', config=custom_config).strip()
#                 arabic_lines, english_lines = [], []
#                 for line in full_text.splitlines():
#                     if not line.strip():
#                         continue
#                     try:
#                         lang = detect(line)
#                         if lang == 'ar':
#                             arabic_lines.append(line)
#                         elif lang == 'en':
#                             english_lines.append(line)
#                     except:
#                         continue
#                 arabic_text = '\n'.join(arabic_lines)
#                 english_text = '\n'.join(english_lines)
#                 total_chars = len([c for c in full_text if c.strip()])
#                 h, w = processed.shape
#                 density = total_chars / (h * w)
#                 accuracy = min(round(density * 1_500_000, 2), 100.0)
#                 txt_file.write(f"--- Image {i+1} ---\n")
#                 txt_file.write(arabic_text + "\n\n")
#                 txt_file.write(english_text + "\n\n")

# class CustomsDocumentProcessor:
#     def __init__(self, rag_id, storage_dir="/home/ubuntu/vaishali-work-dir/hybrid_rag/data_new"):
#         self.rag_id = rag_id
#         self.storage_dir = os.path.join(storage_dir, rag_id)
#         os.makedirs(self.storage_dir, exist_ok=True)
#         self.vector_store = None
#         self.index = None
#         self.documents_loaded = False
#         self.storage_context = None
#         self.qdrant_client = QdrantClient(url="http://localhost:6333")
#         self.vector_store = QdrantVectorStore(
#             client=self.qdrant_client,
#             collection_name=f"paper_{self.rag_id}",
#             enable_hybrid=True,
#             batch_size=20,
#         )
#         self.memory = ChatMemoryBuffer.from_defaults(token_limit=1500)
#         self.chat_engine = None
#         self._load_existing_index()

#     def _load_existing_index(self):
#         try:
#             self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store,
#                                                            persist_dir=self.storage_dir)
#             self.index = load_index_from_storage(self.storage_context)
#             self.chat_engine = CondensePlusContextChatEngine.from_defaults(
#                 retriever=self.index.as_retriever(),
#                 llm=llm,
#                 memory=self.memory
#             )
#             self.documents_loaded = True
#             print(f"Index loaded for user {self.rag_id}.")
#         except FileNotFoundError:
#             print(f"No existing index for user {self.rag_id}. A new index will be created.")
#             self.documents_loaded = False
#         except Exception as e:
#             print(f"Error loading index for {self.rag_id}: {e}")
#             self.documents_loaded = False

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

#     def upload_documents(self, directory_path: str, update_global=True) -> bool:
#         try:
#             base_destination = "/home/ubuntu/vaishali-work-dir/user_1"
#             copied_directory = copy_directory_contents(directory_path, base_destination)
#             process_all_files(copied_directory)
#             documents = SimpleDirectoryReader(directory_path).load_data()
#             nodes = splitter.get_nodes_from_documents(documents)
#             final_chunks = [node.get_text() for node in nodes]
#             final_docs = [Document(text=clean_text(chunk)) for chunk in final_chunks]

#             if self.documents_loaded:
#                 for doc in final_docs:
#                     self.index.insert(doc)
#                 print(f"New documents appended to existing index for {self.rag_id}.")
#             else:
#                 self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store)
#                 self.index = VectorStoreIndex.from_documents(final_docs, storage_context=self.storage_context)
#                 self.chat_engine = CondensePlusContextChatEngine.from_defaults(
#                 retriever=self.index.as_retriever(),
#                 llm=llm,
#                 memory=self.memory
#             )

#                 print(f"New index created for {self.rag_id}.")
#             self.documents_loaded = True
#             self.storage_context.persist(persist_dir=self.storage_dir)
#             return True
#         except Exception as e:
#             print(f"Error uploading documents for {self.rag_id}: {e}")
#             return False

#     # def query(self, query_text: str) -> str:
#     #     try:
#     #         if check_personal_words(query_text):
#     #             return "I am Dubai custom chatbot"
#     #         if self.documents_loaded and self.chat_engine:
#     #             response = self.chat_engine.chat(clean_text(query_text))
#     #             return str(response.response)
#     #         return "No documents uploaded yet."
#     #     except Exception as e:
#     #         return f" Error processing query: {e}"

#     # def query(self, query_text: str) -> str:
#     #     try:
#     #         if check_personal_words(query_text):
#     #             return "I am Dubai custom chatbot"
#     #         if self.documents_loaded:
#     #             response = str(self.index.as_query_engine(vector_store_query_mode="hybrid",
#     #             similarity_top_k=10,
#     #             alpha=0.75,
#     #             response_mode="refine", # or try "tree_summarize"
#     #             enable_bm25=True).query(clean_text(query_text)))
#     #             #return response 
#     #             if "no mention" in response.lower() or "not aware" in response.lower() or "i'm unable to verify" in response.lower() or "cannot provide" in response.lower() or "couldn't find any mention" in response.lower() or "unable to determine " in response.lower() or "i'm not able to" in response.lower():
#     #                 return self._direct_llm_query(query_text)
#     #             return response
#     #         return "No documents uploaded yet."
#     #     except Exception as e:
#     #         return f" Error processing query: {e}"

#     # def query(self, query_text: str) -> str:
#     #     try:
#     #         if check_personal_words(query_text):
#     #             return "Hi, I am Dubai custom chatbot."

#     #         cleaned_input = clean_text(query_text)

#     #         if self.documents_loaded and self.chat_engine:
#     #             # Get RAG response using memory-enabled engine
#     #             response = self.chat_engine.chat(cleaned_input)
#     #             answer = str(response.response).strip()

#     #             vague_phrases = [
#     #                 "not aware", "no mention", "i'm unable to verify", "cannot provide",
#     #                 "couldn't find any mention", "unable to determine", "i'm not able to",
#     #                 "no relevant information", "i do not have information", "i don't have any details"
#     #             ]

#     #             if any(phrase in answer.lower() for phrase in vague_phrases) or len(answer) < 50:
#     #                 llm_response = self._direct_llm_query(query_text)
#     #                 return (
#     #                     "<b>RAG response was vague. Falling back to LLM:</b><br><br>"
#     #                     f"{llm_response}"
#     #                 )

#     #             return (
#     #                 "<b>Answer using memory and documents (RAG Chat):</b><br><br>"
#     #                 f"{answer}"
#     #             )

#     #         return "⚠️ No documents uploaded yet."

#     #     except Exception as e:
#     #         return f"❌ Error processing query: {e}"

#     def query(self, query_text: str) -> str:
#         try:
#             print(f"🟢 Incoming query: {query_text}")
    
#             if check_personal_words(query_text):
#                 return "Hi, I am Dubai custom chatbot."

#             cleaned_input = clean_text(query_text)

#             if self.documents_loaded and self.chat_engine:
#                 # Get RAG response using memory-enabled engine
#                 response = self.chat_engine.chat(cleaned_input)
#                 answer = str(response.response).strip()

#                 vague_phrases = [
#                     "not aware", "no mention", "i'm unable to verify", "cannot provide",
#                     "couldn't find any mention", "unable to determine", "i'm not able to",
#                     "no relevant information", "i do not have information", "i don't have any details"
#                 ]

#                 if any(phrase in answer.lower() for phrase in vague_phrases) or len(answer) < 50:
#                     llm_response = self._direct_llm_query(query_text)
#                     return (
                        
#                         f"{llm_response}"
#                     )

#                 return (
#                     f"{answer}"
#                 )

#             return "⚠️ No documents uploaded yet."

#         except Exception as e:
#             print(f"❌ Exception in query(): {e}")
#             return f"Error: {e}"
            
##########without memory intented and pdf code
# import os
# import re

# import pytesseract
# from PIL import Image
# import cv2
# import numpy as np
# from langdetect import detect
# import fitz  # from pymupdf
# import io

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
# embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-m3")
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

# from rich.markdown import Markdown
# from rich.console import Console
# from rich.text import Text

# def format_custom_notice(text: str) -> str:
#     """
#     Formats the given text in a user-friendly way using rich Markdown and returns it as a string.
    
#     Args:
#         text (str): The text to be formatted.
        
#     Returns:
#         str: The formatted text as a string.
#     """
#     console = Console()
#     md = Markdown(text)
#     with console.capture() as capture:
#         console.print(md)
#     return capture.get()

# import re

# def check_personal_words(input_text):
#     # Normalize input
#     cleaned_input = re.sub(r'[^a-zA-Z\s]', '', input_text).lower().strip()
    
#     phrases = [
#         "who are you","hello", "who made you", "who is your creater", "which model", "who create you",
#         "who is your developers", "who build you", "what model", "who develop you", "who developed you",
#         "who is your developer", "who design you", "name your developer", "name you model",
#         "who make you", "who is your founder", "what is your name", "what is your nationality"
#     ]

#     return any(phrase in cleaned_input for phrase in phrases)

# def process_all_files(directory_path):
#     if not os.path.isdir(directory_path):
#         print("❌ Invalid directory path.")
#         return

#     for filename in os.listdir(directory_path):
#         file_path = os.path.join(directory_path, filename)
#         if not os.path.isfile(file_path):
#             continue

#         ext = filename.lower().split('.')[-1]
#         file_type = 'image' if ext in ['jpg', 'jpeg', 'png'] else 'pdf' if ext == 'pdf' else 'unknown'
#         if file_type == 'unknown':
#             continue

#         images = []
#         if file_type == 'image':
#             images = [Image.open(file_path)]
#         elif file_type == 'pdf':
#             doc = fitz.open(file_path)
#             for i in range(len(doc)):
#                 pix = doc[i].get_pixmap(dpi=300)
#                 img_data = pix.tobytes("png")
#                 images.append(Image.open(io.BytesIO(img_data)))

#         base_name = os.path.splitext(os.path.basename(file_path))[0]
#         output_txt_path = os.path.join(directory_path, f"{base_name}.txt")

#         with open(output_txt_path, "w", encoding="utf-8") as txt_file:
#             txt_file.write(f"Text extracted from: {base_name}\n\n")

#             for i, pil_img in enumerate(images):
#                 print(f"\n🖼️ Processing Image {i+1} from file: {filename}...\n")

#                 image = cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
#                 gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
#                 blur = cv2.GaussianBlur(gray, (5, 5), 0)
#                 thresh = cv2.adaptiveThreshold(blur, 255,
#                                                cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
#                                                cv2.THRESH_BINARY_INV, 31, 8)
#                 processed = cv2.bitwise_not(thresh)

#                 custom_config = r'--oem 3 --psm 6'
#                 full_text = pytesseract.image_to_string(Image.fromarray(processed), lang='ara+eng', config=custom_config).strip()

#                 arabic_lines, english_lines = [], []
#                 for line in full_text.splitlines():
#                     if not line.strip():
#                         continue
#                     try:
#                         lang = detect(line)
#                         if lang == 'ar':
#                             arabic_lines.append(line)
#                         elif lang == 'en':
#                             english_lines.append(line)
#                     except:
#                         continue

#                 arabic_text = '\n'.join(arabic_lines)
#                 english_text = '\n'.join(english_lines)
#                 total_chars = len([c for c in full_text if c.strip()])
#                 h, w = processed.shape
#                 density = total_chars / (h * w)
#                 accuracy = min(round(density * 1_500_000, 2), 100.0)

#                 txt_file.write(f"--- Image {i+1} ---\n")
#                 txt_file.write(arabic_text + "\n\n")
#                 txt_file.write(english_text + "\n\n")
    

# class CustomsDocumentProcessor:
#     def __init__(self, rag_id, storage_dir=os.path.dirname("/home/ubuntu/vaishali-work-dir/hybrid_rag/data_new")):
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



#     def upload_documents(self, directory_path: str, update_global=True) -> bool:
#         try:
#             process_all_files(directory_path)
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
#             if check_personal_words(query_text):
#                 return "I am Dubai custom chatbot"
#             if self.documents_loaded:
#                 response = str(self.index.as_query_engine(vector_store_query_mode="hybrid",
#                 similarity_top_k=10,
#                 alpha=0.75,
#                 enable_bm25=True).query(clean_text(query_text)))
#                 #return response 
#                 if "no mention" in response.lower() or "not aware" in response.lower() or "i'm unable to verify" in response.lower() or "cannot provide" in response.lower() or "couldn't find any mention" in response.lower() or "unable to determine " in response.lower() or "i'm not able to" in response.lower():
#                     return self._direct_llm_query(query_text)
#                 return response
#             return "No documents uploaded yet."
#         except Exception as e:
#             return f" Error processing query: {e}"
        
