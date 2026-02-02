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
            print(f"No match found for HS code {original["hs_code"]} in declaration data")
            print("Searching for similar products...")
            original_product_desc=original["hs_code_goods"]
            print("Original HS code is: \n", original["hs_code"])
            print("Original HS code product is: \n", original_product_desc)
            retrieved_similar_hs_codeproducts = retriever.retrieve(f"Product Description (English):{original_product_desc}")
            print(retrieved_similar_hs_codeproducts)
            list_of_extracted_similar_products=[]
            for node in retrieved_similar_hs_codeproducts:
                print("Score:", node.score)
                print(node.node.text)
                print("------")
                
                #print("You can try with the following HS codes based on similar products")
            
                patterns = {"new_hs_code": r"New HS Code\s*:\s*(\d+)",
                        "product_description_en": r"Product Description \(English\):\s*(.+)",
                        "duty_percentage": r"Duty Percentage:\s*([0-9.]+)"}
                extracted = {} 
                for key, pattern in patterns.items():
                    match = re.search(pattern, node.node.text)
                    extracted[key] = match.group(1).strip() if match else None
                list_of_extracted_similar_products.append(extracted)
                print("extracted:",extracted)

                print("------")
            print("You can try with the following HS codes based on similar products")
            print("Similar HS codes:",list_of_extracted_similar_products)

            # take original 
            return None

retrieved_exact_hs_code_json=compare_original_and_all_retrieved(original,retrieved)
if retrieved_exact_hs_code_json:
    llm_comparison_result=llm_comparison(original, retrieved_exact_hs_code_json)
    print("LLM comparison result:",llm_comparison_result)