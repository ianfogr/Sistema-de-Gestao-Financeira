from django.contrib import admin
from .models import (
    AlocacaoCascata,
    Categoria,
    Conta,
    CotacaoCambio,
    Lancamento,
    MetaPoupanca,
    RegraCascata,
)

admin.site.register(Conta)
admin.site.register(Categoria)
admin.site.register(Lancamento)
admin.site.register(MetaPoupanca)
admin.site.register(CotacaoCambio)
admin.site.register(RegraCascata)
admin.site.register(AlocacaoCascata)
