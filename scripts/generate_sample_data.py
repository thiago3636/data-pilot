"""Gera a base bruta de vendas (data/raw/sales.csv) com sujeiras propositais.

A base simula as vendas de uma loja de varejo entre jan/2024 e dez/2025 e
inclui problemas comuns de dados reais para exercitar a etapa de limpeza:

- datas em dois formatos (ISO e dd/mm/aaaa);
- status escritos de formas diferentes (maiúsculas, acentos, inglês, espaços);
- preços com vírgula decimal em parte das linhas;
- linhas duplicadas.

Uso:
    python scripts/generate_sample_data.py
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

SEED = 42
N_ORDERS = 2400
N_CUSTOMERS = 420
START = date(2024, 1, 1)
END = date(2025, 12, 31)

OUTPUT = Path(__file__).resolve().parents[1] / "data" / "raw" / "sales.csv"

CITIES = [
    ("São Paulo", "SP", 0.24),
    ("Rio de Janeiro", "RJ", 0.16),
    ("Belo Horizonte", "MG", 0.11),
    ("Curitiba", "PR", 0.09),
    ("Porto Alegre", "RS", 0.08),
    ("Salvador", "BA", 0.08),
    ("Recife", "PE", 0.07),
    ("Fortaleza", "CE", 0.06),
    ("Brasília", "DF", 0.06),
    ("Goiânia", "GO", 0.05),
]

CATALOG = {
    "Eletrônicos": [("Fone Bluetooth", 189.90), ("Smartwatch", 649.00), ("Caixa de Som", 299.90), ("Carregador Turbo", 89.90)],
    "Casa": [("Jogo de Panelas", 459.00), ("Luminária LED", 129.90), ("Organizador", 59.90), ("Cafeteira", 349.00)],
    "Moda": [("Camiseta Básica", 69.90), ("Tênis Casual", 299.00), ("Jaqueta Jeans", 239.90), ("Mochila", 179.90)],
    "Esportes": [("Garrafa Térmica", 99.90), ("Tapete de Yoga", 139.90), ("Halter 5kg", 119.00), ("Bicicleta Ergométrica", 1290.00)],
    "Livros": [("Livro de Negócios", 59.90), ("Romance", 44.90), ("Livro Técnico", 129.00), ("HQ", 39.90)],
}
CATEGORY_WEIGHTS = [0.28, 0.22, 0.22, 0.16, 0.12]

STATUS_VARIANTS = {
    "concluido": ["Concluído", "concluido", "CONCLUIDO", "completed", " Concluído "],
    "cancelado": ["Cancelado", "cancelado", "CANCELED", "cancelled "],
    "pendente": ["Pendente", "pendente", "pending"],
}
STATUS_WEIGHTS = {"concluido": 0.86, "cancelado": 0.09, "pendente": 0.05}


def _random_date(rng: random.Random) -> date:
    span = (END - START).days
    # leve sazonalidade: mais vendas em nov/dez
    while True:
        d = START + timedelta(days=rng.randint(0, span))
        if d.month in (11, 12) or rng.random() < 0.82:
            return d


def build() -> pd.DataFrame:
    rng = random.Random(SEED)
    customers = []
    for i in range(1, N_CUSTOMERS + 1):
        city, state, _ = rng.choices(CITIES, weights=[c[2] for c in CITIES])[0]
        customers.append((f"C{i:04d}", city, state))

    rows = []
    for i in range(1, N_ORDERS + 1):
        customer_id, city, state = rng.choice(customers)
        category = rng.choices(list(CATALOG), weights=CATEGORY_WEIGHTS)[0]
        product, price = rng.choice(CATALOG[category])
        quantity = rng.choices([1, 2, 3, 4], weights=[0.62, 0.24, 0.10, 0.04])[0]
        status_key = rng.choices(list(STATUS_WEIGHTS), weights=list(STATUS_WEIGHTS.values()))[0]
        d = _random_date(rng)

        date_str = d.isoformat() if rng.random() < 0.7 else d.strftime("%d/%m/%Y")
        price_str = f"{price:.2f}" if rng.random() < 0.75 else f"{price:.2f}".replace(".", ",")

        rows.append(
            {
                "order_id": f"P{i:05d}",
                "order_date": date_str,
                "customer_id": customer_id,
                "city": city,
                "state": state,
                "category": category,
                "product": product,
                "quantity": quantity,
                "unit_price": price_str,
                "status": rng.choice(STATUS_VARIANTS[status_key]),
            }
        )

    df = pd.DataFrame(rows)
    duplicates = df.sample(n=60, random_state=SEED)
    df = pd.concat([df, duplicates], ignore_index=True).sample(frac=1, random_state=SEED)
    return df.reset_index(drop=True)


if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    data = build()
    data.to_csv(OUTPUT, index=False, encoding="utf-8")
    print(f"{len(data)} linhas gravadas em {OUTPUT}")
