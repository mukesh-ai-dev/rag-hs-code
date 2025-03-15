from django.urls import path
from . import views
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('', views.upload_documents, name='upload_documents'),
    path('global_model_training/', views.global_model_training, name='global_model_training'),
    path("proxy/walletmanager.js", views.proxy_walletmanager, name="proxy_walletmanager"),
    path('fetch/user/', views.fetch_user_info, name="fetch_user_info"),
    path("delete_session/", views.delete_session, name="delete_session"),
    path("delete_cookie/", views.delete_cookie, name="delete_cookie"),
    path("signin/", views.signin, name="signin"),
    path("employee_landing/", views.employee_landing, name="employee_landing"),
    path('main_dashboard/', views.main_dashboard, name='main_dashboard'),
    path('query/', views.query, name='query'),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)