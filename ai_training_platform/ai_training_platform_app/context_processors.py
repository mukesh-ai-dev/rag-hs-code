import os
from django.conf import settings
import socketio

# Initialize the Socket.IO client
socket_io_client = socketio.Client()

# Connect to the external Socket.IO server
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
    desktop_wallet_ports = settings.DESKTOP_WALLET_PORTS
    desktop_wallet_protocol = settings.DESKTOP_WALLET_PROTOCOL
    iam_url = settings.IAM_URL
    socket_io_server = settings.SOCKET_IO_SERVER
    user_role = request.session.get('user_role')
    
    # Format ports as comma-separated string for JavaScript array
    if isinstance(desktop_wallet_ports, str):
        # If it's already a string like "3000,3001,3002", use it as is
        ports_str = desktop_wallet_ports
    else:
        # If it's a list, convert to string
        ports_str = ','.join(map(str, desktop_wallet_ports)) if isinstance(desktop_wallet_ports, list) else str(desktop_wallet_ports)
    
    return { 'extension_url': extension_url,
             'extension_id': extension_id,
             'iam_url' : iam_url, 
             "extension_download_link": extension_download_link,
             "desktop_wallet_url": desktop_wallet_url, 
             'desktop_wallet_ports': ports_str, 
             'desktop_wallet_protocol': desktop_wallet_protocol, 
             'socket_io_server': socket_io_server, 
             'user_role': user_role,
             "CDN_URL": settings.CDN_URL}