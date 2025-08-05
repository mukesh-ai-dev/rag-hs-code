import json
import graphene
from ai_training_platform_app.socket_data import query_system, get_notice_html


class Query(graphene.ObjectType):
    model_query = graphene.JSONString(
        query_text=graphene.String(required=True),
        model_type=graphene.String(required=True),
        user_id=graphene.String(),
        session_id=graphene.String(),
        csrf_token=graphene.String(),
        id=graphene.String()
    )

    def resolve_model_query(self, info, query_text, model_type, user_id=None, session_id=None, csrf_token=None, id=None):
        try:
            if model_type == "RiskEngine":
                query_text = json.dumps({
                    "declaration_details": query_text,
                    "question": "Give me all suggestions on this declaration details data : Is it risky or not? If yes, provide details of the fields that are risky. If no, provide details of the fields that are good and non-risky. Also, provide all department details."
                })
                response = query_system(query_text, rag_id=model_type)
            else:
                response = query_system(query_text, user_id, session_id, model_type)

            # Format the response
            if response and "RiskEngine" in response:
                response["RiskEngine"]["rag_response"] = get_notice_html(str(response["RiskEngine"]["rag_response"]))
                return json.dumps(response["RiskEngine"])
            elif response and "response" in response:
                if isinstance(response['response'], dict) and 'response' in response['response']:
                    formatted_text = get_notice_html(response['response']['response'])
                else:
                    formatted_text = get_notice_html(str(response['response']))
                response['response'] = formatted_text
                return json.dumps(response)

            return json.dumps({"error": "No response generated."})

        except Exception as e:
            return json.dumps({"error": str(e)})

schema = graphene.Schema(query=Query)
