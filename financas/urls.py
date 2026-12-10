from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('sobre', views.sobre, name='sobre'),
    path('dashboard', views.dashboard, name='dashboard'),
    # Lançamentos
    path('listar_lancamentos', views.listar_lancamentos, name='listar_lancamentos'),
    path('detalhar_lancamento/<int:id>', views.detalhar_lancamento, name='detalhar_lancamento'),
    path('cadastrar_lancamento', views.cadastrar_lancamento, name='cadastrar_lancamento'),
    path('alterar_lancamento/<int:id>', views.alterar_lancamento, name='alterar_lancamento'),
    path('excluir_lancamento/<int:id>', views.excluir_lancamento, name='excluir_lancamento'),
    # Contas
    path('listar_contas', views.listar_contas, name='listar_contas'),
    path('cadastrar_conta', views.cadastrar_conta, name='cadastrar_conta'),
    path('alterar_conta/<int:id>', views.alterar_conta, name='alterar_conta'),
    path('excluir_conta/<int:id>', views.excluir_conta, name='excluir_conta'),
    # Categorias
    path('listar_categorias', views.listar_categorias, name='listar_categorias'),
    path('cadastrar_categoria', views.cadastrar_categoria, name='cadastrar_categoria'),
    path('alterar_categoria/<int:id>', views.alterar_categoria, name='alterar_categoria'),
    path('excluir_categoria/<int:id>', views.excluir_categoria, name='excluir_categoria'),
    # Metas
    path('listar_metas', views.listar_metas, name='listar_metas'),
    path('cadastrar_meta', views.cadastrar_meta, name='cadastrar_meta'),
    path('alterar_meta/<int:id>', views.alterar_meta, name='alterar_meta'),
    path('excluir_meta/<int:id>', views.excluir_meta, name='excluir_meta'),
    path('aportar_meta/<int:id>', views.aportar_meta, name='aportar_meta'),
    # Orçamento em Cascata
    path('listar_cascata', views.listar_cascata, name='listar_cascata'),
    path('cadastrar_cascata', views.cadastrar_cascata, name='cadastrar_cascata'),
    path('excluir_cascata/<int:id>', views.excluir_cascata, name='excluir_cascata'),
    # Relatórios
    path('relatorios', views.relatorios, name='relatorios'),
    # Fluxo de autenticação
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('register/', views.register_view, name='register'),
]
