"""Camada 4/5 — Ferramentas que o modelo pode chamar.

Cada ferramenta tem:
- uma descrição (o que o modelo lê para decidir qual chamar);
- um schema de parâmetros (JSON Schema, formato OpenAI/OpenRouter);
- uma função Python que calcula o resultado a partir de src/metrics.py.

O modelo nunca calcula nada: ele escolhe a ferramenta e os parâmetros,
o Python calcula e devolve um JSON, e o modelo apenas explica o resultado.

Dicas que fizeram diferença na escolha correta da ferramenta:
- dizer na descrição QUANDO usar ("Use quando o usuário perguntar...");
- dar exemplos de perguntas que levam àquela ferramenta;
- explicitar o formato das datas (AAAA-MM-DD) e o que acontece se omitidas.
"""

from __future__ import annotations

import json
from typing import Any, Callable

import pandas as pd

from src import metrics

_DATE_DESC = "Data no formato AAAA-MM-DD (inclusive). Omita para não limitar o período."
_CATEGORY_DESC = (
    "Categoria de produto para filtrar (ex.: 'Eletrônicos'). Omita para considerar todas. "
    "Use listar_categorias se não souber os nomes válidos."
)

_COMMON_FILTERS = {
    "categoria": {"type": "string", "description": _CATEGORY_DESC},
    "data_inicio": {"type": "string", "description": "Início do período. " + _DATE_DESC},
    "data_fim": {"type": "string", "description": "Fim do período. " + _DATE_DESC},
}


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "resumo_vendas",
            "description": (
                "Retorna os indicadores gerais de vendas: receita total, pedidos concluídos, ticket médio, "
                "clientes únicos, taxa de cancelamento (%) e receita média por cliente. "
                "Use para perguntas como 'quanto vendemos?', 'qual o ticket médio?', 'quantos clientes compraram?', "
                "'qual a taxa de cancelamento?' ou 'qual a receita média por cliente?'. "
                "Aceita filtro de categoria e de período."
            ),
            "parameters": {"type": "object", "properties": dict(_COMMON_FILTERS), "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "receita_por_mes",
            "description": (
                "Retorna a receita mês a mês (AAAA-MM). Use para perguntas sobre evolução, tendência, "
                "sazonalidade, 'qual foi o melhor mês?' ou 'quanto vendemos em março de 2025?'."
            ),
            "parameters": {"type": "object", "properties": dict(_COMMON_FILTERS), "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "receita_por_categoria",
            "description": (
                "Retorna a receita de cada categoria de produto, da maior para a menor. Use para perguntas "
                "como 'qual categoria vende mais?' ou 'como a receita se divide entre categorias?'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "data_inicio": _COMMON_FILTERS["data_inicio"],
                    "data_fim": _COMMON_FILTERS["data_fim"],
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "top_cidades",
            "description": (
                "Retorna o ranking das cidades que mais vendem (receita e número de pedidos). Use para perguntas "
                "como 'quais cidades mais compram?', 'onde vendemos mais?' ou 'top 3 cidades em Moda'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "quantidade": {
                        "type": "integer",
                        "description": "Quantas cidades retornar no ranking. Padrão: 5.",
                        "minimum": 1,
                        "maximum": 20,
                    },
                    **_COMMON_FILTERS,
                },
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "comparar_periodos",
            "description": (
                "Compara os indicadores gerais entre dois períodos (B em relação a A) e devolve a variação "
                "percentual de cada um. Use para perguntas como '2025 foi melhor que 2024?', 'compare o 1º e o "
                "2º semestre' ou 'como dezembro se saiu em relação a novembro?'. Todas as quatro datas são "
                "obrigatórias, no formato AAAA-MM-DD."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "inicio_a": {"type": "string", "description": "Início do período A (base de comparação)."},
                    "fim_a": {"type": "string", "description": "Fim do período A."},
                    "inicio_b": {"type": "string", "description": "Início do período B (período comparado)."},
                    "fim_b": {"type": "string", "description": "Fim do período B."},
                    "categoria": {"type": "string", "description": _CATEGORY_DESC},
                },
                "required": ["inicio_a", "fim_a", "inicio_b", "fim_b"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "listar_categorias",
            "description": (
                "Lista as categorias de produto existentes e o período coberto pela base (primeira e última data). "
                "Use quando precisar saber nomes válidos de categoria ou o intervalo de datas disponível."
            ),
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
]


def _filters(args: dict) -> dict:
    categoria = args.get("categoria")
    return {
        "categories": [categoria] if categoria else None,
        "start": args.get("data_inicio") or None,
        "end": args.get("data_fim") or None,
    }


def _records(frame: pd.DataFrame) -> list[dict]:
    return json.loads(frame.to_json(orient="records", force_ascii=False))


def _resumo_vendas(df: pd.DataFrame, args: dict) -> dict:
    return {"filtros": args, **metrics.summary(df, **_filters(args))}


def _receita_por_mes(df: pd.DataFrame, args: dict) -> dict:
    return {"filtros": args, "meses": _records(metrics.monthly_revenue(df, **_filters(args)))}


def _receita_por_categoria(df: pd.DataFrame, args: dict) -> dict:
    filters = _filters(args)
    filters["categories"] = None
    return {"filtros": args, "categorias": _records(metrics.revenue_by_category(df, **filters))}


def _top_cidades(df: pd.DataFrame, args: dict) -> dict:
    n = int(args.get("quantidade") or 5)
    return {"filtros": args, "ranking": _records(metrics.top_cities(df, n=n, **_filters(args)))}


def _comparar_periodos(df: pd.DataFrame, args: dict) -> dict:
    categoria = args.get("categoria")
    return {
        "parametros": args,
        **metrics.compare_periods(
            df,
            start_a=args["inicio_a"],
            end_a=args["fim_a"],
            start_b=args["inicio_b"],
            end_b=args["fim_b"],
            categories=[categoria] if categoria else None,
        ),
    }


def _listar_categorias(df: pd.DataFrame, args: dict) -> dict:
    first, last = metrics.date_bounds(df)
    return {"categorias": metrics.categories_list(df), "primeira_data": str(first), "ultima_data": str(last)}


TOOL_FUNCTIONS: dict[str, Callable[[pd.DataFrame, dict], dict]] = {
    "resumo_vendas": _resumo_vendas,
    "receita_por_mes": _receita_por_mes,
    "receita_por_categoria": _receita_por_categoria,
    "top_cidades": _top_cidades,
    "comparar_periodos": _comparar_periodos,
    "listar_categorias": _listar_categorias,
}


def run_tool(df: pd.DataFrame, name: str, arguments: str | dict | None) -> str:
    """Executa a ferramenta pedida pelo modelo e devolve o resultado em JSON (texto)."""
    if name not in TOOL_FUNCTIONS:
        return json.dumps({"erro": f"Ferramenta desconhecida: {name}"}, ensure_ascii=False)
    try:
        args = json.loads(arguments) if isinstance(arguments, str) and arguments.strip() else (arguments or {})
        result = TOOL_FUNCTIONS[name](df, args)
    except Exception as exc:  # devolve o erro ao modelo em vez de quebrar o app
        result = {"erro": f"{type(exc).__name__}: {exc}"}
    return json.dumps(result, ensure_ascii=False, default=str)
