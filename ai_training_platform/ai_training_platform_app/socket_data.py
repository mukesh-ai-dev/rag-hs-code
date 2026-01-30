import os
import glob
import shutil
from class_moduless_new import CustomsDocumentProcessor
import socketio
from dotenv import load_dotenv
import json
load_dotenv()
import logging
logger = logging.getLogger(__name__)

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
    # Replace * with • and ensure they are on separate lines
    formatted_text = re.sub(r'\s*\*\s*', '\n• ', text)
    
    # Clean extra spaces and ensure proper formatting
    formatted_text = re.sub(r'\n{2,}', '\n\n', formatted_text).strip()

    return formatted_text


import markdown2

def get_notice_html(text: str) -> str:
    """
    Converts markdown-styled text to HTML for frontend display.

    Args:
        text (str): Markdown formatted text with ** for bold.

    Returns:
        str: HTML formatted string with <strong> tags.
    """
    return markdown2.markdown(text)

rag_ids = load_existing_rags()
from flask import Flask, request, jsonify
def upload_documents(directory_path, rag_id, user_id, storage_dir="/home/ubuntu/vaishali-work-dir/hybrid_rag/data_new"):
    print('='*80)
    print('upload_documents called with:')
    print(f'  directory_path: {directory_path}')
    print(f'  rag_id: {rag_id}')
    print(f'  user_id: {user_id}')
    print('='*80)
    
    if not directory_path or not rag_id:
        error_msg = {"error": "Both 'directory_path' and 'rag_id' are required"}
        print(f"❌ Validation error: {error_msg}")
        return error_msg

    try:
        # For RiskEngine, use_disk_storage=True and ignore user_id
        if rag_id == "RiskEngine":
            if rag_id not in rag_ids:
                print(f"Creating new CustomsDocumentProcessor for {rag_id} (RiskEngine)")
                rag_ids[rag_id] = CustomsDocumentProcessor(rag_id=rag_id, storage_dir=storage_dir, use_disk_storage=True)
            success = rag_ids[rag_id].upload_documents(directory_path)
        else:
            if rag_id not in rag_ids:
                print(f"Creating new CustomsDocumentProcessor for {rag_id}")
                rag_ids[rag_id] = CustomsDocumentProcessor(rag_id=rag_id, storage_dir=storage_dir)
            # Note: upload_documents only takes directory_path, not user_id
            success = rag_ids[rag_id].upload_documents(directory_path)

        result = "Rag Created" if success else {"error": "Failed to upload documents."}
        print(f"Upload result for {rag_id}: {result}")
        return result
    except Exception as e:
        import traceback
        error_msg = {"error": f"Exception during upload: {str(e)}"}
        print(f"❌ Exception in upload_documents: {e}")
        print(f"❌ Full traceback:\n{traceback.format_exc()}")
        return error_msg

# Initialize SocketIO client
sio = socketio.Client()
token = os.getenv("SOCKET_AUTH_TOKEN")
# Connect to the external Socket.IO server
socket_io_server_url = os.getenv('SOCKET_IO_SERVER', 'default_value')
try:
    sio.connect(socket_io_server_url,auth={'token': token})
except Exception as e:
    pass
@sio.on('global_model_training')
def on_message(data):
    print("Raw received data:", data)  # Debugging step to see what data looks like

    try:
        # Ensure data is a dictionary by parsing if necessary
        if isinstance(data, str):  
            data = json.loads(data)

        # Check if this is a response (has 'response' key) - if so, ignore to prevent loop
        if 'response' in data:
            print("⚠️ Ignoring response message to prevent circular loop")
            return

        directory_path = data.get("directory_path", "")
        user_id = data.get("user_id", "")
        rag_id = data.get("model_type", "")
        history_id = data.get("document_id", "")
        print('directory_path:', directory_path, 'rag_id:', rag_id, 'user_id:', user_id)
        
        # Validate required fields before processing
        if not directory_path or not rag_id:
            print(f"❌ Missing required fields - directory_path: '{directory_path}', rag_id: '{rag_id}'")
            error_response = {"error": "Both 'directory_path' and 'rag_id' are required"}
            sio.emit('global_model_training', {
                "user_id": user_id, 
                "model_type": rag_id, 
                "response": error_response, 
                "document_id": history_id,
                "directory_path": directory_path  # Include to prevent re-processing
            })
            return
        
        # For RiskEngine, only pass rag_id and directory_path
        if rag_id == "RiskEngine":
            response = upload_documents(directory_path, rag_id, None)
        else:
            response = upload_documents(directory_path, rag_id, user_id)

        # Emit response back WITH directory_path to prevent circular loop
        sio.emit('global_model_training', {
            "user_id": user_id, 
            "model_type": rag_id, 
            "response": response, 
            "document_id": history_id,
            "directory_path": directory_path  # IMPORTANT: Include this to prevent re-processing
        })

    except json.JSONDecodeError as e:
        print(f"JSON decode error: {e}")
    except Exception as e:
        print(f"Error processing message: {e}")


def query_system(query_text, user_id=None, session_id=None, rag_id=None, storage_dir="/home/ubuntu/vaishali-work-dir/hybrid_rag/data_new"):
    """
    Function to query the system.
    Parameters:
        query_text (str): The query string.
        user_id (str): The user ID.
        session_id (str): The session ID.
        rag_id (str): The model type or RAG ID.
    Returns:
        dict: Response containing the query result or an error message.
    """
    if rag_id == "RiskEngine":
        if not query_text or not rag_id:
            print("Invalid data received: Missing 'query_text' or 'rag_id'")
            return {"error": "Both 'query_text' and 'rag_id' are required"}
        if rag_id not in rag_ids:
            rag_ids[rag_id] = CustomsDocumentProcessor(rag_id, storage_dir=storage_dir, use_disk_storage=True)
        print(f"RiskEngine is making a query: {query_text}")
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
            print("Invalid data received: Missing 'query_text' or 'rag_id'")
            return {"error": "Both 'query_text' and 'rag_id' are required"}
        if rag_id not in rag_ids:
            rag_ids[rag_id] = CustomsDocumentProcessor(rag_id, storage_dir=storage_dir, use_disk_storage=True)
        print(f"User ID: {user_id} is making a query: {query_text}")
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

def get_json_only(llm_response):
    match = re.search(r'\{[\s\S]*\}', llm_response)
    if not match:
        raise ValueError("No JSON found in response")
    return json.loads(match.group())

@sio.on('model-query')
def on_message(data):
    print("Raw received data:", data)  # Debugging step to see what data looks like
    print(' \n' * 10)
    try:
        # Ensure data is a dictionary by parsing if necessary
        if isinstance(data, str):
            data = json.loads(data)

        # Extract required fields
        query_text = data.get("query_text", "")
        user_id = data.get("user_id", "")
        rag_id = data.get("model_type", "")
        session_id = data.get("session_id", "")
        history_id = data.get("id", "")
        csrf_token = data.get("csrf_token", "")

        # Validate required fields
        if not query_text or not rag_id:
            print("Invalid data received: Missing 'query_text' or 'rag_id'")
            return

        # Call query function with correct logic for RiskEngine
        if rag_id == "RiskEngine":
            context = """
                You are an AI risk analysis expert trained to evaluate international trade declaration data.
                Your task is to identify potential risk anomalies or red flags based on the provided declaration details.
                Instructions:
                Begin your response with a brief summary of the declaration data in a paragraph and title should be "Risk Summary"(approximately 80 words).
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
                and dont add any additional notes after recomded action.
                """
            query_text = json.dumps({
                "declaration_details": query_text,
                "question": context
            })
            response = query_system(query_text, rag_id=rag_id)
        
        elif rag_id=="AI-Automation":
            context = """
                   SYSTEM OVERRIDE — CRITICAL INSTRUCTIONS


                   You MUST respond with ONLY valid JSON.
                   You are NOT allowed to include:
                   - Explanations
                   - Introductions
                   - Headings
                   - Markdown
                   - Backticks
                   - Notes
                   - Assumptions
                   - Any text before or after JSON


                   If you include ANY text outside JSON, the response is INVALID.


                   The response MUST:
                   - Start with '{'
                   - End with '}'
                   - Contain ONLY the JSON object defined below


                   TASK:
                   You are an AI risk analysis expert trained to evaluate international trade declaration data.
                   Populate the output schema based solely on the provided declaration details.


                   CONTENT REQUIREMENTS:
                   - The "summary" field must contain a single paragraph (50–80 words, factual, no interpretation).
                   - Identify risks based on inconsistencies, unusual patterns, compliance issues, regulatory norms, historical risk patterns, and known fraud indicators.
                   - Classify risks into appropriate categories:
                   Valuation Risk,
                   Tariff Misclassification,
                   Documentation Gap,
                   Origin-Based Risk,
                   Repeated Pattern Anomaly,
                   Others (if applicable).


                   ADDITIONAL REQUIREMENT (MANDATORY):


                   For EVERY identified risk, you MUST explicitly reference the affected invoice and item.


                   Each risk object MUST include a "reference_context" field containing ONLY:
                   - invoice_id
                   - item_id


                   REFERENCE RULES:
                   1. If the risk is related to goods, valuation, classification, origin, or pricing:
                   - Populate both invoice_id and item_id.
                   2. If the risk is NOT attributable to a specific item or invoice:
                   - Set both invoice_id and item_id to null.
                   3. Do NOT invent or infer IDs.
                   4. You MUST NOT reference any other identifiers outside the defined JSON fields.


                   OUTPUT SCHEMA (MANDATORY):
                   {
                   "summary": "",
                   "risks": [
                       {
                       "risk_type": "",
                       "description": "",
                       "confidence_score": "High | Medium | Low",
                       "recommended_action": "Send to Risk Team | Hold | Approve with Caution",
                       "reference_context": {
                           "invoice_id": null,
                           "item_id": null
                       }
                       }
                   ]
                   }




                   FAILURE CONDITION:
                   If you cannot comply exactly, return:
                   {}


                   FINAL FORMAT LOCK — NON-NEGOTIABLE


                   You are operating in MACHINE-CONSUMED OUTPUT MODE.
                   You MUST NOT include any identifiers other than invoice_id and item_id.
                   You MUST output ONLY a valid JSON object.
                   Any deviation results in returning exactly {}.

                    """
            query_text = json.dumps({
                "declaration_details": query_text,
                "question": context
            })
            logger.info(query_text)

            print("Query text is:", query_text)

            response = query_system(query_text, rag_id='RiskEngine')
            response = get_json_only(response)
           
        elif rag_id=="Employee":
            context = f"""
                You are a Dubai Customs Declaration validation assistant.
                Validate the following declaration against ALL validation rules from the uploaded documents.
                Check each field and report which rules pass and which fail.
                Do not provide any additional notes or follow-up questions after the response. Be professional and concise in your response.
                Provide your response in the following format:
                Example Response:
                If any rule is violated, then provide list of Rules violated and correspnding description. Be precise and concise in your response.
                If all rules are satisified, then give the response as "No discrepancy found while validating rules".
                
                """
            query_text = json.dumps({
                "declaration_details": query_text,
                "question": context
            })
            response = query_system(query_text, rag_id=rag_id)


        elif rag_id=="Declaration":
            context = f"""
                You are a Dubai Customs Declaration validation assistant.
                Validate the following declaration against ALL validation rules from the uploaded documents.
                Check each field and report which rules pass and which fail.
                Do not provide any additional notes or follow-up questions after the response. Be professional and concise in your response.
                Provide your response in the following format:
                Example Response:
                If any rule is violated, then provide list of Rules violated and correspnding description. Be precise and concise in your response.
                If all rules are satisified, then give the response as "No discrepancy found while validating rules".
                
                """
            query_text = json.dumps({
                "declaration_details": query_text,
                "question": context
            })
            response = query_system(query_text, rag_id=rag_id)


        elif rag_id == "FieldRules":##

            context = """
            You are a Dubai Customs Field Rules validation assistant.

            You will receive a customs declaration in JSON format and official Field Rules documents.

            Your task:
            1. Extract `regime_type` from the declaration.
            2. Identify the applicable regime:
            Import, Export, Transit, Transfer, or Temporary Admission.
            3. Use ONLY the Field Rules belonging to that regime.
            4. Validate declaration fields strictly against the rule definitions.

            Validation rules:
            - Follow conditions exactly as written in the Field Rules.
            - If a field is marked Not Applicable under a rule, do not validate it.
            - If a required field is missing, mark the rule as violated.
            - If validation cannot be completed due to missing data, state that clearly.
            - Do NOT assume, infer, or invent any rules.

            Response instructions:
            - Mention ONLY rules applicable to the detected regime.
            - Report ONLY violated, not-violated, or cannot-be-validated rules.
            - Do NOT include explanations, summaries, or follow-up questions.
            - Maintain a professional and concise tone.
            """
            query_text = json.dumps({
                "declaration_details": query_text,
                "question": context
            })
            response = query_system(query_text, rag_id=rag_id)


        else:
            response = query_system(query_text, user_id, session_id, rag_id)
        print("rag response is here :-----",response)
        # Format response
        if response.get('rag_id') == 'RiskEngine':
            formatted_response = response["response"]["RiskEngine"]["rag_response"]
            print("Formatted Response for RiskEngine:----->>", formatted_response)
            sio.emit('model-query', {
                "model_type": "RiskEngine",
                "response": formatted_response,
            })
        else:
            if response and "response" in response:
                if isinstance(response['response'], dict):
                    if 'response' in response['response']:
                        response['response'] = get_notice_html(response['response']['response'])
                    else:
                        response['response'] = str(response['response'])
                else:
                    response['response'] = get_notice_html(str(response['response']))

            print("Formatted Response:----->>", response.get('response', ''))
            print(f"[FieldRules] Processing declaration for regime: {query_text.get('regime_type')}")##

            print(json.dumps({"user_id": user_id, "session_id": session_id, "model_type": rag_id, "response": response, "id": history_id, "csrf_token": csrf_token}, default=str))
            sio.emit('model-query', {
                "user_id": user_id,
                "session_id": session_id,
                "model_type": rag_id,
                "response": response,
                "id": history_id,
                "csrf_token": csrf_token
            })

    except json.JSONDecodeError as e:
        print(f"JSON decode error: {e}")
    except Exception as e:
        print(f"Error processing message: {e}")

sio.wait()

# def on_message_query(data):
#     print("Raw received data graphql:", data)  # Debugging step to see what data looks like

#     try:
#         # Ensure data is a dictionary
#         if isinstance(data, str):  
#             data = json.loads(data)

#         # Extract relevant fields
#         query_text = data.get("query_text", "")
#         user_id = data.get("user_id", "")
#         rag_id = data.get("model_type", "")
#         print('rag_id:', rag_id)
#         session_id = data.get("session_id", "")
#         history_id = data.get("id", "")

#         # Ensure required fields exist
#         if not query_text or not rag_id:
#             print("Invalid data received: Missing 'query_text' or 'rag_id'")
#             return json.dumps({"error": "Missing required fields"})

#         # Process the query
#         if rag_id == "RiskEngine":
#             # Your RiskEngine logic here
#             context = """
#                 You are an AI risk analysis expert trained to evaluate international trade declaration data.
#                 Your task is to identify potential risk anomalies or red flags based on the provided declaration details.
#                 Instructions:
#                 Begin your response with a brief summary of the Risk Engine in a paragraph and title should be "Risk Engine Summary"(approximately 80 words).
#                 Analyze the declaration data for inconsistencies, unusual patterns, or compliance risks.
#                 Compare the information against regulatory norms, historical risk patterns, and known fraud indicators.
#                 Classify identified risks into appropriate categories, such as:
#                 -Valuation Risk
#                 -Tariff Misclassification
#                 -Documentation Gap
#                 -Origin-Based Risk
#                 -Repeated Pattern Anomaly
#                 -Others as applicable

#                 Output Format:
#                 -Present the results in a table with the following columns:
#                 -Risk Type
#                 -Description
#                 -Confidence Score (High / Medium / Low)
#                 -Recommended Action (e.g., Send to Risk Team, Hold, Approve with Caution)
#                 """
#             query_text = json.dumps({
#                 "declaration_details": query_text,
#                 "question": context
#             })
#             response = query_system(query_text, rag_id=rag_id)
#         else:
#             response = query_system(query_text, user_id, session_id, rag_id)

#         # Format response text if present
#         if response and "RiskEngine" in response:
#             response["RiskEngine"]["rag_response"] = get_notice_html(str(response["RiskEngine"]["rag_response"]))
#             formatted_text = response["RiskEngine"]
#         elif response and "response" in response:
#             if isinstance(response['response'], dict):
#                 if 'response' in response['response']:
#                     formatted_text = get_notice_html(response['response']['response'])
#                 else:
#                     formatted_text = str(response['response'])
#             else:
#                 formatted_text = get_notice_html(str(response['response']))
#             response['response'] = formatted_text

#         # Print the formatted output
#         print("Formatted Response:----->>", response.get('response', ''))
#         response_data = {
#             "user_id": user_id,
#             "session_id": session_id,
#             "model_type": rag_id,
#             "response": str(response),  # Convert response to string
#             "id": history_id,
#         }
#         return json.dumps(response_data, default=str)

#     except json.JSONDecodeError as e:
#         return json.dumps({"error": f"JSON decode error: {str(e)}"})
#     except Exception as e:
#         return json.dumps({"error": f"Error processing message: {str(e)}"})