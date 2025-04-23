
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
from .utils import csrf_to_uuid, time_since
from django.core.paginator import Paginator
from django.http import HttpResponseNotAllowed

# Initialize the Socket.IO client
socket_io_client = socketio.Client()

# Connect to the external Socket.IO server
socket_io_server_url = os.getenv('SOCKET_IO_SERVER', 'default_value')
try:
    socket_io_client.connect(socket_io_server_url)
except Exception as e:
    pass


def upload_documents(request):

    if request.method == 'GET':
        session_id = request.COOKIES.get('sessionid', 'no_session')
        user_id = request.session.get('user_id')
        is_employee = request.session.get('is_employee', False)
        user_email = request.session.get('email')
        is_employee = True
        user_name = request.session.get('name') or 'User'

        if user_id:
            chat_data = ChatData.objects.filter(user_id=user_id, session_id=session_id).last()
            if chat_data:
                chats = chat_data.chats
            else:
                chats = []
        else:
            chats = []
        side_bar_chats = ChatData.objects.filter(user_id=user_id).values('id', 'chats', 'created_at', 'session_id').order_by('-created_at')
        recent_messages, yesterday_messages, last_week_messages = time_since(side_bar_chats)
        return render(request, 'upload_document.html', {'user_id': user_id, 'user_email': user_email, 'is_employee': is_employee, 'user_name': user_name, 'socket_io_server_url':socket_io_server_url, 'chats': chats, 'recent_messages': recent_messages, 'yesterday_messages': yesterday_messages, 'last_week_messages': last_week_messages, 'id': uuid.uuid4(), 'session_id': session_id})
        
    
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
                status="Pending"
            )
            print('after inserting document: ', document)
            document_id = document.id
            print('document_id: ', document_id)
            socket_io_client.emit('global_model_training', {
                'user_id': user_id,
                'model_type': model_type,
                'document_id': str(document_id),
                'directory_path': os.path.dirname(document.document.path)
            })
            print('after emitting event')
            document.status= 'pending'
            document.save()
            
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
            EXTERNAL_API_URL = os.getenv('IAM_URL') + '/api/ext-verify-wallet-address'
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
                    request.session['is_employee'] = result['is_employee']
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
   url = os.getenv('CDN_URL')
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
                request.session.flush()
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

def availService(request):
    if request.method == 'POST':
        
        headers = {
            'Content-Type': 'application/json',
            'Cookie': 'csrftoken=' + request.COOKIES.get('csrftoken', '') + '; sessionid=bahx51u2m33plb382cudc8abzil5x96s',
            'Authorization': 'token ' + request.session.get('registration_token')
        }
        
        body = {
            'email': request.POST.get('email'),
            'service_name': 'Octa AI',
        }

        try:
            AVAIL_SERVICE_API_URL = os.getenv('IAM_URL') + '/api/start-service/?email='+request.POST.get('email')+'&service_name=Octa AI'

            response = requests.post(AVAIL_SERVICE_API_URL, json=body, headers=headers)
            result = response.json()
            if response.status_code == 200:
                return JsonResponse({'success': True, 'message': 'Service started successfully'}, status=200)
            return JsonResponse({'success': False, 'error': result['message']}, status=500)
        except Exception as exception:
            print('got error while calling IAM Avail Service API: ', exception)

def mobileOtpVerification(request):
    if request.method == 'POST':
        print('inside mobile otp verification')
        data = json.loads(request.body)
        
        headers = {
            'Content-Type': 'application/json',
            'Cookie': 'csrftoken=' + request.COOKIES.get('csrftoken', '') + '; sessionid=bahx51u2m33plb382cudc8abzil5x96s',
            'Authorization': 'token ' + request.session.get('registration_token')
        }

        body = {
            'email': request.session.get('user_email'),
            "contact_number": data.get("mobile_number"),
            'otp': data.get('otp')
        }

        print('body: ', body)

        try:
            PHONE_API_URL = os.getenv('IAM_URL') + '/api/verify-otp/'
            response = requests.post(PHONE_API_URL, json=body, headers=headers)
            result = response.json()
            
            if response.status_code == 200:
                return JsonResponse({'success': True, 'message': 'OTP verified successfully'}, status=200)
            
            error_messages = {}
            if 'error' in result:
                error_messages['error'] = result['error']

            return JsonResponse({'success': False, 'error': result['error']}, status=400)
        except Exception as exception:
            print('got error while calling IAM register API: ', exception)
    
    return render(request, 'signin.html', {'sign_up': True})

def emailOtpVerification(request):
    if request.method == 'POST':
        data = json.loads(request.body)
        
        headers = {
            'Content-Type': 'application/json',
            'Cookie': 'csrftoken=' + request.COOKIES.get('csrftoken', '') + '; sessionid=bahx51u2m33plb382cudc8abzil5x96s',
            'Authorization': 'token ' + request.session.get('registration_token')
        }

        body = {
            'email': data.get('email'),
            'otp': data.get('otp')
        }

        try:
            EMAIL_API_URL = os.getenv('IAM_URL') + '/api/verify-otp/'
            response = requests.post(EMAIL_API_URL, json=body, headers=headers)
            result = response.json()
            
            if response.status_code == 200:
                return JsonResponse({'success': True, 'message': 'OTP verified successfully'}, status=200)
            
            error_messages = {}
            if 'error' in result:
                error_messages['error'] = result['error']

            return JsonResponse({'success': False, 'error': result['error']}, status=400)
        except Exception as exception:
            print('got error while calling IAM register API: ', exception)
    
    return render(request, 'signin.html', {'sign_up': True})

def signup(request):
    if request.method == 'POST':
        headers = {
            'Content-Type': 'application/json',
            'Cookie': 'csrftoken=' + request.COOKIES.get('csrftoken', '') + '; sessionid=bahx51u2m33plb382cudc8abzil5x96s'
        }

        data = {
            'first_name': request.POST.get('firstName'),
            'last_name': request.POST.get('lastName'),
            'email': request.POST.get('email'),
            'password': request.POST.get('password'),
            'confirm_password': request.POST.get('confirm_password'),
            'contact_number': request.POST.get('contactNo'),
            'country_flag': request.POST.get('countryCode'),
            'service_name': 'Octa AI'
        }

        try:
            REGISTER_API_URL = os.getenv('IAM_URL') + '/api/register/'
            response = requests.post(REGISTER_API_URL, json=data, headers=headers)
            result = response.json()
            
            if response.status_code == 201:
                # return render(request, 'signin.html', {'sign_up': False})
                request.session['user_email'] = data['email']
                request.session['user_mobile_number'] = request.POST.get('countryCode') + request.POST.get('contactNo')
                request.session['registration_token'] = result['token']
                request.session['registration_user_id'] = result['user_id']
                print('token: ', result['token'])
                print('user_id: ', result['user_id'])
                return JsonResponse({'message': 'Registration successful'}, status=201)
            
            result = response.json()
            error_messages = {}
            for field in data.keys():
                if field in result:
                    error_messages[field] = result[field][0]
            return JsonResponse(error_messages, status=400)
        except Exception as exception:
            print('got error while calling IAM register API: ', exception)
    return render(request, 'signin.html', {'sign_up': True})

def resendOtp(request):
    if request.method == 'POST':
        email = request.session.get('user_email')

        headers = {
            'Content-Type': 'application/json',
            'Cookie': 'csrftoken=' + request.COOKIES.get('csrftoken', '') + '; sessionid=bahx51u2m33plb382cudc8abzil5x96s'
        }
        
        EMAIL_API_URL = os.getenv('IAM_URL') + '/api/resend-otp/'

        response = requests.post(EMAIL_API_URL, json={'email': 'ejaz@finloge.com'}, headers=headers)

        result = response.json()

        if response.status_code == 200:
            return JsonResponse({'message': 'OTP sent successful'}, status=200)
        return JsonResponse({'message': 'Internal Server Error'}, status=500)
        
def delete_user(request):
    print('insinde delte user fnction: ', request.method)
    if request.method == 'POST' and request.POST.get('_method') == 'DELETE':
        headers = {
            'Content-Type': 'application/json',
            'Cookie': 'csrftoken=' + request.COOKIES.get('csrftoken', '') + '; sessionid=bahx51u2m33plb382cudc8abzil5x96s',
            'Authorization': 'token ' + request.session.get('registration_token')
        }

        DELETE_USER_API_URL = os.getenv('IAM_URL') + '/api/delete-user/'

        response = requests.delete(DELETE_USER_API_URL, headers=headers)
        result = response.json()

        print('respnse: ', response.json())
        print('status code: ', response.status_code)
        if response.status_code == 200:
            request.session.pop('user_email', None)
            request.session.pop('registration_token', None)
            return redirect('signup')
        return JsonResponse({'message': 'Internal Server Error'}, status=500)
    return HttpResponseNotAllowed(['POST'])

def login_qr_code(request):
    if request.method == 'GET':
        headers = {
            'Content-Type': 'application/json',
            'Cookie': 'csrftoken=' + request.COOKIES.get('csrftoken', '') + '; sessionid=bahx51u2m33plb382cudc8abzil5x96s',
            'Authorization': 'token ' + request.session.get('registration_token')
        }

        QR_CODE_API_URL = os.getenv('IAM_URL') + '/api/login-details/'

        response = requests.get(QR_CODE_API_URL, headers=headers)
        result = response.json()
        print('result: ', result)

        if response.status_code == 200:
            return JsonResponse(result, status=200)
        return JsonResponse({'message': 'Internal Server Error'}, status=500)

def signupsteps(request):
    mobile_number = request.session.get('user_mobile_number')
    email = request.session.get('user_email')
    session_id = str(request.COOKIES.get('sessionid', "no_session"))
    registration_token = request.session.get('registration_token')
    registration_user_id = request.session.get('registration_user_id')
    return render(request, 'signup-steps.html', {'email': email, 'mobile_number': mobile_number, 'session_id': session_id , 'registration_token': registration_token, 'registration_user_id': registration_user_id, 'socket_io_server_url':socket_io_server_url})

def settings(request):
    return render(request, 'settings.html', {'sidebar_active_tab': 'settings'})

def employee_landing(request):
    user_id = request.session.get('user_id')
    is_employee = request.session.get('is_employee')
    is_employee = True
    if not user_id:
        return render(request, 'signin.html')
    if not is_employee:
        return redirect('upload_documents')
    documents = Document.objects.filter(user_id=user_id).order_by('-created_at').values('id', 'document', 'status', 'created_at', 'title', 'model_type')
    paginator = Paginator(documents, 10)
    page_number = request.GET.get('page')
    active_tab = request.GET.get('tab')

    if active_tab is None:
        active_tab = 'all'

    page_obj = paginator.get_page(page_number)

    completed_documents = documents.filter(status = 'Trained')
    completed_paginator = Paginator(completed_documents, 10)
    completed_page_obj = completed_paginator.get_page(page_number)

    failed_documents = documents.filter(status = 'Failed')
    failed_paginator = Paginator(failed_documents, 10)
    failed_page_obj = failed_paginator.get_page(page_number)
    return render(request, 'employee-landing.html', {'user_id': user_id, 'documents': documents, 'socket_io_server_url': socket_io_server_url, 'page_obj': page_obj, 'completed_page_obj': completed_page_obj, 'failed_page_obj': failed_page_obj, 'active_tab': active_tab, 'sidebar_active_tab': 'fine_tuning'})

# @csrf_exempt
def query(request, id=''):
    if request.method == 'POST':
        query_text = request.POST.get('query_text')
        model_type = request.POST.get('model_type')
        user_id = request.session.get('user_id')
        csrf_token = request.POST.get('csrfmiddlewaretoken')
        if not query_text:
            return JsonResponse({"error": "'query_text' is required"}, status=400)
        if user_id:
            user_id=user_id
            # model_type = "Employee"
        else:
            user_id = csrf_to_uuid(csrf_token)
            # model_type = "User"
        session_id = str(request.COOKIES.get('sessionid', None))
        chat_data_count= ChatData.objects.filter(id=id).count()
        if chat_data_count > 0:
            chat_data, created = ChatData.objects.get_or_create(user_id=user_id, id=id)
            chat_data.chats.append({'Owner': 'User', 'Message': query_text, 'Timestamp': datetime.datetime.now().isoformat()})
            chat_data.save()
        else:
            chat_data, created = ChatData.objects.get_or_create(user_id=user_id, session_id=session_id)
            chat_data.chats.append({'Owner': 'User', 'Message': query_text, 'Timestamp': datetime.datetime.now().isoformat()})
            chat_data.save()
        # user_id = user_id
        # model_type = model_type

        socket_io_client.emit('model-query', {'user_id': user_id, 'query_text': query_text, 'model_type': model_type, 'id': str(chat_data.id), 'csrf_token': csrf_token})
        return JsonResponse({"message": "event trigerred successfully"}, status=200)

# # Listen for a response
@socket_io_client.on('model-query')
def query_response(data):
    print('data from model-query: ', data)
    # user_id = data['user_id']
    user_id = data.get('user_id')
    # session_id = data['session_id']
    # id = data['id']
    id = data.get('id')
    # print('session_id: ', session_id)
    # chat_data = ChatData.objects.get(user_id=user_id, session_id = session_id)
    try:
        chat_data = ChatData.objects.get(user_id=user_id, id=id)
        chat_data.chats.append({'Owner': 'AI BOT', 'Message': data['response']['response'], 'Timestamp': datetime.datetime.now().isoformat()})
        chat_data.save()
    except:
        chat_data = []
    return JsonResponse({"message": "got the response"}, status=200)

@socket_io_client.on('global_model_training')
def upload_document_response(data):
    print('data: ', data)
    # response = data['response']
    response = data.get('response')
    print('response from global model training event: ', str(response).lower())
    if response:
        print('insinde response')
        if str(response).lower() == 'rag created':
            print('inside rag created if')
            Document.objects.filter(id=data['document_id']).update(status='Trained')
        else:
            print('inside rag created else')
            Document.objects.filter(id=data['document_id']).update(status='Failed')
    return JsonResponse({"message": "got the response"}, status=200)

def get_session_chat(request, id):
    session_id = request.COOKIES.get('sessionid', None)
    user_id = request.session.get('user_id')
    if user_id:
        chat_data = ChatData.objects.filter(id=id).last()
        if chat_data:
            chats = chat_data.chats
        else:
            chats = []
    else:
        chats = []
    side_bar_chats = ChatData.objects.filter(user_id=user_id).values('id', 'chats', 'created_at', 'session_id').order_by('-created_at')
    recent_messages, yesterday_messages, last_week_messages = time_since(side_bar_chats)
    return render(request, 'upload_document.html', {'user_id': user_id,'socket_io_server_url':socket_io_server_url, 'chats': chats, 'recent_messages': recent_messages, 'yesterday_messages': yesterday_messages, 'last_week_messages': last_week_messages, 'id': id})

def fetch_recent_messages(request):
    if request.method == 'GET':
        user_id = request.session.get('user_id')

        recent_messages = []
        yesterday_messages = []
        last_week_messages = []
        if user_id:
            side_bar_chats = ChatData.objects.filter(user_id=user_id).values('id', 'chats', 'created_at', 'session_id').order_by('-created_at')
            recent_messages, yesterday_messages, last_week_messages = time_since(side_bar_chats)
        
        return JsonResponse({
            'recent_messages': recent_messages,
            'yesterday_messages': yesterday_messages,
            'last_week_messages': last_week_messages,
        })
    
def create_new_chat(request):
    user_id = request.session.get('user_id')
    user_name = request.session.get('name')
    user_email = request.session.get('email')
    request.session.flush()
    request.session['user_id'] = user_id
    request.session['name'] = user_name
    request.session['email'] = user_email
    request.session.save()
    return redirect('/')


def usage(request):
    return render(request, 'usage.html', {'sidebar_active_tab': 'usage'})