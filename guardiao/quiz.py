
import random

import pandas as pd

from avaliacao import CONJUNTOS
from links import extrair_urls
from regras import CATEGORIAS, CONSELHOS, analisar_por_regras

_MENSAGENS = None


def mensagens() -> pd.DataFrame:
    global _MENSAGENS
    if _MENSAGENS is None:
        _MENSAGENS = pd.concat([pd.read_csv(CONJUNTOS["treino"]), pd.read_csv(CONJUNTOS["teste"])],
                               ignore_index=True)
    return _MENSAGENS


def sortear(excluir: set | None = None) -> tuple[int, dict]:
    df = mensagens()
    opcoes = [i for i in df.index if not excluir or i not in excluir]
    i = random.choice(opcoes or list(df.index))
    return int(i), df.loc[i].to_dict()


def corrigir(indice: int, resposta: str) -> dict:

    m = mensagens().loc[indice]
    acertou = m["rotulo"] == resposta
    r = analisar_por_regras(m["texto"])
    if m["rotulo"] == "golpe":
        titulo = "✅ Acertou! Era golpe." if acertou else "❌ Cuidado: era golpe."
        corpo = f"Tipo: {CATEGORIAS[m['categoria']]}."
        if r["sinais"]:
            corpo += "\n\nSinais que entregam o golpe:\n" + "\n".join(f"• {s}" for s in r["sinais"][:4])
        corpo += f"\n\nDica: {r['o_que_fazer'][0] if r['risco'] != 'baixo' else 'desconfie de pedidos de dinheiro, códigos e links.'}"
    else:
        titulo = "✅ Acertou! Era uma mensagem normal." if acertou else "🙂 Essa era uma mensagem normal."
        corpo = ("Ela não pede dinheiro, senha ou código, não tem link estranho e não cria pressa."
                 if not acertou else "Não pede dinheiro, senha ou código e não tem link estranho.")
    return {"acertou": bool(acertou), "titulo": titulo, "explicacao": corpo,
            "categoria": m["categoria"], "rotulo": m["rotulo"]}


def texto_seguro(texto: str) -> str:

    for u in extrair_urls(texto):
        texto = texto.replace(u, u.replace(".", "\u2024"))
    return texto
