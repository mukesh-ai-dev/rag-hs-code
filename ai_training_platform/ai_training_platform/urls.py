"""
URL configuration for ai_training_platform project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
import os

urlpatterns = [
    path('', include('ai_training_platform_app.urls')),
    
] 

if os.environ.get('DJANGO_ADMIN', 'False').lower() == 'true':
    urlpatterns += [
        path('admin/', admin.site.urls),
    ]

handler404 = 'ai_training_platform_app.views.custom_404'
handler500 = 'ai_training_platform_app.views.custom_500'