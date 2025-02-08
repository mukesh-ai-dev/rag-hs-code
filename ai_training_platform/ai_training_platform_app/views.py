
import os
from django.db.models import F
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status
from .models import Document
from django.http import JsonResponse
from .forms import DocumentUploadForm
from django.shortcuts import render,redirect
import requests
from django.conf import settings
from django.http import HttpResponse
import json
from django.views.decorators.csrf import csrf_exempt




BASE_URL = "http://54.196.72.97:5000"

def home(request):
    return render(request, 'home.html')

class UploadDocumentsView(APIView):
    def post(self, request):
        directory_path = request.data.get("upload_document")
        user_id = request.data.get("user_id")
        print('directory_path--->>',directory_path,user_id)
        if not directory_path or not user_id:
            return Response({"error": "Both 'directory_path' and 'user_id' are required"}, status=status.HTTP_400_BAD_REQUEST)
        
        # Implement document upload and training logic here
        
        return Response({
            "message": "Documents uploaded and trained successfully!",
            "user_id": user_id
        }, status=status.HTTP_200_OK)


class GlobalModelTrainingView(APIView):
    def post(self, request):
        directory_path = request.data.get("directory_path")
        user_id = request.data.get("user_id")
        
        if not directory_path or not user_id:
            return Response({"error": "Both 'directory_path' and 'user_id' are required"}, status=status.HTTP_400_BAD_REQUEST)
        
        # Implement global model training logic here
        
        return Response({
            "message": "Documents uploaded and trained successfully!",
            "user_id": user_id
        }, status=status.HTTP_200_OK)
        

def upload_documents_view(request):
    if request.method == 'POST':
        form = DocumentUploadForm(request.POST, request.FILES)
        if form.is_valid():
            user_id = form.cleaned_data['user_id']
            upload_document = form.cleaned_data['upload_document']
            # Process the uploaded document here
            # For example, save it to the database or perform other operations
            response = {"message": "Document uploaded successfully!", "user_id": user_id}
            return JsonResponse(response)
    else:
        form = DocumentUploadForm()
    return render(request, 'upload_document.html', {'form': form})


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


