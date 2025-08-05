import graphene
import json
from graphene_django import DjangoObjectType
from .socket_data import query_system, upload_documents, get_notice_html

class QueryType(graphene.ObjectType):
    model_query = graphene.String(
        query_text=graphene.String(required=True),
        user_id=graphene.String(),
        session_id=graphene.String(),
        rag_id=graphene.String(required=True)
    )

    def resolve_model_query(self, info, query_text, rag_id, user_id=None, session_id=None):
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

        return json.dumps(response)


class MutationType(graphene.ObjectType):
    global_model_training = graphene.String(
        directory_path=graphene.String(required=True),
        user_id=graphene.String(),
        rag_id=graphene.String(required=True)
    )

    def resolve_global_model_training(self, info, directory_path, rag_id, user_id=None):
        if rag_id == "RiskEngine":
            response = upload_documents(directory_path, rag_id, None)
        else:
            response = upload_documents(directory_path, rag_id, user_id)

        return json.dumps(response)


schema = graphene.Schema(query=QueryType, mutation=MutationType)