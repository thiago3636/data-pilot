"""Camada 4 — Agente de chat via OpenRouter (sem framework de agentes).

Fluxo de cada pergunta:
1. envia histórico + lista de ferramentas ao modelo;
2. se o modelo pedir ferramentas (tool_calls), o Python executa cada uma
   e devolve o resultado como mensagem "tool";
3. repete até o modelo responder em texto (ou atingir o limite de rodadas).

O modelo só explica números que vieram das ferramentas.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

import pandas as pd
from dotenv import load_dotenv
from openai import OpenAI

from src.tools import TOOL_SCHEMAS, run_tool

load_dotenv()

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "openrouter/free"
MAX_ROUNDS = 5

SYSTEM_PROMPT = """Você é o Data Pilot, assistente de análise de vendas de uma loja de varejo.

Regras obrigatórias:
- Responda sempre em português do Brasil, de forma objetiva.
- NUNCA invente, estime ou calcule números por conta própria. Todo número da resposta deve vir de uma ferramenta.
- Para qualquer pergunta sobre vendas, chame a ferramenta adequada antes de responder.
- Se a pergunta citar um período (ano, mês, semestre), converta para datas AAAA-MM-DD e passe nos parâmetros.
- Se não souber o nome exato de uma categoria ou o período disponível, chame listar_categorias.
- Formate valores em reais como R$ 1.234,56 e percentuais com vírgula (ex.: 8,5%).
- Se nenhuma ferramenta responder à pergunta, diga isso claramente em vez de improvisar.
"""


@dataclass
class AgentReply:
    text: str
    tool_calls: list[dict[str, Any]] = field(default_factory=list)


def get_client() -> OpenAI:
    api_key = os.getenv("OPENROUTER_API_KEY")
    if not api_key:
        raise RuntimeError("OPENROUTER_API_KEY não encontrada. Copie .env.example para .env e informe sua chave.")
    return OpenAI(base_url=OPENROUTER_BASE_URL, api_key=api_key)


def get_model() -> str:
    return os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL)


def ask(
    df: pd.DataFrame,
    history: list[dict[str, str]],
    client: OpenAI | None = None,
    model: str | None = None,
) -> AgentReply:
    """Responde à última pergunta do histórico usando chamada de ferramentas.

    history: lista de mensagens {"role": "user"|"assistant", "content": str}.
    """
    client = client or get_client()
    model = model or get_model()
    messages: list[dict[str, Any]] = [{"role": "system", "content": SYSTEM_PROMPT}, *history]
    executed: list[dict[str, Any]] = []

    for _ in range(MAX_ROUNDS):
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            tools=TOOL_SCHEMAS,
            tool_choice="auto",
            temperature=0,
        )
        message = response.choices[0].message
        calls = message.tool_calls or []

        if not calls:
            return AgentReply(text=(message.content or "").strip() or "Não consegui gerar uma resposta.", tool_calls=executed)

        messages.append(
            {
                "role": "assistant",
                "content": message.content or "",
                "tool_calls": [
                    {
                        "id": call.id,
                        "type": "function",
                        "function": {"name": call.function.name, "arguments": call.function.arguments or "{}"},
                    }
                    for call in calls
                ],
            }
        )
        for call in calls:
            result = run_tool(df, call.function.name, call.function.arguments)
            executed.append({"ferramenta": call.function.name, "argumentos": call.function.arguments, "resultado": result})
            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    return AgentReply(
        text="Atingi o limite de chamadas de ferramenta sem chegar a uma resposta. Tente reformular a pergunta.",
        tool_calls=executed,
    )
