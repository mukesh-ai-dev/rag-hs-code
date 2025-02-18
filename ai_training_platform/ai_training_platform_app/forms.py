from django import forms
from .models import Document

class DocumentUploadForm(forms.Form):
    user_id = forms.CharField(label='User ID', max_length=50)
    upload_document = forms.FileField(label='Upload Document')
    
    

class DocumentForm(forms.ModelForm):
    class Meta:
        model = Document
        fields = ['document']
