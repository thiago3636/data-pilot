"""Camada 1 — Preparação do dado.

Lê data/raw/sales.csv, limpa e grava data/processed/sales_clean.csv
(separador ";" e vírgula como decimal, padrão brasileiro).

Etapas:
1. converte datas (ISO e dd/mm/aaaa);
2. converte preço para número (aceita vírgula decimal);
3. padroniza o status em: concluido, cancelado, pendente;
4. remove linhas duplicadas;
5. cria a coluna revenue = quantity * unit_price.

Uso:
    python -m src.prepare_data
"""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_PATH = ROOT / "data" / "raw" / "sales.csv"
CLEAN_PATH = ROOT / "data" / "processed" / "sales_clean.csv"

CSV_SEP = ";"
CSV_DECIMAL = ","

STATUS_MAP = {
    "concluido": "concluido",
    "completed": "concluido",
    "cancelado": "cancelado",
    "canceled": "cancelado",
    "cancelled": "cancelado",
    "pendente": "pendente",
    "pending": "pendente",
}


def _strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def normalize_status(value: object) -> str:
    key = _strip_accents(str(value)).strip().lower()
    return STATUS_MAP.get(key, "desconhecido")


def parse_dates(series: pd.Series) -> pd.Series:
    text = series.astype(str).str.strip()
    iso = pd.to_datetime(text, format="%Y-%m-%d", errors="coerce")
    br = pd.to_datetime(text, format="%d/%m/%Y", errors="coerce")
    return iso.fillna(br)


def parse_price(series: pd.Series) -> pd.Series:
    text = series.astype(str).str.strip().str.replace(",", ".", regex=False)
    return pd.to_numeric(text, errors="coerce")


def clean(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["order_date"] = parse_dates(out["order_date"])
    out["unit_price"] = parse_price(out["unit_price"])
    out["quantity"] = pd.to_numeric(out["quantity"], errors="coerce")
    out["status"] = out["status"].map(normalize_status)
    for col in ("city", "state", "category", "product", "customer_id", "order_id"):
        out[col] = out[col].astype(str).str.strip()

    out = out.drop_duplicates()
    out = out.drop_duplicates(subset="order_id", keep="first")
    out = out.dropna(subset=["order_date", "unit_price", "quantity"])

    out["quantity"] = out["quantity"].astype(int)
    out["revenue"] = (out["quantity"] * out["unit_price"]).round(2)
    return out.sort_values("order_date").reset_index(drop=True)


def save_clean(df: pd.DataFrame, path: Path = CLEAN_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, sep=CSV_SEP, decimal=CSV_DECIMAL, index=False, date_format="%Y-%m-%d", encoding="utf-8")


def load_clean(path: Path = CLEAN_PATH) -> pd.DataFrame:
    """Lê o arquivo limpo com o mesmo padrão em que foi gravado."""
    df = pd.read_csv(path, sep=CSV_SEP, decimal=CSV_DECIMAL, encoding="utf-8", parse_dates=["order_date"])
    return df


def main() -> None:
    raw = pd.read_csv(RAW_PATH, dtype=str, encoding="utf-8")
    cleaned = clean(raw)
    save_clean(cleaned)
    print(f"Bruto: {len(raw)} linhas | Limpo: {len(cleaned)} linhas | Removidas: {len(raw) - len(cleaned)}")
    print(cleaned["status"].value_counts().to_string())
    print(f"Arquivo gravado em {CLEAN_PATH}")


if __name__ == "__main__":
    main()
