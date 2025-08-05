import graphene
from .utils import process_data

class MutationType(graphene.ObjectType):
    post_data = graphene.String(
        query_text=graphene.String(required=True),
        rag_id=graphene.String(required=True),
        user_id=graphene.String(),
        session_id=graphene.String(),
        history_id=graphene.String(),
        csrf_token=graphene.String()
    )

    def resolve_post_data(self, info, query_text, rag_id, user_id=None, session_id=None, history_id=None, csrf_token=None):
        data = {
            "query_text": query_text,
            "model_type": rag_id,
            "user_id": user_id,
            "session_id": session_id,
            "id": history_id,
            "csrf_token": csrf_token
        }
        process_data(data)
        return "Data processed successfully"

schema = graphene.Schema(query=MutationType)