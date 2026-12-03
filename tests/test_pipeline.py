"""Testes das camadas: limpeza, métricas, ferramentas e laço do agente.

Rode com:
    pytest -q
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pandas as pd
import pytest

from src import metrics
from src.agent import ask
from src.prepare_data import clean, load_clean, normalize_status, save_clean
from src.tools import TOOL_FUNCTIONS, TOOL_SCHEMAS, run_tool


@pytest.fixture
def raw() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_id": ["P1", "P2", "P3", "P4", "P4", "P5"],
            "order_date": ["2025-01-10", "15/01/2025", "2025-02-05", "2025-02-20", "2025-02-20", "2025-03-01"],
            "customer_id": ["C1", "C2", "C1", "C3", "C3", "C2"],
            "city": ["São Paulo", "Recife", "São Paulo", "Recife", "Recife", "Curitiba"],
            "state": ["SP", "PE", "SP", "PE", "PE", "PR"],
            "category": ["Casa", "Moda", "Casa", "Moda", "Moda", "Casa"],
            "product": ["A", "B", "A", "B", "B", "A"],
            "quantity": ["2", "1", "1", "3", "3", "1"],
            "unit_price": ["100.00", "50,00", "100.00", "50.00", "50.00", "100.00"],
            "status": ["Concluído", "completed", " CONCLUIDO ", "Cancelado", "Cancelado", "pending"],
        }
    )


@pytest.fixture
def df(raw) -> pd.DataFrame:
    return clean(raw)


def test_normalize_status():
    assert normalize_status(" Concluído ") == "concluido"
    assert normalize_status("cancelled ") == "cancelado"
    assert normalize_status("pending") == "pendente"


def test_clean_removes_duplicates_and_creates_revenue(df):
    assert len(df) == 5
    assert df["order_date"].dt.month.tolist() == [1, 1, 2, 2, 3]
    assert df.loc[df["order_id"] == "P1", "revenue"].item() == 200.0
    assert df.loc[df["order_id"] == "P2", "unit_price"].item() == 50.0


def test_csv_roundtrip(df, tmp_path):
    path = tmp_path / "clean.csv"
    save_clean(df, path)
    assert ";" in path.read_text(encoding="utf-8").splitlines()[0]
    back = load_clean(path)
    assert back["revenue"].sum() == pytest.approx(df["revenue"].sum())


def test_core_metrics(df):
    # concluídos: P1 (200), P2 (50), P3 (100)
    assert metrics.total_revenue(df) == 350.0
    assert metrics.total_orders(df) == 3
    assert metrics.average_ticket(df) == pytest.approx(116.67)
    assert metrics.unique_customers(df) == 2
    assert metrics.cancellation_rate(df) == 20.0  # 1 de 5
    assert metrics.revenue_per_customer(df) == 175.0


def test_filters(df):
    assert metrics.total_revenue(df, categories=["casa"]) == 300.0
    assert metrics.total_revenue(df, start="2025-02-01", end="2025-02-28") == 100.0


def test_top_cities_and_monthly(df):
    top = metrics.top_cities(df, n=1)
    assert top.iloc[0]["city"] == "São Paulo"
    monthly = metrics.monthly_revenue(df)
    assert monthly.set_index("month")["revenue"].to_dict() == {"2025-01": 250.0, "2025-02": 100.0}


def test_compare_periods(df):
    out = metrics.compare_periods(df, "2025-01-01", "2025-01-31", "2025-02-01", "2025-02-28")
    assert out["periodo_a"]["receita_total"] == 250.0
    assert out["periodo_b"]["receita_total"] == 100.0
    assert out["variacao_b_vs_a"]["receita_total_variacao_pct"] == -60.0


def test_every_schema_has_a_function():
    names = {t["function"]["name"] for t in TOOL_SCHEMAS}
    assert names == set(TOOL_FUNCTIONS)


def test_run_tool_matches_dashboard(df):
    result = json.loads(run_tool(df, "resumo_vendas", json.dumps({"categoria": "Casa"})))
    assert result["receita_total"] == metrics.total_revenue(df, categories=["Casa"])
    assert "erro" in json.loads(run_tool(df, "nao_existe", "{}"))
    assert "erro" in json.loads(run_tool(df, "comparar_periodos", "{}"))


class FakeClient:
    """Simula o OpenRouter: 1ª resposta pede uma ferramenta, 2ª responde em texto."""

    def __init__(self):
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        if len(self.calls) == 1:
            call = SimpleNamespace(
                id="call_1",
                function=SimpleNamespace(name="resumo_vendas", arguments='{"categoria": "Casa"}'),
            )
            message = SimpleNamespace(content=None, tool_calls=[call])
        else:
            tool_msg = kwargs["messages"][-1]
            receita = json.loads(tool_msg["content"])["receita_total"]
            message = SimpleNamespace(content=f"Receita de Casa: {receita}", tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def test_agent_loop_executes_tool(df):
    client = FakeClient()
    reply = ask(df, [{"role": "user", "content": "Quanto vendemos em Casa?"}], client=client, model="fake")
    assert reply.text == "Receita de Casa: 300.0"
    assert reply.tool_calls[0]["ferramenta"] == "resumo_vendas"
    assert client.calls[0]["tools"] == TOOL_SCHEMAS
