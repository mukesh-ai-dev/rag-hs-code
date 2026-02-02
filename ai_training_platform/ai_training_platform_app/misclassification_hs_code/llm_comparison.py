import requests
import json

def llm_comparison(original, retrieved_exact_hs_code):
    prompt=f"""You are expert investigator in analyzing anamolies in trade import and export declarations. You will be given 
    original declaration filed by importer or exporter and a standard retrieved declaration from official database. 
    You need to analyze what are the flaws in the original declaration and how it is different from the retrieved declaration.
    
    You need to only compare 3 values:
    1. whether HS code is matching. If matching say yes otherwise say No. Provide details if not matching. 
    2. whether duty Percentage is different. If in original filed declaration by importer/exporter, duty rate is lower than customs(retrieved customs database) data, then say that duty claimed is lower than customs database and vice-versa. Provide the anamoly details. 
    3. whether product Description in both the datasets mathces or not. If matches, say that yes product Description matches. if not, tell what is not matching, provide details for the same. 

    Keep the response concise. 
    Original filed declaration by importer/exporter:{original}
    Retrieved customs database declaration:{retrieved_exact_hs_code}"""
    print("Prompt:",prompt)
    response = requests.post(
        "http://185.216.21.192:11434/api/generate",
        json={
            "model": "llama3.1:8b",
            "prompt": prompt,
            "stream": False
        }
    )
    llm_comparison_result=response.json()['response']
    print("LLM comparison result:",llm_comparison_result)
    return llm_comparison_result
