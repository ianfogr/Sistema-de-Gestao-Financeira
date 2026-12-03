"""Inicialização padrão de perfil, conta e categorias para novos usuários."""

from decimal import Decimal
from financas.models import Categoria, Conta, PerfilUsuario


def inicializar_dados_usuario(usuario) -> None:
    """Cria perfil, conta padrão e categorias iniciais caso ainda não existam."""
    PerfilUsuario.objects.get_or_create(usuario=usuario)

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
            ('Educação', 'DESPESA'),
            ('Lazer', 'DESPESA'),
        ]
        Categoria.objects.bulk_create(
            [Categoria(usuario=usuario, nome=nome, tipo=tipo) for nome, tipo in padroes]
        )
