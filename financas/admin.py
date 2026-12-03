"""Registro dos modelos no Django Admin."""

from django.contrib import admin
from .models import (
    AlocacaoCascata,
    Categoria,
    Conta,
    CotacaoCambio,
    Lancamento,
    MetaPoupanca,
    PerfilUsuario,
    RegraCascata,
)

admin.site.register(PerfilUsuario)
admin.site.register(Conta)
admin.site.register(Categoria)
admin.site.register(Lancamento)
admin.site.register(MetaPoupanca)
admin.site.register(CotacaoCambio)
admin.site.register(RegraCascata)
admin.site.register(AlocacaoCascata)
