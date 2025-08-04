import socketio
import json
from declaration_delay import declaration_graphql_query

# Initialize the Socket.IO client
socket_io_client = socketio.Client()

# Connect to the external Socket.IO server
socket_io_server_url = 'https://websocket.finloge.com/'
print(f"Connecting to Socket.IO server at {socket_io_server_url}")
try:
    socket_io_client.connect(socket_io_server_url)
except Exception as e:
    print(f"Socket.IO connection failed: {str(e)}")

def send_graphql_data(declaration_id, model_type="RiskEngine"):
    """
    Fetches GraphQL data for a given declaration_id and sends it to the WebSocket server.
    
    Args:
        declaration_id (str): The ID of the declaration to fetch.
        model_type (str): The type of model to send with the query (default: "RiskEngine").
    """
    # Fetch GraphQL data from declaration_delay.py
    graphql_data = declaration_graphql_query(declaration_id)
    
    # Prepare the data to send
    payload = {
        "query_text": json.dumps(graphql_data),  # Convert GraphQL data to JSON string
        "model_type": model_type
    }
    
    # Send data to WebSocket server
    try:
        socket_io_client.emit('model-query', payload)
        print(f"Sent data to WebSocket server: {payload}")
    except Exception as e:
        print(f"Failed to send data to WebSocket server: {str(e)}")

# Example usage
if __name__ == "__main__":
    declaration_id = "d973143e-75f4-4c55-bde1-7f2d006956e9"  # Replace with actual ID
    model_type = "RiskEngine"  # Can be dynamically changed
    send_graphql_data(declaration_id, model_type)