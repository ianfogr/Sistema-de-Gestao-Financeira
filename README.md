# Sistema-de-Gestao-Financeira

[![Status](https://img.shields.io/badge/status-MVP-green)]()
[![Versão](https://img.shields.io/badge/versão-0.1.0-blue)]()
[![Licença](https://img.shields.io/badge/licença-acadêmica-lightgrey)]()

- **Instituição:** CEUB - Asa Norte
- **Curso:** Ciência da Computação
- **Disciplina:** Desenvolvimenro Web
- **Turma / Semestre:** Turma B, 4º Semestre
- **Professor(a):** Felippe Pires
- **Status do projeto:** MVP

---

## Sumário

- [1. Descrição do projeto](#1-descrição-do-projeto)
- [2. Funcionalidades](#2-funcionalidades)
- [4. Tecnologias utilizadas](#4-tecnologias-utilizadas)
- [6. Organização dos diretórios](#6-organização-dos-diretórios)
- [7. Participantes](#7-participantes)
- [8. Como executar](#8-como-executar)
- [9. Configuração](#9-configuração)
- [10. Testes](#10-testes)
- [11. Uso de inteligência artificial](#11-uso-de-inteligência-artificial)

---

## 1. Descrição do projeto

Muitos jovens adultos, estudantes universitários e profissionais em início de carreira enfrentam dificuldades significativas no planejamento financeiro a médio e longo prazo. A ausência de uma ferramenta integrada que una o rastreamento diário de despesas a mecânicas inteligentes de projeção de orçamentos dificulta a poupança para projetos futuros — como viagens internacionais e intercâmbios —, resultando em desorganização e perda de poder de compra devido a variações cambiais.

Para solucionar esse problema, o projeto consiste no desenvolvimento de um sistema web de gestão de finanças pessoais focado em proporcionar previsibilidade e controle rigoroso. A plataforma introduz regras claras de distribuição de rendimentos (como a alocação de orçamentos em cascata) e automatiza o acompanhamento de contas em diferentes moedas. Com isso, o usuário consegue gerenciar suas finanças de forma sustentável e consolidar valores em contas dolarizadas em tempo real por meio de integração com API de câmbio externa.

### Objetivos

- **Objetivo geral:** Desenvolver uma aplicação web robusta e integrada para o gerenciamento de finanças pessoais, automatizando o planejamento orçamentário e o acompanhamento de metas internacionais.
- **Objetivos específicos:**
  - Proporcionar um controle rigoroso, categorizado e seguro de receitas e despesas (CRUD completo e busca avançada).
  - Automatizar o planejamento financeiro por meio de regras de alocação de orçamento em cascata.
  - Facilitar o acompanhamento de metas financeiras internacionais consumindo uma API externa de cotação de moedas para cálculo do câmbio atualizado.
  - Disponibilizar um painel interativo (dashboard) e uma API REST própria para exportação de dados consolidados do orçamento.

### Público-alvo

- Jovens adultos, estudantes universitários e profissionais em início de carreira que necessitam organizar suas finanças pessoais.
- Pessoas com objetivos claros de poupança a médio e longo prazo, focadas em realizar intercâmbios ou viagens internacionais.

---

## 2. Funcionalidades

_Lista das funções implementadas e previstas no sistema:_

| Funcionalidade                     | Descrição                                                                                        | Status       |
| ---------------------------------- | ------------------------------------------------------------------------------------------------ | ------------ |
| **Autenticação e Acesso**          | Login, cadastro, logout, troca de senha e autenticação JWT na API.                               | Implementada |
| **Gestão de Contas**               | Cadastro e gerenciamento de contas bancárias, cartões e carteiras digitais.                      | Implementada |
| **Lançamentos Financeiros**        | Registro, edição, exclusão, busca/filtros avançados e transferências entre contas.               | Implementada |
| **Categorização**                  | Organização de despesas e receitas por categorias personalizadas.                                | Implementada |
| **Orçamento em Cascata**           | Regras por prioridade, percentual e teto mensal para distribuir receitas.                        | Implementada |
| **Metas e Câmbio (AwesomeAPI)**    | Metas em USD com cotação em tempo real, cache local e endpoint `/api/v1/metas/conversao-dolar/`. | Implementada |
| **Painel de Controle (Dashboard)** | Cards de saldo/receitas/despesas, gráficos por dia e categoria e últimos lançamentos.            | Implementada |
| **Relatórios e Exportação**        | Resumo por período e categoria com exportação em CSV.                                            | Implementada |
| **Alertas e Notificações**         | Avisos de contas a pagar e faturas próximas ao vencimento.                                       | Planejada    |

### Requisitos não funcionais

_Restrições de qualidade e especificações técnicas da aplicação:_

- **Desempenho:** Respostas das rotas da API e carregamento do painel em menos de 2 segundos sob condições normais de uso.
- **Segurança:** Armazenamento de senhas utilizando criptografia de hash do Django, proteção contra injeção de dados via Django ORM e uso de tokens JWT para autenticação na API.
- **Usabilidade:** Interface totalmente responsiva e intuitiva, adaptada para telas de desktop, tablets e dispositivos móveis.
- **Disponibilidade e Confiabilidade:** Aplicação estruturada para ambiente acadêmico/local em Python/Django com banco SQLite e cache local de cotações para fallback.

---

## 4. Tecnologias utilizadas

| Camada             | Tecnologia                     | Versão                  |
| ------------------ | ------------------------------ | ----------------------- |
| Linguagem          | Python                         | 3.14.0                  |
| Frontend           | HTML e CSS                     | HTML5 / CSS3            |
| Backend            | Django / DRF / drf-spectacular | 6.1.4 / 3.18.3 / 0.30.0 |
| Banco de dados     | SQLite                         | 3.50.4                  |
| Testes             | pytest / pytest-django         | 9.2.0 / 4.14.0          |
| Outras ferramentas | Git e AwesomeAPI               | —                       |

---

## 6. Organização dos diretórios

```text
.
├── README.md                 # Documentação principal do projeto
├── manage.py                 # Utilitário CLI do Django
├── requirements.txt          # Dependências Python do projeto
├── config/                   # Configurações globais do projeto Django (settings, urls)
├── financas/                 # App web principal (models, forms, views, urls, services, tests)
├── api/                      # App da API REST (serializers, viewsets, urls, Swagger)
├── templates/                # Templates HTML globais (base, menu, auth) e de financas/
├── static/                   # Arquivos estáticos (imagens)
└── docs/                     # Modelagem e demais artefatos técnicos (PDF)
    ├── api/
    │    └── Contrato inicial da api.pdf
    └── modelagem/
        ├── Arquitetura e Diagramas UML - Sistema de Gestão Financeira.pdf
        └── Modelo de Dados e Diagrama ER - Sistema de Gestao Financeira.pdf
```

| Diretório / arquivo | Função                                                                                 |
| ------------------- | -------------------------------------------------------------------------------------- |
| `README.md`         | Apresentação do projeto, objetivos, tecnologias e instruções de uso                    |
| `config/`           | Configurações, roteamento principal, JWT e documentação Swagger/Redoc                  |
| `financas/`         | Modelos, formulários, views web, regras de negócio (AwesomeAPI/cascata) e testes       |
| `api/`              | Serializers, ViewSets (`ModelViewSet`) e roteamento da API REST                        |
| `templates/`        | Templates HTML base (`base.html`, `menu.html`, `messages.html`) e telas de `financas/` |
| `docs/`             | Artefatos de análise, contrato de API e modelagem em PDF                               |

---

## 7. Participantes

_Informe nome completo, função no grupo e, se houver, o identificador acadêmico (matrícula)._

| Nome                           | Matrícula | Função no projeto                   |
| ------------------------------ | --------- | ----------------------------------- |
| Ian Felipe de Oliveira Granato | 22501402  | [backend / frontend / testes]       |
| Gabriel Sousa Lima             | 22506568  | [backend / frontend / documentação] |
| Davi Carneiro da Costa         | 22505026  | [frontend / documentação]           |

---

**Professor(a) responsável:** Felippe Pires

---

## 8. Como executar

```bash
# 1. Crie e ative o ambiente virtual
python3 -m venv .venv
source .venv/bin/activate

# 2. Instale as dependências
pip install -r requirements.txt

# 3. Aplique as migrations e inicie o servidor
python manage.py migrate
python manage.py runserver
```

Acesse `http://127.0.0.1:8000/` no navegador.

---

## 9. Configuração

Copie o arquivo `.env.example` para `.env` na raiz do projeto se quiser personalizar as variáveis de ambiente (`DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `AWESOMEAPI_BASE_URL`, `AWESOMEAPI_TIMEOUT_SECONDS`). Sem `.env`, o sistema utiliza os padrões locais de desenvolvimento e o banco `db.sqlite3`.

**Endpoints principais da API REST (JWT + Swagger):**

- `POST /api/token/` e `POST /api/token/refresh/` — obtenção e renovação do token JWT
- `GET /api/docs/swagger/` e `GET /api/docs/redoc/` — documentação interativa da API (`drf-spectacular`)
- `GET /api/metas/conversao-dolar/` e `GET /api/v1/metas/conversao-dolar/` — metas convertidas em USD via AwesomeAPI (suporta `?Incluir_histórico=true`)
- `GET /api/lancamentos/resumo_mensal/` — resumo financeiro consolidado do mês
- CRUD REST via router em `/api/contas/`, `/api/categorias/`, `/api/lancamentos/`, `/api/metas/` e `/api/regras-cascata/`

---

## 10. Testes

Execute a suíte de testes automatizados com:

```bash
pytest -v
```

---

## 11. Uso de inteligência artificial

Este repositório segue a política de uso de IA da disciplina (semáforo pedagógico):

![Política de uso de IA — semáforo]
<img width="1594" height="892" alt="semaforo" src="https://github.com/user-attachments/assets/8b30d3b6-6909-4482-8b5c-f27a081d23bd" />

| Situação                    | Significado                                                                 |
| --------------------------- | --------------------------------------------------------------------------- |
| **Vermelho — uso proibido** | Atividades de autonomia intelectual (ex.: provas presenciais sem consulta). |
| **Amarelo — uso limitado**  | IA pode ser ferramenta auxiliar, desde que haja declaração de uso.          |
| **Verde — uso permitido**   | Uso livre ao longo da atividade acadêmica.                                  |

### Declaração de uso

_Preencha de forma honesta. Se não houve uso de IA, declare explicitamente._

- **Houve uso de IA neste projeto?** Sim
- **Ferramentas utilizadas:** Gemini e Copilot
- **Finalidade:** revisão de texto, geração de esboço de testes, esclarecimento de dúvidas de sintaxe
- **O que NÃO foi delegado à IA:** nao ha

---

---
