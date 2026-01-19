import os
from django.conf import settings
import socketio

socket_io_client = socketio.Client()

socket_io_server_url = os.getenv('SOCKET_IO_SERVER', 'default_value')
token = os.getenv("SOCKET_AUTH_TOKEN")
try:
    socket_io_client.connect(socket_io_server_url,auth={'token': token})
    print(f"Connected to Socket.IO server at {socket_io_server_url}")
except Exception as e:
    print(f"Error connecting to Socket.IO server: {e}")
    
def get_extension_id(request):
    extension_url = settings.EXTENSTION_URL
    extension_id = settings.EXTENSION_ID
    extension_download_link = settings.EXTENSION_DOWNLOAD_LINK
    desktop_wallet_url = settings.DESKTOP_WALLET_URL
    iam_url = settings.IAM_URL
    socket_io_server = settings.SOCKET_IO_SERVER
    user_role = request.session.get('user_role')    
    
    return { 
        'extension_url': extension_url, 
        'extension_id': extension_id, 
        'iam_url' : iam_url, 
        "extension_download_link": extension_download_link,
        "desktop_wallet_url": desktop_wallet_url, 
        'socket_io_server': socket_io_server, 
        'user_role': user_role,
        "CDN_URL": settings.CDN_URL,
        "token": request.session.get("token", ""),
        "name": request.session.get("name", ""),
        "desktop_wallet_url": settings.DESKTOP_WALLET_URL,
        "user_id": request.session.get("id"),
        "source": request.GET.get("source"),
    }