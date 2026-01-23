import datetime
import hashlib
import json
import logging
import os
import shutil
import traceback
import uuid
from datetime import timedelta
from io import BytesIO
from pathlib import Path

import pytz
import requests
import socketio
from bs4 import BeautifulSoup
from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F, Q
from django.http import HttpResponse, HttpResponseNotAllowed, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST, require_http_methods
from gtts import gTTS
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from ai_training_platform_app.llm_assessment_criterias.smart_objective_llm import (
    get_evaluation_criteria,
)

from .forms import DocumentUploadForm
from .models import ChatData, Document, RiskSummary, RiskyWord, RiskyWordSynonym
from .serializers import RiskyWordSerializer, RiskyWordSynonymSerializer
from .utils import csrf_to_uuid, time_since

logger = logging.getLogger(__name__)

socket_io_client = socketio.Client()
socket_io_server_url = os.getenv("SOCKET_IO_SERVER", "default_value")
token = os.getenv("SOCKET_AUTH_TOKEN")

try:
    socket_io_client.connect(socket_io_server_url, auth={"token": token})
except Exception:
    pass


def upload_documents(request):
    session_id = request.COOKIES.get('sessionid', 'no_session')
    user_id = request.session.get('user_id')
    is_employee = request.session.get('is_employee', False)
    user_email = request.session.get('email')
    is_employee = True
    user_name = request.session.get('name') or 'User'

    chats = []
    if user_id:
        chat_data = ChatData.objects.filter(user_id=user_id, session_id=session_id,is_deleted=False).last()
        chats = chat_data.chats if chat_data else []

    side_bar_chats = ChatData.objects.filter(user_id=user_id,is_deleted=False).values('id', 'chats', 'created_at', 'session_id').order_by('-created_at')

    recent_messages, yesterday_messages, last_week_messages = time_since(side_bar_chats)

    context = {
        'user_id': user_id,
        'user_email': user_email,
        'is_employee': is_employee,
        'user_name': user_name,
        'socket_io_server_url': socket_io_server_url,
        'chats': chats,
        'recent_messages': recent_messages,
        'yesterday_messages': yesterday_messages,
        'last_week_messages': last_week_messages,
        'id': uuid.uuid4(),
        'session_id': session_id
    }
    return render(request, 'upload_document.html', context)

@require_POST
def text_to_speech_stream(request):
    """
    Receives text from frontend, converts to speech (MP3),
    and streams the audio directly without storing.
    """
    text = request.POST.get("text")
    if not text:
        return JsonResponse({"error": "No text provided"}, status=400)
    
    plain_text = BeautifulSoup(text, "html.parser").get_text().strip()
    
    lang_code = "ar" if any("\u0600" <= c <= "\u06FF" for c in plain_text) else "en"

    mp3_fp = BytesIO()
    tts = gTTS(text=text, lang=lang_code)
    tts.write_to_fp(mp3_fp)
    mp3_fp.seek(0)

    # Return MP3 file as response
    return HttpResponse(mp3_fp, content_type="audio/mpeg")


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
                    if "octa ai" in result.get("services", []):
                        request.session['wallet_address'] = result['walletAddress']
                        request.session['name'] = result['fullName']
                        request.session['user_id'] = result['id']
                        request.session['email'] = result['email']
                        request.session['is_employee'] = result['is_employee']
                        # request.session['username'] = result['username']
                        request.session['register_token'] = result['register_token']
                        request.session['token'] = token
                        request.session['services'] = result.get("services")
                        request.session['user_role'] = result['octa ai_role']
                        return JsonResponse({'status': 'success', 'user': result})
                    else:                        
                        request.session['popup_flag'] = True
                        request.session['services'] = result.get("services")                                                
                        return JsonResponse({'status': 'error', 'message': 'You dont have access to this service'}, status=200)
                return JsonResponse({'status': 'error', 'message': 'You dont have access to this service'}, status=200)

            else:
                return JsonResponse({'status': 'error', 'message': 'External API call failed'}, status=response.status_code)

        except ValueError:
            return JsonResponse({'status': 'error', 'message': 'Failed to decode JSON from response'}, status=500)

        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=500)

    return JsonResponse({'status': 'error', 'message': 'Invalid request method'}, status=405)

def check_token(request):
    """
    Validates the session token by calling the IAM auth endpoint and returns
    a 200 or 401 response based on authentication success.
    """
    token = request.session.get("token")
    email = request.session.get("email")
    header = {"Authorization": f"Bearer {token}"}
    response = requests.get(
        f"{settings.IAM_URL}/api/ext-check-auth?email={email}",
        headers=header,
        timeout=(5, 30),  # (connect timeout, read timeout)
    )
    if response.status_code == 200:
        return Response({"status": 200}, status=status.HTTP_200_OK)
    else:
        return Response({"status": 401}, status=status.HTTP_401_UNAUTHORIZED)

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

def signin(request):

    if "source" in request.GET:
        return render(request, "loader.html")
    
    """Render the sign-in page (GET only)."""
    return render(request, 'signin.html')

@require_POST
def availService(request):
    """
    Handle POST request to start a service via IAM API.
    """
    email = request.POST.get('email')
    service_name = 'Octa AI'
    registration_token = request.session.get('registration_token')
    csrftoken = request.COOKIES.get('csrftoken', '')

    if not email or not registration_token:
        return JsonResponse({'success': False, 'error': 'Missing required parameters'}, status=400)

    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'token {registration_token}',
        'Cookie': f'csrftoken={csrftoken}; sessionid=bahx51u2m33plb382cudc8abzil5x96s',
    }
    
    payload = {
        'email': email,
        'service_name': service_name,
    }

    try:
        AVAIL_SERVICE_API_URL = f"{os.getenv('IAM_URL')}/api/start-service/?email={email}&service_name={service_name}"

        response = requests.post(AVAIL_SERVICE_API_URL, json=payload, headers=headers)
        data = response.json()

        if response.status_code == 200:
            return JsonResponse({'success': True, 'message': 'Service started successfully'}, status=200)
        return JsonResponse({'success': False, 'error': data.get('message', 'unknown error')}, status=response.status_code)
    except Exception as exception:
        print('got error while calling IAM Avail Service API: ', exception)
        return JsonResponse({'success': False, 'error': 'Service request failed'}, status=500)

@require_POST
def mobileOtpVerification(request):
    """
    Verifies mobile OTP via IAM API.
    """
    try:
        data = json.loads(request.body)

        user_email = request.session.get('user_email')
        registration_token = request.session.get('registration_token')
        csrftoken = request.COOKIES.get('csrftoken', '')
        mobile_number = data.get('mobile_number')
        otp = data.get('otp')
        
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'token {registration_token}',
            'Cookie': f'csrftoken={csrftoken}; sessionid=bahx51u2m33plb382cudc8abzil5x96s',
        }

        payload = {
            'email': user_email,
            "contact_number": mobile_number,
            'otp': otp
        }

        PHONE_API_URL = os.getenv('IAM_URL') + '/api/verify-otp/'
        response = requests.post(PHONE_API_URL, json=payload, headers=headers)
        result = response.json()
        
        if response.status_code == 200:
            return JsonResponse({'success': True, 'message': 'OTP verified successfully'}, status=200)
        
        error_messages = {}
        if 'errors' in result:
            error_messages['error'] = result['errors']

        return JsonResponse({'success': False, 'error': error_messages}, status=400)
    except Exception as exception:
        print('got error while calling IAM register API: ', exception)
        return JsonResponse({'success': False, 'error': 'Internal server error'}, status=500)

@require_POST
def emailOtpVerification(request):
    """
    Verifies email OTP using IAM API.
    """
    try:
        data = json.loads(request.body)

        email = data.get('email')
        otp = data.get('otp')
        registration_token = request.session.get('registration_token')
        csrftoken = request.COOKIES.get('csrftoken', '')
        
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'token {registration_token}',
            'Cookie': f'csrftoken={csrftoken}; sessionid=bahx51u2m33plb382cudc8abzil5x96s',
        }

        payload = {
            'email': email,
            'otp': otp
        }

        EMAIL_API_URL = os.getenv('IAM_URL') + '/api/verify-otp/'
        response = requests.post(EMAIL_API_URL, json=payload, headers=headers)
        result = response.json()
        
        if response.status_code == 200:
            return JsonResponse({'success': True, 'message': 'OTP verified successfully'}, status=200)
        
        error_messages = {}
        if 'errors' in result:
            error_messages['error'] = result['errors']

        return JsonResponse({'success': False, 'error': error_messages}, status=400)
    except Exception as exception:
        print('got error while calling IAM register API: ', exception)
        return JsonResponse({'success': False, 'error': 'Internal server error'}, status=500)

def signup(request):
    """
    Handles both GET and POST for user registration.
    - GET: Renders the sign-up page
    - POST: Submits registration form data to IAM API
    """
    if request.method == 'GET':
        return render(request, 'signin.html', {'sign_up': True})

    if request.method == 'POST':
        try:
            headers = {
                'Content-Type': 'application/json',
                'Cookie': 'csrftoken=' + request.COOKIES.get('csrftoken', '') + '; sessionid=bahx51u2m33plb382cudc8abzil5x96s',
                'Authorization': 'Token ' + os.getenv('REGISTER_API_AUTHORIZATION_TOKEN')
            }

            payload = {
                'first_name': request.POST.get('firstName'),
                'last_name': request.POST.get('lastName'),
                'email': request.POST.get('email'),
                'password': request.POST.get('password'),
                'confirm_password': request.POST.get('confirm_password'),
                'contact_number': request.POST.get('contactNo'),
                'country_flag': request.POST.get('countryCode'),
                'service_name': 'Octa AI'
            }

            REGISTER_API_URL = os.getenv('IAM_URL') + '/api/register/'
            response = requests.post(REGISTER_API_URL, json=payload, headers=headers)
            result = response.json()
            
            if response.status_code == 201:
                request.session['user_email'] = payload['email']
                request.session['user_mobile_number'] = payload['country_flag'] + payload['contact_number']
                request.session['registration_token'] = result.get('data').get('token')
                request.session['registration_user_id'] = result.get('data').get('user_id')

                return JsonResponse({'message': 'Registration successful'}, status=201)
            
            # result = response.json()
            # error_messages = {}
            # for field in payload.keys():
            #     if field in result:
            #         error_messages[field] = result[field][0]
            # return JsonResponse(error_messages, status=400)

            if result.get('status') == 'error':
                if result.get('message') == 'Email already exists.':
                    return JsonResponse({"email": result["message"]}, status=400)
                return JsonResponse({"error": result.get("message", "Registration failed.")}, status=400)
        except Exception as exception:
            print('got error while calling IAM register API: ', exception)
            return JsonResponse({'success': False, 'error': 'Internal server error'}, status=500)

@require_POST
def resendOtp(request):
    """
    Resends OTP to the user email stored in session.
    """
    try:
        email = request.session.get('user_email')

        if not email:
            return JsonResponse({'error': 'User email not found in session.'}, status=400)

        headers = {
            'Content-Type': 'application/json',
            'Cookie': 'csrftoken=' + request.COOKIES.get('csrftoken', '') + '; sessionid=bahx51u2m33plb382cudc8abzil5x96s'
        }

        payload = {
            'email': email
        }
        
        EMAIL_API_URL = os.getenv('IAM_URL') + '/api/resend-otp/'

        response = requests.post(EMAIL_API_URL, json=payload, headers=headers)

        result = response.json()

        if response.status_code == 200:
            return JsonResponse({'message': 'OTP sent successful'}, status=200)
        return JsonResponse({'error': result.get('error', 'Failed to resend OTP')}, status=response.status_code)
    except Exception as e:
        print(f"Unexpected error in resend_otp: {e}")
        return JsonResponse({'error': 'Internal server error'}, status=500)

@require_POST
def delete_user(request):
    """
    Handles user deletion via IAM API.
    Requires a POST request with _method='DELETE'.
    """
    if request.POST.get('_method') != 'DELETE':
        return HttpResponseNotAllowed(['POST'])

    try:
        registration_token = request.session.get('registration_token')
        csrf_token = request.COOKIES.get('csrftoken', '')

        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'token {registration_token}',
            'Cookie': f'csrftoken={csrf_token}; sessionid=bahx51u2m33plb382cudc8abzil5x96s',
        }

        DELETE_USER_API_URL = os.getenv('IAM_URL') + '/api/delete-user/'

        response = requests.delete(DELETE_USER_API_URL, headers=headers)
        result = response.json()

        if response.status_code == 200:
            request.session.pop('user_email', None)
            request.session.pop('registration_token', None)
            request.session.pop('registration_user_id', None)
            request.session.pop('user_mobile_number', None)
            request.session.flush()
            return redirect('upload_documents')
        return JsonResponse({'error': result.get('error', 'Failed to delete user')}, status=response.status_code)
    except Exception as e:
        print(f"Unexpected error in delete_user: {e}")
        return JsonResponse({'error': 'Internal server error'}, status=500)

@require_GET
def login_qr_code(request):
    """
    Fetches login QR code or login details via IAM API.
    """
    try:
        csrf_token = request.COOKIES.get('csrftoken', '')
        registration_token = request.session.get('registration_token')

        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'token {registration_token}',
            'Cookie': f'csrftoken={csrf_token}; sessionid=bahx51u2m33plb382cudc8abzil5x96s',
        }

        QR_CODE_API_URL = os.getenv('IAM_URL') + '/api/login-details/'

        response = requests.get(QR_CODE_API_URL, headers=headers)
        result = response.json()
        print('result: ', result)

        if response.status_code == 200:
            return JsonResponse(result, status=200)
        return JsonResponse({'error': result.get('error', 'Failed to fetch login details')}, status=response.status_code)
    except Exception as e:
        print(f"Unexpected error in login_qr_code: {e}")
        return JsonResponse({'error': 'Internal server error'}, status=500)

@require_GET
def signupsteps(request):
    """
    Renders the signup steps page with user session details.
    """
    context = {
        'email': request.session.get('user_email'),
        'mobile_number': request.session.get('user_mobile_number'),
        'session_id': str(request.COOKIES.get('sessionid', "no_session")),
        'registration_token': request.session.get('registration_token'),
        'registration_user_id': request.session.get('registration_user_id'),
        'socket_io_server_url':socket_io_server_url
    }
    return render(request, 'signup-steps.html', context)

@require_GET
def settings_page(request):
    return render(request, 'settings.html', {'sidebar_active_tab': 'settings'})

MAX_FILE_SIZE_MB = 25
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024  # 25 MB

def employee_landing(request):
    user_id = request.session.get('user_id')
    user_role = request.session.get('user_role')
    is_employee = request.session.get('is_employee')
    is_employee = True
    if not user_id:
        return render(request, 'signin.html')
    if not is_employee:
        return redirect('upload_documents')
    
    if request.method == 'POST':
        directory_path = request.FILES.get('upload_document')
        print("under upload document - user id --", user_id,directory_path)
        if not directory_path:
            return JsonResponse({'error': 'No document uploaded'}, status = 400)
        
        # Check file size (backend validation)
        if directory_path.size > MAX_FILE_SIZE_BYTES:
            return JsonResponse(
                {'error': f'File size exceeds {MAX_FILE_SIZE_MB} MB limit. Please upload a smaller file.'},
                status=400
            )
        
        try:
            model_type = request.POST.get('model_type')
            title = request.POST.get('title')

            document = Document.objects.create(
                user_id = user_id,
                document = directory_path,
                title = title,
                model_type = model_type,
                status = 'Pending'
            )

            document_id = document.id
            print('status: ', document.status)
            print("global_model_training event triggerd BEFORE ---", model_type,user_id,directory_path,document_id)
            socket_io_client.emit('global_model_training', {
                'user_id': user_id,
                'model_type': model_type,
                'document_id': str(document_id),
                'directory_path': os.path.dirname(document.document.path)
            })
            print("global_model_training event triggerd AFTER ---", model_type,user_id,directory_path,document_id)

            return JsonResponse({'message': 'Document uploaded successfully!'}, status = 200)
        except Document.DoesNotExist:
            return JsonResponse({'error': 'Document creation failed'}, status = 400)
        except Exception as e:
            print(f'Error in POST request: {e}')
            return JsonResponse({'error': str(e)}, status = 500)

    documents = Document.objects.filter(user_id=user_id).order_by('-created_at').values('id', 'document', 'status', 'created_at', 'title', 'model_type')
    paginator = Paginator(documents, 10)
    page_number = request.GET.get('page')
    active_tab = request.GET.get('tab') or 'all'

    page_obj = paginator.get_page(page_number)

    completed_documents = documents.filter(status = 'Trained')
    completed_paginator = Paginator(completed_documents, 10)
    completed_page_obj = completed_paginator.get_page(page_number)

    failed_documents = documents.filter(status = 'Failed')
    failed_paginator = Paginator(failed_documents, 10)
    failed_page_obj = failed_paginator.get_page(page_number)

    context = {
        'user_id': user_id,
        'user_role': user_role,
        'documents': documents,
        'socket_io_server_url': socket_io_server_url,
        'page_obj': page_obj,
        'completed_page_obj': completed_page_obj,
        'failed_page_obj': failed_page_obj,
        'active_tab': active_tab,
        'sidebar_active_tab': 'fine_tuning'
    }    
    return render(request, 'employee-landing.html', context)

@require_POST
def delete_document(request, document_id):
    user_id = request.session.get('user_id')
    document = get_object_or_404(Document, id=document_id, user_id=user_id)
    document.delete()
    return JsonResponse({'success': True, 'message': 'Document deleted successfully'})


@require_POST
def declaration_rules_check(request):

    project_type = request.POST.get('project_type')
    form_type = request.POST.get('form_type')
    form_data = request.POST.get('form_data')

    if not project_type or not form_data:
        return JsonResponse({
            'success': False,
            'message': 'Missing required fields'
        }, status=400)

    if project_type != "Declaration":
        return JsonResponse({
            'success': False,
            'message': 'Invalid project type'
        }, status=400)

    context = f"""
    You are trained on validation rules.
    Validate whether the following declaration data follows the rules.

    Declaration Data:
    {form_data}
    """

    query_payload = {
        "declaration_details": form_data,
        "question": context
    }

    query_text = json.dumps(query_payload)
    response="static"

    # response = query_system(query_text, rag_id="Employee")

    return JsonResponse({
        'success': True,
        'data': response,
        'message': 'Declaration rules checked successfully'
    })





@require_POST
def query(request, id=''):
    """
    Handles user query submission and stores the query in ChatData.
    Emits a socket event for processing.
    """
    logger.info('calling query function')
    query_text = request.POST.get('query_text')
    model_type = request.POST.get('model_type')
    csrf_token = request.POST.get('csrfmiddlewaretoken')
    session_id = str(request.COOKIES.get('sessionid') or csrf_to_uuid(csrf_token))
    user_id = request.session.get('user_id') or csrf_to_uuid(csrf_token)

    if not query_text:
        return JsonResponse({"error": "'query_text' is required"}, status=400)
    
    try:
        chat_data_count= ChatData.objects.filter(id=id).count()
        if chat_data_count > 0:
            chat_data, created = ChatData.objects.get_or_create(user_id=user_id, id=id)
        else:
            chat_data, created = ChatData.objects.get_or_create(user_id=user_id, session_id=session_id)
        
        chat_data.chats.append({
            'Owner': 'User',
            'Message': query_text,
            'Timestamp': datetime.datetime.now().isoformat()
        })
        chat_data.save()

        socket_io_client.emit('model-query', {
            'user_id': user_id,
            'query_text': query_text,
            'model_type': model_type,
            'id': str(chat_data.id),
            'csrf_token': csrf_token,
            'session_id': session_id
        })
        return JsonResponse({"message": "event trigerred successfully"}, status=200)
    except Exception as e:
        logger.error(f"Error handling query: {e}")
        return JsonResponse({"error": "Internal server error"}, status=500)


last_decl_id = None

## LISTEN FOR MODEL QUERY RESPONSE

# @socket_io_client.on('model-query')
# def query_response(data):
#     """
#     Handles both AI Bot and RiskEngine responses via WebSocket.
#     - AI Bot → Saves chat messages in ChatData.
#     - RiskEngine → Saves or updates RiskSummary with versioning.
#     """
#     global last_decl_id

#     try:
#         print("data from model-query:", data)

#         # Ensure data is a dictionary
#         if isinstance(data, str):
#             try:
#                 data = json.loads(data)
#                 print("Converted JSON string to dict successfully.")
#             except json.JSONDecodeError:
#                 print("Failed to decode JSON string. Skipping.")
#                 return

#         user_id = data.get('user_id')
#         chat_id = data.get('id')
#         model_type = data.get("model_type")
#         rag_id = data.get("rag_id")
#         declaration_id = data.get("declaration_id")
#         raw_response = data.get("response")
#         print("##Declaration ID: ", declaration_id)
#         print("## Declaration payload:",data.get("query_text"))


#         if declaration_id:
#             last_decl_id = declaration_id
#             print(f"📦 Stored declaration_id for next response: {last_decl_id}")

#         # RISK ENGINE RESPONSE HANDLING
        
#         if rag_id == "RiskEngine" or model_type == "RiskEngine":
            
#             if not declaration_id and last_decl_id:
#                 declaration_id = last_decl_id
#                 print(f"♻️ Using stored declaration_id: {declaration_id}")

#             if not declaration_id:
#                 print("⚠️ No declaration_id found — skipping RiskSummary creation.")
#                 return

#             # Handle raw_response cases
#             if raw_response is None:
#                 print("⚠️ Response is None — ignoring (likely a query event).")
#                 return
#             elif isinstance(raw_response, str):
#                 summary_text = raw_response
#                 summary_rating = 0
#             elif isinstance(raw_response, dict):
#                 summary_text = raw_response.get("response", "No summary")
#                 summary_rating = raw_response.get("summary_rating", 0)
#             else:
#                 print("⚠️ Unsupported response format:", type(raw_response))
#                 return

            
#             try:
#                 risk_summary = RiskSummary.objects.get(declaration_id=declaration_id)
#                 existing_versions = risk_summary.declaration_summary or []
#                 latest_version = max(
#                     [item.get("declaration_version", 0) for item in existing_versions],
#                     default=-1
#                 )
#                 new_version = latest_version + 1

#                 existing_versions.append({
#                     "declaration_version": new_version,
#                     "summary": summary_text
#                 })

#                 risk_summary.declaration_summary = existing_versions
#                 risk_summary.summary_rating = summary_rating
#                 risk_summary.save()

#                 print(f"Updated RiskSummary for {declaration_id} (version={new_version})")

#             except RiskSummary.DoesNotExist:
#                 RiskSummary.objects.create(
#                     declaration_id=declaration_id,
#                     declaration_summary=[{
#                         "declaration_version": 0,
#                         "summary": summary_text
#                     }],
#                     summary_rating=summary_rating
#                 )
#                 print(f"Created new RiskSummary for declaration_id={declaration_id}")

#             return JsonResponse(
#                 {"message": "RiskEngine suggestion saved/updated successfully"},
#                 status=200
#             )

#         # NORMAL AI BOT RESPONSE HANDLING
        
#         if raw_response:
#             bot_response = raw_response.get('response') if isinstance(raw_response, dict) else raw_response

#             try:
#                 chat_data = ChatData.objects.get(user_id=user_id, id=chat_id)
#             except ChatData.DoesNotExist:
#                 print(f'ChatData not found for user_id={user_id} and id={chat_id}')
#                 return JsonResponse({'error': 'Chat session not found'}, status=404)

#             # Avoid duplicate BOT responses
#             if any(chat.get('Message') == bot_response and chat.get('Owner') == 'AI BOT'
#                    for chat in chat_data.chats):
#                 print("Duplicate BOT response ignored.")
#                 return JsonResponse({"message": "Duplicate response ignored"}, status=200)

#             # Append new bot message
#             chat_data.chats.append({
#                 'Owner': 'AI BOT',
#                 'Message': bot_response,
#                 'Timestamp': datetime.datetime.now().isoformat()
#             })
#             chat_data.save()

#             print("BOT response saved successfully.")
#             return JsonResponse({"message": "BOT response saved successfully"}, status=200)

#     except Exception as e:
#         print(f"Error in query_response: {e}")
#         return JsonResponse({"error": "Internal server error"}, status=500)

    
@socket_io_client.on('model-query')
def query_response(data):
    """
    Handles both AI Bot and RiskEngine responses via WebSocket.
    - AI Bot → Saves chat messages in ChatData.
    - RiskEngine → Saves or updates RiskSummary with versioning.
    """
    global last_decl_id

    try:
        print("data from model-query:", data)

        # Ensure data is a dictionary
        if isinstance(data, str):
            try:
                data = json.loads(data)
                print("Converted JSON string to dict successfully.")
            except json.JSONDecodeError:
                print("Failed to decode JSON string. Skipping.")
                return

        user_id = data.get('user_id')
        chat_id = data.get('id')
        model_type = data.get("model_type")
        rag_id = data.get("rag_id")
        declaration_id = data.get("declaration_id")
        raw_response = data.get("response")

        # ✅ MINIMAL PATCH — only triggers for new payload format
        if not declaration_id and isinstance(data.get("query_text"), dict):
            declaration_id = data["query_text"].get("declaration_id")

        if raw_response is None and isinstance(data.get("query_text"), dict):
            raw_response = data["query_text"].get("response")

        if declaration_id:
            last_decl_id = declaration_id
            print(f"📦 Stored declaration_id for next response: {last_decl_id}")

        # RISK ENGINE RESPONSE HANDLING
        
        if rag_id == "RiskEngine" or model_type == "RiskEngine":
            
            if not declaration_id and last_decl_id:
                declaration_id = last_decl_id
                print(f"♻️ Using stored declaration_id: {declaration_id}")

            if not declaration_id:
                print("⚠️ No declaration_id found — skipping RiskSummary creation.")
                return

            # Handle raw_response cases
            if raw_response is None:
                print("⚠️ Response is None — ignoring (likely a query event).")
                return
            elif isinstance(raw_response, str):
                summary_text = raw_response
                summary_rating = 0
            elif isinstance(raw_response, dict):
                summary_text = raw_response.get("response", "No summary")
                summary_rating = raw_response.get("summary_rating", 0)
            else:
                print("⚠️ Unsupported response format:", type(raw_response))
                return

            try:
                risk_summary = RiskSummary.objects.get(declaration_id=declaration_id)
                existing_versions = risk_summary.declaration_summary or []
                latest_version = max(
                    [item.get("declaration_version", 0) for item in existing_versions],
                    default=-1
                )
                new_version = latest_version + 1

                existing_versions.append({
                    "declaration_version": new_version,
                    "summary": summary_text
                })

                risk_summary.declaration_summary = existing_versions
                risk_summary.summary_rating = summary_rating
                risk_summary.save()

                print(f"Updated RiskSummary for {declaration_id} (version={new_version})")

            except RiskSummary.DoesNotExist:
                RiskSummary.objects.create(
                    declaration_id=declaration_id,
                    declaration_summary=[{
                        "declaration_version": 0,
                        "summary": summary_text
                    }],
                    summary_rating=summary_rating
                )
                print(f"Created new RiskSummary for declaration_id={declaration_id}")

            return JsonResponse(
                {"message": "RiskEngine suggestion saved/updated successfully"},
                status=200
            )

        # NORMAL AI BOT RESPONSE HANDLING
        
        if raw_response:
            bot_response = raw_response.get('response') if isinstance(raw_response, dict) else raw_response

            try:
                chat_data = ChatData.objects.get(user_id=user_id, id=chat_id)
            except ChatData.DoesNotExist:
                print(f'ChatData not found for user_id={user_id} and id={chat_id}')
                return JsonResponse({'error': 'Chat session not found'}, status=404)

            # Avoid duplicate BOT responses
            if any(chat.get('Message') == bot_response and chat.get('Owner') == 'AI BOT'
                   for chat in chat_data.chats):
                print("Duplicate BOT response ignored.")
                return JsonResponse({"message": "Duplicate response ignored"}, status=200)

            # Append new bot message
            chat_data.chats.append({
                'Owner': 'AI BOT',
                'Message': bot_response,
                'Timestamp': datetime.datetime.now().isoformat()
            })
            chat_data.save()

            print("BOT response saved successfully.")
            return JsonResponse({"message": "BOT response saved successfully"}, status=200)

    except Exception as e:
        print(f"Error in query_response: {e}")
        return JsonResponse({"error": "Internal server error"}, status=500)


@csrf_exempt
def update_and_get_summary(request):
    if request.method == "POST":
        try:
            print("👉 Received POST request to update_and_get_summary")

            # Raw body
            raw_body = request.body.decode("utf-8")
            print(f"📩 Raw Request Body: {raw_body}")

            # Parse JSON body
            body = json.loads(raw_body)
            print(f"✅ Parsed Body: {body}")

            declaration_id_str = body.get("declaration_id")
            summary_rating = body.get("summary_rating")
            print(f"📝 Extracted - declaration_id: {declaration_id_str}, summary_rating: {summary_rating}")

            # Validate declaration_id
            if not declaration_id_str:
                print("❌ Missing declaration_id")
                return JsonResponse({"error": "declaration_id is required"}, status=400)

            try:
                declaration_id = uuid.UUID(declaration_id_str)
                print(f"🔸 Converted declaration_id to UUID: {declaration_id}")
            except ValueError:
                print("❌ Invalid declaration_id format")
                return JsonResponse({"error": "Invalid declaration_id format. Must be UUID."}, status=400)

            # Query the DB
            try:
                risk_summary = (
                    RiskSummary.objects
                    .filter(declaration_id=declaration_id, is_deleted=False)
                    .order_by('-created_at')
                    .first()
                )
                print(f"✅ Found RiskSummary: ID={risk_summary.summary_id}, declaration_id={risk_summary.declaration_id}")
            except RiskSummary.DoesNotExist:
                print(f"❌ RiskSummary not found for declaration_id: {declaration_id}")
                return JsonResponse({"error": "Declaration not found"}, status=404)

            # Update summary_rating if provided
            if summary_rating is not None:
                try:
                    print(f"✏️ Updating summary_rating to {summary_rating}")
                    risk_summary.summary_rating = float(summary_rating)
                    risk_summary.save()
                    print("💾 Summary rating updated successfully")
                except ValueError:
                    print("❌ summary_rating must be a number")
                    return JsonResponse({"error": "summary_rating must be a number"}, status=400)

            # Filter declaration_summary to return only the latest version
            declaration_summary_data = risk_summary.declaration_summary
            print(f"📌 Original Declaration Summary: {declaration_summary_data}")

            if isinstance(declaration_summary_data, list) and declaration_summary_data:
                # Find the item with the highest declaration_version
                latest_summary = max(
                    declaration_summary_data,
                    key=lambda x: x.get("declaration_version", 0)
                )
                declaration_summary_data = [latest_summary]
                print(f"✅ Latest Declaration Summary Selected: {latest_summary}")

            # Prepare response
            response_data = {
                "declaration_id": str(risk_summary.declaration_id),
                "summary_rating": risk_summary.summary_rating,
                "declaration_summary": declaration_summary_data
            }

            print(f"📤 Sending Response (Latest Version): {response_data}")
            return JsonResponse(response_data, status=200)

        except json.JSONDecodeError as e:
            print(f"❌ JSON Decode Error: {e}")
            return JsonResponse({"error": "Invalid JSON format"}, status=400)

        except Exception as e:
            print(f"🔥 Unexpected Error: {str(e)}")
            return JsonResponse({"error": str(e)}, status=500)

    print("⚠️ Invalid request method (not POST)")
    return JsonResponse({"error": "Only POST method allowed"}, status=405)
    
    
@socket_io_client.on('global_model_training')
def upload_document_response(data):
    """
    Handles the response from the global model training event.
    Updates the document status based on the response.
    Only processes messages that contain a 'response' key (actual responses from processing).
    """
    try:
        print('='*80)
        print('📥 Received global_model_training event in views.py:')
        print(f'   Full data: {data}')
        print('='*80)
        
        # Only process if this is a response message (has 'response' key)
        if 'response' not in data:
            print("⚠️ No 'response' key found - this is an initial request, not a response. Ignoring.")
            return
        
        document_id = data.get('document_id')
        response_raw = data.get('response')
        
        print(f'   document_id: {document_id}')
        print(f'   response_raw type: {type(response_raw)}')
        print(f'   response_raw: {response_raw}')

        if not document_id:
            print("❌ Missing document_id in response")
            return JsonResponse({"error": "Missing document_id"}, status=400)
        
        # Handle both string and dict responses
        if isinstance(response_raw, dict):
            # If response is a dict, it's likely an error
            error_msg = response_raw.get('error', 'Unknown error')
            print(f"⚠️ Response is a dict (error): {error_msg}")
            status = 'Failed'
        elif isinstance(response_raw, str):
            response_lower = response_raw.strip().lower()
            print(f"   response_lower: '{response_lower}'")
            status = 'Trained' if response_lower == 'rag created' else 'Failed'
        else:
            print(f"⚠️ Unexpected response type: {type(response_raw)}")
            status = 'Failed'
        
        print(f"   Final status to set: {status}")
        
        # Update the document status
        updated_count = Document.objects.filter(id=document_id).update(status=status)
        print(f"   Updated {updated_count} document(s) with status: {status}")
        
        if updated_count == 0:
            print(f"⚠️ No document found with id: {document_id}")
            return JsonResponse({"error": f"Document with id {document_id} not found"}, status=404)

        print(f"✅ Document {document_id} status updated to: {status}")
        return JsonResponse({"message": f"Document status updated to {status}"}, status=200)
        
    except Exception as e:
        import traceback
        print(f"❌ Error in global_model_training handler: {e}")
        print(f"❌ Full traceback:\n{traceback.format_exc()}")
        return JsonResponse({"error": "Internal server error"}, status=500)

def get_session_chat(request, id):
    """
    Fetch and render chat session details for a given chat ID.
    """
    user_id = request.session.get('user_id')
    is_employee = request.session.get('is_employee', False)
    user_email = request.session.get('email')
    is_employee = True
    user_name = request.session.get('name') or 'User'
    chats = []

    if user_id:
        chat_data = ChatData.objects.filter(id=id, user_id=user_id, is_deleted=False).last()
        if chat_data:
            chats = chat_data.chats

        side_bar_chats = ChatData.objects.filter(user_id=user_id,is_deleted=False).values('id', 'chats', 'created_at', 'session_id').order_by('-updated_at') 
        recent_messages, yesterday_messages, last_week_messages = time_since(side_bar_chats)
    else:
        side_bar_chats = []
        recent_messages = yesterday_messages = last_week_messages = []
    
    context = {
        'user_id': user_id,
        'socket_io_server_url': socket_io_server_url,
        'chats': chats,
        'recent_messages': recent_messages,
        'yesterday_messages': yesterday_messages,
        'last_week_messages': last_week_messages,
        'id': id,
        'is_employee': is_employee,
        'user_email': user_email,
        'user_name': user_name
    }

    return render(request, 'upload_document.html', context)

@require_GET
def fetch_recent_messages(request):
    """
    Returns categorized recent messages (today, yesterday, last week) 
    for the logged-in user.
    """
    user_id = request.session.get('user_id')

    recent_messages = []
    yesterday_messages = []
    last_week_messages = []

    if user_id:
        chat_queryset = ChatData.objects.filter(user_id=user_id,is_deleted=False).values('id', 'chats', 'created_at', 'session_id','is_deleted','title').order_by('-updated_at') 
        
        recent_messages, yesterday_messages, last_week_messages = time_since(chat_queryset)
    
    return JsonResponse({
        'recent_messages': recent_messages,
        'yesterday_messages': yesterday_messages,
        'last_week_messages': last_week_messages,
    })
    
def delete_chat(request):
    if request.method == 'POST':
        chat_id = request.POST.get('chat_id')
        print("deleted chat id:", chat_id)
        try:
            chat_data = ChatData.objects.get(id=chat_id)
            chat_data.is_deleted = True
            chat_data.save()
            return JsonResponse({'status': 'success'})
        except ChatData.DoesNotExist:
            return JsonResponse({'status': 'error', 'message': 'Chat not found'})
    return JsonResponse({'status': 'error', 'message': 'Invalid request'})

def create_new_chat(request):
    """
    Clears the current session and starts a new chat by preserving essential user info.
    """
    user_data = {
        'user_id': request.session.get('user_id'),
        'name': request.session.get('name'),
        'email': request.session.get('email'),
        'user_role' : request.session.get('user_role'),
    }
    request.session.flush()
    for key, value in user_data.items():
        if value is not None:
            request.session[key] = value
    request.session.save()
    return redirect('/')


def usage(request):
    return render(request, 'usage.html', {'sidebar_active_tab': 'usage'})


def update_profile(request):
    """Fetch user profile from IAM and render profile page."""
    token = request.session.get("token")
    if not token:
        messages.error(request, "Authentication missing — please login.")
        return redirect("login")

    headers = {"Authorization": f"Bearer {token}"}
    url = f"{settings.IAM_URL.rstrip('/')}/api/user-profile/"

    try:
        resp = requests.get(url, headers=headers, timeout=10)
    except Exception as e:
        messages.error(request, f"Error calling IAM: {e}")
        return redirect("login")

    if resp.status_code == 200:
        data = resp.json()
        user = data.get("data", {})

        # Normalize profile_pic
        pic = user.get("profile_pic")
        if pic and not pic.startswith("http"):
            if not pic.startswith("/"):
                pic = "/" + pic
            pic = settings.IAM_URL.rstrip("/") + pic
        request.session["profile_pic"] = pic or None
        user["profile_pic"] = pic

        # Update session fields
        request.session["name"] = f"{user.get('first_name','')} {user.get('last_name','')}".strip()
        request.session["email"] = user.get("email", request.session.get("email"))
        request.session["contact_number"] = user.get("contact_number", request.session.get("contact_number"))
        request.session["country_flag"] = user.get("country_flag", request.session.get("country_flag"))

        return render(request, "update-profile.html", {"profile_data": data})

    if resp.status_code in (401, 403, 500):
        request.session.flush()
        messages.error(request, "Session expired — please login again.")
        return redirect("login")

    messages.error(request, f"IAM error {resp.status_code}")
    return redirect("login")


def get_user_details(request):
    """Return user profile JSON for AJAX calls."""
    token = request.session.get("token")
    if not token:
        return JsonResponse({"status": "error", "message": "User not logged in"}, status=403)

    headers = {"Authorization": f"Bearer {token}"}
    url = f"{settings.IAM_URL.rstrip('/')}/api/user-profile/"

    try:
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        user = data.get("data", {})

        return JsonResponse({
            "status": "success",
            "data": user
        })
    except Exception as e:
        return JsonResponse({"status": "error", "message": str(e)}, status=500)



@require_POST
def update_user_profile(request):
    """Update user profile via IAM and refresh session data."""
    token = request.session.get("token")
    if not token:
        messages.error(request, "Authentication missing — please login.")
        return redirect("login")
    
    country_flag = request.POST.get("country_flag", "").strip()
    contact_number_raw = request.POST.get("contact_number", "").strip()

   
    if not country_flag.startswith("+"):
        country_flag = f"+{country_flag}"

   
    contact_number = f"{contact_number_raw}"
    print("Contact Number:", contact_number)

    headers = {"Authorization": f"Bearer {token}"}

    payload = {
        "first_name": request.POST.get("first_name", "").strip(),
        "last_name": request.POST.get("last_name", "").strip(),
        "contact_number": contact_number,     
        "country_flag": country_flag          
    }

    print(payload)

    files = {}
    f = request.FILES.get("profile_pic")
    if f:
        if f.content_type not in ["image/jpeg", "image/png", "image/webp"]:
            messages.error(request, "Profile picture must be JPG, PNG, or WEBP.")
            return redirect("update_profile")
        if f.size > 2 * 1024 * 1024:
            messages.error(request, "Profile picture must not exceed 2MB.")
            return redirect("update_profile")
        files["profile_pic"] = (f.name, f.file, f.content_type)

    url = f"{settings.IAM_URL.rstrip('/')}/api/user-profile/"
    try:
        resp = requests.put(url, data=payload, headers=headers, files=files or None, timeout=20)
    except Exception as e:
        messages.error(request, f"Error updating profile: {e}")
        return redirect("update_profile")

    try:
        resp_json = resp.json()
    except Exception:
        resp_json = {}

    if resp.status_code in (200, 201) and (resp_json.get("success") or resp_json.get("status") == "success"):
        user = resp_json.get("data", {})

        # Normalize profile_pic
        pic = user.get("profile_pic")
        if pic and not pic.startswith("http"):
            if not pic.startswith("/"):
                pic = "/" + pic
            pic = settings.IAM_URL.rstrip("/") + pic
        request.session["profile_pic"] = pic or None

        # Update session fields
        request.session["name"] = f"{user.get('first_name','')} {user.get('last_name','')}".strip()
        request.session["email"] = user.get("email", request.session.get("email"))
        request.session["contact_number"] = user.get("contact_number", request.session.get("contact_number"))
        request.session["country_flag"] = user.get("country_flag", request.session.get("country_flag"))

        messages.success(request, resp_json.get("message", "Profile updated successfully."))
        
        return redirect("update_profile")

    if resp.status_code in (401, 403, 500):
        request.session.flush()
        messages.error(request, "Session expired — please login again.")
        return redirect("update_profile")

    messages.error(request, resp_json.get("message", f"IAM error {resp.status_code}"))
    return redirect("update_profile")

# @require_http_methods(["POST"])
# def risk_summary(request):
#     auth_token = request.headers.get('Authorization')
#     if auth_token != '2104abc2000abc':
#         return JsonResponse({"error": "Unauthorized"}, status=401)
    
#     try:
#         data = json.loads(request.body.decode('utf-8')) # Decode bytes to str
#         response_data =on_message_query(data)
#         return JsonResponse(response_data)
#     except json.JSONDecodeError as e:
#         return JsonResponse({"error": f"JSON decode error: {str(e)}"}, status=400)
#     except Exception as e:
#         return JsonResponse({"error": f"An error occurred: {str(e)}"}, status=500)

def custom_404(request, exception):
    return render(request, '404.html', status=404)

def custom_500(request):
    return render(request, '505.html', status=500)

#Method to get all trained models
def get_documents(request, status="all"):
    user_id = request.session.get('user_id')
    if not user_id:
        return JsonResponse({'error': 'Unauthorized'}, status=401)

    documents = Document.objects.filter(user_id=user_id, is_deleted=False).order_by('-created_at')

    if status.lower() == "success":
        documents = documents.filter(status__iexact="Trained")
    elif status.lower() == "failed":
        documents = documents.filter(status__iexact="Failed")
    # else: "all" → no extra filter

    # Search filter
    search_term = request.GET.get("search", "").strip()
    if search_term:
        documents = documents.filter(
            Q(title__icontains=search_term) |
            Q(model_type__icontains=search_term) |
            Q(document__icontains=search_term)
        )

    # Pagination
    page_number = request.GET.get('page', 1)
    paginator = Paginator(documents, 10)
    page_obj = paginator.get_page(page_number)
    page_size = int(request.GET.get('limit', 10))  # Default to 10
    paginator = Paginator(documents, page_size)

    data = []
    for doc in page_obj:
        file_size = None
        if doc.document and os.path.exists(doc.document.path):
            size_bytes = os.path.getsize(doc.document.path)
            file_size = f"{round(size_bytes / 1024, 2)} KB" if size_bytes < 1024*1024 else f"{round(size_bytes / (1024*1024), 2)} MB"

        data.append({
            "id": str(doc.id),
            "title": doc.title,
            "model_type": doc.model_type,
            "status": doc.status,
            "created_at": doc.created_at.strftime("%Y-%m-%d %H:%M"),
            "document_url": doc.document.url if doc.document else None,
            "document_name": os.path.basename(doc.document.name) if doc.document else None,
            "document_size": file_size,
        })
    return JsonResponse({
        "documents": data,
        "has_next": page_obj.has_next(),
        "has_previous": page_obj.has_previous(),
        "num_pages": paginator.num_pages,
        "current_page": page_obj.number,
        "total_items": paginator.count,
        "items_per_page": paginator.per_page,
    })
    
    
@require_POST
def update_chat_title(request):
    try:
        chat_id = request.POST.get('chat_id')
        new_title = request.POST.get('title')

        if not chat_id or not new_title:
            return JsonResponse({'error': 'Chat ID and title are required'}, status=400)

        chat_data = ChatData.objects.get(id=chat_id)
        chat_data.title = new_title
        chat_data.save()

        return JsonResponse({'status': 'success', 'message': 'Chat title updated successfully'})
    except ChatData.DoesNotExist:
        return JsonResponse({'error': 'Chat not found'}, status=404)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
@csrf_exempt
def reset_popup_flag(request):
    if request.method == 'POST':
        # Update the session value
        request.session['popup_flag'] = False  # Reset the flag
        return JsonResponse({'status': 'success'}, status=200)
    return JsonResponse({'status': 'failed'}, status=400)




def landing(request):      
    return render(request, 'landing.html')


# ========== Risky Word Management APIs ==========

@api_view(["POST"])
def bulk_save_risky_words(request):
    """Bulk create/update risky words with synonyms support."""
    words = request.data.get("words")

    if not isinstance(words, list):
        return Response(
            {"error": "words must be a list"},
            status=status.HTTP_400_BAD_REQUEST
        )

    if not words:
        return Response(
            {"error": "words list cannot be empty"},
            status=status.HTTP_400_BAD_REQUEST
        )

    created_words = []
    existing_words = []
    failed_synonyms = []

    try:
        with transaction.atomic():
            for item in words:
                if not isinstance(item, dict):
                    continue

                name = item.get("name")
                if not name or not str(name).strip():
                    continue

                normalized_name = str(name).strip().lower()
                risky_word, created = RiskyWord.objects.update_or_create(
                    name=normalized_name,
                    defaults={"is_active": item.get("is_active", True)},
                )

                word_data = RiskyWordSerializer(risky_word).data
                word_data["status"] = "created" if created else "already_exists"

                if created:
                    created_words.append(word_data)
                else:
                    existing_words.append(word_data)

                # Handle synonyms
                synonyms = item.get("synonyms", [])
                if isinstance(synonyms, list):
                    for syn in synonyms:
                        if isinstance(syn, dict):
                            syn_name = syn.get("name")
                            if syn_name and str(syn_name).strip():
                                normalized_syn = str(syn_name).strip().lower()
                                syn_obj, syn_created = RiskyWordSynonym.objects.update_or_create(
                                    risky_word=risky_word,
                                    name=normalized_syn,
                                    defaults={"is_active": syn.get("is_active", True)},
                                )

                                if not syn_created:
                                    failed_synonyms.append({
                                        "risky_word": normalized_name,
                                        "synonym": normalized_syn,
                                        "message": "Synonym already exists for this word"
                                    })

        response = {
            "message": "Risky words processed",
            "created_count": len(created_words),
            "existing_count": len(existing_words),
            "failed_synonyms_count": len(failed_synonyms),
            "created_words": created_words,
            "existing_words": existing_words,
        }

        if failed_synonyms:
            response["failed_synonyms"] = failed_synonyms

        return Response(response, status=status.HTTP_200_OK)

    except Exception as e:
        return Response(
            {"error": f"Failed to process words: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )



@api_view(["GET"])
def list_risky_words(request):
    """List all risky words with optional filtering."""
    try:
        queryset = RiskyWord.objects.prefetch_related("synonyms")

        is_active = request.query_params.get("is_active")
        if is_active is not None:
            is_active_bool = is_active.lower() == "true"
            queryset = queryset.filter(is_active=is_active_bool)

        serializer = RiskyWordSerializer(queryset, many=True)
        return Response(
            {
                "count": queryset.count(),
                "results": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    except Exception as e:
        return Response(
            {"error": f"Failed to retrieve risky words: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )



@api_view(["GET", "PUT"])
def retrieve_update_risky_word(request, pk):
    """Retrieve or update a single risky word."""
    try:
        risky_word = RiskyWord.objects.prefetch_related("synonyms").get(pk=pk)
    except RiskyWord.DoesNotExist:
        return Response(
            {"error": "Risky word not found"},
            status=status.HTTP_404_NOT_FOUND,
        )

    if request.method == "GET":
        serializer = RiskyWordSerializer(risky_word)
        return Response(serializer.data, status=status.HTTP_200_OK)

    elif request.method == "PUT":
        serializer = RiskyWordSerializer(
            risky_word, data=request.data, partial=True
        )
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



@api_view(["POST"])
def toggle_risky_word_status(request, pk):
    """Toggle activate/deactivate a risky word."""
    try:
        risky_word = RiskyWord.objects.get(pk=pk)
    except RiskyWord.DoesNotExist:
        return Response(
            {"error": "Risky word not found"},
            status=status.HTTP_404_NOT_FOUND,
        )

    risky_word.is_active = not risky_word.is_active
    risky_word.save(update_fields=["is_active", "updated"])

    serializer = RiskyWordSerializer(risky_word)
    return Response(
        {
            "message": f"Status updated to {'active' if risky_word.is_active else 'inactive'}",
            "data": serializer.data,
        },
        status=status.HTTP_200_OK,
    )


@api_view(["DELETE"])
def delete_risky_word(request, pk):
    """Soft delete a risky word (mark as inactive). Requires confirmation."""
    try:
        risky_word = RiskyWord.objects.get(pk=pk)
    except RiskyWord.DoesNotExist:
        return Response(
            {"error": "Risky word not found"},
            status=status.HTTP_404_NOT_FOUND,
        )

    word_name = risky_word.name
    risky_word.is_active = False
    risky_word.save(update_fields=["is_active", "updated"])

    return Response(
        {
            "message": f"Risky word '{word_name}' deactivated successfully (Err005)",
            "data": RiskyWordSerializer(risky_word).data,
        },
        status=status.HTTP_200_OK,
    )



@api_view(["GET"])
def search_risky_words(request):
    """Search risky words by name (case-insensitive substring match)."""
    search_query = request.query_params.get("q", "").strip()

    if not search_query:
        return Response(
            {"error": "Search query 'q' is required"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        queryset = RiskyWord.objects.prefetch_related("synonyms").filter(
            name__icontains=search_query
        )

        is_active = request.query_params.get("is_active")
        if is_active is not None:
            is_active_bool = is_active.lower() == "true"
            queryset = queryset.filter(is_active=is_active_bool)

        serializer = RiskyWordSerializer(queryset, many=True)
        return Response(
            {
                "count": queryset.count(),
                "results": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    except Exception as e:
        return Response(
            {"error": f"Search failed: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


# ========== Synonym Management APIs ==========

@api_view(["GET", "POST"])
def manage_synonyms(request, risky_word_id):
    """Get all synonyms for a word or create new synonyms."""
    try:
        risky_word = RiskyWord.objects.prefetch_related("synonyms").get(pk=risky_word_id)
    except RiskyWord.DoesNotExist:
        return Response(
            {"error": "Risky word not found"},
            status=status.HTTP_404_NOT_FOUND,
        )

    if request.method == "GET":
        is_active = request.query_params.get("is_active")
        synonyms = risky_word.synonyms.all()
        
        if is_active is not None:
            is_active_bool = is_active.lower() == "true"
            synonyms = synonyms.filter(is_active=is_active_bool)

        serializer = RiskyWordSynonymSerializer(synonyms, many=True)
        return Response(
            {
                "risky_word_id": risky_word.id,
                "risky_word": risky_word.name,
                "count": synonyms.count(),
                "synonyms": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    elif request.method == "POST":
        synonyms_data = request.data.get("synonyms", [])
        
        if not isinstance(synonyms_data, list):
            return Response(
                {"error": "synonyms must be a list"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not synonyms_data:
            return Response(
                {"error": "synonyms list cannot be empty"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        current_count = risky_word.synonyms.filter(is_active=True).count()
        total_count = current_count + len([s for s in synonyms_data if s.get("is_active", True)])
        
        if total_count > 200:
            return Response(
                {"error": f"Maximum 200 synonyms allowed per word. Current: {current_count}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        created_synonyms = []
        existing_synonyms = []
        failed_synonyms = []

        try:
            with transaction.atomic():
                for syn_data in synonyms_data:
                    syn_name = syn_data.get("name")
                    if not syn_name or not str(syn_name).strip():
                        continue

                    normalized_name = str(syn_name).strip().lower()
                    
                    if len(normalized_name) > 255:
                        failed_synonyms.append({
                            "name": syn_name,
                            "message": "Synonym name exceeds maximum length (255 characters)"
                        })
                        continue

                    syn_obj, created = RiskyWordSynonym.objects.update_or_create(
                        risky_word=risky_word,
                        name=normalized_name,
                        defaults={"is_active": syn_data.get("is_active", True)},
                    )

                    syn_serialized = RiskyWordSynonymSerializer(syn_obj).data
                    if created:
                        created_synonyms.append(syn_serialized)
                    else:
                        existing_synonyms.append(syn_serialized)

            response = {
                "message": "Synonyms processed",
                "risky_word_id": risky_word.id,
                "created_count": len(created_synonyms),
                "existing_count": len(existing_synonyms),
                "created": created_synonyms,
                "existing": existing_synonyms,
            }

            if failed_synonyms:
                response["failed_count"] = len(failed_synonyms)
                response["failed"] = failed_synonyms

            return Response(response, status=status.HTTP_200_OK)

        except Exception as e:
            return Response(
                {"error": f"Failed to process synonyms: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


@api_view(["GET", "PUT", "DELETE"])
def manage_single_synonym(request, risky_word_id, synonym_id):
    """Retrieve, update, or delete a single synonym."""
    try:
        risky_word = RiskyWord.objects.get(pk=risky_word_id)
        synonym = RiskyWordSynonym.objects.get(pk=synonym_id, risky_word=risky_word)
    except RiskyWord.DoesNotExist:
        return Response(
            {"error": "Risky word not found"},
            status=status.HTTP_404_NOT_FOUND,
        )
    except RiskyWordSynonym.DoesNotExist:
        return Response(
            {"error": "Synonym not found"},
            status=status.HTTP_404_NOT_FOUND,
        )

    if request.method == "GET":
        serializer = RiskyWordSynonymSerializer(synonym)
        return Response(serializer.data, status=status.HTTP_200_OK)

    elif request.method == "PUT":
        syn_name = request.data.get("name")
        is_active = request.data.get("is_active")

        if syn_name:
            normalized_name = str(syn_name).strip().lower()
            
            if len(normalized_name) > 255:
                return Response(
                    {"error": "Synonym name exceeds maximum length (255 characters)"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Check for duplicate under same word
            existing = RiskyWordSynonym.objects.filter(
                risky_word=risky_word,
                name=normalized_name,
                is_active=True
            ).exclude(id=synonym.id).exists()

            if existing:
                return Response(
                    {"error": f"Synonym already exists for this word (Err004)"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            synonym.name = normalized_name

        if is_active is not None:
            synonym.is_active = is_active

        synonym.save()
        serializer = RiskyWordSynonymSerializer(synonym)
        return Response(serializer.data, status=status.HTTP_200_OK)

    elif request.method == "DELETE":
        syn_name = synonym.name
        synonym.is_active = False
        synonym.save(update_fields=["is_active", "updated"])

        return Response(
            {
                "message": f"Synonym '{syn_name}' deactivated successfully (Err006)",
                "data": RiskyWordSynonymSerializer(synonym).data,
            },
            status=status.HTTP_200_OK,
        )


@api_view(["GET"])
def search_synonyms(request, risky_word_id):
    """Search synonyms for a word by name."""
    search_query = request.query_params.get("q", "").strip()

    if not search_query:
        return Response(
            {"error": "Search query 'q' is required"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        risky_word = RiskyWord.objects.get(pk=risky_word_id)
    except RiskyWord.DoesNotExist:
        return Response(
            {"error": "Risky word not found"},
            status=status.HTTP_404_NOT_FOUND,
        )

    try:
        synonyms = risky_word.synonyms.filter(
            name__icontains=search_query,
            is_active=True
        )

        serializer = RiskyWordSynonymSerializer(synonyms, many=True)
        return Response(
            {
                "risky_word_id": risky_word.id,
                "search_query": search_query,
                "count": synonyms.count(),
                "results": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    except Exception as e:
        return Response(
            {"error": f"Search failed: {str(e)}"},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )


def evaluate_smart_objective(request):
    """Evaluate smart objectives based on position, department, and experience."""
    if request.method == "POST":
        data = json.loads(request.body)

        position = data.get("position")
        department = data.get("department")
        experience = data.get("experience")

        try:
            criteria = get_evaluation_criteria(
                position=position,
                department=department,
                years_of_experience=experience
            )

            return JsonResponse({"status": "success", "criteria": criteria})

        except Exception as e:
            traceback.print_exc()
            return JsonResponse({"status": "error", "message": str(e)}, status=500)

    return JsonResponse({"status": "error", "message": "Invalid request"}, status=400)
