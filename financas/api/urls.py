"""Rotas da API REST v1."""

from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from .views import MetasConversaoDolarAPIView, ResumoMensalAPIView

urlpatterns = [
    path('auth/token/', TokenObtainPairView.as_view(), name='api_token_obtain'),
    path('auth/token/refresh/', TokenRefreshView.as_view(), name='api_token_refresh'),
    path(
        'metas/conversao-dolar/',
        MetasConversaoDolarAPIView.as_view(),
        name='api_metas_conversao_dolar',
    ),
    path(
        'resumo-mensal/',
        ResumoMensalAPIView.as_view(),
        name='api_resumo_mensal',
    ),
]
