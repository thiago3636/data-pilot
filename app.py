"""Data Pilot — painel de vendas que também conversa.

Execute com:
    streamlit run app.py
"""

from __future__ import annotations

import json

import pandas as pd
import plotly.express as px
import streamlit as st

from src import metrics
from src.prepare_data import CLEAN_PATH, load_clean

st.set_page_config(page_title="Data Pilot", page_icon="📊", layout="wide")

PRIMARY = "#2563EB"


def brl(value: float) -> str:
    text = f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {text}"


def integer(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def pct(value: float) -> str:
    return f"{value:.1f}%".replace(".", ",")


@st.cache_data
def get_data() -> pd.DataFrame:
    return load_clean(CLEAN_PATH)


def render_dashboard(df: pd.DataFrame) -> None:
    st.title("📊 Painel de Vendas")
    st.caption("Indicadores calculados em Python a partir dos pedidos concluídos (taxa de cancelamento usa todos os pedidos).")

    min_date, max_date = metrics.date_bounds(df)
    with st.sidebar:
        st.subheader("Filtros")
        selected = st.multiselect("Categoria", metrics.categories_list(df), placeholder="Todas")
        period = st.date_input("Período", value=(min_date, max_date), min_value=min_date, max_value=max_date, format="DD/MM/YYYY")

    start, end = (period if isinstance(period, tuple) and len(period) == 2 else (min_date, max_date))
    filters = {"categories": selected or None, "start": start, "end": end}
    data = metrics.summary(df, **filters)

    row1 = st.columns(3)
    row1[0].metric("Receita total", brl(data["receita_total"]))
    row1[1].metric("Pedidos concluídos", integer(data["pedidos_concluidos"]))
    row1[2].metric("Ticket médio", brl(data["ticket_medio"]))
    row2 = st.columns(3)
    row2[0].metric("Clientes únicos", integer(data["clientes_unicos"]))
    row2[1].metric("Taxa de cancelamento", pct(data["taxa_cancelamento_pct"]))
    row2[2].metric("Receita média por cliente", brl(data["receita_media_por_cliente"]))

    st.divider()
    monthly = metrics.monthly_revenue(df, **filters)
    if monthly.empty:
        st.info("Nenhum pedido concluído no recorte selecionado.")
        return

    fig = px.line(monthly, x="month", y="revenue", markers=True, labels={"month": "Mês", "revenue": "Receita (R$)"})
    fig.update_traces(line_color=PRIMARY, hovertemplate="%{x}<br>R$ %{y:,.2f}<extra></extra>")
    fig.update_layout(title="Receita mensal", separators=",.", margin=dict(t=50, b=10))
    fig.update_xaxes(tickformat="%m/%Y", dtick="M3")
    st.plotly_chart(fig, width="stretch")

    left, right = st.columns(2)
    cities = metrics.top_cities(df, n=5, **filters)
    cities["label"] = cities["city"] + " (" + cities["state"] + ")"
    fig_c = px.bar(
        cities.sort_values("revenue"), x="revenue", y="label", orientation="h",
        labels={"revenue": "Receita (R$)", "label": ""}, text_auto=".3s",
    )
    fig_c.update_traces(marker_color=PRIMARY, hovertemplate="%{y}<br>R$ %{x:,.2f}<extra></extra>")
    fig_c.update_layout(title="Top 5 cidades por receita", separators=",.", margin=dict(t=50, b=10))
    left.plotly_chart(fig_c, width="stretch")

    cats = metrics.revenue_by_category(df, **filters)
    fig_k = px.bar(cats, x="category", y="revenue", labels={"category": "", "revenue": "Receita (R$)"}, text_auto=".3s")
    fig_k.update_traces(marker_color=PRIMARY, hovertemplate="%{x}<br>R$ %{y:,.2f}<extra></extra>")
    fig_k.update_layout(title="Receita por categoria", separators=",.", margin=dict(t=50, b=10))
    right.plotly_chart(fig_k, width="stretch")


def render_chat(df: pd.DataFrame) -> None:
    from src.agent import ask, get_model

    st.title("💬 Converse com os dados")
    st.caption(f"Modelo: `{get_model()}` via OpenRouter. O Python calcula, a IA só explica.")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    with st.sidebar:
        st.subheader("Exemplos")
        examples = [
            "Qual foi a receita total e o ticket médio em 2025?",
            "Quais são as 3 cidades que mais vendem em Eletrônicos?",
            "Compare o 1º e o 2º semestre de 2025.",
            "Qual a receita média por cliente?",
        ]
        for ex in examples:
            if st.button(ex, width="stretch"):
                st.session_state.pending = ex
        if st.button("Limpar conversa", type="secondary"):
            st.session_state.messages = []
            st.rerun()

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            for call in msg.get("tools", []):
                with st.expander(f"🔧 {call['ferramenta']}"):
                    st.code(call["argumentos"] or "{}", language="json")
                    st.code(json.dumps(json.loads(call["resultado"]), ensure_ascii=False, indent=2), language="json")

    question = st.chat_input("Pergunte sobre as vendas...") or st.session_state.pop("pending", None)
    if not question:
        return

    st.session_state.messages.append({"role": "user", "content": question})
    history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
    with st.spinner("Consultando as ferramentas..."):
        try:
            reply = ask(df, history)
            st.session_state.messages.append({"role": "assistant", "content": reply.text, "tools": reply.tool_calls})
        except Exception as exc:
            st.session_state.messages.append(
                {"role": "assistant", "content": f"⚠️ Não foi possível obter resposta do modelo: `{exc}`. "
                 "O modelo gratuito tem limite de uso; tente novamente em instantes."}
            )
    st.rerun()


def main() -> None:
    if not CLEAN_PATH.exists():
        st.error("Arquivo limpo não encontrado. Rode `python -m src.prepare_data` antes de abrir o app.")
        st.stop()
    df = get_data()
    with st.sidebar:
        st.markdown("## Data Pilot")
        page = st.radio("Menu", ["Painel", "Chat"], label_visibility="collapsed")
        st.divider()
    if page == "Painel":
        render_dashboard(df)
    else:
        render_chat(df)


if __name__ == "__main__":
    main()
