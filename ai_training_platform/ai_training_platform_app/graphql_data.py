import os
import glob
import shutil
from ai_training_platform_app.class_moduless_new import CustomsDocumentProcessor
import socketio
from dotenv import load_dotenv
import json
import traceback
load_dotenv()

from flask import Flask, request, jsonify

def load_existing_rags(storage_dir="/home/ubuntu/vaishali-work-dir/hybrid_rag/data_new"):
    rags = {}
    rag_dirs = glob.glob(f"{storage_dir}/*")
    for rag_dir in rag_dirs:
        rag_id = os.path.basename(rag_dir)
        rags[rag_id] = CustomsDocumentProcessor(rag_id=rag_id, storage_dir=storage_dir)
    return rags

import re
def replace_bullets(text):
    formatted_text = re.sub(r'\s*\*\s*', '\n• ', text)
    formatted_text = re.sub(r'\n{2,}', '\n\n', formatted_text).strip()
    return formatted_text

import markdown2

def get_notice_html(text: str) -> str:
    return markdown2.markdown(text)

rag_ids = load_existing_rags()

def upload_documents(directory_path, rag_id, user_id, storage_dir="/home/ubuntu/vaishali-work-dir/hybrid_rag/data_new"):
    try:
        if not directory_path or not rag_id:
            return {"error": "Both 'directory_path' and 'rag_id' are required"}

        if rag_id == "RiskEngine":
            if rag_id not in rag_ids:
                rag_ids[rag_id] = CustomsDocumentProcessor(rag_id=rag_id, storage_dir=storage_dir, use_disk_storage=True)
            success = rag_ids[rag_id].upload_documents(directory_path)
        else:
            if rag_id not in rag_ids:
                rag_ids[rag_id] = CustomsDocumentProcessor(rag_id=rag_id, storage_dir=storage_dir)
            success = rag_ids[rag_id].upload_documents(directory_path, user_id)

        return "Rag Created" if success else {"error": "Failed to upload documents."}
    except Exception as e:
        traceback.print_exc()
        return {"error": f"Error: {str(e)}"}

def query_system(query_text, user_id=None, session_id=None, rag_id=None, storage_dir="/home/ubuntu/vaishali-work-dir/hybrid_rag/data_new"):
    try:
        if rag_id == "RiskEngine":
            if not query_text or not rag_id:
                return {"error": "Both 'query_text' and 'rag_id' are required"}
            if rag_id not in rag_ids:
                rag_ids[rag_id] = CustomsDocumentProcessor(rag_id, storage_dir=storage_dir, use_disk_storage=True)
            response = rag_ids[rag_id].query(query_text, rag_id)
            if response:
                return {
                    "rag_id": rag_id,
                    "query": query_text,
                    "response": response
                }
            else:
                return {"error": "Failed to process query."}
        else:
            if not query_text or not rag_id:
                return {"error": "Both 'query_text' and 'rag_id' are required"}
            if rag_id not in rag_ids:
                rag_ids[rag_id] = CustomsDocumentProcessor(rag_id, storage_dir=storage_dir, use_disk_storage=True)
            response = rag_ids[rag_id].query(query_text, user_id, session_id)
            if response:
                return {
                    "rag_id": rag_id,
                    "user_id": user_id,
                    "session_id": session_id,
                    "query": query_text,
                    "response": response
                }
            else:
                return {"error": "Failed to process query.", "user_id": user_id, "session_id": session_id}
    except Exception as e:
        traceback.print_exc()
        return {"error": f"Error: {str(e)}"}

def on_message_query(data):
    try:
        if isinstance(data, str):  
            data = json.loads(data)

        query_text = data.get("query_text", "")
        user_id = data.get("user_id", "")
        rag_id = data.get("model_type", "")
        session_id = data.get("session_id", "")
        history_id = data.get("id", "")

        if not query_text or not rag_id:
            return json.dumps({"error": "Missing required fields"})

        if rag_id == "RiskEngine":
            context = """
                You are an AI risk analysis expert trained to evaluate international trade declaration data.
                Your task is to identify potential risk anomalies or red flags based on the provided declaration details.
                Instructions:
                Begin your response with a brief summary of the Risk Engine in a paragraph and title should be "Risk Engine Summary"(approximately 80 words).
                Analyze the declaration data for inconsistencies, unusual patterns, or compliance risks.
                Compare the information against regulatory norms, historical risk patterns, and known fraud indicators.
                Classify identified risks into appropriate categories, such as:
                -Valuation Risk
                -Tariff Misclassification
                -Documentation Gap
                -Origin-Based Risk
                -Repeated Pattern Anomaly
                -Others as applicable

                Output Format:
                -Present the results in a table with the following columns:
                -Risk Type
                -Description
                -Confidence Score (High / Medium / Low)
                -Recommended Action (e.g., Send to Risk Team, Hold, Approve with Caution)
                """
            query_text = json.dumps({
                "declaration_details": query_text,
                "question": context
            })
            response = query_system(query_text, rag_id=rag_id)
        else:
            response = query_system(query_text, user_id, session_id, rag_id)

        if response and "RiskEngine" in response:
            response["RiskEngine"]["rag_response"] = get_notice_html(str(response["RiskEngine"]["rag_response"]))
            formatted_text = response["RiskEngine"]
        elif response and "response" in response:
            if isinstance(response['response'], dict):
                if 'response' in response['response']:
                    formatted_text = get_notice_html(response['response']['response'])
                else:
                    formatted_text = str(response['response'])
            else:
                formatted_text = get_notice_html(str(response['response']))
            response['response'] = formatted_text

        response_data = {
            "user_id": user_id,
            "session_id": session_id,
            "model_type": rag_id,
            "response": str(response),  
            "id": history_id,
        }
        return json.dumps(response_data, default=str)

    except json.JSONDecodeError as e:
        traceback.print_exc()
        return json.dumps({"error": f"JSON decode error: {str(e)}"})
    except Exception as e:
        traceback.print_exc()
        return json.dumps({"error": f"Error processing message: {str(e)}"})