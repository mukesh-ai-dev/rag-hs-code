import graphene
import json
from graphene_django import DjangoObjectType
from .socket_data import query_system, upload_documents, get_notice_html

class MutationType(graphene.ObjectType):
    post_data = graphene.Field(graphene.String, 
                               query_text=graphene.String(required=True), 
                               user_id=graphene.String(), 
                               session_id=graphene.String(), 
                               rag_id=graphene.String(required=True))

    def resolve_post_data(self, info, query_text, rag_id, user_id=None, session_id=None):
        # Your existing code here...

        # Call the other functionality after the data is posted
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

        # Format response text if present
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

        return json.dumps(response)