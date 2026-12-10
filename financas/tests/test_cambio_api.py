from decimal import Decimal
from unittest.mock import Mock, patch
import pytest
import requests
from django.contrib.auth.models import User
from rest_framework.test import APIClient
from financas.models import CotacaoCambio, MetaPoupanca
from financas.services import CambioIndisponivelError, obter_cotacao_atual


@pytest.mark.django_db
def test_obter_cotacao_awesomeapi_sucesso_e_fallback_cache():
    mock_resp = Mock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        'USDBRL': {'bid': '5.4500', 'create_date': '2026-10-08 16:24:00'}
    }

    with patch('financas.services.requests.get', return_value=mock_resp):
        res = obter_cotacao_atual('USD', 'BRL')

    assert res['valor_brl'] == Decimal('5.4500')
    assert res['em_cache'] is False
    assert CotacaoCambio.objects.count() == 1

    with patch('financas.services.requests.get', side_effect=requests.Timeout('timeout')):
        res_cache = obter_cotacao_atual('USD', 'BRL')

    assert res_cache['em_cache'] is True
    assert res_cache['valor_brl'] == Decimal('5.4500')


@pytest.mark.django_db
def test_obter_cotacao_sem_cache_levanta_erro():
    with patch('financas.services.requests.get', side_effect=requests.ConnectionError('erro')):
        with pytest.raises(CambioIndisponivelError):
            obter_cotacao_atual('USD', 'BRL')


@pytest.mark.django_db
def test_api_jwt_viewset_conversao_dolar_e_swagger():
    user = User.objects.create_user(username='davi', password='Password123!')
    MetaPoupanca.objects.create(
        usuario=user,
        titulo='Viagem aos Estados Unidos',
        valor_alvo_usd=Decimal('3500.00'),
        progresso_atual_brl=Decimal('9537.50'),
    )

    client = APIClient()

    # Sem JWT -> 401
    assert client.get('/api/metas/conversao-dolar/').status_code == 401
    assert client.get('/api/v1/metas/conversao-dolar/').status_code == 401

    # Obter token no endpoint padrão da aula (/api/token/)
    resp_token = client.post(
        '/api/token/',
        {'username': 'davi', 'password': 'Password123!'},
        format='json',
    )
    assert resp_token.status_code == 200
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {resp_token.data["access"]}')

    mock_resp = Mock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        'USDBRL': {'bid': '5.45', 'create_date': '2026-10-08 16:24:00'}
    }
    with patch('financas.services.requests.get', return_value=mock_resp):
        resp = client.get('/api/v1/metas/conversao-dolar/?Incluir_histórico=true')

    assert resp.status_code == 200
    data = resp.json()
    assert data['cotacao_atual']['valor_brl'] == 5.45
    assert data['metas_dolarizadas'][0]['progresso_convertido_usd'] == 1750.0
    assert data['metas_dolarizadas'][0]['percentagem_concluida'] == 50.0
    assert len(data['historico_cotacoes']) == 1

    with patch('financas.services.requests.get', return_value=mock_resp):
        resp_router = client.get('/api/metas/conversao-dolar/')
    assert resp_router.status_code == 200

    # Swagger e Schema OpenAPI
    assert client.get('/api/schema/').status_code == 200
    assert client.get('/api/docs/swagger/').status_code == 200


@pytest.mark.django_db
def test_api_metas_conversao_dolar_502_sem_cache():
    User.objects.create_user(username='edu', password='Password123!')
    client = APIClient()
    resp_token = client.post(
        '/api/token/',
        {'username': 'edu', 'password': 'Password123!'},
        format='json',
    )
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {resp_token.data["access"]}')

    with patch('financas.services.requests.get', side_effect=requests.RequestException('erro')):
        resp = client.get('/api/v1/metas/conversao-dolar/')
    assert resp.status_code == 502


@pytest.mark.django_db
def test_api_resumo_mensal():
    User.objects.create_user(username='gabriel', password='Password123!')
    client = APIClient()
    resp_token = client.post(
        '/api/token/',
        {'username': 'gabriel', 'password': 'Password123!'},
        format='json',
    )
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {resp_token.data["access"]}')

    resp = client.get('/api/lancamentos/resumo_mensal/?ano=2026&mes=12')
    assert resp.status_code == 200
    assert resp.json()['periodo'] == {'ano': 2026, 'mes': 12}
