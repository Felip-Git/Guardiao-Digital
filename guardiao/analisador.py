
import time

import config
from links import analisar_links
from regras import CATEGORIAS, GERAL_SEMPRE, analisar_por_regras

ORDEM_RISCO = {"baixo": 0, "medio": 1, "alto": 2}


def analisar(texto: str, usar_ia: bool | None = None) -> dict:
    inicio = time.perf_counter()
    resultado_regras = analisar_por_regras(texto)
    if usar_ia is None:
        usar_ia = config.llm_configurado()

    resultado = resultado_regras
    erro_ia = None
    if usar_ia:
        try:
            from llm import chamar_llm

            info_links = analisar_links(texto)
            r = chamar_llm(texto, info_links)
            r["qtd_links"] = resultado_regras["qtd_links"]
            r["pontos_links"] = resultado_regras["pontos_links"]
            r["pontuacao"] = resultado_regras["pontuacao"]
            r["metodo"] = "ia"
            
            if r["pontos_links"] >= 3 and ORDEM_RISCO[r["risco"]] < 2:
                r["risco"] = "alto"
                r["metodo"] = "ia+regras"
                if r["categoria"] == "nenhuma":
                    r["categoria"] = "link_suspeito"
            if r["risco"] != "baixo" and GERAL_SEMPRE not in r["o_que_fazer"]:
                r["o_que_fazer"].append(GERAL_SEMPRE)
            resultado = r
        except Exception as e:  
            erro_ia = f"{type(e).__name__}: {e}"[:200]
            resultado = dict(resultado_regras, metodo="regras (IA indisponível)")

    ids = resultado_regras.get("sinais_ids", [])
    resultado["sinais_ids"] = ids
    resultado["pede_dinheiro"] = "pede_dinheiro" in ids or resultado["categoria"] == "falso_parente"
    resultado["numero_novo"] = "numero_novo" in ids
    resultado["tempo_ms"] = int((time.perf_counter() - inicio) * 1000)
    resultado["categoria_nome"] = CATEGORIAS.get(resultado["categoria"], resultado["categoria"])
    resultado["erro_ia"] = erro_ia
    return resultado


EMOJI = {"alto": "🔴", "medio": "🟡", "baixo": "🟢"}
TITULO = {
    "alto": "ALTO RISCO DE GOLPE",
    "medio": "ATENÇÃO: CONFIRME ANTES DE AGIR",
    "baixo": "NÃO PARECE GOLPE",
}


def formatar_resposta(r: dict) -> str:

    linhas = [f"{EMOJI[r['risco']]} *{TITULO[r['risco']]}*", ""]
    if r["risco"] != "baixo" and r["categoria"] != "nenhuma":
        linhas.append(f"Tipo: {r['categoria_nome']}")
        linhas.append("")
    linhas.append(r["explicacao"])
    linhas.append("")
    linhas.append("*O que fazer:*")
    for i, passo in enumerate(r["o_que_fazer"], 1):
        linhas.append(f"{i}. {passo}")
    return "\n".join(linhas)



PERGUNTA_CONTEXTO = "📱 *Essa mensagem veio de qual número?*"


def deve_perguntar_contexto(r: dict) -> bool:

    ids = r.get("sinais_ids", [])
    pessoal = "pedido_pessoal" in ids or r["categoria"] == "falso_parente"
    return pessoal and not r.get("numero_novo", False)


def ajustar_por_contexto(r: dict, contexto: str) -> tuple[str, str]:

    if contexto == "novo":
        return "alto", (
            "🔴 *Número novo pedindo dinheiro é o sinal mais comum do golpe do falso parente.*\n\n"
            "1. Não faça o Pix agora.\n"
            "2. Ligue para o número *antigo* da pessoa, aquele que você já tinha salvo.\n"
            "3. Se não conseguir falar, pergunte a outro parente.")
    
    if "pede_codigo" in r.get("sinais_ids", []) or r.get("pontos_links", 0) >= 3:
        return r["risco"], (
            "Mesmo vindo de um número conhecido, essa mensagem pede código ou tem link suspeito. "
            "Contas de WhatsApp podem ser invadidas. *Ligue para a pessoa antes de qualquer coisa.*")
    return "medio" if r["risco"] == "alto" else r["risco"], (
        "🟡 Se veio do número que você já tem salvo, é mais provável que seja a pessoa mesmo.\n\n"
        "Ainda assim, se o pedido for com pressa ou estranho, *faça uma ligação rápida* para confirmar. "
        "Golpistas às vezes invadem o WhatsApp de conhecidos.")


if __name__ == "__main__":
    import sys

    msg = " ".join(sys.argv[1:]) or "Oi mãe, troquei de número. Salva esse aqui. Consegue me fazer um Pix urgente?"
    res = analisar(msg)
    print(formatar_resposta(res))
    print(f"\n[método: {res['metodo']} | pontuação regras: {res['pontuacao']} | {res['tempo_ms']} ms]")
