"""Serviço de integração com a AwesomeAPI e fallback em cache local."""

from dataclasses import dataclass
from datetime import datetime, timezone as dt_timezone
from decimal import Decimal, InvalidOperation
import requests
from django.conf import settings
from django.utils import timezone
from financas.models import CotacaoCambio


class CambioIndisponivelError(Exception):
    """Lançada quando a API externa falha e não há cotação em cache."""


@dataclass
class ResultadoCotacao:
    """Resultado consolidado de consulta cambial."""

    moeda: str
    moeda_base: str
    valor_brl: Decimal
    fonte: str
    data_consulta: datetime
    em_cache: bool = False
    alerta: str = ''


def _parse_create_date(raw_date: str | None) -> datetime:
    """Converte o campo create_date da AwesomeAPI para datetime aware em UTC."""
    if raw_date:
        for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%dT%H:%M:%S%z', '%Y-%m-%dT%H:%M:%S'):
            try:
                parsed = datetime.strptime(raw_date, fmt)
                if timezone.is_naive(parsed):
                    return timezone.make_aware(parsed, dt_timezone.utc)
                return parsed.astimezone(dt_timezone.utc)
            except ValueError:
                continue
    return timezone.now().astimezone(dt_timezone.utc)


def obter_cotacao_atual(moeda: str = 'USD', moeda_base: str = 'BRL') -> ResultadoCotacao:
    """Busca a cotação atual na AwesomeAPI com fallback para cache no SQLite."""
    par_url = f'{settings.AWESOMEAPI_BASE_URL.rstrip("/")}/{moeda}-{moeda_base}'
    chave_json = f'{moeda}{moeda_base}'

    try:
        resp = requests.get(par_url, timeout=settings.AWESOMEAPI_TIMEOUT_SECONDS)
        resp.raise_for_status()
        payload = resp.json()
        dados = payload.get(chave_json)
        if not dados or 'bid' not in dados:
            raise ValueError('Resposta da AwesomeAPI sem campo bid.')

        valor_brl = Decimal(str(dados['bid'])).quantize(Decimal('0.0001'))
        data_consulta = _parse_create_date(dados.get('create_date'))

        registro = CotacaoCambio.objects.create(
            moeda=moeda,
            moeda_base=moeda_base,
            valor_brl=valor_brl,
            fonte='AwesomeAPI',
            data_consulta=data_consulta,
        )
        return ResultadoCotacao(
            moeda=registro.moeda,
            moeda_base=registro.moeda_base,
            valor_brl=registro.valor_brl,
            fonte=registro.fonte,
            data_consulta=registro.data_consulta,
            em_cache=False,
        )
    except (requests.RequestException, ValueError, InvalidOperation, KeyError) as exc:
        ultimo_cache = (
            CotacaoCambio.objects.filter(moeda=moeda, moeda_base=moeda_base)
            .order_by('-data_consulta', '-criado_em')
            .first()
        )
        if not ultimo_cache:
            raise CambioIndisponivelError(
                'Não foi possível obter a cotação na AwesomeAPI e não há cache local.'
            ) from exc

        return ResultadoCotacao(
            moeda=ultimo_cache.moeda,
            moeda_base=ultimo_cache.moeda_base,
            valor_brl=ultimo_cache.valor_brl,
            fonte=ultimo_cache.fonte,
            data_consulta=ultimo_cache.data_consulta,
            em_cache=True,
            alerta=(
                'Os valores apresentados baseiam-se na última cotação em cache '
                'devido à indisponibilidade temporária do serviço de câmbio.'
            ),
        )
