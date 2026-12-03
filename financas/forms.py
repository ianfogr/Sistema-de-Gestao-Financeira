"""Formulários da interface web do Sistema de Gestão Financeira."""

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.utils import timezone
from .models import Categoria, Conta, Lancamento, MetaPoupanca, PerfilUsuario, RegraCascata

User = get_user_model()


class CadastroUsuarioForm(UserCreationForm):
    """Formulário de cadastro de novo usuário."""

    first_name = forms.CharField(label='Nome completo', max_length=120, required=True)
    email = forms.EmailField(label='E-mail', required=True)

    class Meta:
        model = User
        fields = ('username', 'first_name', 'email')

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('Já existe uma conta cadastrada com este e-mail.')
        return email


class PerfilForm(forms.ModelForm):
    """Edição de dados básicos e preferências do usuário."""

    first_name = forms.CharField(label='Nome', max_length=120, required=True)
    email = forms.EmailField(label='E-mail', required=True)

    class Meta:
        model = PerfilUsuario
        fields = ('moeda_padrao',)
        labels = {'moeda_padrao': 'Moeda padrão'}

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        if usuario:
            self.fields['first_name'].initial = usuario.first_name
            self.fields['email'].initial = usuario.email

    def save(self, commit=True):
        perfil = super().save(commit=commit)
        if self.usuario:
            self.usuario.first_name = self.cleaned_data['first_name']
            self.usuario.email = self.cleaned_data['email']
            if commit:
                self.usuario.save(update_fields=['first_name', 'email'])
        return perfil


class ContaForm(forms.ModelForm):
    """Cadastro e edição de contas."""

    class Meta:
        model = Conta
        fields = ('nome', 'tipo', 'moeda', 'saldo_inicial')
        labels = {
            'nome': 'Nome da conta',
            'tipo': 'Tipo',
            'moeda': 'Moeda',
            'saldo_inicial': 'Saldo inicial',
        }


class CategoriaForm(forms.ModelForm):
    """Cadastro e edição de categorias."""

    class Meta:
        model = Categoria
        fields = ('nome', 'tipo')
        labels = {
            'nome': 'Nome da categoria',
            'tipo': 'Tipo',
        }


class LancamentoForm(forms.ModelForm):
    """Formulário de criação e edição de lançamentos financeiros."""

    aplicar_cascata = forms.BooleanField(
        label='Aplicar regras de orçamento em cascata (somente receitas)',
        required=False,
    )

    class Meta:
        model = Lancamento
        fields = (
            'tipo',
            'data',
            'descricao',
            'conta',
            'conta_destino',
            'categoria',
            'valor',
            'forma_pagamento',
            'observacoes',
        )
        labels = {
            'tipo': 'Tipo',
            'data': 'Data',
            'descricao': 'Descrição',
            'conta': 'Conta',
            'conta_destino': 'Conta de destino (se transferência)',
            'categoria': 'Categoria',
            'valor': 'Valor (R$)',
            'forma_pagamento': 'Forma de pagamento',
            'observacoes': 'Observações (opcional)',
        }
        widgets = {
            'data': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'observacoes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = usuario
        if not self.instance.pk and not self.initial.get('data'):
            self.initial['data'] = timezone.localdate()
        if usuario:
            contas = Conta.objects.filter(usuario=usuario)
            self.fields['conta'].queryset = contas
            self.fields['conta_destino'].queryset = contas
            self.fields['categoria'].queryset = Categoria.objects.filter(usuario=usuario)
        self.fields['conta_destino'].required = False
        self.fields['categoria'].required = False
        if self.instance.pk:
            self.fields['aplicar_cascata'].widget = forms.HiddenInput()


class MetaPoupancaForm(forms.ModelForm):
    """Cadastro e edição de metas de poupança internacionais."""

    class Meta:
        model = MetaPoupanca
        fields = ('titulo', 'valor_alvo_usd', 'progresso_atual_brl', 'data_limite')
        labels = {
            'titulo': 'Título da meta',
            'valor_alvo_usd': 'Valor alvo (US$)',
            'progresso_atual_brl': 'Valor já guardado (R$)',
            'data_limite': 'Data limite (opcional)',
        }
        widgets = {
            'data_limite': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
        }


class AporteMetaForm(forms.Form):
    """Formulário rápido para somar um aporte em R$ em uma meta."""

    valor_brl = forms.DecimalField(
        label='Valor do aporte (R$)',
        max_digits=12,
        decimal_places=2,
        min_value='0.01',
    )


class RegraCascataForm(forms.ModelForm):
    """Cadastro e edição de regra de alocação em cascata."""

    class Meta:
        model = RegraCascata
        fields = (
            'ordem',
            'nome',
            'tipo_destino',
            'categoria',
            'meta',
            'percentual',
            'teto_mensal_brl',
            'ativa',
        )
        labels = {
            'ordem': 'Ordem de prioridade',
            'nome': 'Nome da regra',
            'tipo_destino': 'Tipo de destino',
            'categoria': 'Categoria de destino',
            'meta': 'Meta de destino',
            'percentual': 'Percentual (%)',
            'teto_mensal_brl': 'Teto mensal (R$, opcional)',
            'ativa': 'Regra ativa',
        }

    def __init__(self, *args, usuario=None, **kwargs):
        super().__init__(*args, **kwargs)
        if usuario:
            self.fields['categoria'].queryset = Categoria.objects.filter(usuario=usuario)
            self.fields['meta'].queryset = MetaPoupanca.objects.filter(usuario=usuario)
        self.fields['categoria'].required = False
        self.fields['meta'].required = False
