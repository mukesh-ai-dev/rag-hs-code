from django import forms

class DocumentUploadForm(forms.Form):
    user_id = forms.CharField(label='User ID', max_length=50)
    upload_document = forms.FileField(label='Upload Document')
