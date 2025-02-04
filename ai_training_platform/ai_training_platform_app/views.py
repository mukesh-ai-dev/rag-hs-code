
import os
from django.db.models import F
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from rest_framework import status
from .models import Document
from django.http import JsonResponse
from .forms import DocumentUploadForm
from django.shortcuts import render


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

