
import os
from django.db.models import F
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status
from .models import Document, ChatData
from django.http import JsonResponse
from .forms import DocumentUploadForm
from django.shortcuts import render,redirect
import requests
from django.conf import settings
from django.http import HttpResponse
import json
import shutil
from django.views.decorators.csrf import csrf_exempt
import socketio
from django.http import JsonResponse
import datetime
import uuid
import hashlib
import pytz
from datetime import timedelta
from django.utils import timezone

# Initialize the Socket.IO client
socket_io_client = socketio.Client()

# Connect to the external Socket.IO server
socket_io_server_url = os.getenv('SOCKET_IO_SERVER', 'default_value')
try:
    socket_io_client.connect(socket_io_server_url)
except Exception as e:
    pass

#  Listening for incoming messages from the WebSocket server
@socket_io_client.on('global_model_training')
def handle_received_message(data):
    print(" Received data from WebSocket:", data)

def upload_documents(request):

    if request.method == 'GET':
        user_id = request.session.get('user_id')
        try:
            if user_id:
                chat_data = ChatData.objects.get(user_id=user_id)
                chats = chat_data.chats
            else:
                chats = []
            recent_messages, yesterday_messages, last_week_messages = time_since(chats)
            return render(request, 'upload_document.html', {
                'user_id': user_id,
                'socket_io_server_url': socket_io_server_url,
                'chats': chats,
                'recent_messages': recent_messages,
                'yesterday_messages': yesterday_messages,
                'last_week_messages': last_week_messages
            })
        except ChatData.DoesNotExist:
            return render(request, 'upload_document.html', {
                'user_id': user_id,
                'socket_io_server_url': socket_io_server_url,
                'chats': [],
                'recent_messages': [],
                'yesterday_messages': [],
                'last_week_messages': []
            })
        except Exception as e:
            # Log the error for debugging purposes
            print(f"Error in GET request: {e}")
            return render(request, 'upload_document.html', {
                'user_id': user_id,
                'socket_io_server_url': socket_io_server_url,
                'chats': [],
                'recent_messages': [],
                'yesterday_messages': [],
                'last_week_messages': [],
                'error': "An unexpected error occurred."
            })

    if request.method == 'POST':
        directory_path = request.FILES.get("upload_document")
        user_id = request.session.get("user_id")
        
        if not directory_path:
            return JsonResponse({"error": "No document uploaded"}, status=400)

        if not user_id:
            return render(request, 'signin.html')
        
        try:
            model_type = request.POST.get("model_type")
            title = request.POST.get("title")
            document = Document.objects.create(
                user_id=user_id,
                document=directory_path,
                title=title,
                model_type=model_type,
                status="pending"
            )

            socket_io_client.emit('global_model_training', {
                'user_id': user_id,
                'rag_id': model_type,
                'directory_path': os.path.dirname(document.document.path)
            })
            return redirect('employee_landing')

        except Document.DoesNotExist:
            return JsonResponse({"error": "Document creation failed"}, status=400)
        except Exception as e:
            # Log the error for debugging purposes
            print(f"Error in POST request: {e}")
            return JsonResponse({"error": str(e)}, status=500)

def global_model_training(request):
    if request.method == 'POST':
        directory_path = request.FILES.get("directory_path")
        user_id = request.data.get("user_id")
        
        if not directory_path or not user_id:
            return Response({"error": "Both 'directory_path' and 'user_id' are required"}, status=status.HTTP_400_BAD_REQUEST)
        
        # user = request.session.get("user_id")
        # document = Document.objects.create(
        #     user_id=user_id,
        #     document=directory_path,
        #     status="pending"
        # )

        socket_io_client.emit('global_model_training', {
            'user_id': user_id,
            'directory_path': directory_path      # Sending document path
        })
        
        return Response({
            "message": "Documents uploaded and trained successfully!",
            "user_id": user_id
        }, status=status.HTTP_200_OK)

#wallet manager function
@csrf_exempt
def fetch_user_info(request):
    if request.method == 'POST':
        try:
            token = json.loads(request.body).get('token')
            if not token:
                return JsonResponse({'message': 'No accounts provided'}, status=400)

            headers = {
                'Content-Type': 'application/json',
                'Authorization': 'Bearer ' + token
            }
            EXTERNAL_API_URL = settings.IAM_URL + '/api/ext-verify-wallet-address'
            response = requests.post(EXTERNAL_API_URL, headers=headers)
            print("result",response)
            if response.status_code == 200:
                result = response.json()
                print(result, "result")

                if result['status'] == 'success':
                    request.session['wallet_address'] = result['walletAddress']
                    request.session['name'] = result['fullName']
                    request.session['user_id'] = result['id']
                    request.session['email'] = result['email']
                    # request.session['username'] = result['username']
                    request.session['token'] = token
                    request.session['services'] = result.get("services")
                    return JsonResponse({'status': 'success', 'user': result})
                return JsonResponse({'status': 'error', 'message': 'You dont have access to this service'}, status=200)

            else:
                return JsonResponse({'status': 'error', 'message': 'External API call failed'}, status=response.status_code)

        except ValueError:
            return JsonResponse({'status': 'error', 'message': 'Failed to decode JSON from response'}, status=500)

        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

    return JsonResponse({'status': 'error', 'message': 'Invalid request method'}, status=405)

def proxy_walletmanager(request):
   url = settings.CDN_URL
   response = requests.get(url)
   return HttpResponse(response.content, content_type="application/javascript")

def delete_session(request):
    """
    This view deletes the user session and either returns a JSON response (if AJAX)
    or redirects to the homepage (if a normal request).
    """
    try:
        if 'wallet_address' in request.session:
            request.session.flush()

            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({"status": "success", "message": "Wallet address removed from session"}, status=200)
            else:
                return redirect('/')

        else:
            if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return JsonResponse({"status": "error", "message": "No wallet address found in session"}, status=400)
            else:
                return redirect('/')

    except Exception as e:
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            return JsonResponse({"status": "error", "message": f"Failed to delete session: {str(e)}"}, status=500)
        else:
            return redirect('/')
        
def delete_cookie(request):
    """
    This view deletes the specified cookies from the user's browser.
    Inputs: None (uses cookies from the request)
    Returns: JSON response with success or error message.
    """
    try:
        response = HttpResponse({"message": "Cookies deleted"}, status=200)

        response.delete_cookie('wallet_address')
        response.delete_cookie('name')

        return response
    except Exception as e:
        return JsonResponse({"message": f"Failed to delete cookies: {str(e)}"}, status=500)
    
   
# Create a Socket.IO client


# # Send a message to the server (this could be any data, e.g., a query)
# sio.emit('query', {'user_id': '12345', 'query_text': 'What is the trade agreement with Cambodia?'})

# # Listen for a response
# @sio.event
# def query_response(data):
#     print(f"Received response: {data['response']}")
#     # Handle the response in your Django backend (e.g., save to database, etc.)
#     # You can also send a response back to the frontend via JsonResponse

# def handle_query(request):
#     # Example view that sends data to the WebSocket server
#     sio.emit('query', {'user_id': '12345', 'query_text': 'What is the trade agreement with Cambodia?'})
    
#     # Optionally, return a response to the client
#     return JsonResponse({"message": "Query sent successfully"})



def signin(request):
    return render(request, 'signin.html')


def employee_landing(request):
    user_id = request.session.get('user_id')
    if not user_id:
        return render(request, 'signin.html')
    documents = Document.objects.filter(user_id=user_id).order_by('-created_at').values('document', 'status')
    return render(request, 'employee-landing.html', {'user_id': user_id, 'documents': documents})

# @csrf_exempt
def query(request):
    if request.method == 'POST':
        query_text = request.POST.get('query_text')
        user_id = request.session.get('user_id')
        if not query_text:
            return JsonResponse({"error": "'query_text' is required"}, status=400)
        if user_id:
            user_id=user_id
            model_type = "Employee"
        else:
            user_id = csrf_to_uuid(request.POST.get('csrfmiddlewaretoken'))
            model_type = "User"
        chat_data, created = ChatData.objects.get_or_create(user_id=user_id)
        chat_data.chats.append({'Owner': 'User', 'Message': query_text, 'Timestamp': datetime.datetime.now().isoformat()})
        chat_data.save()
        user_id = user_id
        model_type = model_type

        socket_io_client.emit('model-query', {'user_id': user_id, 'query_text': query_text, 'rag_id': model_type})
        return JsonResponse({"message": "event trigerred successfully"}, status=200)
    
def csrf_to_uuid(csrf_token):
    hashed_token = hashlib.sha256(csrf_token.encode('utf-8')).hexdigest()
    
    csrf_uuid = uuid.UUID(hashed_token[:32])
    
    return str(csrf_uuid)

# # Listen for a response
@socket_io_client.on('model-query')
def query_response(data):
    user_id = data['user_id']
    chat_data = ChatData.objects.get(user_id=user_id)
    chat_data.chats.append({'Owner': 'AI BOT', 'Message': data['response'], 'Timestamp': datetime.datetime.now().isoformat()})
    chat_data.save()
    return JsonResponse({"message": "got the response"}, status=200)

def time_since(chats):
    dubai_timezone = pytz.timezone('Asia/Dubai')
    
    now_dubai = timezone.localtime(timezone.now(), dubai_timezone)
    recent_messages = []
    yesterday_messages = []
    last_week_messages = []
    for chat in chats:
        chat_timestamp = datetime.datetime.strptime(chat['Timestamp'], '%Y-%m-%dT%H:%M:%S.%f')
        if chat_timestamp.tzinfo is None:
            chat_timestamp = dubai_timezone.localize(chat_timestamp)
        chat_time = timezone.localtime(chat_timestamp, dubai_timezone)
        diff = now_dubai - chat_time

        if diff < timedelta(hours=24):
            recent_messages.append(chat)
        elif diff < timedelta(hours=48):
            yesterday_messages.append(chat)
        else:
            last_week_messages.append(chat)
        
    return recent_messages, yesterday_messages, last_week_messages