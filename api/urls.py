from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import (
    CategoriaViewSet,
    ContaViewSet,
    LancamentoViewSet,
    MetaPoupancaViewSet,
    RegraCascataViewSet,
)

router = DefaultRouter()
router.register(r'contas', ContaViewSet, basename='conta')
router.register(r'categorias', CategoriaViewSet, basename='categoria')
router.register(r'lancamentos', LancamentoViewSet, basename='lancamento')
router.register(r'metas', MetaPoupancaViewSet, basename='meta')
router.register(r'regras-cascata', RegraCascataViewSet, basename='regra-cascata')

urlpatterns = [
    path('', include(router.urls)),
    # Compatibilidade direta com o contrato v1 documentado em Entregáveis.pdf
    path(
        'v1/metas/conversao-dolar/',
        MetaPoupancaViewSet.as_view({'get': 'conversao_dolar'}),
        name='v1_metas_conversao_dolar',
    ),
]
