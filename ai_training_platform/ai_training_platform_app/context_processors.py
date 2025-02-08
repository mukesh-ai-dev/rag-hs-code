from django.conf import settings

def get_extension_id(request):
    extension_id = settings.EXTENSION_ID
    iam_url = settings.IAM_URL
    
    return {'extension_id': extension_id, 'iam_url' : iam_url}