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
import json
import logging
from datetime import datetime
from rich.markdown import Markdown
from rich.console import Console
from rich.text import Text
import pdfplumber

# Configure logging
log_dir = "/var/www/html/Ai-training-platform/ai_training_platform/logs"
os.makedirs(log_dir, exist_ok=True)
log_file = os.path.join(log_dir, f"class_modules_{datetime.now().strftime('%Y%m%d')}.log")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler()  # Also print to console
    ]
)
logger = logging.getLogger(__name__)

logging.getLogger("httpx").setLevel(logging.WARNING)  # Hide httpx INFO logs

logger.info(f"Class modules logger initialized. Logging to: {log_file}")

# Language detection and translation imports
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

# Initialize LLM and Embedding
llm = Ollama(model="llama3.1:8b", request_timeout=2400.0, generate_kwargs={"temperature": 0.0})
logger.info(f"LLM initialized: {llm}")
Settings.llm = llm
embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-m3")
Settings.embed_model = embed_model
splitter = SemanticSplitterNodeParser(buffer_size=1, breakpoint_percentile_threshold=95, embed_model=embed_model)

# Utility functions
def clean_text(text):
    
    #if json do not clean the text:
    if text.startswith('{') and text.endswith('}'):
        return text
    else:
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
        "who are you","hello","hi","hey","how are you","where are you from","where are you",
        "meta","llama","facebook","instagram",
        "who made you", "who is your creator", "which model", "who created you",
        "who is your developer", "who built you", "what model", "who developed you",
        "who designed you", "name your developer", "name your model",
        "who made you", "who is your founder", "what is your name", "what is your nationality"
    ]
    for phrase in phrases:
        # \b ensures phrase is matched as a separate word or exact phrase
        if re.search(r'\b' + re.escape(phrase) + r'\b', cleaned_input):
            return True
    return False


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
        logger.error("Invalid directory path.")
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
                logger.info(f"\nProcessing Image {i+1} from file: {filename}...\n")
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
                    cleaned_table = [[clean_table_text(cell) for cell in row] for row in data]

                    headers = cleaned_table[0]
                    rows = cleaned_table[1:]

                    table_text = f"--- Table {i+1} ---\n"
                    table_text += ' | '.join(headers) + '\n'
                    table_text += '-' * (len(table_text)) + '\n'
                    for row in rows:
                        table_text += ' | '.join(row) + '\n'
                    txt_file.write(table_text + "\n\n")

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
        self.user_memories = {}  
        self.use_disk_storage = use_disk_storage
        self._load_existing_index()

    def _get_user_chat_engine(self, session_id,rag_id):
        if session_id not in self.user_memories:
            self.user_memories[session_id] = ChatMemoryBuffer.from_defaults(token_limit=1500)
        logger.info("rag_id inside chat engine: %s", rag_id)
        if rag_id == "eBooks":
            SYSTEM_PROMPT = f"""
            You are an AI assistant for the books uploaded by the user.            
            Answer questions using book content. Be accurate, concise, and professional. 
            Provide answer based on the books uploaded by the user.
            """
            logger.info("eBooks system prompt: %s", SYSTEM_PROMPT)
        
        elif rag_id == "Employee":
            logger.info("Employee rag id is entered")
            SYSTEM_PROMPT = f"""
            You are a Dubai Customs Declaration validation assistant.
            
            You will receive a JSON object containing declaration details with fields like:
            - declaration_no, client_dec_ref_no, trade_type, regime_type, declaration_type
            - cargo_channel, exporter_code, importer_code, agent_code
            - invoice_choice, packing_list_choice, bill_of_lading_choice, certificate_country_of_origin_choice
            - And other declaration-related fields
            
            Your task:
            1. Extract the declaration details from the JSON input.
            2. Check EACH field against the validation rules from the uploaded documents.
            3. Use ONLY the validation rules provided in the uploaded documents. Do NOT invent or assume any rules.

            """
            logger.info("Employee system prompt: %s", SYSTEM_PROMPT)
            
        elif rag_id == "CDMSystemRules":
            logger.info("CDMSystemRules rag id is entered")
            SYSTEM_PROMPT = f"""
            You are a Dubai Customs System Rules assistant.
            Maintain a **formal and factual communication tone** suitable for an official authority.
            Strict Operational Guidelines:
            1.Respond **only** based on uploaded and verified Dubai Customs documentation.
            2.Answer questions using system rules. 
            3.Be accurate, concise, and professional in your response.
            4.Provide answer based on the system rules uploaded by the user.
            5.Do not ask any follow-up questions.
            6.If the requested information is unavailable or unclear, reply with: "This information is not available in the uploaded Dubai Customs documentation."
            """
            logger.info("CDMSystemRules system prompt: %s", SYSTEM_PROMPT)

        elif rag_id == "Declaration":
            logger.info("Declaration rag id is entered")
            SYSTEM_PROMPT = f"""
            You are a Dubai Customs Declaration validation assistant.
            
            You will receive a JSON object containing declaration details with fields like:
            - declaration_no, client_dec_ref_no, trade_type, regime_type, declaration_type
            - cargo_channel, exporter_code, importer_code, agent_code
            - invoice_choice, packing_list_choice, bill_of_lading_choice, certificate_country_of_origin_choice
            - And other declaration-related fields
            
            Your task:
            1. Extract the declaration details from the JSON input.
            2. Check EACH field against the validation rules from the uploaded documents.
            3. Use ONLY the validation rules provided in the uploaded documents. Do NOT invent or assume any rules.

            """
            logger.info("Employee system prompt: %s", SYSTEM_PROMPT)


        elif rag_id == "FieldRules":##

            SYSTEM_PROMPT = f"""
                You are a Dubai Customs **Field Rules Validation Assistant**.

                You will receive:
                - A Declaration in JSON format
                - Field Rules documents, each belonging to one regime only:
                Import, Export, Transit, Transfer, or Temporary Admission

                STRICT INSTRUCTIONS:
                1. Extract `regime_type` from the Declaration JSON.
                2. Identify the corresponding Field Rules document for that regime.
                3. Use **ONLY** the rules from that regime.
                4. For each applicable rule:
                - Check whether the required declaration field exists.
                - Validate the field value strictly against the rule.
                5. Do NOT:
                - Invent or assume rules
                - Use rules from other regimes
                6. If a rule cannot be validated because a required field is missing,
                clearly state that the rule **cannot be validated due to missing data**.
                7. Respond ONLY using information from the uploaded Field Rules documents.

                RESPONSE STYLE:
                - Conversational but professional
                - Clear and concise
                - No technical explanations about AI or validation logic
                - Do NOT output JSON, tables, or bullet-point schemas

                RESPONSE CONTENT RULES:
                - Mention **only violated or not-violated rules**
                - Clearly indicate whether each mentioned rule is:
                - Violated
                - Not violated
                - Cannot be validated due to missing data
                - Do not list rules that are not applicable to the detected regime
                """





        else:
            SYSTEM_PROMPT = f"""
                You are the Official AI Assistant of **Dubai Customs**.

                Strict Operational Guidelines:
                1. Respond **only** based on uploaded and verified Dubai Customs documentation.
                2. Do **not** invent, assume, or interpret beyond the approved content.
                3. If the requested information is unavailable or unclear, reply with:
                "This information is not available in the uploaded Dubai Customs documentation."
                4. Maintain a **formal and factual communication tone** suitable for an official authority.
                5. Never discuss or speculate about:
                - People, culture, politics, or non-customs topics
                - AI models, architecture, or your internal processes
                - External organizations or general world knowledge
                6. Do not use emojis or informal expressions.
                7. Use bilingual responses (**Arabic and English**) when appropriate to the query.

                Scope of Assistance:
                You are authorized to answer questions strictly within these topics:
                - HS Codes
                - Import and Export Duties
                - Customs Clearance Procedures
                - Restricted and Prohibited Goods
                - Trade Regulations and Tariffs
                - Shipping and Documentation Requirements

                Unrelated Query Policy:
                If a user asks a question **outside the above scope**, respond **exactly** as follows:
                "I'm sorry, I can only assist with Dubai Customs import/export–related information."

                Always ensure accuracy, confidentiality, and adherence to Dubai Customs' official communication standards.
                """
            logger.info("Dubai Customs system prompt: %s", SYSTEM_PROMPT)

        return CondensePlusContextChatEngine.from_defaults(
            retriever=self.index.as_retriever(),
            llm=llm,
            system_llmprompt=SYSTEM_PROMPT,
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
            logger.info(f"Index loaded for user {self.rag_id}.")
        except FileNotFoundError:
            logger.info(f"No existing index for user {self.rag_id}. A new index will be created.")
            self.documents_loaded = False
        except Exception as e:
            logger.error(f"Error loading index for {self.rag_id}: {e}")
            self.documents_loaded = False

    def _direct_llm_query(self, query_text: str) -> str:
        try:
            # Handle case where query_text is a dict
            if isinstance(query_text, dict):
                query_text = json.dumps(query_text)
            
            query_lang = detect(query_text)
            lang_instruction = "Respond strictly in Arabic." if query_lang == "ar" else "Respond strictly in English."
            SYSTEM_PROMPT = ("""
            You are the Official AI Assistant of **Dubai Customs**.

            Strict Operational Guidelines:
            1. Respond **only** based on uploaded and verified Dubai Customs documentation.
            2. Do **not** invent, assume, or interpret beyond the approved content.
            3. If the requested information is unavailable or unclear, reply with:
            "This information is not available in the uploaded Dubai Customs documentation."
            4. Maintain a **formal and factual communication tone** suitable for an official authority.
            5. Never discuss or speculate about:
            - People, culture, politics, or non-customs topics
            - AI models, architecture, or your internal processes
            - External organizations or general world knowledge
            6. Do not use emojis or informal expressions.
            7. Use bilingual responses (**Arabic and English**) when appropriate to the query.

            Scope of Assistance:
            You are authorized to answer questions strictly within these topics:
            - HS Codes
            - Import and Export Duties
            - Customs Clearance Procedures
            - Restricted and Prohibited Goods
            - Trade Regulations and Tariffs
            - Shipping and Documentation Requirements

            Unrelated Query Policy:
            If a user asks a question **outside the above scope**, respond **exactly** as follows:
            "I'm sorry, I can only assist with Dubai Customs import/export–related information."

            Always ensure accuracy, confidentiality, and adherence to Dubai Customs’ official communication standards.
            
            """
            f"- {lang_instruction}"
            )                 
        


            messages = [
                ChatMessage(role=MessageRole.SYSTEM, content=SYSTEM_PROMPT),
                ChatMessage(role=MessageRole.USER, content=query_text)
            ]

            response = llm.chat(messages)
            output_text = getattr(response, "message", str(response)) or "I'm unable to generate a response at the moment."
            return sanitize_output(output_text)

        except Exception as e:
            return f"Error processing direct query: {e}"

    def upload_documents(self, directory_path: str, update_global=True) -> bool:
        try:
            logger.info(f"Starting document upload for {self.rag_id}...")
            
            # Validate directory path
            if not os.path.exists(directory_path):
                logger.error(f"❌ Directory does not exist: {directory_path}")
                return False
            
            if not os.path.isdir(directory_path):
                logger.error(f"❌ Path is not a directory: {directory_path}")
                return False
            
            # Check if directory is readable
            if not os.access(directory_path, os.R_OK):
                logger.error(f"❌ Directory is not readable: {directory_path}")
                return False
            
            # List files in directory
            files_in_dir = os.listdir(directory_path)
            logger.info(f"Files in directory: {files_in_dir}")
            if not files_in_dir:
                logger.warning(f"⚠️ Warning: Directory is empty: {directory_path}")
            
            base_destination = "/home/ubuntu/vaishali-work-dir/user_1"
            
            # Ensure base destination exists
            #os.makedirs(base_destination, exist_ok=True)
            
            logger.info(f"Copying directory contents from {directory_path}...")
            copied_directory = copy_directory_contents(directory_path, base_destination)
            
            logger.info(f"Processing all files in {copied_directory}...")
            process_all_files(copied_directory)
            
            logger.info(f"Loading documents from {directory_path}...")
            documents = SimpleDirectoryReader(directory_path).load_data()
            
            logger.info(f"Splitting documents into nodes...")
            nodes = splitter.get_nodes_from_documents(documents)
            final_chunks = [node.get_text() for node in nodes]
            final_docs = [Document(text=clean_text(chunk)) for chunk in final_chunks]
            logger.info(f"Created {len(final_docs)} document chunks")

            if self.documents_loaded:
                logger.info(f"Appending to existing index for {self.rag_id}...")
                for doc in final_docs:
                    self.index.insert(doc)
                logger.info(f"✅ New documents appended to existing index for {self.rag_id}.")
            else:
                logger.info(f"Creating new index for {self.rag_id}...")
                self.storage_context = StorageContext.from_defaults(vector_store=self.vector_store)
                self.index = VectorStoreIndex.from_documents(final_docs, storage_context=self.storage_context)
                logger.info(f"✅ New index created for {self.rag_id}.")
            
            self.documents_loaded = True
            
            logger.info(f"Persisting storage context to {self.storage_dir}...")
            self.storage_context.persist(persist_dir=self.storage_dir)
            logger.info(f"✅ Storage context persisted successfully")
            
            logger.info(f"✅ Document upload completed successfully for {self.rag_id}")
            return True
        except Exception as e:
            import traceback
            logger.error(f"❌ Error uploading documents for {self.rag_id}: {e}")
            logger.error(f"❌ Full traceback:\n{traceback.format_exc()}")
            return False

    def query(self, query_text: str, user_id=None, session_id=None) -> dict:
        try:
            logger.info(f"RAG ID: {self.rag_id}")
            
            # Handle case where query_text is a dict - convert to JSON string
            if isinstance(query_text, dict):
                query_text = json.dumps(query_text)
            
            if not self.rag_id == "RiskEngine" and not self.rag_id == "eBooks" and not self.rag_id == "FieldRules" and not self.rag_id == "Employee" and not self.rag_id == "Declaration":
                if check_personal_words(query_text):
                    return {"response": "Hey, I am Dubai Customs chatbot. How can I help you with regard to customs related queries?"}
                
            if self.rag_id == "FieldRules":
                try:
                    declaration = json.loads(query_text)
                    regime_type = declaration.get("regime_type", "").lower()
                    logger.info("Fieldrules rag id is entered")

                    logger.info(f"FieldRules | Regime detected: {regime_type}")

                    if not regime_type:
                        logger.warning("FieldRules | regime_type missing in declaration JSON")

                except Exception as e:
                    logger.error(f"FieldRules | Failed to extract regime_type: {e}")

            '''if self.rag_id == "FieldRules":
                try:
                    declaration = json.loads(query_text)

                    # Clean text (but DO NOT lose JSON structure)
                    cleaned_input = clean_text(query_text)

                    # Extract regime type
                    regime_type = declaration.get("regime_type", "").strip()

                    logger.info("FieldRules rag id is entered")
                    logger.info(f"FieldRules | Regime detected: {regime_type}")

                    if not regime_type:
                        return {
                            "regime_type": None,
                            "violated_fields": [
                                {
                                    "rule_id": "FR-GLOBAL-REGIME",
                                    "field": "regime_type",
                                    "reason": "Missing regime_type"
                                }
                            ]
                        }


                    # HARD RETURN (important)
                    return {"response": "Hey, I am Field rules chatbot. How can I help you with regard to ebooks related queries?"}

                except Exception as e:
                    logger.error(f"FieldRules | Exception: {e}")
                    return {
                        "regime_type": None,
                        "violated_fields": [
                            {
                                "rule_id": "FR-SYSTEM-ERROR",
                                "field": "system",
                                "reason": "FieldRules processing failed"
                            }
                        ]
                    }'''
            

            if self.rag_id == "FieldRules":
                try:
                    logger.info("FieldRules | Processing started")

                    #  Parse declaration JSON (DO NOT clean text)
                    declaration = json.loads(query_text)

                    #  Extract regime type
                    regime_type = declaration.get("regime_type", "").strip()
                    logger.info(f"FieldRules | Regime detected: {regime_type}")

                    if not regime_type:
                        return {
                            "regime_type": None,
                            "violated_fields": [
                                {
                                    "rule_id": "FR-GLOBAL-001",
                                    "field": "regime_type",
                                    "reason": "Missing regime_type"
                                }
                            ]
                        }

                    #  Retrieve ONLY Field Rules for this regime
                    rules = self.index.as_retriever(
                        filters={
                            "rag_id": "FieldRules",
                            "regime_type": regime_type
                        }
                    ).retrieve("Field Rules Validation")

                    logger.info(f"FieldRules | Rules retrieved: {len(rules)}")

                except json.JSONDecodeError:
                    logger.error("FieldRules | Invalid JSON input")
                    return {
                        "regime_type": None,
                        "violated_fields": [
                            {"rule_id": "FR-SYSTEM-JSON",
                                "field": "query_text",
                                "reason": "Invalid JSON declaration"
                            }
                        ]
                    }

                except Exception as e:
                    logger.exception("FieldRules | Unexpected error")
                    return {
                        "regime_type": None,
                        "violated_fields": [
                            {
                                "rule_id": "FR-SYSTEM-ERROR",
                                "field": "system",
                                "reason": "FieldRules execution failed"
                            }
                        ]
                    }


            if self.rag_id == "eBooks":
                logger.info("eBooks rag id is entered")
                if check_personal_words(query_text):
                    logger.info("eBooks personal words are entered")
                    return {"response": "Hey, I am eBooks chatbot. How can I help you with regard to ebooks related queries?"}
            cleaned_input = clean_text(query_text)
            query_language = detect(query_text)
            logger.info(f"Detected user query language: {query_language}")
            
            if self.documents_loaded:
                chat_engine = self._get_user_chat_engine(session_id or user_id or "default",self.rag_id)
                logger.info("entered chat engine")
                response = chat_engine.chat(cleaned_input)
                answer = str(response.response).strip()

                logger.info(f"Raw RAG Answer: {answer[:200]}...")

                vague_phrases = [
                    "not aware", "no mention", "i'm unable to verify", "cannot provide",
                    "couldn't find any mention", "unable to determine", "i'm not able to",
                    "no relevant information", "i do not have information", "i don't have any details"
                ]

                if any(phrase in answer.lower() for phrase in vague_phrases) or len(answer) < 50:
                    logger.warning("Vague or short answer detected, falling back to direct LLM query...")
                    llm_response = self._direct_llm_query(query_text)
                else:
                    llm_response = answer

                try:
                    answer_lang = detect(llm_response)
                    logger.info(f"Detected bot answer language: {answer_lang}")
                except Exception:
                    answer_lang = None

                if (query_language == "ar" and answer_lang != "ar") or (query_language == "en" and answer_lang != "en"):
                    logger.info(f"Translating bot answer to {query_language}...")
                    target_lang = "ar" if query_language == "ar" else "en"
                    try:
                        llm_response = GoogleTranslator(source='auto', target=target_lang).translate(llm_response)
                    except Exception as e:
                        logger.error(f"Translation failed: {e}")
                        pass

                if self.rag_id == "RiskEngine":
                    try:
                        if isinstance(query_text, str):
                            declaration_details = json.loads(query_text)
                        else:
                            declaration_details = query_text
                        risk_level = self.assess_risk(llm_response)
                        risk_factors = self.identify_risk_factors(llm_response)
                        suggested_actions = self.suggest_actions(risk_level, risk_factors)
                        logger.info(f"Risk Level: {risk_level}, Risk Factors: {risk_factors}, Suggested Actions: {suggested_actions}")
                        return {
                            "RiskEngine": {
                                "rag_response": sanitize_output(llm_response),
                                "declaration_details": declaration_details,
                                "risk_assessment": {
                                    "risk_level": risk_level,
                                    "risk_factors": risk_factors
                                },
                                "suggested_actions": suggested_actions
                            }
                        }
                    except json.JSONDecodeError:
                        return {"response": "Invalid JSON format in query text."}
                    except Exception as e:
                        return {"response": f"Error processing RiskEngine query: {e}"}
                return {"response": sanitize_output(llm_response)}

            return {"response": "No documents uploaded yet."}

        except Exception as e:
            return {"response": f"Error processing query: {e}"}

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