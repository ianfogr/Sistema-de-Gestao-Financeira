from datetime import date
from decimal import Decimal
from unittest.mock import Mock, patch
import pytest
import requests
from django.contrib.auth.models import User
from django.urls import reverse
from financas.models import Categoria, Conta, Lancamento, MetaPoupanca


@pytest.mark.django_db
def test_registro_e_login_fluxo_professor(client):
    resp_reg = client.post(
        reverse('register'),
        {
            'username': 'novo_user',
            'password': 'SenhaForte123!',
            'confirm_password': 'SenhaForte123!',
        },
    )
    assert resp_reg.status_code == 302
    assert resp_reg.url == reverse('login')

    user = User.objects.get(username='novo_user')
    assert Conta.objects.filter(usuario=user).count() == 1
    assert Categoria.objects.filter(usuario=user).count() >= 5

    resp_login = client.post(
        reverse('login'),
        {'username': 'novo_user', 'password': 'SenhaForte123!'},
    )
    assert resp_login.status_code == 302
    assert resp_login.url == reverse('dashboard')


@pytest.mark.django_db
def test_fluxo_lancamento_filtros_confirmacao_exclusao_e_csv(client):
    user = User.objects.create_user(username='maria', password='Password123!')
    conta = Conta.objects.create(usuario=user, nome='Nubank', saldo_inicial=Decimal('500.00'))
    cat = Categoria.objects.create(usuario=user, nome='Alimentação', tipo='DESPESA')

    client.force_login(user)

    resp_create = client.post(
        reverse('cadastrar_lancamento'),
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
    lanc = Lancamento.objects.get(usuario=user, descricao='Almoço executivo')

    # Filtro por busca
    resp_list = client.get(reverse('listar_lancamentos'), {'q': 'Almoço'})
    assert resp_list.status_code == 200
    assert 'Almoço executivo' in resp_list.content.decode('utf-8')

    # Detalhar e página de confirmação de exclusão (GET)
    assert client.get(reverse('detalhar_lancamento', args=[lanc.pk])).status_code == 200
    resp_confirm = client.get(reverse('excluir_lancamento', args=[lanc.pk]))
    assert resp_confirm.status_code == 200
    assert 'Tem certeza' in resp_confirm.content.decode('utf-8')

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
    resp = client.get(reverse('alterar_meta', args=[meta_u1.pk]))
    assert resp.status_code == 404


@pytest.mark.django_db
def test_metas_view_exibe_alerta_quando_em_cache_e_dashboard(client):
    user = User.objects.create_user(username='paulo', password='Password123!')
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
    with patch('financas.services.requests.get', return_value=mock_resp):
        client.get(reverse('listar_metas'))

    with patch('financas.services.requests.get', side_effect=requests.Timeout('offline')):
        resp_metas = client.get(reverse('listar_metas'))
        resp_dash = client.get(reverse('dashboard'))

    assert resp_metas.status_code == 200
    assert 'cache' in resp_metas.content.decode('utf-8').lower()
    assert resp_dash.status_code == 200
    assert 'Salário mensal' in resp_dash.content.decode('utf-8')
    assert client.get(reverse('index')).status_code == 200
    assert client.get(reverse('sobre')).status_code == 200
    assert client.get(reverse('listar_contas')).status_code == 200
    assert client.get(reverse('listar_categorias')).status_code == 200
    assert client.get(reverse('listar_cascata')).status_code == 200
