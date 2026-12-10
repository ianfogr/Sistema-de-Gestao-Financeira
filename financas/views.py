from calendar import monthrange
from datetime import date
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import ProtectedError, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import (
    CategoriaForm,
    ContaForm,
    LancamentoForm,
    MetaPoupancaForm,
    RegraCascataForm,
)
from .models import (
    AlocacaoCascata,
    Categoria,
    Conta,
    Lancamento,
    MetaPoupanca,
    RegraCascata,
)
from .services import (
    CambioIndisponivelError,
    aplicar_cascata,
    calcular_resumo_usuario,
    gerar_csv_lancamentos,
    inicializar_dados_usuario,
    obter_cotacao_atual,
    simular_cascata,
)


def _limites_mes_atual():
    hoje = timezone.localdate()
    ultimo_dia = monthrange(hoje.year, hoje.month)[1]
    return date(hoje.year, hoje.month, 1), date(hoje.year, hoje.month, ultimo_dia)


def _parse_date(raw, fallback):
    if raw:
        try:
            return date.fromisoformat(raw)
        except ValueError:
            pass
    return fallback


# ---------------------------------------------------------------------------
# Páginas Institucionais e Autenticação (mesmo padrão da aula)
# ---------------------------------------------------------------------------

def index(request):
    return render(request, 'financas/index.html', {})


def sobre(request):
    return render(request, 'financas/sobre.html', {'nome_projeto': 'Sistema de Gestão Financeira'})


def register_view(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not username or not password:
            messages.error(request, 'Preencha usuário e senha.')
        elif password != confirm_password:
            messages.error(request, 'As senhas não conferem!')
        elif User.objects.filter(username=username).exists():
            messages.error(request, 'Este nome de usuário já está em uso.')
        else:
            user = User.objects.create_user(username=username, password=password)
            inicializar_dados_usuario(user)
            messages.success(request, 'Usuário criado com sucesso!')
            return redirect('login')

    return render(request, 'register.html')


def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            inicializar_dados_usuario(user)
            return redirect('dashboard')
        else:
            messages.error(request, 'Usuário ou senha inválidos!')
    return render(request, 'login.html')


def logout_view(request):
    logout(request)
    return redirect('login')


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@login_required(login_url='login')
def dashboard(request):
    inicializar_dados_usuario(request.user)
    inicio_mes, fim_mes = _limites_mes_atual()
    resumo = calcular_resumo_usuario(request.user, inicio_mes, fim_mes)
    ultimos_lancamentos = Lancamento.objects.filter(usuario=request.user).select_related(
        'categoria', 'conta'
    )[:8]

    cotacao = None
    erro_cambio = ''
    try:
        cotacao = obter_cotacao_atual('USD', 'BRL')
    except CambioIndisponivelError as exc:
        erro_cambio = str(exc)

    metas = MetaPoupanca.objects.filter(usuario=request.user)[:3]
    metas_resumo = []
    for meta in metas:
        if cotacao:
            metas_resumo.append({
                'meta': meta,
                'convertido_usd': meta.converter_para_usd(cotacao['valor_brl']),
                'percentual': meta.percentagem_concluida(cotacao['valor_brl']),
            })
        else:
            metas_resumo.append({'meta': meta, 'convertido_usd': None, 'percentual': 0})

    return render(
        request,
        'financas/dashboard.html',
        {
            'resumo': resumo,
            'ultimos_lancamentos': ultimos_lancamentos,
            'metas_resumo': metas_resumo,
            'cotacao': cotacao,
            'erro_cambio': erro_cambio,
            'inicio_mes': inicio_mes,
            'fim_mes': fim_mes,
        },
    )


# ---------------------------------------------------------------------------
# Lançamentos (CRUD + Busca/Filtros)
# ---------------------------------------------------------------------------

@login_required(login_url='login')
def listar_lancamentos(request):
    lancamentos = Lancamento.objects.filter(usuario=request.user).select_related(
        'categoria', 'conta', 'conta_destino'
    )

    busca = request.GET.get('q', '').strip()
    inicio = request.GET.get('inicio', '').strip()
    fim = request.GET.get('fim', '').strip()
    tipo = request.GET.get('tipo', '').strip()
    categoria_id = request.GET.get('categoria', '').strip()
    valor_min = request.GET.get('valor_min', '').strip()
    valor_max = request.GET.get('valor_max', '').strip()

    if busca:
        lancamentos = lancamentos.filter(Q(descricao__icontains=busca) | Q(observacoes__icontains=busca))
    if inicio:
        try:
            lancamentos = lancamentos.filter(data__gte=date.fromisoformat(inicio))
        except ValueError:
            pass
    if fim:
        try:
            lancamentos = lancamentos.filter(data__lte=date.fromisoformat(fim))
        except ValueError:
            pass
    if tipo in ('RECEITA', 'DESPESA', 'TRANSFERENCIA'):
        lancamentos = lancamentos.filter(tipo=tipo)
    if categoria_id.isdigit():
        lancamentos = lancamentos.filter(categoria_id=int(categoria_id))
    if valor_min:
        try:
            lancamentos = lancamentos.filter(valor__gte=Decimal(valor_min))
        except InvalidOperation:
            pass
    if valor_max:
        try:
            lancamentos = lancamentos.filter(valor__lte=Decimal(valor_max))
        except InvalidOperation:
            pass

    return render(
        request,
        'financas/listar_lancamentos.html',
        {
            'lancamentos': lancamentos,
            'categorias': Categoria.objects.filter(usuario=request.user),
            'filtros': {
                'q': busca,
                'inicio': inicio,
                'fim': fim,
                'tipo': tipo,
                'categoria': categoria_id,
                'valor_min': valor_min,
                'valor_max': valor_max,
            },
        },
    )


@login_required(login_url='login')
def detalhar_lancamento(request, id):
    lancamento = Lancamento.objects.filter(pk=id, usuario=request.user).select_related(
        'categoria', 'conta', 'conta_destino'
    ).first()
    return render(request, 'financas/detalhar_lancamento.html', {'lancamento': lancamento})


@login_required(login_url='login')
def cadastrar_lancamento(request):
    inicializar_dados_usuario(request.user)
    if request.POST:
        form = LancamentoForm(request.POST, usuario=request.user)
        form.instance.usuario = request.user
        if form.is_valid():
            lancamento = form.save(commit=False)
            lancamento.usuario = request.user
            lancamento.save()

            if lancamento.tipo == 'RECEITA' and form.cleaned_data.get('aplicar_cascata'):
                aplicar_cascata(
                    request.user,
                    lancamento.valor,
                    referencia=lancamento.data,
                    lancamento=lancamento,
                )
            messages.success(request, 'Lançamento cadastrado com sucesso.')
            return redirect('listar_lancamentos')
        messages.error(request, 'Erro no preenchimento do formulário.')
        return render(request, 'financas/form_lancamento.html', {'form': form})

    form = LancamentoForm(usuario=request.user)
    return render(request, 'financas/form_lancamento.html', {'form': form})


@login_required(login_url='login')
def alterar_lancamento(request, id):
    lancamento = get_object_or_404(Lancamento, pk=id, usuario=request.user)
    if request.POST:
        form = LancamentoForm(request.POST, instance=lancamento, usuario=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Lançamento alterado com sucesso.')
            return redirect('listar_lancamentos')
        messages.error(request, 'Erro no preenchimento do formulário.')
        return render(request, 'financas/form_lancamento.html', {'form': form, 'editar': True})

    form = LancamentoForm(instance=lancamento, usuario=request.user)
    return render(request, 'financas/form_lancamento.html', {'form': form, 'editar': True})


@login_required(login_url='login')
def excluir_lancamento(request, id):
    lancamento = get_object_or_404(Lancamento, pk=id, usuario=request.user)
    if request.POST:
        lancamento.delete()
        messages.success(request, 'Lançamento deletado com sucesso.')
        return redirect('listar_lancamentos')
    return render(request, 'financas/excluir_lancamento.html', {'lancamento': lancamento})


# ---------------------------------------------------------------------------
# Contas (CRUD)
# ---------------------------------------------------------------------------

@login_required(login_url='login')
def listar_contas(request):
    contas = Conta.objects.filter(usuario=request.user)
    return render(request, 'financas/listar_contas.html', {'contas': contas})


@login_required(login_url='login')
def cadastrar_conta(request):
    if request.POST:
        form = ContaForm(request.POST)
        if form.is_valid():
            conta = form.save(commit=False)
            conta.usuario = request.user
            conta.save()
            messages.success(request, 'Conta cadastrada com sucesso.')
            return redirect('listar_contas')
        messages.error(request, 'Erro no preenchimento do formulário.')
        return render(request, 'financas/form_conta.html', {'form': form})

    form = ContaForm()
    return render(request, 'financas/form_conta.html', {'form': form})


@login_required(login_url='login')
def alterar_conta(request, id):
    conta = get_object_or_404(Conta, pk=id, usuario=request.user)
    if request.POST:
        form = ContaForm(request.POST, instance=conta)
        if form.is_valid():
            form.save()
            messages.success(request, 'Conta alterada com sucesso.')
            return redirect('listar_contas')
        messages.error(request, 'Erro no preenchimento do formulário.')
        return render(request, 'financas/form_conta.html', {'form': form, 'editar': True})

    form = ContaForm(instance=conta)
    return render(request, 'financas/form_conta.html', {'form': form, 'editar': True})


@login_required(login_url='login')
def excluir_conta(request, id):
    conta = get_object_or_404(Conta, pk=id, usuario=request.user)
    if request.POST:
        try:
            conta.delete()
            messages.success(request, 'Conta deletada com sucesso.')
        except ProtectedError:
            messages.error(request, 'Não é possível excluir conta com lançamentos vinculados.')
        return redirect('listar_contas')
    return render(request, 'financas/excluir_conta.html', {'conta': conta})


# ---------------------------------------------------------------------------
# Categorias (CRUD)
# ---------------------------------------------------------------------------

@login_required(login_url='login')
def listar_categorias(request):
    categorias = Categoria.objects.filter(usuario=request.user)
    return render(request, 'financas/listar_categorias.html', {'categorias': categorias})


@login_required(login_url='login')
def cadastrar_categoria(request):
    if request.POST:
        form = CategoriaForm(request.POST)
        if form.is_valid():
            nome = form.cleaned_data['nome']
            tipo = form.cleaned_data['tipo']
            if Categoria.objects.filter(usuario=request.user, nome__iexact=nome, tipo=tipo).exists():
                messages.error(request, 'Já existe uma categoria com este nome e tipo.')
            else:
                categoria = form.save(commit=False)
                categoria.usuario = request.user
                categoria.save()
                messages.success(request, 'Categoria cadastrada com sucesso.')
                return redirect('listar_categorias')
        else:
            messages.error(request, 'Erro no preenchimento do formulário.')
        return render(request, 'financas/form_categoria.html', {'form': form})

    form = CategoriaForm()
    return render(request, 'financas/form_categoria.html', {'form': form})


@login_required(login_url='login')
def alterar_categoria(request, id):
    categoria = get_object_or_404(Categoria, pk=id, usuario=request.user)
    if request.POST:
        form = CategoriaForm(request.POST, instance=categoria)
        if form.is_valid():
            form.save()
            messages.success(request, 'Categoria alterada com sucesso.')
            return redirect('listar_categorias')
        messages.error(request, 'Erro no preenchimento do formulário.')
        return render(request, 'financas/form_categoria.html', {'form': form, 'editar': True})

    form = CategoriaForm(instance=categoria)
    return render(request, 'financas/form_categoria.html', {'form': form, 'editar': True})


@login_required(login_url='login')
def excluir_categoria(request, id):
    categoria = get_object_or_404(Categoria, pk=id, usuario=request.user)
    if request.POST:
        try:
            categoria.delete()
            messages.success(request, 'Categoria deletada com sucesso.')
        except ProtectedError:
            messages.error(request, 'Não é possível excluir categoria com lançamentos vinculados.')
        return redirect('listar_categorias')
    return render(request, 'financas/excluir_categoria.html', {'categoria': categoria})


# ---------------------------------------------------------------------------
# Metas de Poupança + AwesomeAPI
# ---------------------------------------------------------------------------

@login_required(login_url='login')
def listar_metas(request):
    cotacao = None
    erro_cambio = ''
    try:
        cotacao = obter_cotacao_atual('USD', 'BRL')
    except CambioIndisponivelError as exc:
        erro_cambio = str(exc)

    metas = MetaPoupanca.objects.filter(usuario=request.user)
    metas_view = []
    for meta in metas:
        convertido = meta.converter_para_usd(cotacao['valor_brl']) if cotacao else None
        percentual = meta.percentagem_concluida(cotacao['valor_brl']) if cotacao else 0.0
        metas_view.append({
            'meta': meta,
            'convertido_usd': convertido,
            'percentual': percentual,
        })

    return render(
        request,
        'financas/listar_metas.html',
        {
            'metas_view': metas_view,
            'cotacao': cotacao,
            'erro_cambio': erro_cambio,
        },
    )


@login_required(login_url='login')
def cadastrar_meta(request):
    if request.POST:
        form = MetaPoupancaForm(request.POST)
        if form.is_valid():
            meta = form.save(commit=False)
            meta.usuario = request.user
            meta.save()
            messages.success(request, 'Meta cadastrada com sucesso.')
            return redirect('listar_metas')
        messages.error(request, 'Erro no preenchimento do formulário.')
        return render(request, 'financas/form_meta.html', {'form': form})

    form = MetaPoupancaForm()
    return render(request, 'financas/form_meta.html', {'form': form})


@login_required(login_url='login')
def alterar_meta(request, id):
    meta = get_object_or_404(MetaPoupanca, pk=id, usuario=request.user)
    if request.POST:
        form = MetaPoupancaForm(request.POST, instance=meta)
        if form.is_valid():
            form.save()
            messages.success(request, 'Meta alterada com sucesso.')
            return redirect('listar_metas')
        messages.error(request, 'Erro no preenchimento do formulário.')
        return render(request, 'financas/form_meta.html', {'form': form, 'editar': True})

    form = MetaPoupancaForm(instance=meta)
    return render(request, 'financas/form_meta.html', {'form': form, 'editar': True})


@login_required(login_url='login')
def excluir_meta(request, id):
    meta = get_object_or_404(MetaPoupanca, pk=id, usuario=request.user)
    if request.POST:
        meta.delete()
        messages.success(request, 'Meta deletada com sucesso.')
        return redirect('listar_metas')
    return render(request, 'financas/excluir_meta.html', {'meta': meta})


@login_required(login_url='login')
def aportar_meta(request, id):
    meta = get_object_or_404(MetaPoupanca, pk=id, usuario=request.user)
    if request.POST:
        try:
            valor = Decimal(request.POST.get('valor_brl', '0'))
            if valor <= Decimal('0.00'):
                raise InvalidOperation
            meta.progresso_atual_brl += valor
            meta.save(update_fields=['progresso_atual_brl'])
            messages.success(request, 'Aporte adicionado à meta com sucesso.')
        except InvalidOperation:
            messages.error(request, 'Informe um valor de aporte válido.')
    return redirect('listar_metas')


# ---------------------------------------------------------------------------
# Orçamento em Cascata
# ---------------------------------------------------------------------------

@login_required(login_url='login')
def listar_cascata(request):
    simulacao = None
    valor_simulado = ''

    if request.method == 'POST':
        acao = request.POST.get('acao', 'simular')
        valor_simulado = request.POST.get('valor_base', '').strip()
        try:
            valor = Decimal(valor_simulado)
            if valor <= Decimal('0.00'):
                raise InvalidOperation
            if acao == 'aplicar':
                alocacoes = aplicar_cascata(request.user, valor)
                messages.success(request, f'Cascata aplicada ({len(alocacoes)} alocações).')
                return redirect('listar_cascata')
            simulacao = simular_cascata(request.user, valor)
        except (InvalidOperation, ValueError):
            messages.error(request, 'Informe um valor positivo válido.')

    regras = RegraCascata.objects.filter(usuario=request.user).select_related('categoria', 'meta')
    alocacoes = AlocacaoCascata.objects.filter(usuario=request.user)[:15]
    return render(
        request,
        'financas/listar_cascata.html',
        {
            'regras': regras,
            'alocacoes': alocacoes,
            'simulacao': simulacao,
            'valor_simulado': valor_simulado,
        },
    )


@login_required(login_url='login')
def cadastrar_cascata(request):
    if request.POST:
        form = RegraCascataForm(request.POST, usuario=request.user)
        if form.is_valid():
            regra = form.save(commit=False)
            regra.usuario = request.user
            regra.save()
            messages.success(request, 'Regra em cascata cadastrada com sucesso.')
            return redirect('listar_cascata')
        messages.error(request, 'Erro no preenchimento do formulário.')
        return render(request, 'financas/form_cascata.html', {'form': form})

    form = RegraCascataForm(usuario=request.user)
    return render(request, 'financas/form_cascata.html', {'form': form})


@login_required(login_url='login')
def excluir_cascata(request, id):
    regra = get_object_or_404(RegraCascata, pk=id, usuario=request.user)
    if request.POST:
        regra.delete()
        messages.success(request, 'Regra removida com sucesso.')
        return redirect('listar_cascata')
    return render(request, 'financas/excluir_cascata.html', {'regra': regra})


# ---------------------------------------------------------------------------
# Relatórios & Exportação CSV
# ---------------------------------------------------------------------------

@login_required(login_url='login')
def relatorios(request):
    inicio_padrao, fim_padrao = _limites_mes_atual()
    data_inicio = _parse_date(request.GET.get('inicio'), inicio_padrao)
    data_fim = _parse_date(request.GET.get('fim'), fim_padrao)
    if data_inicio > data_fim:
        data_inicio, data_fim = data_fim, data_inicio

    resumo = calcular_resumo_usuario(request.user, data_inicio, data_fim)

    if request.GET.get('export') == 'csv':
        conteudo_csv = gerar_csv_lancamentos(resumo['lancamentos'])
        resposta = HttpResponse(conteudo_csv, content_type='text/csv; charset=utf-8')
        nome_arquivo = f'relatorio_{data_inicio.isoformat()}_{data_fim.isoformat()}.csv'
        resposta['Content-Disposition'] = f'attachment; filename="{nome_arquivo}"'
        return resposta

    return render(
        request,
        'financas/relatorios.html',
        {
            'resumo': resumo,
            'data_inicio': data_inicio,
            'data_fim': data_fim,
        },
    )
