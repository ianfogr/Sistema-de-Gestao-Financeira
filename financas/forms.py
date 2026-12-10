from decimal import Decimal
from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import Categoria, Conta, Lancamento, MetaPoupanca, RegraCascata


class ContaForm(forms.ModelForm):
    class Meta:
        model = Conta
        fields = ['nome', 'tipo', 'moeda', 'saldo_inicial']
        widgets = {
            'nome': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex.: Nubank'}),
            'tipo': forms.Select(attrs={'class': 'form-control'}),
            'moeda': forms.Select(attrs={'class': 'form-control'}),
            'saldo_inicial': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
        }
        labels = {
            'nome': 'Nome da Conta',
            'tipo': 'Tipo',
            'moeda': 'Moeda',
            'saldo_inicial': 'Saldo Inicial',
        }


class CategoriaForm(forms.ModelForm):
    class Meta:
        model = Categoria
        fields = ['nome', 'tipo']
        widgets = {
            'nome': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex.: Alimentação'}),
            'tipo': forms.Select(attrs={'class': 'form-control'}),
        }
        labels = {
            'nome': 'Nome da Categoria',
            'tipo': 'Tipo',
        }


class LancamentoForm(forms.ModelForm):
    aplicar_cascata = forms.BooleanField(
        label='Aplicar alocação em cascata (somente receitas)',
        required=False,
    )

    class Meta:
        model = Lancamento
        fields = [
            'tipo',
            'data',
            'descricao',
            'conta',
            'conta_destino',
            'categoria',
            'valor',
            'forma_pagamento',
            'observacoes',
        ]
        widgets = {
            'tipo': forms.Select(attrs={'class': 'form-control'}),
            'data': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}, format='%Y-%m-%d'),
            'descricao': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Descrição'}),
            'conta': forms.Select(attrs={'class': 'form-control'}),
            'conta_destino': forms.Select(attrs={'class': 'form-control'}),
            'categoria': forms.Select(attrs={'class': 'form-control'}),
            'valor': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'forma_pagamento': forms.Select(attrs={'class': 'form-control'}),
            'observacoes': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }
        labels = {
            'tipo': 'Tipo',
            'data': 'Data',
            'descricao': 'Descrição',
            'conta': 'Conta',
            'conta_destino': 'Conta de Destino (se transferência)',
            'categoria': 'Categoria',
            'valor': 'Valor (R$)',
            'forma_pagamento': 'Forma de Pagamento',
            'observacoes': 'Observações (opcional)',
        }

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk and not self.initial.get('data'):
            self.initial['data'] = timezone.localdate()
        if usuario:
            contas = Conta.objects.filter(usuario=usuario)
            self.fields['conta'].queryset = contas
            self.fields['conta_destino'].queryset = contas
            self.fields['categoria'].queryset = Categoria.objects.filter(usuario=usuario)
        self.fields['conta_destino'].required = False
        self.fields['categoria'].required = False

    def clean_valor(self):
        valor = self.cleaned_data['valor']
        if valor <= Decimal('0.00'):
            raise ValidationError('O valor deve ser maior que zero.')
        return valor


class MetaPoupancaForm(forms.ModelForm):
    class Meta:
        model = MetaPoupanca
        fields = ['titulo', 'valor_alvo_usd', 'progresso_atual_brl', 'data_limite']
        widgets = {
            'titulo': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex.: Viagem aos EUA'}),
            'valor_alvo_usd': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'progresso_atual_brl': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'data_limite': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}, format='%Y-%m-%d'),
        }
        labels = {
            'titulo': 'Título da Meta',
            'valor_alvo_usd': 'Valor Alvo (US$)',
            'progresso_atual_brl': 'Progresso Atual (R$)',
            'data_limite': 'Data Limite (opcional)',
        }

    def clean_valor_alvo_usd(self):
        valor = self.cleaned_data['valor_alvo_usd']
        if valor <= Decimal('0.00'):
            raise ValidationError('O valor alvo deve ser maior que zero.')
        return valor


class RegraCascataForm(forms.ModelForm):
    class Meta:
        model = RegraCascata
        fields = [
            'ordem',
            'nome',
            'tipo_destino',
            'categoria',
            'meta',
            'percentual',
            'teto_mensal_brl',
            'ativa',
        ]
        widgets = {
            'ordem': forms.NumberInput(attrs={'class': 'form-control', 'min': '1'}),
            'nome': forms.TextInput(attrs={'class': 'form-control'}),
            'tipo_destino': forms.Select(attrs={'class': 'form-control'}),
            'categoria': forms.Select(attrs={'class': 'form-control'}),
            'meta': forms.Select(attrs={'class': 'form-control'}),
            'percentual': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'teto_mensal_brl': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
        }
        labels = {
            'ordem': 'Ordem de Prioridade',
            'nome': 'Nome da Regra',
            'tipo_destino': 'Destino',
            'categoria': 'Categoria',
            'meta': 'Meta de Poupança',
            'percentual': 'Percentual (%)',
            'teto_mensal_brl': 'Teto Mensal (R$, opcional)',
            'ativa': 'Regra Ativa',
        }

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        if usuario:
            self.fields['categoria'].queryset = Categoria.objects.filter(usuario=usuario)
            self.fields['meta'].queryset = MetaPoupanca.objects.filter(usuario=usuario)
        self.fields['categoria'].required = False
        self.fields['meta'].required = False
