"""
URL configuration for selftracker project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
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

urlpatterns = [
    path('admin/', admin.site.urls, name='admin'),
    path('accounts/', include('accounts.urls')),
    path('statements/', include(('statement.urls', 'statements'), namespace='statements')),
    path('blogs/', include(('blog.urls', 'blogs'), namespace='blogs')),
    path('music/', include(('music.urls', 'music'), namespace='music')),
    path('chat/', include(('chat.urls', 'chat'), namespace='chat')),
    path('journal/', include(('journal.urls', 'journal'), namespace='journal')),
    path('social/', include(('social.urls', 'social'), namespace='social')),
    path('', include(('tracker.urls', 'tracker'), namespace='tracker')),
]
