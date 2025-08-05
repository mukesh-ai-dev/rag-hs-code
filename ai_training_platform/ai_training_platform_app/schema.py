import graphene


class MutationType(graphene.ObjectType):
    postData = graphene.String(
        query_text=graphene.String(required=True),
        rag_id=graphene.String(required=True),
        user_id=graphene.String(),
        session_id=graphene.String(),
        history_id=graphene.String(),
        csrf_token=graphene.String()
    )

    def resolve_postData(self, info, query_text, rag_id, user_id=None, session_id=None, history_id=None, csrf_token=None):
        data = {
            "query_text": query_text,
            "model_type": rag_id,
            "user_id": user_id,
            "session_id": session_id,
            "id": history_id,
            "csrf_token": csrf_token
        }
        from .socket_data import on_message_query
        on_message_query(data)
        return "Data processed successfully"

class QueryType(graphene.ObjectType):
    dummy = graphene.String()

    def resolve_dummy(self, info):
        return "Dummy field for GraphQL schema requirement"

schema = graphene.Schema(query=QueryType, mutation=MutationType)