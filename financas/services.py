import csv
from datetime import datetime, timezone as dt_timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import io
import requests
from django.conf import settings
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from .models import AlocacaoCascata, Categoria, Conta, CotacaoCambio, Lancamento, RegraCascata


class CambioIndisponivelError(Exception):
    pass


def inicializar_dados_usuario(usuario):
    if not Conta.objects.filter(usuario=usuario).exists():
        Conta.objects.create(
            usuario=usuario,
            nome='Conta Principal',
            tipo='CORRENTE',
            moeda='BRL',
            saldo_inicial=Decimal('0.00'),
        )

    if not Categoria.objects.filter(usuario=usuario).exists():
        padroes = [
            ('Salário', 'RECEITA'),
            ('Renda Extra', 'RECEITA'),
            ('Alimentação', 'DESPESA'),
            ('Moradia', 'DESPESA'),
            ('Transporte', 'DESPESA'),
            ('Lazer', 'DESPESA'),
        ]
        Categoria.objects.bulk_create(
            [Categoria(usuario=usuario, nome=nome, tipo=tipo) for nome, tipo in padroes]
        )


def _parse_create_date(raw_date):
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


def obter_cotacao_atual(moeda='USD', moeda_base='BRL'):
    url = f'{settings.AWESOMEAPI_BASE_URL.rstrip("/")}/{moeda}-{moeda_base}'
    chave = f'{moeda}{moeda_base}'

    try:
        resp = requests.get(url, timeout=settings.AWESOMEAPI_TIMEOUT_SECONDS)
        resp.raise_for_status()
        dados = resp.json().get(chave)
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
        return {
            'moeda': registro.moeda,
            'moeda_base': registro.moeda_base,
            'valor_brl': registro.valor_brl,
            'fonte': registro.fonte,
            'data_consulta': registro.data_consulta,
            'em_cache': False,
            'alerta': '',
        }
    except (requests.RequestException, ValueError, InvalidOperation, KeyError) as exc:
        ultimo_cache = (
            CotacaoCambio.objects.filter(moeda=moeda, moeda_base=moeda_base)
            .order_by('-data_consulta', '-id')
            .first()
        )
        if not ultimo_cache:
            raise CambioIndisponivelError(
                'Serviço AwesomeAPI indisponível e sem cotação em cache.'
            ) from exc

        return {
            'moeda': ultimo_cache.moeda,
            'moeda_base': ultimo_cache.moeda_base,
            'valor_brl': ultimo_cache.valor_brl,
            'fonte': ultimo_cache.fonte,
            'data_consulta': ultimo_cache.data_consulta,
            'em_cache': True,
            'alerta': 'Valores calculados com base na última cotação em cache devido à indisponibilidade da AwesomeAPI.',
        }


def simular_cascata(usuario, valor_base, referencia=None):
    referencia = referencia or timezone.localdate()
    restante = Decimal(valor_base)
    regras = RegraCascata.objects.filter(usuario=usuario, ativa=True).order_by('ordem', 'id')
    resultado = []

    for regra in regras:
        if restante <= Decimal('0.00'):
            break

        valor_calculado = (valor_base * (regra.percentual / Decimal('100'))).quantize(
            Decimal('0.01'),
            rounding=ROUND_HALF_UP,
        )
        valor_aplicavel = min(valor_calculado, restante)

        if regra.teto_mensal_brl is not None:
            ja_alocado = (
                AlocacaoCascata.objects.filter(
                    regra=regra,
                    data_alocacao__year=referencia.year,
                    data_alocacao__month=referencia.month,
                ).aggregate(total=Sum('valor_alocado'))['total']
                or Decimal('0.00')
            )
            disponivel = max(regra.teto_mensal_brl - ja_alocado, Decimal('0.00'))
            valor_aplicavel = min(valor_aplicavel, disponivel)

        if valor_aplicavel <= Decimal('0.00'):
            continue

        destino = (
            f'Categoria: {regra.categoria.nome}'
            if regra.tipo_destino == 'CATEGORIA' and regra.categoria
            else f'Meta: {regra.meta.titulo}'
        )
        resultado.append({
            'regra': regra,
            'destino': destino,
            'valor_alocado': valor_aplicavel,
        })
        restante -= valor_aplicavel

    return resultado


@transaction.atomic
def aplicar_cascata(usuario, valor_base, referencia=None, lancamento=None):
    referencia = referencia or timezone.localdate()
    itens = simular_cascata(usuario, valor_base, referencia=referencia)
    criados = []

    for item in itens:
        regra = item['regra']
        valor = item['valor_alocado']
        alocacao = AlocacaoCascata.objects.create(
            usuario=usuario,
            lancamento=lancamento,
            regra=regra,
            descricao_destino=item['destino'],
            valor_alocado=valor,
            data_alocacao=referencia,
        )
        if regra.tipo_destino == 'META' and regra.meta:
            regra.meta.progresso_atual_brl += valor
            regra.meta.save(update_fields=['progresso_atual_brl'])
        criados.append(alocacao)

    return criados


def calcular_resumo_usuario(usuario, data_inicio, data_fim):
    contas = list(Conta.objects.filter(usuario=usuario))
    saldo_total = sum((c.saldo_atual for c in contas), Decimal('0.00'))

    qs = Lancamento.objects.filter(
        usuario=usuario,
        data__gte=data_inicio,
        data__lte=data_fim,
    ).select_related('categoria', 'conta')

    receitas = qs.filter(tipo='RECEITA').aggregate(total=Sum('valor'))['total'] or Decimal('0.00')
    despesas = qs.filter(tipo='DESPESA').aggregate(total=Sum('valor'))['total'] or Decimal('0.00')

    por_categoria = list(
        qs.filter(tipo__in=['RECEITA', 'DESPESA'], categoria__isnull=False)
        .values('categoria__nome', 'tipo')
        .annotate(total=Sum('valor'))
        .order_by('-total')
    )

    return {
        'saldo_total': saldo_total,
        'receitas_periodo': receitas,
        'despesas_periodo': despesas,
        'saldo_periodo': receitas - despesas,
        'por_categoria': por_categoria,
        'lancamentos': qs,
    }


def gerar_csv_lancamentos(lancamentos):
    buffer = io.StringIO()
    buffer.write('\ufeff')
    writer = csv.writer(buffer, delimiter=';')
    writer.writerow(['Data', 'Tipo', 'Descrição', 'Categoria', 'Conta', 'Forma de Pagamento', 'Valor (R$)', 'Observações'])
    for item in lancamentos:
        writer.writerow([
            item.data.strftime('%d/%m/%Y'),
            item.get_tipo_display(),
            item.descricao,
            item.categoria.nome if item.categoria else '-',
            item.conta.nome,
            item.get_forma_pagamento_display(),
            f'{item.valor:.2f}',
            item.observacoes,
        ])
    return buffer.getvalue()
