from datetime import date
from decimal import Decimal
import pytest
from django.contrib.auth import get_user_model
from financas.models import AlocacaoCascata, Categoria, MetaPoupanca, RegraCascata
from financas.services.cascata import aplicar_cascata

User = get_user_model()


@pytest.mark.django_db
def test_alocacao_cascata_respeita_ordem_e_teto_e_atualiza_meta():
    user = User.objects.create_user(username='ian', password='Password123!')
    meta = MetaPoupanca.objects.create(
        usuario=user,
        titulo='Reserva Viagem',
        valor_alvo_usd=Decimal('2000.00'),
        progresso_atual_brl=Decimal('0.00'),
    )
    cat = Categoria.objects.create(usuario=user, nome='Moradia', tipo='DESPESA')

    RegraCascata.objects.create(
        usuario=user,
        ordem=1,
        nome='Prioridade Meta',
        tipo_destino='META',
        meta=meta,
        percentual=Decimal('30.00'),
        teto_mensal_brl=Decimal('500.00'),
    )
    RegraCascata.objects.create(
        usuario=user,
        ordem=2,
        nome='Essenciais',
        tipo_destino='CATEGORIA',
        categoria=cat,
        percentual=Decimal('50.00'),
    )

    alocacoes = aplicar_cascata(user, Decimal('3000.00'), referencia=date(2026, 12, 3))
    assert len(alocacoes) == 2
    assert alocacoes[0].valor_alocado == Decimal('500.00')  # limitado pelo teto
    assert alocacoes[1].valor_alocado == Decimal('1500.00')

    meta.refresh_from_db()
    assert meta.progresso_atual_brl == Decimal('500.00')
    assert AlocacaoCascata.objects.filter(usuario=user).count() == 2
