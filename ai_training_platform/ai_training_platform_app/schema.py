import graphene
from graphene import ObjectType
import json
import traceback
from graphql import GraphQLError

def authenticate_request(info):
    # Get the Authorization header from the request
    auth_header = info.context.headers.get('Authorization')
    print("Authorization header:", auth_header)  # Debugging step to see the header
    # Check if the Authorization header is present and valid
    if not auth_header or not auth_header.startswith('Bearer '):
        raise GraphQLError('Unauthorized')

    # Extract the token from the Authorization header
    token = auth_header.split(' ')[1]

    # Validate the token (you can replace this with your own validation logic)
    if token != '2104abc2000abc':
        raise GraphQLError('Invalid token')

class QueryType(ObjectType):
    """Dummy query for GraphQL schema requirement"""
    dummy = graphene.String()

    def resolve_dummy(self, info):
        return "Dummy field for GraphQL schema requirement"

class QueryResponseType(graphene.ObjectType):
    """Response type for postData mutation"""
    user_id = graphene.String()
    session_id = graphene.String()
    model_type = graphene.String()
    response = graphene.String()
    id = graphene.String()

    def __init__(self, user_id, session_id, model_type, response, id):
        self.user_id = user_id
        self.session_id = session_id
        self.model_type = model_type
        self.response = str(response)
        self.id = id

class MutationType(graphene.ObjectType):
    """Mutation type for postData"""
    postData = graphene.Field(QueryResponseType,
        query_text=graphene.String(required=True),
        rag_id=graphene.String(required=True),
        user_id=graphene.String(),
        session_id=graphene.String(),
        history_id=graphene.String(),
    )

    def resolve_postData(self, info, query_text, rag_id, user_id=None, session_id=None, history_id=None):
        try:
            # Authenticate the request
            authenticate_request(info)

            data = {
                "query_text": query_text,
                "model_type": rag_id,
                "user_id": user_id,
                "session_id": session_id,
                "id": history_id
            }
            from ai_training_platform_app.graphql_data import on_message_query
            response = on_message_query(data)
            response = json.loads(response)
            return QueryResponseType(
                user_id=response.get("user_id", ""),
                session_id=response.get("session_id", ""),
                model_type=response.get("model_type", ""),
                response=response.get("response", ""),
                id=response.get("id", ""),
            )
        except GraphQLError as e:
            raise e
        except Exception as e:
            traceback.print_exc()
            return QueryResponseType(
                user_id="",
                session_id="",
                model_type="",
                response=f"Error: {str(e)}",
                id="",
            )

schema = graphene.Schema(query=QueryType, mutation=MutationType)