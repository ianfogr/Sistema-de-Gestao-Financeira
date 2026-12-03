"""Rotas da interface web."""

from django.contrib.auth import views as auth_views
from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard_view, name='dashboard'),
    path(
        'login/',
        auth_views.LoginView.as_view(
            template_name='financas/login.html',
            redirect_authenticated_user=True,
        ),
        name='login',
    ),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('cadastro/', views.cadastro_view, name='cadastro'),
    path('perfil/', views.perfil_view, name='perfil'),
    # Lançamentos
    path('lancamentos/', views.lancamentos_lista_view, name='lancamentos_lista'),
    path('lancamentos/novo/', views.lancamento_criar_view, name='lancamento_criar'),
    path('lancamentos/<int:pk>/editar/', views.lancamento_editar_view, name='lancamento_editar'),
    path('lancamentos/<int:pk>/excluir/', views.lancamento_excluir_view, name='lancamento_excluir'),
    # Categorias
    path('categorias/', views.categorias_lista_view, name='categorias_lista'),
    path('categorias/<int:pk>/editar/', views.categoria_editar_view, name='categoria_editar'),
    path('categorias/<int:pk>/excluir/', views.categoria_excluir_view, name='categoria_excluir'),
    # Contas
    path('contas/', views.contas_lista_view, name='contas_lista'),
    path('contas/<int:pk>/editar/', views.conta_editar_view, name='conta_editar'),
    path('contas/<int:pk>/excluir/', views.conta_excluir_view, name='conta_excluir'),
    # Metas de Poupança
    path('metas/', views.metas_lista_view, name='metas_lista'),
    path('metas/<int:pk>/editar/', views.meta_editar_view, name='meta_editar'),
    path('metas/<int:pk>/excluir/', views.meta_excluir_view, name='meta_excluir'),
    path('metas/<int:pk>/aportar/', views.meta_aportar_view, name='meta_aportar'),
    # Orçamento em Cascata
    path('cascata/', views.cascata_view, name='cascata'),
    path('cascata/<int:pk>/excluir/', views.regra_cascata_excluir_view, name='regra_cascata_excluir'),
    # Relatórios
    path('relatorios/', views.relatorios_view, name='relatorios'),
]
