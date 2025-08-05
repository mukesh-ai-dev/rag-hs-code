import graphene
from graphene import ObjectType
import json

class QueryType(ObjectType):
    dummy = graphene.String()

    def resolve_dummy(self, info):
        return "Dummy field for GraphQL schema requirement"

class QueryResponseType(graphene.ObjectType):
    user_id = graphene.String()
    session_id = graphene.String()
    model_type = graphene.String()
    response = graphene.String()
    id = graphene.String()
    csrf_token = graphene.String()

    def __init__(self, user_id, session_id, model_type, response, id, csrf_token):
        self.user_id = user_id
        self.session_id = session_id
        self.model_type = model_type
        self.response = str(response)
        self.id = id
        self.csrf_token = csrf_token

class MutationType(graphene.ObjectType):
    postData = graphene.Field(QueryResponseType,
        query_text=graphene.String(required=True),
        rag_id=graphene.String(required=True),
        user_id=graphene.String(),
        session_id=graphene.String(),
        history_id=graphene.String(),
        csrf_token=graphene.String()
    )

    def resolve_postData(self, info, query_text, rag_id, user_id=None, session_id=None, history_id=None, csrf_token=None):
        # Call on_message_query function
        data = {
            "query_text": query_text,
            "model_type": rag_id,
            "user_id": user_id,
            "session_id": session_id,
            "id": history_id,
            "csrf_token": csrf_token
        }
        print("Processing data by graphql:", data)
        from .socket_data import on_message_query
        response = on_message_query(data)
        print("Response from on_message_query:", response)  # Debugging step to see the response
        try:
            response = json.loads(response)
        except json.JSONDecodeError:
            response = {"error": "Invalid JSON response"}

        return QueryResponseType(
            user_id=response.get("user_id", ""),
            session_id=response.get("session_id", ""),
            model_type=response.get("model_type", ""),
            response=response.get("response", ""),
            id=response.get("id", ""),
            csrf_token=response.get("csrf_token", "")
        )

schema = graphene.Schema(query=QueryType, mutation=MutationType)