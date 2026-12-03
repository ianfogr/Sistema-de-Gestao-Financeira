"""Motor de alocação de orçamento em cascata."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from financas.models import AlocacaoCascata, Lancamento, RegraCascata


def _total_alocado_regra_no_mes(regra: RegraCascata, referencia: date) -> Decimal:
    """Retorna quanto já foi alocado para a regra no mês/ano da data de referência."""
    total = (
        AlocacaoCascata.objects.filter(
            regra=regra,
            data_alocacao__year=referencia.year,
            data_alocacao__month=referencia.month,
        ).aggregate(total=Sum('valor_alocado'))['total']
        or Decimal('0.00')
    )
    return total


def simular_cascata(usuario, valor_base: Decimal, referencia: date | None = None) -> list[dict]:
    """Calcula a distribuição em cascata sem persistir no banco."""
    referencia = referencia or timezone.localdate()
    restante = Decimal(valor_base)
    regras = RegraCascata.objects.filter(usuario=usuario, ativa=True).order_by('ordem', 'id')
    resultado: list[dict] = []

    for regra in regras:
        if restante <= Decimal('0.00'):
            break

        valor_calculado = (valor_base * (regra.percentual / Decimal('100'))).quantize(
            Decimal('0.01'),
            rounding=ROUND_HALF_UP,
        )
        valor_aplicavel = min(valor_calculado, restante)

        if regra.teto_mensal_brl is not None:
            ja_alocado = _total_alocado_regra_no_mes(regra, referencia)
            disponivel_teto = max(regra.teto_mensal_brl - ja_alocado, Decimal('0.00'))
            valor_aplicavel = min(valor_aplicavel, disponivel_teto)

        if valor_aplicavel <= Decimal('0.00'):
            continue

        destino = (
            f'Categoria: {regra.categoria.nome}'
            if regra.tipo_destino == 'CATEGORIA' and regra.categoria
            else f'Meta: {regra.meta.titulo}'
            if regra.meta
            else regra.nome
        )
        resultado.append(
            {
                'regra': regra,
                'destino': destino,
                'valor_alocado': valor_aplicavel,
            }
        )
        restante -= valor_aplicavel

    return resultado


@transaction.atomic
def aplicar_cascata(
    usuario,
    valor_base: Decimal,
    referencia: date | None = None,
    lancamento: Lancamento | None = None,
) -> list[AlocacaoCascata]:
    """Aplica a alocação em cascata, registra o histórico e atualiza metas vinculadas."""
    referencia = referencia or timezone.localdate()
    itens = simular_cascata(usuario, valor_base, referencia=referencia)
    criados: list[AlocacaoCascata] = []

    for item in itens:
        regra: RegraCascata = item['regra']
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
