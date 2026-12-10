from calendar import monthrange
from datetime import date
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.authentication import JWTAuthentication

from financas.models import (
    Categoria,
    Conta,
    CotacaoCambio,
    Lancamento,
    MetaPoupanca,
    RegraCascata,
)
from financas.services import (
    CambioIndisponivelError,
    calcular_resumo_usuario,
    obter_cotacao_atual,
)
from .serializers import (
    CategoriaSerializer,
    ContaSerializer,
    LancamentoSerializer,
    MetaPoupancaSerializer,
    RegraCascataSerializer,
)


def _deve_incluir_historico(query_params):
    for key in ('Incluir_histórico', 'incluir_historico', 'incluir_histórico'):
        val = query_params.get(key)
        if val is not None and val.strip().lower() in ('true', '1', 'sim'):
            return True
    return False


class ContaViewSet(viewsets.ModelViewSet):
    serializer_class = ContaSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Conta.objects.filter(usuario=self.request.user)

    def perform_create(self, serializer):
        serializer.save(usuario=self.request.user)


class CategoriaViewSet(viewsets.ModelViewSet):
    serializer_class = CategoriaSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Categoria.objects.filter(usuario=self.request.user)

    def perform_create(self, serializer):
        serializer.save(usuario=self.request.user)


class LancamentoViewSet(viewsets.ModelViewSet):
    serializer_class = LancamentoSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Lancamento.objects.filter(usuario=self.request.user).select_related('categoria', 'conta')

    def perform_create(self, serializer):
        serializer.save(usuario=self.request.user)

    @extend_schema(
        summary='Retorna o resumo financeiro mensal do usuário autenticado',
        description='Consolida saldo total, receitas, despesas e totais por categoria no mês.',
        responses={200: dict},
    )
    @action(detail=False, methods=['get'])
    def resumo_mensal(self, request):
        hoje = timezone.localdate()
        try:
            ano = int(request.query_params.get('ano', hoje.year))
            mes = int(request.query_params.get('mes', hoje.month))
            ultimo_dia = monthrange(ano, mes)[1]
        except (ValueError, TypeError):
            return Response({'erro': 'Parâmetros ano/mes inválidos.'}, status=status.HTTP_400_BAD_REQUEST)

        resumo = calcular_resumo_usuario(request.user, date(ano, mes, 1), date(ano, mes, ultimo_dia))
        return Response({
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
        })


class MetaPoupancaViewSet(viewsets.ModelViewSet):
    serializer_class = MetaPoupancaSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return MetaPoupanca.objects.filter(usuario=self.request.user).order_by('id')

    def perform_create(self, serializer):
        serializer.save(usuario=self.request.user)

    @extend_schema(
        summary='Converte as metas do usuário para dólar com a AwesomeAPI',
        description='Consulta a cotação atual USD/BRL na AwesomeAPI (com fallback em cache local) e calcula o progresso em USD.',
        responses={200: dict, 502: dict},
    )
    @action(detail=False, methods=['get'], url_path='conversao-dolar')
    def conversao_dolar(self, request):
        try:
            cotacao = obter_cotacao_atual(moeda='USD', moeda_base='BRL')
        except CambioIndisponivelError as exc:
            return Response({'erro': str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

        metas = self.get_queryset()
        metas_dolarizadas = [
            {
                'id_meta': meta.id,
                'titulo': meta.titulo,
                'valor_alvo_usd': float(meta.valor_alvo_usd),
                'progresso_atual_brl': float(meta.progresso_atual_brl),
                'progresso_convertido_usd': float(meta.converter_para_usd(cotacao['valor_brl'])),
                'percentagem_concluida': meta.percentagem_concluida(cotacao['valor_brl']),
            }
            for meta in metas
        ]

        cotacao_payload = {
            'moeda': cotacao['moeda'],
            'valor_brl': float(cotacao['valor_brl']),
            'fonte': cotacao['fonte'],
            'data_consulta': cotacao['data_consulta'].strftime('%Y-%m-%dT%H:%M:%SZ'),
        }
        if cotacao['em_cache']:
            cotacao_payload['em_cache'] = True
            cotacao_payload['alerta'] = cotacao['alerta']

        resposta = {
            'cotacao_atual': cotacao_payload,
            'metas_dolarizadas': metas_dolarizadas,
        }

        if _deve_incluir_historico(request.query_params):
            historico = CotacaoCambio.objects.filter(moeda='USD', moeda_base='BRL').order_by('-data_consulta')[:10]
            resposta['historico_cotacoes'] = [
                {
                    'valor_brl': float(item.valor_brl),
                    'fonte': item.fonte,
                    'data_consulta': item.data_consulta.strftime('%Y-%m-%dT%H:%M:%SZ'),
                }
                for item in historico
            ]

        return Response(resposta, status=status.HTTP_200_OK)


class RegraCascataViewSet(viewsets.ModelViewSet):
    serializer_class = RegraCascataSerializer
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return RegraCascata.objects.filter(usuario=self.request.user)

    def perform_create(self, serializer):
        serializer.save(usuario=self.request.user)
