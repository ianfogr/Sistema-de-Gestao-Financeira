"""Endpoints REST da aplicação autenticados via JWT."""

from calendar import monthrange
from datetime import date
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from financas.models import CotacaoCambio, MetaPoupanca
from financas.services.cambio import CambioIndisponivelError, obter_cotacao_atual
from financas.services.dashboard import calcular_resumo_usuario


def _deve_incluir_historico(query_params) -> bool:
    """Aceita variações com/sem acento e caixa para Incluir_histórico=true."""
    for key in ('Incluir_histórico', 'incluir_historico', 'incluir_histórico'):
        val = query_params.get(key)
        if val is not None and val.strip().lower() in ('true', '1', 'sim'):
            return True
    return False


class MetasConversaoDolarAPIView(APIView):
    """Retorna as metas do usuário convertidas para dólar com cotação da AwesomeAPI."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            cotacao = obter_cotacao_atual(moeda='USD', moeda_base='BRL')
        except CambioIndisponivelError as exc:
            return Response(
                {'erro': str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        metas = MetaPoupanca.objects.filter(usuario=request.user).order_by('id')
        metas_dolarizadas = [
            {
                'id_meta': meta.id,
                'titulo': meta.titulo,
                'valor_alvo_usd': float(meta.valor_alvo_usd),
                'progresso_atual_brl': float(meta.progresso_atual_brl),
                'progresso_convertido_usd': float(meta.converter_para_usd(cotacao.valor_brl)),
                'percentagem_concluida': meta.percentagem_concluida(cotacao.valor_brl),
            }
            for meta in metas
        ]

        cotacao_payload = {
            'moeda': cotacao.moeda,
            'valor_brl': float(cotacao.valor_brl),
            'fonte': cotacao.fonte,
            'data_consulta': cotacao.data_consulta.strftime('%Y-%m-%dT%H:%M:%SZ'),
        }
        if cotacao.em_cache:
            cotacao_payload['em_cache'] = True
            cotacao_payload['alerta'] = cotacao.alerta

        resposta = {
            'cotacao_atual': cotacao_payload,
            'metas_dolarizadas': metas_dolarizadas,
        }

        if _deve_incluir_historico(request.query_params):
            historico = CotacaoCambio.objects.filter(
                moeda='USD', moeda_base='BRL'
            ).order_by('-data_consulta')[:10]
            resposta['historico_cotacoes'] = [
                {
                    'valor_brl': float(item.valor_brl),
                    'fonte': item.fonte,
                    'data_consulta': item.data_consulta.strftime('%Y-%m-%dT%H:%M:%SZ'),
                }
                for item in historico
            ]

        return Response(resposta, status=status.HTTP_200_OK)


class ResumoMensalAPIView(APIView):
    """Exporta o resumo financeiro mensal consolidado do usuário autenticado."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        hoje = timezone.localdate()
        try:
            ano = int(request.query_params.get('ano', hoje.year))
            mes = int(request.query_params.get('mes', hoje.month))
            ultimo_dia = monthrange(ano, mes)[1]
        except (ValueError, TypeError):
            return Response(
                {'erro': 'Parâmetros ano/mes inválidos.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        data_inicio = date(ano, mes, 1)
        data_fim = date(ano, mes, ultimo_dia)
        resumo = calcular_resumo_usuario(request.user, data_inicio, data_fim)

        return Response(
            {
                'periodo': {'ano': ano, 'mes': mes},
                'saldo_total_brl': float(resumo['saldo_total']),
                'receitas_mes_brl': float(resumo['receitas_periodo']),
                'despesas_mes_brl': float(resumo['despesas_periodo']),
                'saldo_mes_brl': float(resumo['saldo_periodo']),
                'por_categoria': [
                    {
                        'categoria': item['categoria__nome'],
                        'tipo': item['tipo'],
                        'total_brl': float(item['total']),
                    }
                    for item in resumo['por_categoria']
                ],
            },
            status=status.HTTP_200_OK,
        )
