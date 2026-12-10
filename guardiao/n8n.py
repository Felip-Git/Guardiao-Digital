
import threading
from datetime import datetime

import requests

import config


def _enviar(payload: dict):
    try:
        requests.post(config.N8N_WEBHOOK_URL, json=payload, timeout=5)
    except requests.RequestException as e:
        print("n8n indisponível:", type(e).__name__)


def notificar(evento: str, **dados):
    if not config.N8N_WEBHOOK_URL:
        return
    payload = {"evento": evento, "criado_em": datetime.now().isoformat(timespec="seconds"), **dados}
    threading.Thread(target=_enviar, args=(payload,), daemon=True).start()


def dados_analise(r: dict, analise_id: int, canal: str, usuario_hash: str | None) -> dict:

    return {
        "analise_id": analise_id, "canal": canal, "usuario": usuario_hash,
        "risco": r["risco"], "categoria": r["categoria"], "categoria_nome": r.get("categoria_nome"),
        "metodo": r["metodo"], "qtd_links": r.get("qtd_links", 0),
        "pede_dinheiro": bool(r.get("pede_dinheiro")),
    }
