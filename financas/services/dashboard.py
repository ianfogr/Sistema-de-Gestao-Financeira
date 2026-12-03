"""Cálculos consolidados para dashboard, relatórios e exportação CSV."""

import csv
from datetime import date
from decimal import Decimal
import io
from django.db.models import F, Sum
from financas.models import Conta, Lancamento


def calcular_resumo_usuario(usuario, data_inicio: date, data_fim: date) -> dict:
    """Calcula saldo total, receitas/despesas do período e agrupamentos."""
    contas = list(Conta.objects.filter(usuario=usuario))
    saldo_total = sum((c.saldo_atual for c in contas), Decimal('0.00'))

    qs_periodo = Lancamento.objects.filter(
        usuario=usuario,
        data__gte=data_inicio,
        data__lte=data_fim,
    ).select_related('categoria', 'conta')

    receitas_periodo = (
        qs_periodo.filter(tipo='RECEITA').aggregate(total=Sum('valor'))['total']
        or Decimal('0.00')
    )
    despesas_periodo = (
        qs_periodo.filter(tipo='DESPESA').aggregate(total=Sum('valor'))['total']
        or Decimal('0.00')
    )
    saldo_periodo = receitas_periodo - despesas_periodo

    por_categoria = list(
        qs_periodo.filter(tipo__in=['RECEITA', 'DESPESA'], categoria__isnull=False)
        .values('categoria__nome', 'tipo')
        .annotate(total=Sum('valor'))
        .order_by('-total')
    )

    movimentacao_diaria = list(
        qs_periodo.filter(tipo__in=['RECEITA', 'DESPESA'])
        .values(dia=F('data'), tipo_mov=F('tipo'))
        .annotate(total=Sum('valor'))
        .order_by('dia')
    )
    for item in movimentacao_diaria:
        item['tipo'] = item.pop('tipo_mov')

    return {
        'saldo_total': saldo_total,
        'receitas_periodo': receitas_periodo,
        'despesas_periodo': despesas_periodo,
        'saldo_periodo': saldo_periodo,
        'por_categoria': por_categoria,
        'movimentacao_diaria': movimentacao_diaria,
        'lancamentos': qs_periodo,
    }


def gerar_csv_lancamentos(lancamentos) -> str:
    """Gera o conteúdo CSV UTF-8 com BOM para abertura direta no Excel."""
    buffer = io.StringIO()
    buffer.write('\ufeff')
    writer = csv.writer(buffer, delimiter=';')
    writer.writerow(
        ['Data', 'Tipo', 'Descrição', 'Categoria', 'Conta', 'Forma de Pagamento', 'Valor (R$)', 'Observações']
    )
    for item in lancamentos:
        writer.writerow(
            [
                item.data.strftime('%d/%m/%Y'),
                item.get_tipo_display(),
                item.descricao,
                item.categoria.nome if item.categoria else '-',
                item.conta.nome,
                item.get_forma_pagamento_display(),
                f'{item.valor:.2f}',
                item.observacoes,
            ]
        )
    return buffer.getvalue()
