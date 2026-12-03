"""Camada 2 — Métricas de negócio.

Uma função por pergunta de negócio. Regra geral: receita, pedidos, ticket
médio, clientes únicos e rankings consideram apenas pedidos CONCLUÍDOS.
A taxa de cancelamento usa todos os pedidos do recorte.

Todas as funções aceitam os mesmos filtros opcionais:
- categories: lista de categorias (None = todas);
- start / end: período (inclusive), em "AAAA-MM-DD" ou date/datetime.

Este módulo é usado tanto pelo painel quanto pelas ferramentas do chat,
o que garante que os dois mostrem exatamente os mesmos números.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Iterable, Optional, Union

import pandas as pd

DateLike = Optional[Union[str, date, datetime, pd.Timestamp]]
COMPLETED = "concluido"
CANCELED = "cancelado"


def _to_ts(value: DateLike) -> Optional[pd.Timestamp]:
    if value is None or value == "":
        return None
    return pd.Timestamp(value)


def apply_filters(
    df: pd.DataFrame,
    categories: Optional[Iterable[str]] = None,
    start: DateLike = None,
    end: DateLike = None,
) -> pd.DataFrame:
    out = df
    if categories:
        cats = {c.strip().lower() for c in categories}
        out = out[out["category"].str.lower().isin(cats)]
    start_ts, end_ts = _to_ts(start), _to_ts(end)
    if start_ts is not None:
        out = out[out["order_date"] >= start_ts]
    if end_ts is not None:
        out = out[out["order_date"] <= end_ts]
    return out


def completed_orders(df: pd.DataFrame, **filters) -> pd.DataFrame:
    filtered = apply_filters(df, **filters)
    return filtered[filtered["status"] == COMPLETED]


def total_revenue(df: pd.DataFrame, **filters) -> float:
    return round(float(completed_orders(df, **filters)["revenue"].sum()), 2)


def total_orders(df: pd.DataFrame, **filters) -> int:
    return int(completed_orders(df, **filters)["order_id"].nunique())


def average_ticket(df: pd.DataFrame, **filters) -> float:
    orders = total_orders(df, **filters)
    return round(total_revenue(df, **filters) / orders, 2) if orders else 0.0


def unique_customers(df: pd.DataFrame, **filters) -> int:
    return int(completed_orders(df, **filters)["customer_id"].nunique())


def cancellation_rate(df: pd.DataFrame, **filters) -> float:
    """Percentual de pedidos cancelados sobre todos os pedidos do recorte."""
    filtered = apply_filters(df, **filters)
    total = filtered["order_id"].nunique()
    if not total:
        return 0.0
    canceled = filtered.loc[filtered["status"] == CANCELED, "order_id"].nunique()
    return round(100 * canceled / total, 2)


def revenue_per_customer(df: pd.DataFrame, **filters) -> float:
    """Melhoria 1 — receita média por cliente (receita / clientes únicos)."""
    customers = unique_customers(df, **filters)
    return round(total_revenue(df, **filters) / customers, 2) if customers else 0.0


def monthly_revenue(df: pd.DataFrame, **filters) -> pd.DataFrame:
    data = completed_orders(df, **filters)
    if data.empty:
        return pd.DataFrame(columns=["month", "revenue"])
    grouped = (
        data.groupby(data["order_date"].dt.to_period("M"))["revenue"].sum().round(2).reset_index()
    )
    grouped.columns = ["month", "revenue"]
    grouped["month"] = grouped["month"].astype(str)
    return grouped


def revenue_by_category(df: pd.DataFrame, **filters) -> pd.DataFrame:
    data = completed_orders(df, **filters)
    grouped = data.groupby("category")["revenue"].sum().round(2).sort_values(ascending=False).reset_index()
    return grouped


def top_cities(df: pd.DataFrame, n: int = 5, **filters) -> pd.DataFrame:
    """Melhoria 2 — cidades que mais vendem (por receita)."""
    data = completed_orders(df, **filters)
    grouped = (
        data.groupby(["city", "state"])
        .agg(revenue=("revenue", "sum"), orders=("order_id", "nunique"))
        .round(2)
        .sort_values("revenue", ascending=False)
        .head(n)
        .reset_index()
    )
    return grouped


def summary(df: pd.DataFrame, **filters) -> dict:
    return {
        "receita_total": total_revenue(df, **filters),
        "pedidos_concluidos": total_orders(df, **filters),
        "ticket_medio": average_ticket(df, **filters),
        "clientes_unicos": unique_customers(df, **filters),
        "taxa_cancelamento_pct": cancellation_rate(df, **filters),
        "receita_media_por_cliente": revenue_per_customer(df, **filters),
    }


def compare_periods(
    df: pd.DataFrame,
    start_a: DateLike,
    end_a: DateLike,
    start_b: DateLike,
    end_b: DateLike,
    categories: Optional[Iterable[str]] = None,
) -> dict:
    """Melhoria 3 — compara os indicadores de dois períodos (B em relação a A)."""
    a = summary(df, categories=categories, start=start_a, end=end_a)
    b = summary(df, categories=categories, start=start_b, end=end_b)
    variation = {}
    for key, value_a in a.items():
        value_b = b[key]
        if key == "taxa_cancelamento_pct":
            variation[key + "_diferenca_pp"] = round(value_b - value_a, 2)
        else:
            variation[key + "_variacao_pct"] = round(100 * (value_b - value_a) / value_a, 2) if value_a else None
    return {"periodo_a": a, "periodo_b": b, "variacao_b_vs_a": variation}


def date_bounds(df: pd.DataFrame) -> tuple[date, date]:
    return df["order_date"].min().date(), df["order_date"].max().date()


def categories_list(df: pd.DataFrame) -> list[str]:
    return sorted(df["category"].dropna().unique().tolist())
