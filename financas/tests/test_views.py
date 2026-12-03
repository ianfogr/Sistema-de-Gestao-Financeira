from datetime import date
from decimal import Decimal
from unittest.mock import Mock, patch
import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from financas.models import Categoria, Conta, Lancamento, MetaPoupanca

User = get_user_model()


@pytest.mark.django_db
def test_cadastro_cria_dados_iniciais_e_acessa_dashboard(client):
    resp = client.post(
        reverse('cadastro'),
        {
            'username': 'novo_user',
            'first_name': 'Novo Usuário',
            'email': 'novo@example.com',
            'password1': 'SenhaForte123!',
            'password2': 'SenhaForte123!',
        },
    )
    assert resp.status_code == 302
    assert resp.url == reverse('dashboard')

    user = User.objects.get(username='novo_user')
    assert Conta.objects.filter(usuario=user).count() == 1
    assert Categoria.objects.filter(usuario=user).count() >= 5


@pytest.mark.django_db
def test_fluxo_lancamento_filtros_e_exportacao_csv(client):
    user = User.objects.create_user(username='maria', password='Password123!')
    conta = Conta.objects.create(usuario=user, nome='Nubank', saldo_inicial=Decimal('500.00'))
    cat = Categoria.objects.create(usuario=user, nome='Alimentação', tipo='DESPESA')

    client.force_login(user)

    resp_create = client.post(
        reverse('lancamento_criar'),
        {
            'tipo': 'DESPESA',
            'data': '2026-12-03',
            'descricao': 'Almoço executivo',
            'conta': conta.id,
            'categoria': cat.id,
            'valor': '45.90',
            'forma_pagamento': 'PIX',
            'observacoes': 'Restaurante centro',
        },
    )
    assert resp_create.status_code == 302
    assert Lancamento.objects.filter(usuario=user, descricao='Almoço executivo').exists()

    # Filtro por busca
    resp_list = client.get(reverse('lancamentos_lista'), {'q': 'Almoço'})
    assert resp_list.status_code == 200
    assert 'Almoço executivo' in resp_list.content.decode('utf-8')

    # Exportação CSV
    resp_csv = client.get(
        reverse('relatorios'),
        {'inicio': '2026-12-01', 'fim': '2026-12-31', 'export': 'csv'},
    )
    assert resp_csv.status_code == 200
    assert 'text/csv' in resp_csv['Content-Type']
    conteudo = resp_csv.content.decode('utf-8')
    assert 'Almoço executivo' in conteudo
    assert 'PIX' in conteudo


@pytest.mark.django_db
def test_isolamento_entre_usuarios(client):
    user1 = User.objects.create_user(username='u1', password='Password123!')
    user2 = User.objects.create_user(username='u2', password='Password123!')
    meta_u1 = MetaPoupanca.objects.create(
        usuario=user1,
        titulo='Meta Privada',
        valor_alvo_usd=Decimal('1000.00'),
    )

    client.force_login(user2)
    resp = client.get(reverse('meta_editar', args=[meta_u1.pk]))
    assert resp.status_code == 404


@pytest.mark.django_db
def test_metas_view_exibe_alerta_quando_em_cache(client):
    user = User.objects.create_user(username='paulo', password='Password123!')
    MetaPoupanca.objects.create(
        usuario=user,
        titulo='Intercâmbio',
        valor_alvo_usd=Decimal('5000.00'),
        progresso_atual_brl=Decimal('5450.00'),
    )
    client.force_login(user)

    mock_resp = Mock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        'USDBRL': {'bid': '5.45', 'create_date': '2026-12-03 10:00:00'}
    }
    with patch('financas.services.cambio.requests.get', return_value=mock_resp):
        client.get(reverse('metas_lista'))

    import requests as req_lib
    with patch('financas.services.cambio.requests.get', side_effect=req_lib.Timeout('offline')):
        resp = client.get(reverse('metas_lista'))

    assert resp.status_code == 200
    assert 'cache' in resp.content.decode('utf-8').lower()


@pytest.mark.django_db
def test_dashboard_contas_categorias_cascata_e_perfil(client):
    user = User.objects.create_user(username='lucas', password='Password123!')
    conta = Conta.objects.create(usuario=user, nome='Carteira', saldo_inicial=Decimal('200.00'))
    cat = Categoria.objects.create(usuario=user, nome='Salário', tipo='RECEITA')
    Lancamento.objects.create(
        usuario=user,
        conta=conta,
        categoria=cat,
        tipo='RECEITA',
        descricao='Salário mensal',
        valor=Decimal('1000.00'),
        data=date.today(),
        forma_pagamento='PIX',
    )
    client.force_login(user)

    import requests as req_lib
    with patch('financas.services.cambio.requests.get', side_effect=req_lib.Timeout('offline')):
        resp_dash = client.get(reverse('dashboard'))
    assert resp_dash.status_code == 200
    assert 'Salário mensal' in resp_dash.content.decode('utf-8')

    assert client.get(reverse('contas_lista')).status_code == 200
    assert client.get(reverse('categorias_lista')).status_code == 200
    assert client.get(reverse('cascata')).status_code == 200
    assert client.get(reverse('perfil')).status_code == 200
