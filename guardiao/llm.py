
import json
import re

import requests

import config
from regras import CATEGORIAS

PROMPT_SISTEMA = f"""Você é o Guardião Digital, um assistente que ajuda pessoas idosas e pessoas com pouca
familiaridade com tecnologia a identificar golpes em mensagens de WhatsApp, SMS e e-mail no Brasil.

Analise a mensagem recebida pelo usuário e responda SOMENTE com um JSON válido, neste formato:
{{
  "risco": "alto" | "medio" | "baixo",
  "categoria": uma destas chaves: {", ".join(CATEGORIAS.keys())},
  "sinais": [lista curta de sinais de golpe encontrados, em linguagem simples],
  "explicacao": "2 ou 3 frases curtas explicando o motivo",
  "o_que_fazer": [2 a 4 orientações práticas e curtas]
}}

Regras:
- Linguagem simples, respeitosa e direta. Não infantilize e não use termos técnicos.
- Não seja alarmista com mensagens comuns (conversa de família, avisos legítimos sem link estranho e sem pedido de dinheiro ou código).
- Golpes comuns no Brasil: falso parente com número novo pedindo Pix, falsa central do banco, falso INSS/gov.br/Receita,
  falsa taxa dos Correios, prêmio falso, emprego de renda extra fácil, cobrança falsa, investimento com lucro garantido.
- Pedido de senha, código de verificação ou token é sempre risco alto.
- Considere a análise automática de links fornecida junto com a mensagem.
- Nunca peça dados pessoais, senhas ou códigos ao usuário.
- Oriente sempre a conferir por um canal oficial que o próprio usuário procure (app do banco, gov.br, ligar para o parente).
"""


def _extrair_json(texto: str) -> dict:
    texto = texto.strip()
    texto = re.sub(r"^```(?:json)?|```$", "", texto, flags=re.MULTILINE).strip()
    inicio, fim = texto.find("{"), texto.rfind("}")
    return json.loads(texto[inicio : fim + 1])


def _montar_mensagem(texto: str, info_links: dict) -> str:
    resumo_links = "Nenhum link encontrado."
    if info_links["links"]:
        partes = []
        for l in info_links["links"]:
            s = "; ".join(l["sinais"]) or "nenhum sinal automático"
            partes.append(f"- {l['dominio']}: {s}")
        resumo_links = "\n".join(partes)
    return f"Mensagem recebida pelo usuário:\n\"\"\"\n{texto}\n\"\"\"\n\nAnálise automática de links:\n{resumo_links}"


def chamar_llm(texto: str, info_links: dict, timeout: int = 30) -> dict:
    prov, modelo = config.LLM_PROVIDER, config.modelo_ativo()
    usuario = _montar_mensagem(texto, info_links)

    if prov == "gemini":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
        r = requests.post(
            url,
            headers={"x-goog-api-key": config.GEMINI_API_KEY},
            json={
                "systemInstruction": {"parts": [{"text": PROMPT_SISTEMA}]},
                "contents": [{"role": "user", "parts": [{"text": usuario}]}],
                "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
            },
            timeout=timeout,
        )
        r.raise_for_status()
        saida = r.json()["candidates"][0]["content"]["parts"][0]["text"]

    elif prov == "openai":
        r = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {config.OPENAI_API_KEY}"},
            json={
                "model": modelo,
                "temperature": 0.2,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": PROMPT_SISTEMA},
                    {"role": "user", "content": usuario},
                ],
            },
            timeout=timeout,
        )
        r.raise_for_status()
        saida = r.json()["choices"][0]["message"]["content"]

    elif prov == "anthropic":
        r = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={
                "x-api-key": config.ANTHROPIC_API_KEY,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            json={
                "model": modelo,
                "max_tokens": 800,
                "temperature": 0.2,
                "system": PROMPT_SISTEMA,
                "messages": [{"role": "user", "content": usuario}],
            },
            timeout=timeout,
        )
        r.raise_for_status()
        saida = r.json()["content"][0]["text"]
    else:
        raise RuntimeError("Nenhum provedor de IA configurado")

    dados = _extrair_json(saida)
    risco = str(dados.get("risco", "medio")).lower().replace("é", "e")
    if risco not in ("alto", "medio", "baixo"):
        risco = "medio"
    categoria = dados.get("categoria", "nenhuma")
    if categoria not in CATEGORIAS:
        categoria = "nenhuma"
    return {
        "risco": risco,
        "categoria": categoria,
        "sinais": list(dados.get("sinais", []))[:6],
        "explicacao": str(dados.get("explicacao", "")),
        "o_que_fazer": list(dados.get("o_que_fazer", []))[:4],
    }
