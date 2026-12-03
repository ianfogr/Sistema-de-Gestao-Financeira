"""Roteamento principal do projeto."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/v1/', include('financas.api.urls')),
    path('', include('financas.urls')),
]
