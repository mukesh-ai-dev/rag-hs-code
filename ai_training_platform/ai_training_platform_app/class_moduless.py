import os
from typing import List, Optional, Union
from llama_index.embeddings.fastembed import FastEmbedEmbedding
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
import qdrant_client
from llama_index.embeddings.ollama import OllamaEmbedding

llm = Ollama(
            model="llama3.1:8b",
            request_timeout=2400.0,
            generate_kwargs={"temperature": 0.0}
        )
Settings.llm =llm
embed_model = FastEmbedEmbedding()
Settings.embed_model = embed_model

class CustomsDocumentProcessor:
    def __init__(self, user_id, storage_dir="data", use_disk_storage=True):
        """
        Initialize the processor with persistent storage.
        Args:
            user_id (str): Unique identifier for the user.
            storage_dir (str): Directory to store user-specific data.
        """
        self.user_id = user_id
        self.storage_dir = os.path.join(storage_dir, user_id)
        os.makedirs(self.storage_dir, exist_ok=True)  # Create a unique directory for each user

        # Use a unique storage path for the Qdrant storage
        self.storage_path = os.path.join(self.storage_dir, "qdrant_storage")
        os.makedirs(self.storage_path, exist_ok=True)  # Ensure the directory exists

        # self.embed_model = FastEmbedEmbedding()
        # Settings.embed_model = self.embed_model

        self.vector_store = None
        self.index = None
        self.query_engine = None
        self.documents_loaded = False

        # Initialize vector store and load index if available
        self._initialize_vector_store()
        self._load_existing_index()

    def _initialize_vector_store(self):
    # Connect to Qdrant server instead of local path
        self.qdrant_client = QdrantClient(url="http://localhost:6333")  # Replace with your Qdrant server URL
        self.vector_store = QdrantVectorStore(
            client=self.qdrant_client,
            collection_name=f"paper_{self.user_id}",  # Unique collection name for each user
            enable_hybrid=True,
            batch_size=20,
        
        )


    def _load_existing_index(self):
        try:
            # Pass self.storage_path explicitly to StorageContext
            storage_context = StorageContext.from_defaults(
                persist_dir=self.storage_path,  # Use the correct storage path
                vector_store=self.vector_store
            )
            self.index = load_index_from_storage(storage_context)  # Load index
            self.query_engine = self.index.as_query_engine(vector_store_query_mode="hybrid")
            self.documents_loaded = True
            print("Index successfully loaded from storage.")
        except FileNotFoundError:
            print("No index found in the specified storage path. Please upload documents to create a new index.")
            self.documents_loaded = False
        except Exception as e:
            print(f"Error loading existing index: {e}")
            self.documents_loaded = False

    def upload_documents(self, directory_path: str) -> bool:
        try:
            documents = SimpleDirectoryReader(directory_path).load_data()
            for idx, doc in enumerate(documents):
                processed_text = self._process_document(doc)
                documents[idx].__dict__["text"] = processed_text

            storage_context = StorageContext.from_defaults(vector_store=self.vector_store)
            self.index = VectorStoreIndex.from_documents(
                documents,
                storage_context=storage_context
            )

            # Save the index
            storage_context.persist(persist_dir=self.storage_path)

            self.query_engine = self.index.as_query_engine(vector_store_query_mode="hybrid")
            self.documents_loaded = True
            return True
        except Exception as e:
            print(f"Error uploading documents: {e}")
            return False

    def global_model_training(self, directory_path: str) -> bool:
        try:
            directory_path= "/home/ubuntu/vaishali-work-dir/vivek_WD/RAG_API/docs"
            documents = SimpleDirectoryReader(directory_path).load_data()
            for idx, doc in enumerate(documents):
                processed_text = self._process_document(doc)
                documents[idx].__dict__["text"] = processed_text

            storage_context = StorageContext.from_defaults(vector_store=self.vector_store)
            self.index = VectorStoreIndex.from_documents(
                documents,
                storage_context=storage_context
            )

            # Save the index
            storage_context.persist(persist_dir=self.storage_path)

            self.query_engine = self.index.as_query_engine(vector_store_query_mode="hybrid")
            self.documents_loaded = True
            return True
        except Exception as e:
            print(f"Error uploading documents: {e}")
            return False



    # def upload_documents(self, directory_path: str, batch_size=50):
    #     try:
    #         doc_files = os.listdir(directory_path)
    #         for i in range(0, len(doc_files), batch_size):
    #             batch_files = doc_files[i:i+batch_size]
    #             documents = SimpleDirectoryReader(input_files=[os.path.join(directory_path, f) for f in batch_files]).load_data()
                
    #             # Process each document
    #             for idx, doc in enumerate(documents):
    #                 documents[idx].__dict__["text"] = self._process_document(doc)

    #             storage_context = StorageContext.from_defaults(vector_store=self.vector_store)
    #             self.index = VectorStoreIndex.from_documents(documents, storage_context=storage_context)
    #             storage_context.persist(persist_dir=self.storage_path)

    #         self.query_engine = self.index.as_query_engine(vector_store_query_mode="hybrid")
    #         self.documents_loaded = True
    #         return True
    #     except Exception as e:
    #         print(f"Error uploading documents: {e}")
    #         return False



    def _process_document(self, document: Document) -> str:
        """
        Process a single document using the LLM.

        Args:
            document (Document): Document to process

        Returns:
            str: Processed document text
        """
        prompt = """
        Your task is to clean and simplify the provided document text while preserving its meaning, structure, and key details. Follow these steps:

        1. Instructions:
        -Remove Redundancies: Eliminate repetitive phrases or unnecessary text while keeping the document clear and concise.
        -Preserve Structure: Retain the hierarchical structure of the document, including titles, sections, and articles.
        -Ensure Consistency: Ensure that references (e.g., notice numbers, article numbers) are consistently mentioned where applicable.
        -Simplify Language: Rewrite long or complex sentences into simpler, more readable forms without losing meaning.
        -Format Clearly: Use headings and proper formatting to make the document easy to read.
        -Output Format: Return the cleaned document in a structured format, with clear headings and articles. Use the following example as a reference:
        
        2. MANDATORY: PRIMARY DOCUMENT IDENTIFICATION
           A. Document Type Classification:
              - Identify if the document is a Customs Notice, Customs Policy
              - Look for explicit mentions of document types in headers, footers, or body text


           B. Reference Number Extraction:
              PRIMARY SEARCH:
              - "Customs Notice No: XX/XXXX" 
              - "Customs Policy No: XX/XXXX" 
        3. Example Output:
        
        Customs Notice No. (01/2022)
        On the Implementation of the 2022 Edition of the GCC Unified Customs Tariff
        
        Pursuant to the decision of the Commission for Financial and Economic Cooperation in its 114th meeting on November 7, 2021, and the Federal Authority for Identity, Citizenship, Customs, and Ports Security’s letter (Ref. No. FCA/CS/T/2022/82) endorsing the GCC Unified Customs Tariff, which incorporates amendments from the 2022 Edition of the WCO Harmonized System (HS) Nomenclature, the following has been decided:
        
        Article 1 of Customs Notice No. (01/2022)
        The Unified Commodity Description and Coding Table of the GCC States shall be applied based on the Harmonized System - Edition 2022.
        
        Article 2 of Customs Notice No. (01/2022)
        The Tariff and Origin Department shall serve as the referential agency to address inquiries and resolve disputes related to the implementation of the GCC Unified Customs Tariff.
        
        Article 3 of Customs Notice No. (01/2022)
        This Customs Notice shall take effect on February 1, 2022. Any prior provisions that conflict with this notice are hereby repealed. All relevant departments must take the necessary actions to implement this notice within their respective areas of responsibility.
        
        4.Rules:
        -Do not remove any important information such as dates, reference numbers, or article numbers.
        -Ensure the cleaned text is professional and easy to read.
        -Maintain the original intent and meaning of the document.

        Provide only the cleaned and organized document text as output. Do not include any notes, explanations, or additional comments.

        Here is the document text:
        {text}
        """
        try:
            response = llm.complete(prompt.format(text=document.text))
            return response.text
        except Exception as e:
            print(f"Error processing document: {e}")
            return ""



    # import os

    # def _process_document(self, document: Document) -> str:
    #     """
    #     Process a single document using the LLM and save it in the 'after_process' folder with the original filename.

    #     Args:
    #         document (Document): Document to process

    #     Returns:
    #         str: Processed document text
    #     """
    #     prompt = """
    #     Your task is to clean and simplify the provided document text while preserving its meaning, structure, and key details. Follow these steps:

    #     1. Instructions:
    #     - Remove Redundancies: Eliminate repetitive phrases or unnecessary text while keeping the document clear and concise.
    #     - Preserve Structure: Retain the hierarchical structure of the document, including titles, sections, and articles.
    #     - Ensure Consistency: Ensure that references (e.g., notice numbers, article numbers) are consistently mentioned where applicable.
    #     - Simplify Language: Rewrite long or complex sentences into simpler, more readable forms without losing meaning.
    #     - Format Clearly: Use headings and proper formatting to make the document easy to read.

    #     2. MANDATORY: PRIMARY DOCUMENT IDENTIFICATION
    #     A. Document Type Classification:
    #         - Identify if the document is a Customs Notice, Customs Policy
    #         - Look for explicit mentions of document types in headers, footers, or body text

    #     B. Reference Number Extraction:
    #         PRIMARY SEARCH:
    #         - "Customs Notice No: XX/XXXX"
    #         - "Customs Policy No: XX/XXXX"

    #     3. Rules:
    #     - Do not remove any important information such as dates, reference numbers, or article numbers.
    #     - Ensure the cleaned text is professional and easy to read.
    #     - Maintain the original intent and meaning of the document.

    #     Here is the document text:
    #     {text}
    #     """
        
    #     try:
    #         response = llm.complete(prompt.format(text=document.text))
    #         processed_text = response.text

    #         #Ensure the 'after_process' folder exists
    #         output_dir = "after_process"
    #         os.makedirs(output_dir, exist_ok=True)

    #         # Use the original filename if available, otherwise generate one
    #         original_filename = document.filename if hasattr(document, 'filename') else f"processed_{hash(document.text)}.txt"
    #         file_path = os.path.join(output_dir, original_filename)

    #         # Save processed text to the file
    #         with open(file_path, "w", encoding="utf-8") as f:
    #             f.write(processed_text)

    #         print(f"Processed document saved at: {file_path}")

    #         return processed_text
        
    #     except Exception as e:
    #         print(f"Error processing document: {e}")
    #         return ""




    def _direct_llm_query(self, query_text: str) -> str:
        """
        Query the LLM directly without using documents.

        Args:
            query_text (str): Query text

        Returns:
            str: Response from LLM
        """
        prompt = f"""
        Please provide a helpful and informative response to the following query:

        Query: {query_text}

        Note: This is a general query not specific to any documents. Please provide a comprehensive response based on your general knowledge.
        """
        try:
            response = llm.complete(prompt)
            return response.text
        except Exception as e:
            return f"Error processing direct query: {e}"

    def query(self, query_text: str) -> str:
        """
        Query the system. If documents are loaded, it will search through them.
        If not, it will provide a general response using the LLM.

        Args:
            query_text (str): Query text

        Returns:
            str: Response to the query
        """
        try:
            if self.documents_loaded and self.query_engine:
                # Query using the document index
                response = str(self.query_engine.query(query_text))
                if "no mention" in response.lower() or "not aware" in response.lower():
                    return self._direct_llm_query(query_text)
                return str(response)
            else:
                # Use direct LLM query if no documents are loaded
                return self._direct_llm_query(query_text)
        except Exception as e:
            return f"Error processing query: {e}"

