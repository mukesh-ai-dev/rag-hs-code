from django.urls import path
from . import views
from django.conf import settings
from django.conf.urls.static import static
from graphene_django.views import GraphQLView
from django.views.decorators.csrf import csrf_exempt

urlpatterns = [
    path('get_started/', views.upload_documents, name='upload_documents'),
    path('<uuid:id>/', views.get_session_chat, name='get_session_chat'),
    path("proxy/walletmanager.js", views.proxy_walletmanager, name="proxy_walletmanager"),
    path('fetch/user/', views.fetch_user_info, name="fetch_user_info"),
    path('check-token/', views.check_token, name="check_token"),
    path("delete_session/", views.delete_session, name="delete_session"),
    path("delete_cookie/", views.delete_cookie, name="delete_cookie"),
    path("signin/", views.signin, name="signin"),
    path("employee_landing/", views.employee_landing, name="employee_landing"),
    path('query/<uuid:id>/', views.query, name='query'),
    path('fetch_recent_messages/', views.fetch_recent_messages, name='fetch_recent_messages'),
    path('new-chat/', views.create_new_chat, name='create_new_chat'),
    path("usage/", views.usage, name="usage"),
    path("signup/", views.signup, name="signup"),
    path("emailOtpVerification/", views.emailOtpVerification, name="emailOtpVerification"),
    path("mobileOtpVerification/", views.mobileOtpVerification, name="mobileOtpVerification"),
    path("availService/", views.availService, name="availService"),
    path("resendOtp/", views.resendOtp, name="resendOtp"),
    path("settings_page/", views.settings_page, name="settings_page"),
    path("signupsteps/", views.signupsteps, name="signupsteps"),
    path("delete_user/", views.delete_user, name="delete_user"),
    path("login_qr_code/", views.login_qr_code, name="login_qr_code"),
    path('update-profile/', views.update_profile, name='update_profile'),
    path('api/get-user-details/', views.get_user_details, name='get_user_details'),
    path('user/profile/update/', views.update_user_profile, name='update_user_profile'),
    # path('graphql/', GraphQLView.as_view(graphiql=True, schema=schema)),
    # path('risk_summary/', views.risk_summary, name='risk_summary'),
    path("api/get-octa-ai/suggestions/", views.update_and_get_summary, name="update_and_get_summary"),
    path("api/get-octa-ai/declaration-rules-check/", views.declaration_rules_check, name="declaration_rules_check"),
    path('delete-document/<uuid:document_id>/', views.delete_document, name='delete_document'),
    path('delete_chat/', views.delete_chat, name='delete_chat'),
    path("signin/", views.signin, name="login"), 
    path("api/get-tunnings/<str:status>/", views.get_documents, name="get_documents"),
    path('update_chat_title/', views.update_chat_title, name='update_chat_title'),
    path('reset_popup_flag/', views.reset_popup_flag, name='reset_popup_flag'),
    path('', views.landing, name='landing'),
    path('text-to-speech-stream/', views.text_to_speech_stream, name='text-to-speech-stream'),
    path("evaluate-smart-objective/", views.evaluate_smart_objective, name="evaluate_smart_objective"),

    # ========== Risky Word Management APIs ==========
    path("api/risky-words/", views.list_risky_words, name="list_risky_words"),
    path("api/risky-words/bulk-save/", views.bulk_save_risky_words, name="bulk_save_risky_words"),
    path("api/risky-words/search/", views.search_risky_words, name="search_risky_words"),
    path("api/risky-words/<int:pk>/", views.retrieve_update_risky_word, name="retrieve_update_risky_word"),
    path("api/risky-words/<int:pk>/toggle/", views.toggle_risky_word_status, name="toggle_risky_word_status"),
    path("api/risky-words/<int:pk>/delete/", views.delete_risky_word, name="delete_risky_word"),
    
    # ========== Synonym Management APIs ==========
    path("api/risky-words/<int:risky_word_id>/synonyms/", views.manage_synonyms, name="manage_synonyms"),
    path("api/risky-words/<int:risky_word_id>/synonyms/<int:synonym_id>/", views.manage_single_synonym, name="manage_single_synonym"),
    path("api/risky-words/<int:risky_word_id>/synonyms/search/", views.search_synonyms, name="search_synonyms"),

    
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
