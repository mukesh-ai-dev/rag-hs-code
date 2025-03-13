from django.conf import settings
import socketio

# Initialize the Socket.IO client
socket_io_client = socketio.Client(logger=True, engineio_logger=True)

# Connect to the external Socket.IO server
socket_io_server_url = 'https://websocket.finloge.com'
try:
    socket_io_client.connect(socket_io_server_url)
    print(f"Connected to Socket.IO server at {socket_io_server_url}")
except Exception as e:
    print(f"Error connecting to Socket.IO server: {e}")

def get_extension_id(request):
    extension_id = settings.EXTENSION_ID
    iam_url = settings.IAM_URL
    socket_io_server = settings.SOCKET_IO_SERVER
    
    return {'extension_id': extension_id, 'iam_url' : iam_url, 'socket_io_server': socket_io_server}