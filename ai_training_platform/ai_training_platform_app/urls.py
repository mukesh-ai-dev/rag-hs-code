from django.urls import path
from . import views
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('upload-documents/', views.UploadDocumentsView.as_view(), name='upload_documents'),
    path('global_model_training/', views.GlobalModelTrainingView.as_view(), name='global_model_training'),
     path('uploaddocument/', views.upload_documents_view, name='uploaddocument'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)