"""Modelos de dados do Sistema de Gestão Financeira Pessoal."""

from decimal import Decimal
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum


class PerfilUsuario(models.Model):
    """Preferências pessoais do usuário."""

    MOEDA_CHOICES = [
        ('BRL', 'Real Brasileiro (BRL)'),
        ('USD', 'Dólar Americano (USD)'),
    ]

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='perfil',
    )
    moeda_padrao = models.CharField(
        max_length=3,
        choices=MOEDA_CHOICES,
        default='BRL',
    )

    class Meta:
        verbose_name = 'Perfil do Usuário'
        verbose_name_plural = 'Perfis dos Usuários'

    def __str__(self) -> str:
        return f'{self.usuario.username} ({self.moeda_padrao})'


class Conta(models.Model):
    """Conta bancária, cartão ou carteira digital do usuário."""

    TIPO_CHOICES = [
        ('CORRENTE', 'Conta Corrente'),
        ('POUPANCA', 'Poupança'),
        ('CARTAO', 'Cartão'),
        ('CARTEIRA', 'Carteira Digital'),
    ]

    MOEDA_CHOICES = [
        ('BRL', 'BRL'),
        ('USD', 'USD'),
    ]

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='contas',
    )
    nome = models.CharField(max_length=80)
    tipo = models.CharField(max_length=15, choices=TIPO_CHOICES, default='CORRENTE')
    moeda = models.CharField(max_length=3, choices=MOEDA_CHOICES, default='BRL')
    saldo_inicial = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
    )
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['nome']
        verbose_name = 'Conta'
        verbose_name_plural = 'Contas'

    @property
    def saldo_atual(self) -> Decimal:
        """Calcula o saldo atual considerando receitas, despesas e transferências."""
        receitas = (
            self.lancamentos.filter(tipo='RECEITA').aggregate(total=Sum('valor'))['total']
            or Decimal('0.00')
        )
        despesas = (
            self.lancamentos.filter(tipo='DESPESA').aggregate(total=Sum('valor'))['total']
            or Decimal('0.00')
        )
        transf_saida = (
            self.lancamentos.filter(tipo='TRANSFERENCIA').aggregate(total=Sum('valor'))['total']
            or Decimal('0.00')
        )
        transf_entrada = (
            self.lancamentos_recebidos.filter(tipo='TRANSFERENCIA').aggregate(
                total=Sum('valor')
            )['total']
            or Decimal('0.00')
        )
        return self.saldo_inicial + receitas + transf_entrada - despesas - transf_saida

    def __str__(self) -> str:
        return f'{self.nome} ({self.moeda})'


class Categoria(models.Model):
    """Categoria de receitas ou despesas por usuário."""

    TIPO_CHOICES = [
        ('RECEITA', 'Receita'),
        ('DESPESA', 'Despesa'),
    ]

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='categorias',
    )
    nome = models.CharField(max_length=80)
    tipo = models.CharField(max_length=10, choices=TIPO_CHOICES, default='DESPESA')
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['tipo', 'nome']
        constraints = [
            models.UniqueConstraint(
                fields=['usuario', 'nome', 'tipo'],
                name='unique_categoria_usuario',
            )
        ]
        verbose_name = 'Categoria'
        verbose_name_plural = 'Categorias'

    def __str__(self) -> str:
        return f'{self.nome} ({self.get_tipo_display()})'


class Lancamento(models.Model):
    """Registro de receita, despesa ou transferência entre contas."""

    TIPO_CHOICES = [
        ('RECEITA', 'Receita'),
        ('DESPESA', 'Despesa'),
        ('TRANSFERENCIA', 'Transferência'),
    ]

    FORMA_PAGAMENTO_CHOICES = [
        ('PIX', 'PIX'),
        ('CARTAO_CREDITO', 'Cartão de Crédito'),
        ('CARTAO_DEBITO', 'Cartão de Débito'),
        ('DINHEIRO', 'Dinheiro'),
        ('BOLETO', 'Boleto'),
        ('TRANSFERENCIA', 'Transferência'),
        ('OUTRO', 'Outro'),
    ]

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='lancamentos',
    )
    conta = models.ForeignKey(
        Conta,
        on_delete=models.PROTECT,
        related_name='lancamentos',
    )
    conta_destino = models.ForeignKey(
        Conta,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='lancamentos_recebidos',
    )
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='lancamentos',
    )
    tipo = models.CharField(max_length=15, choices=TIPO_CHOICES)
    descricao = models.CharField(max_length=200)
    valor = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    data = models.DateField()
    forma_pagamento = models.CharField(
        max_length=20,
        choices=FORMA_PAGAMENTO_CHOICES,
        default='PIX',
    )
    observacoes = models.TextField(blank=True, default='')
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-data', '-criado_em']
        verbose_name = 'Lançamento'
        verbose_name_plural = 'Lançamentos'

    def clean(self) -> None:
        super().clean()
        if self.tipo == 'TRANSFERENCIA':
            if not self.conta_destino:
                raise ValidationError('Transferência exige uma conta de destino.')
            if self.conta_id and self.conta_destino_id == self.conta_id:
                raise ValidationError('A conta de destino deve ser diferente da conta de origem.')
        else:
            if not self.categoria:
                raise ValidationError('Receitas e despesas exigem uma categoria.')
            if self.categoria and self.categoria.tipo != self.tipo:
                raise ValidationError(
                    'O tipo da categoria deve corresponder ao tipo do lançamento.'
                )

    def __str__(self) -> str:
        return f'{self.data} - {self.descricao} (R$ {self.valor})'


class MetaPoupanca(models.Model):
    """Meta de poupança internacional (com alvo em USD e progresso em BRL)."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='metas',
    )
    titulo = models.CharField(max_length=120)
    valor_alvo_usd = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    progresso_atual_brl = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    data_limite = models.DateField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-criado_em']
        verbose_name = 'Meta de Poupança'
        verbose_name_plural = 'Metas de Poupança'

    def converter_para_usd(self, cotacao_brl: Decimal) -> Decimal:
        """Retorna o progresso atual convertido para USD dada a taxa BRL/USD."""
        if cotacao_brl <= 0:
            return Decimal('0.00')
        return (self.progresso_atual_brl / cotacao_brl).quantize(Decimal('0.01'))

    def percentagem_concluida(self, cotacao_brl: Decimal) -> float:
        """Calcula o percentual concluído da meta em relação ao valor alvo em USD."""
        convertido = self.converter_para_usd(cotacao_brl)
        if self.valor_alvo_usd <= 0:
            return 0.0
        pct = float((convertido / self.valor_alvo_usd) * Decimal('100'))
        return round(min(pct, 100.0), 2)

    def __str__(self) -> str:
        return f'{self.titulo} (US$ {self.valor_alvo_usd})'


class CotacaoCambio(models.Model):
    """Cache local e histórico das cotações obtidas via AwesomeAPI."""

    moeda = models.CharField(max_length=10, default='USD')
    moeda_base = models.CharField(max_length=10, default='BRL')
    valor_brl = models.DecimalField(max_digits=10, decimal_places=4)
    fonte = models.CharField(max_length=50, default='AwesomeAPI')
    data_consulta = models.DateTimeField()
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-data_consulta', '-criado_em']
        verbose_name = 'Cotação de Câmbio'
        verbose_name_plural = 'Cotações de Câmbio'

    def __str__(self) -> str:
        return f'{self.moeda}/{self.moeda_base}: {self.valor_brl} em {self.data_consulta}'


class RegraCascata(models.Model):
    """Regra de alocação de orçamento em cascata por ordem de prioridade."""

    TIPO_DESTINO_CHOICES = [
        ('CATEGORIA', 'Categoria'),
        ('META', 'Meta de Poupança'),
    ]

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='regras_cascata',
    )
    ordem = models.PositiveIntegerField(default=1)
    nome = models.CharField(max_length=100)
    tipo_destino = models.CharField(max_length=15, choices=TIPO_DESTINO_CHOICES)
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='regras_cascata',
    )
    meta = models.ForeignKey(
        MetaPoupanca,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='regras_cascata',
    )
    percentual = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01')), MaxValueValidator(Decimal('100.00'))],
    )
    teto_mensal_brl = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    ativa = models.BooleanField(default=True)

    class Meta:
        ordering = ['ordem', 'id']
        verbose_name = 'Regra de Cascata'
        verbose_name_plural = 'Regras de Cascata'

    def clean(self) -> None:
        super().clean()
        if self.tipo_destino == 'CATEGORIA' and not self.categoria:
            raise ValidationError('Selecione uma categoria de destino.')
        if self.tipo_destino == 'META' and not self.meta:
            raise ValidationError('Selecione uma meta de poupança de destino.')

    def __str__(self) -> str:
        return f'#{self.ordem} {self.nome} ({self.percentual}%)'


class AlocacaoCascata(models.Model):
    """Registro de distribuição realizada pela mecânica de cascata."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='alocacoes',
    )
    lancamento = models.ForeignKey(
        Lancamento,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='alocacoes',
    )
    regra = models.ForeignKey(
        RegraCascata,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='alocacoes',
    )
    descricao_destino = models.CharField(max_length=120)
    valor_alocado = models.DecimalField(max_digits=12, decimal_places=2)
    data_alocacao = models.DateField()
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-data_alocacao', '-criado_em']
        verbose_name = 'Alocação em Cascata'
        verbose_name_plural = 'Alocações em Cascata'

    def __str__(self) -> str:
        return f'{self.descricao_destino}: R$ {self.valor_alocado}'
