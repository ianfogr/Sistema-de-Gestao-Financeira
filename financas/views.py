"""Views web do Sistema de Gestão Financeira Pessoal."""

from calendar import monthrange
from datetime import date
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.contrib.auth import login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.db.models import ProtectedError, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from .forms import (
    AporteMetaForm,
    CadastroUsuarioForm,
    CategoriaForm,
    ContaForm,
    LancamentoForm,
    MetaPoupancaForm,
    PerfilForm,
    RegraCascataForm,
)
from .models import (
    AlocacaoCascata,
    Categoria,
    Conta,
    Lancamento,
    MetaPoupanca,
    PerfilUsuario,
    RegraCascata,
)
from .services.cambio import CambioIndisponivelError, obter_cotacao_atual
from .services.cascata import aplicar_cascata, simular_cascata
from .services.dashboard import calcular_resumo_usuario, gerar_csv_lancamentos
from .services.onboarding import inicializar_dados_usuario


def _limites_mes_atual() -> tuple[date, date]:
    hoje = timezone.localdate()
    ultimo_dia = monthrange(hoje.year, hoje.month)[1]
    return date(hoje.year, hoje.month, 1), date(hoje.year, hoje.month, ultimo_dia)


def _parse_date(raw: str | None, fallback: date) -> date:
    if raw:
        try:
            return date.fromisoformat(raw)
        except ValueError:
            pass
    return fallback


# ---------------------------------------------------------------------------
# Autenticação & Perfil
# ---------------------------------------------------------------------------

def cadastro_view(request):
    """Cadastro de novo usuário com criação automática de conta e categorias base."""
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = CadastroUsuarioForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            inicializar_dados_usuario(usuario)
            login(request, usuario)
            messages.success(request, 'Conta criada com sucesso! Bem-vindo ao FlowCash.')
            return redirect('dashboard')
    else:
        form = CadastroUsuarioForm()

    return render(request, 'financas/cadastro.html', {'form': form})


@login_required
def perfil_view(request):
    """Tela 7: Perfil, troca de senha e preferência de moeda padrão."""
    perfil, _ = PerfilUsuario.objects.get_or_create(usuario=request.user)
    perfil_form = PerfilForm(instance=perfil, usuario=request.user)
    senha_form = PasswordChangeForm(user=request.user)

    if request.method == 'POST':
        acao = request.POST.get('acao')
        if acao == 'perfil':
            perfil_form = PerfilForm(request.POST, instance=perfil, usuario=request.user)
            if perfil_form.is_valid():
                perfil_form.save()
                messages.success(request, 'Dados do perfil atualizados com sucesso.')
                return redirect('perfil')
        elif acao == 'senha':
            senha_form = PasswordChangeForm(user=request.user, data=request.POST)
            if senha_form.is_valid():
                user = senha_form.save()
                update_session_auth_hash(request, user)
                messages.success(request, 'Senha alterada com sucesso.')
                return redirect('perfil')

    return render(
        request,
        'financas/perfil.html',
        {'perfil_form': perfil_form, 'senha_form': senha_form},
    )


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@login_required
def dashboard_view(request):
    """Tela 2: Dashboard financeiro com métricas, gráficos e últimos lançamentos."""
    inicializar_dados_usuario(request.user)
    inicio_mes, fim_mes = _limites_mes_atual()
    resumo = calcular_resumo_usuario(request.user, inicio_mes, fim_mes)
    ultimos_lancamentos = Lancamento.objects.filter(usuario=request.user).select_related(
        'categoria', 'conta'
    )[:8]

    # Prepara barras proporcionais por categoria para gráfico visual sem JS externo
    max_cat = max((item['total'] for item in resumo['por_categoria']), default=Decimal('1'))
    categorias_grafico = [
        {
            'nome': item['categoria__nome'],
            'tipo': item['tipo'],
            'total': item['total'],
            'largura_pct': int((item['total'] / max_cat) * 100) if max_cat > 0 else 0,
        }
        for item in resumo['por_categoria'][:8]
    ]

    # Agrupa movimentação por dia (Receita vs Despesa)
    dias_map: dict[date, dict] = {}
    for item in resumo['movimentacao_diaria']:
        dia = item['dia']
        if dia not in dias_map:
            dias_map[dia] = {'dia': dia, 'receita': Decimal('0.00'), 'despesa': Decimal('0.00')}
        if item['tipo'] == 'RECEITA':
            dias_map[dia]['receita'] = item['total']
        else:
            dias_map[dia]['despesa'] = item['total']
    movimentacao_dias = sorted(dias_map.values(), key=lambda d: d['dia'])
    max_dia = max(
        (max(d['receita'], d['despesa']) for d in movimentacao_dias),
        default=Decimal('1'),
    )
    for d in movimentacao_dias:
        d['receita_pct'] = int((d['receita'] / max_dia) * 100) if max_dia > 0 else 0
        d['despesa_pct'] = int((d['despesa'] / max_dia) * 100) if max_dia > 0 else 0

    metas = MetaPoupanca.objects.filter(usuario=request.user)[:3]
    cotacao = None
    erro_cambio = ''
    try:
        cotacao = obter_cotacao_atual('USD', 'BRL')
    except CambioIndisponivelError as exc:
        erro_cambio = str(exc)

    metas_resumo = []
    for meta in metas:
        if cotacao:
            metas_resumo.append(
                {
                    'meta': meta,
                    'convertido_usd': meta.converter_para_usd(cotacao.valor_brl),
                    'percentual': meta.percentagem_concluida(cotacao.valor_brl),
                }
            )
        else:
            metas_resumo.append({'meta': meta, 'convertido_usd': None, 'percentual': 0})

    return render(
        request,
        'financas/dashboard.html',
        {
            'resumo': resumo,
            'ultimos_lancamentos': ultimos_lancamentos,
            'categorias_grafico': categorias_grafico,
            'movimentacao_dias': movimentacao_dias,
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

@login_required
def lancamentos_lista_view(request):
    """Tela 3: Lista de lançamentos com busca textual e filtros avançados."""
    qs = Lancamento.objects.filter(usuario=request.user).select_related(
        'categoria', 'conta', 'conta_destino'
    )

    busca = request.GET.get('q', '').strip()
    data_inicio = request.GET.get('inicio', '').strip()
    data_fim = request.GET.get('fim', '').strip()
    tipo = request.GET.get('tipo', '').strip()
    categoria_id = request.GET.get('categoria', '').strip()
    conta_id = request.GET.get('conta', '').strip()
    valor_min = request.GET.get('valor_min', '').strip()
    valor_max = request.GET.get('valor_max', '').strip()

    if busca:
        qs = qs.filter(Q(descricao__icontains=busca) | Q(observacoes__icontains=busca))
    if data_inicio:
        try:
            qs = qs.filter(data__gte=date.fromisoformat(data_inicio))
        except ValueError:
            pass
    if data_fim:
        try:
            qs = qs.filter(data__lte=date.fromisoformat(data_fim))
        except ValueError:
            pass
    if tipo in ('RECEITA', 'DESPESA', 'TRANSFERENCIA'):
        qs = qs.filter(tipo=tipo)
    if categoria_id.isdigit():
        qs = qs.filter(categoria_id=int(categoria_id))
    if conta_id.isdigit():
        qs = qs.filter(Q(conta_id=int(conta_id)) | Q(conta_destino_id=int(conta_id)))
    if valor_min:
        try:
            qs = qs.filter(valor__gte=Decimal(valor_min))
        except InvalidOperation:
            pass
    if valor_max:
        try:
            qs = qs.filter(valor__lte=Decimal(valor_max))
        except InvalidOperation:
            pass

    return render(
        request,
        'financas/lancamentos_lista.html',
        {
            'lancamentos': qs,
            'categorias': Categoria.objects.filter(usuario=request.user),
            'contas': Conta.objects.filter(usuario=request.user),
            'filtros': {
                'q': busca,
                'inicio': data_inicio,
                'fim': data_fim,
                'tipo': tipo,
                'categoria': categoria_id,
                'conta': conta_id,
                'valor_min': valor_min,
                'valor_max': valor_max,
            },
        },
    )


@login_required
def lancamento_criar_view(request):
    """Tela 4: Criar novo lançamento."""
    inicializar_dados_usuario(request.user)
    if request.method == 'POST':
        form = LancamentoForm(request.POST, usuario=request.user)
        form.instance.usuario = request.user
        if form.is_valid():
            lancamento = form.save(commit=False)
            lancamento.usuario = request.user
            lancamento.save()

            if lancamento.tipo == 'RECEITA' and form.cleaned_data.get('aplicar_cascata'):
                alocacoes = aplicar_cascata(
                    request.user,
                    lancamento.valor,
                    referencia=lancamento.data,
                    lancamento=lancamento,
                )
                messages.success(
                    request,
                    f'Lançamento salvo e cascata aplicada ({len(alocacoes)} alocações).',
                )
            else:
                messages.success(request, 'Lançamento cadastrado com sucesso.')
            return redirect('lancamentos_lista')
    else:
        form = LancamentoForm(usuario=request.user)

    return render(
        request,
        'financas/lancamento_form.html',
        {'form': form, 'titulo': 'Novo Lançamento'},
    )


@login_required
def lancamento_editar_view(request, pk: int):
    """Tela 4: Editar lançamento existente."""
    lancamento = get_object_or_404(Lancamento, pk=pk, usuario=request.user)
    if request.method == 'POST':
        form = LancamentoForm(request.POST, instance=lancamento, usuario=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Lançamento atualizado com sucesso.')
            return redirect('lancamentos_lista')
    else:
        form = LancamentoForm(instance=lancamento, usuario=request.user)

    return render(
        request,
        'financas/lancamento_form.html',
        {'form': form, 'titulo': 'Editar Lançamento'},
    )


@login_required
def lancamento_excluir_view(request, pk: int):
    """Excluir lançamento com confirmação via POST."""
    lancamento = get_object_or_404(Lancamento, pk=pk, usuario=request.user)
    if request.method == 'POST':
        lancamento.delete()
        messages.success(request, 'Lançamento excluído com sucesso.')
    return redirect('lancamentos_lista')


# ---------------------------------------------------------------------------
# Categorias (CRUD)
# ---------------------------------------------------------------------------

@login_required
def categorias_lista_view(request):
    """Tela 5: Lista e cadastro rápido de categorias."""
    if request.method == 'POST':
        form = CategoriaForm(request.POST)
        if form.is_valid():
            nome = form.cleaned_data['nome']
            tipo = form.cleaned_data['tipo']
            if Categoria.objects.filter(usuario=request.user, nome__iexact=nome, tipo=tipo).exists():
                messages.error(request, 'Já existe uma categoria com este nome e tipo.')
            else:
                cat = form.save(commit=False)
                cat.usuario = request.user
                cat.save()
                messages.success(request, 'Categoria cadastrada com sucesso.')
            return redirect('categorias_lista')
    else:
        form = CategoriaForm()

    categorias = Categoria.objects.filter(usuario=request.user)
    return render(
        request,
        'financas/categorias.html',
        {'categorias': categorias, 'form': form},
    )


@login_required
def categoria_editar_view(request, pk: int):
    """Editar categoria do usuário."""
    categoria = get_object_or_404(Categoria, pk=pk, usuario=request.user)
    if request.method == 'POST':
        form = CategoriaForm(request.POST, instance=categoria)
        if form.is_valid():
            form.save()
            messages.success(request, 'Categoria atualizada com sucesso.')
            return redirect('categorias_lista')
    else:
        form = CategoriaForm(instance=categoria)

    return render(
        request,
        'financas/form_generico.html',
        {'form': form, 'titulo': 'Editar Categoria', 'voltar_url': 'categorias_lista'},
    )


@login_required
def categoria_excluir_view(request, pk: int):
    """Excluir categoria, protegendo quando houver lançamentos vinculados."""
    categoria = get_object_or_404(Categoria, pk=pk, usuario=request.user)
    if request.method == 'POST':
        try:
            categoria.delete()
            messages.success(request, 'Categoria excluída com sucesso.')
        except ProtectedError:
            messages.error(
                request,
                'Não é possível excluir esta categoria pois há lançamentos vinculados a ela.',
            )
    return redirect('categorias_lista')


# ---------------------------------------------------------------------------
# Contas (CRUD)
# ---------------------------------------------------------------------------

@login_required
def contas_lista_view(request):
    """Lista e cadastro rápido de contas bancárias, cartões e carteiras."""
    if request.method == 'POST':
        form = ContaForm(request.POST)
        if form.is_valid():
            conta = form.save(commit=False)
            conta.usuario = request.user
            conta.save()
            messages.success(request, 'Conta cadastrada com sucesso.')
            return redirect('contas_lista')
    else:
        form = ContaForm()

    contas = Conta.objects.filter(usuario=request.user)
    return render(request, 'financas/contas.html', {'contas': contas, 'form': form})


@login_required
def conta_editar_view(request, pk: int):
    """Editar conta do usuário."""
    conta = get_object_or_404(Conta, pk=pk, usuario=request.user)
    if request.method == 'POST':
        form = ContaForm(request.POST, instance=conta)
        if form.is_valid():
            form.save()
            messages.success(request, 'Conta atualizada com sucesso.')
            return redirect('contas_lista')
    else:
        form = ContaForm(instance=conta)

    return render(
        request,
        'financas/form_generico.html',
        {'form': form, 'titulo': 'Editar Conta', 'voltar_url': 'contas_lista'},
    )


@login_required
def conta_excluir_view(request, pk: int):
    """Excluir conta, protegendo se existirem lançamentos associados."""
    conta = get_object_or_404(Conta, pk=pk, usuario=request.user)
    if request.method == 'POST':
        try:
            conta.delete()
            messages.success(request, 'Conta excluída com sucesso.')
        except ProtectedError:
            messages.error(
                request,
                'Não é possível excluir esta conta pois existem lançamentos vinculados a ela.',
            )
    return redirect('contas_lista')


# ---------------------------------------------------------------------------
# Metas de Poupança Internacionais + AwesomeAPI
# ---------------------------------------------------------------------------

@login_required
def metas_lista_view(request):
    """Gestão de metas de poupança com conversão USD via AwesomeAPI e alerta de cache."""
    if request.method == 'POST':
        form = MetaPoupancaForm(request.POST)
        if form.is_valid():
            meta = form.save(commit=False)
            meta.usuario = request.user
            meta.save()
            messages.success(request, 'Meta cadastrada com sucesso.')
            return redirect('metas_lista')
    else:
        form = MetaPoupancaForm()

    cotacao = None
    erro_cambio = ''
    try:
        cotacao = obter_cotacao_atual('USD', 'BRL')
    except CambioIndisponivelError as exc:
        erro_cambio = str(exc)

    metas_view = []
    for meta in MetaPoupanca.objects.filter(usuario=request.user):
        convertido = meta.converter_para_usd(cotacao.valor_brl) if cotacao else None
        percentual = meta.percentagem_concluida(cotacao.valor_brl) if cotacao else 0.0
        metas_view.append(
            {
                'meta': meta,
                'convertido_usd': convertido,
                'percentual': percentual,
                'aporte_form': AporteMetaForm(),
            }
        )

    return render(
        request,
        'financas/metas.html',
        {
            'form': form,
            'metas_view': metas_view,
            'cotacao': cotacao,
            'erro_cambio': erro_cambio,
        },
    )


@login_required
def meta_editar_view(request, pk: int):
    """Editar meta de poupança."""
    meta = get_object_or_404(MetaPoupanca, pk=pk, usuario=request.user)
    if request.method == 'POST':
        form = MetaPoupancaForm(request.POST, instance=meta)
        if form.is_valid():
            form.save()
            messages.success(request, 'Meta atualizada com sucesso.')
            return redirect('metas_lista')
    else:
        form = MetaPoupancaForm(instance=meta)

    return render(
        request,
        'financas/form_generico.html',
        {'form': form, 'titulo': 'Editar Meta de Poupança', 'voltar_url': 'metas_lista'},
    )


@login_required
def meta_excluir_view(request, pk: int):
    """Excluir meta de poupança."""
    meta = get_object_or_404(MetaPoupanca, pk=pk, usuario=request.user)
    if request.method == 'POST':
        meta.delete()
        messages.success(request, 'Meta excluída com sucesso.')
    return redirect('metas_lista')


@login_required
def meta_aportar_view(request, pk: int):
    """Adiciona um aporte em BRL ao progresso da meta."""
    meta = get_object_or_404(MetaPoupanca, pk=pk, usuario=request.user)
    if request.method == 'POST':
        form = AporteMetaForm(request.POST)
        if form.is_valid():
            meta.progresso_atual_brl += form.cleaned_data['valor_brl']
            meta.save(update_fields=['progresso_atual_brl'])
            messages.success(
                request,
                f'Aporte de R$ {form.cleaned_data["valor_brl"]:.2f} adicionado à meta!',
            )
    return redirect('metas_lista')


# ---------------------------------------------------------------------------
# Orçamento em Cascata
# ---------------------------------------------------------------------------

@login_required
def cascata_view(request):
    """Gerenciamento de regras de orçamento em cascata, simulação e aplicação."""
    inicializar_dados_usuario(request.user)
    simulacao = None
    valor_simulado = ''

    if request.method == 'POST':
        acao = request.POST.get('acao', 'criar')
        if acao == 'criar':
            form = RegraCascataForm(request.POST, usuario=request.user)
            if form.is_valid():
                regra = form.save(commit=False)
                regra.usuario = request.user
                regra.save()
                messages.success(request, 'Regra em cascata salva com sucesso.')
                return redirect('cascata')
        else:
            form = RegraCascataForm(usuario=request.user)
            valor_simulado = request.POST.get('valor_base', '').strip()
            try:
                valor = Decimal(valor_simulado)
                if valor <= 0:
                    raise InvalidOperation
                if acao == 'aplicar':
                    alocacoes = aplicar_cascata(request.user, valor)
                    messages.success(
                        request,
                        f'Cascata executada! {len(alocacoes)} alocações registradas.',
                    )
                    return redirect('cascata')
                simulacao = simular_cascata(request.user, valor)
            except (InvalidOperation, ValueError):
                messages.error(request, 'Informe um valor positivo válido para simular/aplicar.')
    else:
        form = RegraCascataForm(usuario=request.user)

    regras = RegraCascata.objects.filter(usuario=request.user).select_related('categoria', 'meta')
    alocacoes = AlocacaoCascata.objects.filter(usuario=request.user)[:15]
    return render(
        request,
        'financas/cascata.html',
        {
            'form': form,
            'regras': regras,
            'alocacoes': alocacoes,
            'simulacao': simulacao,
            'valor_simulado': valor_simulado,
        },
    )


@login_required
def regra_cascata_excluir_view(request, pk: int):
    """Remove uma regra de orçamento em cascata."""
    regra = get_object_or_404(RegraCascata, pk=pk, usuario=request.user)
    if request.method == 'POST':
        regra.delete()
        messages.success(request, 'Regra removida com sucesso.')
    return redirect('cascata')


# ---------------------------------------------------------------------------
# Relatórios & Exportação CSV
# ---------------------------------------------------------------------------

@login_required
def relatorios_view(request):
    """Tela 6: Relatórios por período, categoria, fluxo de caixa e exportação CSV."""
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
