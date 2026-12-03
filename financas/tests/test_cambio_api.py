from datetime import datetime, timezone as dt_timezone
from decimal import Decimal
from unittest.mock import Mock, patch
import pytest
import requests
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from financas.models import CotacaoCambio, MetaPoupanca
from financas.services.cambio import CambioIndisponivelError, obter_cotacao_atual

User = get_user_model()


@pytest.mark.django_db
def test_obter_cotacao_awesomeapi_sucesso_e_fallback_cache():
    mock_resp = Mock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        'USDBRL': {
            'bid': '5.4500',
            'create_date': '2026-10-08 16:24:00',
        }
    }

    with patch('financas.services.cambio.requests.get', return_value=mock_resp):
        res = obter_cotacao_atual('USD', 'BRL')

    assert res.valor_brl == Decimal('5.4500')
    assert res.em_cache is False
    assert CotacaoCambio.objects.count() == 1

    with patch(
        'financas.services.cambio.requests.get',
        side_effect=requests.Timeout('timeout simulado'),
    ):
        res_cache = obter_cotacao_atual('USD', 'BRL')

    assert res_cache.em_cache is True
    assert res_cache.valor_brl == Decimal('5.4500')
    assert 'cache' in res_cache.alerta.lower()


@pytest.mark.django_db
def test_obter_cotacao_sem_cache_levanta_erro():
    with patch(
        'financas.services.cambio.requests.get',
        side_effect=requests.ConnectionError('sem internet'),
    ):
        with pytest.raises(CambioIndisponivelError):
            obter_cotacao_atual('USD', 'BRL')


@pytest.mark.django_db
def test_api_metas_conversao_dolar_contrato_e_jwt():
    user = User.objects.create_user(username='davi', password='Password123!')
    MetaPoupanca.objects.create(
        usuario=user,
        titulo='Viagem aos Estados Unidos',
        valor_alvo_usd=Decimal('3500.00'),
        progresso_atual_brl=Decimal('9537.50'),
    )

    client = APIClient()

    # Sem token -> 401
    resp_unauth = client.get('/api/v1/metas/conversao-dolar/')
    assert resp_unauth.status_code == 401

    # Obter token JWT
    resp_token = client.post(
        '/api/v1/auth/token/',
        {'username': 'davi', 'password': 'Password123!'},
        format='json',
    )
    assert resp_token.status_code == 200
    token = resp_token.data['access']
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

    mock_resp = Mock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {
        'USDBRL': {
            'bid': '5.45',
            'create_date': '2026-10-08 16:24:00',
        }
    }
    with patch('financas.services.cambio.requests.get', return_value=mock_resp):
        resp = client.get('/api/v1/metas/conversao-dolar/?Incluir_histórico=true')

    assert resp.status_code == 200
    data = resp.json()
    assert data['cotacao_atual']['moeda'] == 'USD'
    assert data['cotacao_atual']['valor_brl'] == 5.45
    assert data['cotacao_atual']['fonte'] == 'AwesomeAPI'
    assert len(data['metas_dolarizadas']) == 1
    meta_json = data['metas_dolarizadas'][0]
    assert meta_json['titulo'] == 'Viagem aos Estados Unidos'
    assert meta_json['progresso_convertido_usd'] == 1750.0
    assert meta_json['percentagem_concluida'] == 50.0
    assert len(data['historico_cotacoes']) == 1


@pytest.mark.django_db
def test_api_metas_conversao_dolar_502_sem_cache():
    User.objects.create_user(username='edu', password='Password123!')
    client = APIClient()
    resp_token = client.post(
        '/api/v1/auth/token/',
        {'username': 'edu', 'password': 'Password123!'},
        format='json',
    )
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {resp_token.data["access"]}')

    with patch(
        'financas.services.cambio.requests.get',
        side_effect=requests.RequestException('erro externo'),
    ):
        resp = client.get('/api/v1/metas/conversao-dolar/')

    assert resp.status_code == 502


@pytest.mark.django_db
def test_api_resumo_mensal():
    User.objects.create_user(username='gabriel', password='Password123!')
    client = APIClient()
    resp_token = client.post(
        '/api/v1/auth/token/',
        {'username': 'gabriel', 'password': 'Password123!'},
        format='json',
    )
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {resp_token.data["access"]}')

    resp = client.get('/api/v1/resumo-mensal/?ano=2026&mes=12')
    assert resp.status_code == 200
    assert resp.json()['periodo'] == {'ano': 2026, 'mes': 12}
