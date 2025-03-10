from django.urls import path
from . import views
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('',views.home,name='home'),
    path('upload-documents/', views.UploadDocumentsView.as_view(), name='upload_documents'),
    path('global_model_training/', views.GlobalModelTrainingView.as_view(), name='global_model_training'),
    path('uploaddocument/', views.upload_documents_view, name='uploaddocument'),
    path("proxy/walletmanager.js", views.proxy_walletmanager, name="proxy_walletmanager"),
    path('fetch/user/', views.fetch_user_info, name="fetch_user_info"),
    path("delete_session/", views.delete_session, name="delete_session"),
    path("delete_cookie/", views.delete_cookie, name="delete_cookie"),
    path("signin/", views.signin, name="signin"),
   
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)