# Data Pilot — painel de vendas que conversa

Aplicação em Python que reúne, em um só lugar, um **painel de vendas** (Streamlit + Plotly) e um **chat em português** com um agente de IA que responde usando as métricas calculadas pelo próprio código.

> **Regra do projeto:** o Python calcula, a IA só explica. O modelo nunca gera números por conta própria — ele escolhe qual ferramenta chamar, o Python executa o cálculo e o modelo redige a resposta. Por isso o modelo pode ser gratuito sem comprometer a exatidão.

![Painel de vendas](docs/prints/painel.png)

![Chat respondendo com a ferramenta resumo_vendas](docs/prints/chat.png)

*No chat, a pergunta "Qual foi a receita total e o ticket médio em 2025?" aciona a ferramenta `resumo_vendas` com o período de 2025 e devolve R$ 415.946,10 e R$ 389,83 — os mesmos valores do painel filtrado no mesmo período.*

---

## O que o Data Pilot faz

| Menu | Função |
|---|---|
| **Painel** | Cards de receita total, pedidos concluídos, ticket médio, clientes únicos, taxa de cancelamento e receita média por cliente; gráfico de receita mensal; top 5 cidades; receita por categoria. Filtros por categoria e período. |
| **Chat** | Perguntas em linguagem natural. O modelo decide sozinho qual ferramenta chamar e responde com os números retornados. Cada resposta mostra as ferramentas usadas, os argumentos e o JSON de retorno. |

### De onde vêm os dados

`data/raw/sales.csv` é uma base **sintética** de vendas de uma loja de varejo (jan/2024 a dez/2025, 2.460 linhas, 10 cidades, 5 categorias), gerada por `scripts/generate_sample_data.py` com sujeiras propositais para exercitar a limpeza:

- datas em dois formatos (`2025-03-14` e `14/03/2025`);
- status escritos de várias formas (`Concluído`, `CONCLUIDO`, `completed`, `cancelled `…);
- preços com vírgula decimal em parte das linhas;
- 60 linhas duplicadas.

Após a limpeza, o arquivo `data/processed/sales_clean.csv` fica com **2.400 pedidos**, separador `;` e vírgula decimal, e é lido com o mesmo padrão.

---

## Arquitetura em camadas

```
data/raw/sales.csv
      │  src/prepare_data.py   ← 1. Prepara o dado (datas, status, duplicados, receita)
      ▼
data/processed/sales_clean.csv
      │  src/metrics.py        ← 2. Uma função por pergunta de negócio (só pedidos concluídos)
      ├──────────────► app.py  ← 3. Painel Streamlit + Plotly
      │
      │  src/tools.py          ← 5. Ferramentas: nome, descrição, parâmetros → função Python
      ▼
src/agent.py                   ← 4. Laço de chamada de ferramentas via OpenRouter
```

Painel e chat usam **as mesmas funções** de `src/metrics.py`, o que garante que os números batam.

```
data-pilot/
├── app.py                      # aplicação Streamlit (menus Painel e Chat)
├── iniciar.bat                 # atalho Windows: instala e executa com dois cliques
├── src/
│   ├── prepare_data.py         # limpeza e gravação do CSV tratado
│   ├── metrics.py              # métricas de negócio
│   ├── tools.py                # schemas das ferramentas + execução
│   └── agent.py                # cliente OpenRouter e laço de tool calling
├── scripts/generate_sample_data.py
├── data/raw/sales.csv
├── data/processed/sales_clean.csv
├── tests/test_pipeline.py      # testes de limpeza, métricas, ferramentas e agente
├── docs/prints/              # painel.png e chat.png
├── .streamlit/config.toml
├── .env.example
└── requirements.txt
```

---

## Como instalar e rodar

Pré-requisito: Python 3.10 ou superior.

> **Atalho no Windows:** depois de baixar o projeto, dê dois cliques em `iniciar.bat`. Ele cria o ambiente, instala as bibliotecas, pede a chave do OpenRouter na primeira execução e abre o app.

```bash
# 1. Clonar e entrar na pasta
git clone https://github.com/thiago3636/data-pilot.git
cd data-pilot

# 2. Ambiente virtual e dependências
python -m venv .venv
# Windows: .venv\Scripts\activate   |   Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt

# 3. Configurar a chave do OpenRouter
#    Windows: copy .env.example .env   |   Linux/Mac: cp .env.example .env
#    Edite o .env e informe OPENROUTER_API_KEY

# 4. (Opcional) Regerar e limpar os dados
python scripts/generate_sample_data.py
python -m src.prepare_data

# 5. Rodar o app (não use "python app.py")
streamlit run app.py
```

### Configuração do `.env`

| Variável | Descrição |
|---|---|
| `OPENROUTER_API_KEY` | Chave criada em [openrouter.ai](https://openrouter.ai) → *Keys*. |
| `OPENROUTER_MODEL` | Modelo usado no chat. Padrão: `openrouter/free`. Ao trocar, confirme no OpenRouter que o modelo suporta *tool calling*. |

O `.env` está no `.gitignore`; apenas o `.env.example` é versionado.

> O modelo gratuito tem limite de uso e velocidade variável. Se uma resposta falhar, o app mostra o aviso e basta perguntar de novo.

### Testes

```bash
pytest -q
```

Cobrem a limpeza (datas, status, duplicados, CSV `;`/`,`), cada métrica, a correspondência entre ferramenta e painel e o laço do agente com um cliente simulado (sem consumir a API).

---

## Ferramentas que o modelo pode chamar

| Ferramenta | Quando o modelo usa | Parâmetros |
|---|---|---|
| `resumo_vendas` | Receita, pedidos, ticket médio, clientes, cancelamento, receita por cliente | `categoria`, `data_inicio`, `data_fim` (opcionais) |
| `receita_por_mes` | Evolução, sazonalidade, melhor mês | `categoria`, `data_inicio`, `data_fim` |
| `receita_por_categoria` | Qual categoria vende mais | `data_inicio`, `data_fim` |
| `top_cidades` | Cidades que mais vendem | `quantidade` (padrão 5), `categoria`, `data_inicio`, `data_fim` |
| `comparar_periodos` | "2025 foi melhor que 2024?", semestre contra semestre | `inicio_a`, `fim_a`, `inicio_b`, `fim_b` (obrigatórios), `categoria` |
| `listar_categorias` | Nomes válidos de categoria e período disponível | — |

### O que aprendi sobre a descrição das ferramentas

A descrição é o único material que o modelo lê para escolher a ferramenta. O que fez diferença:

1. **Dizer quando usar**, com exemplos de perguntas ("Use para perguntas como 'quais cidades mais compram?'").
2. **Fixar o formato dos parâmetros** (`AAAA-MM-DD`) e dizer o que acontece quando são omitidos.
3. **Separar responsabilidades** — ferramentas com escopos sobrepostos confundem o modelo.
4. **Oferecer uma ferramenta de apoio** (`listar_categorias`) para o modelo descobrir valores válidos em vez de adivinhar.
5. **Devolver erros como JSON** em vez de quebrar o app, para o modelo poder corrigir a chamada.

---

## Melhorias implementadas

O projeto base foi evoluído nos quatro caminhos sugeridos:

1. **Nova métrica — receita média por cliente**: `metrics.revenue_per_customer` (receita ÷ clientes únicos), exibida no painel e disponível no `resumo_vendas`.
2. **Novo gráfico — top 5 cidades por receita**: `metrics.top_cities` no painel; no chat, `top_cidades` aceita a quantidade desejada.
3. **Nova intenção com parâmetro de período — `comparar_periodos`**: compara dois intervalos de datas e devolve a variação percentual de cada indicador (diferença em p.p. para a taxa de cancelamento). Além disso, todas as ferramentas passaram a aceitar `data_inicio`/`data_fim`.
4. **Portfólio**: este README, prints, testes automatizados e transparência no chat (expansor com ferramenta, argumentos e retorno de cada chamada).

### Conferência painel × chat

Valores da base completa, que o chat deve reproduzir:

| Indicador | Valor |
|---|---|
| Receita total | R$ 828.563,60 |
| Pedidos concluídos | 2.076 |
| Ticket médio | R$ 399,12 |
| Clientes únicos | 419 |
| Taxa de cancelamento | 9,12% |
| Receita média por cliente | R$ 1.977,48 |
| Receita 2025 vs. 2024 | R$ 415.946,10 vs. R$ 412.617,50 (+0,81%) |

---

## Tecnologias

Python · pandas · Streamlit · Plotly · OpenRouter (API compatível com OpenAI) · pytest
