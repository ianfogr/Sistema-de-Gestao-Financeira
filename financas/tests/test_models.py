from datetime import date
from decimal import Decimal
import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from financas.models import Categoria, Conta, Lancamento, MetaPoupanca

User = get_user_model()


@pytest.mark.django_db
def test_saldo_atual_conta_receitas_despesas_transferencias():
    user = User.objects.create_user(username='ana', password='Password123!')
    conta_a = Conta.objects.create(usuario=user, nome='Banco A', saldo_inicial=Decimal('1000.00'))
    conta_b = Conta.objects.create(usuario=user, nome='Carteira', saldo_inicial=Decimal('100.00'))
    cat_rec = Categoria.objects.create(usuario=user, nome='Salário', tipo='RECEITA')
    cat_desp = Categoria.objects.create(usuario=user, nome='Mercado', tipo='DESPESA')

    Lancamento.objects.create(
        usuario=user,
        conta=conta_a,
        categoria=cat_rec,
        tipo='RECEITA',
        descricao='Salário',
        valor=Decimal('500.00'),
        data=date(2026, 12, 1),
    )
    Lancamento.objects.create(
        usuario=user,
        conta=conta_a,
        categoria=cat_desp,
        tipo='DESPESA',
        descricao='Compras',
        valor=Decimal('200.00'),
        data=date(2026, 12, 2),
    )
    Lancamento.objects.create(
        usuario=user,
        conta=conta_a,
        conta_destino=conta_b,
        tipo='TRANSFERENCIA',
        descricao='Saque para carteira',
        valor=Decimal('150.00'),
        data=date(2026, 12, 3),
        forma_pagamento='TRANSFERENCIA',
    )

    assert conta_a.saldo_atual == Decimal('1150.00')
    assert conta_b.saldo_atual == Decimal('250.00')


@pytest.mark.django_db
def test_lancamento_validacao_categoria_incompativel():
    user = User.objects.create_user(username='bruno', password='Password123!')
    conta = Conta.objects.create(usuario=user, nome='Conta', saldo_inicial=Decimal('0.00'))
    cat_rec = Categoria.objects.create(usuario=user, nome='Freelance', tipo='RECEITA')

    lanc = Lancamento(
        usuario=user,
        conta=conta,
        categoria=cat_rec,
        tipo='DESPESA',
        descricao='Erro de tipo',
        valor=Decimal('50.00'),
        data=date(2026, 12, 1),
    )
    with pytest.raises(ValidationError):
        lanc.full_clean()


@pytest.mark.django_db
def test_meta_conversao_usd_e_percentual():
    user = User.objects.create_user(username='carla', password='Password123!')
    meta = MetaPoupanca.objects.create(
        usuario=user,
        titulo='Viagem aos Estados Unidos',
        valor_alvo_usd=Decimal('3500.00'),
        progresso_atual_brl=Decimal('9537.50'),
    )
    cotacao = Decimal('5.45')
    assert meta.converter_para_usd(cotacao) == Decimal('1750.00')
    assert meta.percentagem_concluida(cotacao) == 50.0
