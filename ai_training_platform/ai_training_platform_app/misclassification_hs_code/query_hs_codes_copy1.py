from qdrant_client import QdrantClient
from llama_index.vector_stores.qdrant import QdrantVectorStore
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.core import StorageContext, load_index_from_storage
from llm_comparison import llm_comparison
import json
import re

COLLECTION_NAME = "hs_codes_1"

# Qdrant server
qdrant_client = QdrantClient(url="http://localhost:6335")

print("Collections:", qdrant_client.get_collections())

# Vector store 
vector_store = QdrantVectorStore(
    client=qdrant_client,
    collection_name=COLLECTION_NAME
)

# Embedding model (must match ingestion)
embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-m3")

# Storage context WITH vector store
storage_context = StorageContext.from_defaults(
    persist_dir="hs_codes_index_1",
    vector_store=vector_store
)

# Load index
index = load_index_from_storage(
    storage_context=storage_context,
    embed_model=embed_model
)

from hs_code import parsed_declaration_data,declaration_data

original=parsed_declaration_data(declaration_data)
print("Hs code:", original["hs_code"])
print("HS code duty fee", original["hs_code_duty_fee"])

#sample declaration data= ('84341000', '5.0', 'Milking Machine')

# Query
retriever = index.as_retriever(similarity_top_k=3)
retrieved = retriever.retrieve(f"New HS Code:{original["hs_code"]}")

for node in retrieved:
    print("Score:", node.score)
    print(node.node.text)
    print("------")

def compare_original_and_all_retrieved(original, retrieved):
    for node in retrieved:
        print("Score:", node.score)
        if original["hs_code"] in node.node.text:
            retrieved_exact_hs_code=node.node.text
            print("Type of retrieved_exact_hs_code:",type(retrieved_exact_hs_code))
            patterns = {"new_hs_code": r"New HS Code\s*:\s*(\d+)",
                        "product_description_en": r"Product Description \(English\):\s*(.+)",
                        "duty_percentage": r"Duty Percentage:\s*([0-9.]+)"}
            extracted = {}
            for key, pattern in patterns.items():
                match = re.search(pattern, retrieved_exact_hs_code)
                extracted[key] = match.group(1).strip() if match else None
            print("extracted:",extracted)
            print("------")
            json_output = json.dumps(extracted, indent=2)
            return json_output
        else:
            print("No match found for HS code in declaration data")
            print("Searching for similar products...")
            
            # take original 
            return None

retrieved_exact_hs_code_json=compare_original_and_all_retrieved(original,retrieved)
if retrieved_exact_hs_code_json:
    llm_comparison_result=llm_comparison(original, retrieved_exact_hs_code_json)
    print("LLM comparison result:",llm_comparison_result)