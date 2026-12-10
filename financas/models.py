from decimal import Decimal
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum


class Conta(models.Model):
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

    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='contas')
    nome = models.CharField(max_length=80, null=False)
    tipo = models.CharField(max_length=15, choices=TIPO_CHOICES, default='CORRENTE')
    moeda = models.CharField(max_length=3, choices=MOEDA_CHOICES, default='BRL')
    saldo_inicial = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))

    class Meta:
        db_table = 'conta'
        ordering = ['nome']

    @property
    def saldo_atual(self):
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
            self.lancamentos_recebidos.filter(tipo='TRANSFERENCIA').aggregate(total=Sum('valor'))['total']
            or Decimal('0.00')
        )
        return self.saldo_inicial + receitas + transf_entrada - despesas - transf_saida

    def __str__(self):
        return f'{self.nome} ({self.moeda})'


class Categoria(models.Model):
    TIPO_CHOICES = [
        ('RECEITA', 'Receita'),
        ('DESPESA', 'Despesa'),
    ]

    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='categorias')
    nome = models.CharField(max_length=80, null=False)
    tipo = models.CharField(max_length=10, choices=TIPO_CHOICES, default='DESPESA')

    class Meta:
        db_table = 'categoria'
        ordering = ['tipo', 'nome']
        constraints = [
            models.UniqueConstraint(
                fields=['usuario', 'nome', 'tipo'],
                name='unique_categoria_usuario',
            )
        ]

    def __str__(self):
        return f'{self.nome} ({self.get_tipo_display()})'


class Lancamento(models.Model):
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

    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='lancamentos')
    conta = models.ForeignKey(Conta, on_delete=models.PROTECT, related_name='lancamentos')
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
    descricao = models.CharField(max_length=200, null=False)
    valor = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    data = models.DateField(null=False)
    forma_pagamento = models.CharField(
        max_length=20,
        choices=FORMA_PAGAMENTO_CHOICES,
        default='PIX',
    )
    observacoes = models.TextField(blank=True, default='')

    class Meta:
        db_table = 'lancamento'
        ordering = ['-data', '-id']

    def clean(self):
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
                raise ValidationError('O tipo da categoria deve corresponder ao tipo do lançamento.')

    def __str__(self):
        return f'{self.data} - {self.descricao} (R$ {self.valor})'


class MetaPoupanca(models.Model):
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='metas')
    titulo = models.CharField(max_length=120, null=False)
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
        db_table = 'meta_poupanca'
        ordering = ['-criado_em']

    def converter_para_usd(self, cotacao_brl):
        if cotacao_brl <= 0:
            return Decimal('0.00')
        return (self.progresso_atual_brl / cotacao_brl).quantize(Decimal('0.01'))

    def percentagem_concluida(self, cotacao_brl):
        convertido = self.converter_para_usd(cotacao_brl)
        if self.valor_alvo_usd <= 0:
            return 0.0
        pct = float((convertido / self.valor_alvo_usd) * Decimal('100'))
        return round(min(pct, 100.0), 2)

    def __str__(self):
        return f'{self.titulo} (US$ {self.valor_alvo_usd})'


class CotacaoCambio(models.Model):
    moeda = models.CharField(max_length=10, default='USD')
    moeda_base = models.CharField(max_length=10, default='BRL')
    valor_brl = models.DecimalField(max_digits=10, decimal_places=4)
    fonte = models.CharField(max_length=50, default='AwesomeAPI')
    data_consulta = models.DateTimeField()

    class Meta:
        db_table = 'cotacao_cambio'
        ordering = ['-data_consulta', '-id']

    def __str__(self):
        return f'{self.moeda}/{self.moeda_base}: {self.valor_brl}'


class RegraCascata(models.Model):
    TIPO_DESTINO_CHOICES = [
        ('CATEGORIA', 'Categoria'),
        ('META', 'Meta de Poupança'),
    ]

    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='regras_cascata')
    ordem = models.PositiveIntegerField(default=1)
    nome = models.CharField(max_length=100, null=False)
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
        db_table = 'regra_cascata'
        ordering = ['ordem', 'id']

    def clean(self):
        super().clean()
        if self.tipo_destino == 'CATEGORIA' and not self.categoria:
            raise ValidationError('Selecione uma categoria de destino.')
        if self.tipo_destino == 'META' and not self.meta:
            raise ValidationError('Selecione uma meta de poupança de destino.')

    def __str__(self):
        return f'#{self.ordem} {self.nome} ({self.percentual}%)'


class AlocacaoCascata(models.Model):
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='alocacoes')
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

    class Meta:
        db_table = 'alocacao_cascata'
        ordering = ['-data_alocacao', '-id']

    def __str__(self):
        return f'{self.descricao_destino}: R$ {self.valor_alocado}'
