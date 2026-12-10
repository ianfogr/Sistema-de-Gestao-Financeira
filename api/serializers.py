from rest_framework import serializers
from financas.models import Categoria, Conta, Lancamento, MetaPoupanca, RegraCascata


class ContaSerializer(serializers.ModelSerializer):
    saldo_atual = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Conta
        fields = ['id', 'nome', 'tipo', 'moeda', 'saldo_inicial', 'saldo_atual']


class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = ['id', 'nome', 'tipo']


class LancamentoSerializer(serializers.ModelSerializer):
    categoria_nome = serializers.CharField(source='categoria.nome', read_only=True)
    conta_nome = serializers.CharField(source='conta.nome', read_only=True)

    class Meta:
        model = Lancamento
        fields = [
            'id',
            'tipo',
            'data',
            'descricao',
            'conta',
            'conta_nome',
            'conta_destino',
            'categoria',
            'categoria_nome',
            'valor',
            'forma_pagamento',
            'observacoes',
        ]


class MetaPoupancaSerializer(serializers.ModelSerializer):
    class Meta:
        model = MetaPoupanca
        fields = ['id', 'titulo', 'valor_alvo_usd', 'progresso_atual_brl', 'data_limite', 'criado_em']


class RegraCascataSerializer(serializers.ModelSerializer):
    class Meta:
        model = RegraCascata
        fields = ['id', 'ordem', 'nome', 'tipo_destino', 'categoria', 'meta', 'percentual', 'teto_mensal_brl', 'ativa']
