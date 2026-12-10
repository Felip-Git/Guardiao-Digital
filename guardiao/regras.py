
import re
import unicodedata

from links import analisar_links

CATEGORIAS = {
    "falso_parente": "Falso parente ou amigo",
    "falso_banco": "Falso banco ou cartão",
    "falso_governo": "Falso órgão do governo (INSS, gov.br, Receita, Detran)",
    "premio_falso": "Prêmio ou sorteio falso",
    "emprego_falso": "Emprego ou renda extra falsa",
    "cobranca_falsa": "Cobrança ou dívida falsa",
    "entrega_falsa": "Falsa entrega ou taxa dos Correios",
    "investimento_falso": "Investimento milagroso",
    "link_suspeito": "Link suspeito",
    "nenhuma": "Nenhum golpe identificado",
}

PADROES_CATEGORIA = {
    "falso_parente": [
        r"troquei de numero", r"numero novo", r"meu novo numero", r"salva (esse|este|meu)",
        r"(celular|telefone) (quebrou|caiu|foi roubado)", r"me empresta", r"preciso de um favor",
        r"\boi (mae|pai|vo|vovo|tia|tio)\b", r"(consegue|pode) (fazer|me fazer|mandar) um pix",
        r"depois (eu )?te devolvo", r"nao (posso|consigo) (falar|atender) agora",
        r"perdi (meu |o )?celular", r"chave (pix )?nova|nessa chave", r"pediu pra (eu )?te avisar",
        r"mandei por engano", r"codigo que chegou",
    ],
    "falso_banco": [
        r"conta (foi |sera )?(bloqueada|suspensa|desativada)", r"compra (nao reconhecida|suspeita)",
        r"central de (seguranca|atendimento)", r"cartao (foi )?(clonado|bloqueado)",
        r"atualiz\w* (seus |os )?(dados|cadastro)", r"\btoken\b", r"chave de seguranca",
        r"estorno", r"pontos (do cartao|vao expirar|expiram)", r"limite (aumentado|liberado)",
        r"transferencia .*agendada", r"nao reconhece",
    ],
    "falso_governo": [
        r"\binss\b", r"gov\.?br", r"receita federal", r"cpf (esta |foi )?(irregular|bloqueado|suspenso|cancelado)",
        r"restituicao", r"beneficio (sera |foi )?(suspenso|bloqueado|cancelado)", r"prova de vida",
        r"valores a receber", r"\bdetran\b", r"cnh (sera |foi )?(suspensa|cancelada)", r"\bfgts\b",
    ],
    "premio_falso": [
        r"parabens", r"(foi|voce foi|seu numero foi) (sorteado|selecionado|contemplado)",
        r"\bganhou\b", r"premio", r"resgat\w*", r"brinde", r"gratis", r"ultimas unidades",
    ],
    "emprego_falso": [
        r"renda extra", r"trabalh\w* (de|em) casa", r"curtir (videos|posts)", r"avaliar produtos",
        r"ganhe (ate )?r\$", r"por dia", r"tarefas simples", r"vaga (disponivel|aberta) .*whats",
        r"vagas? limitadas", r"pagar o cadastro",
    ],
    "cobranca_falsa": [
        r"(divida|debito)s? (em aberto|pendente|vencid)", r"protesto", r"nome (sujo|negativado)",
        r"\bserasa\b", r"boleto (vencido|em atraso)", r"acordo", r"quitar", r"acao judicial",
        r"\bem atraso\b", r"religacao", r"\bipva\b", r"(corte|cortad\w*) (hoje|da luz|do fornecimento)",
    ],
    "entrega_falsa": [
        r"correios", r"encomenda", r"(taxa|tributo|imposto) (de entrega|alfandeg\w*|de importacao)",
        r"(pacote|objeto|encomenda) (retid|parad|aguardando)", r"rastreio",
    ],
    "investimento_falso": [
        r"lucro garantido", r"rend\w* \d+ ?% ao dia", r"cripto\w*", r"bitcoin", r"retorno garantido",
        r"dobr\w* (o )?seu dinheiro", r"investimento (seguro|sem risco)",
        r"(coloque|invista|aplique) r\$ ?[\d\.]+ .*receba",
    ],
}

SINAIS_GERAIS = [
    ("urgencia", r"urgente|imediatamente|agora mesmo|hoje ainda|ultim[ao]s? (horas|chance|dia|vagas)|vagas limitadas|responda hoje|em ate \d+ ?(h|horas|minutos)|prazo", 1.5,
     "pede pressa, para você não ter tempo de pensar"),
    ("pede_dinheiro", r"\bpix\b|transfer\w*|deposit\w*|pag(ar|ue|amento)|taxa|boleto", 1.5,
     "pede dinheiro ou pagamento"),
    ("pede_codigo", r"codigo|senha|token|\d ?digitos|codigo de verificacao|me (passa|manda|envia) o codigo", 3.0,
     "pede código ou senha, que nunca devem ser passados"),
    ("ameaca", r"bloque\w*|suspens\w*|cancel\w*|protesto|multa|negativ\w*|perder\w*|expira\w*|cortad\w*|apreens\w*", 1.5,
     "faz ameaça de bloqueio, multa ou perda"),
    ("oferta_boa_demais", r"gratis|ganhou|premio|garantido|sorteado|r\$ ?\d{3,}", 1.0,
     "oferece algo bom demais para ser verdade"),
    ("clique_link", r"clique|acesse|entre no link|link abaixo|toque no link", 1.0,
     "pede para clicar em um link"),
    ("segredo", r"nao conta|segredo|so entre nos|nao fala pra ninguem", 2.0,
     "pede segredo"),
]

CONSELHOS = {
    "falso_parente": [
        "Não faça nenhum Pix agora.",
        "Ligue para o número antigo da pessoa ou para outro parente e confirme.",
        "Faça uma pergunta que só a pessoa verdadeira saberia responder.",
    ],
    "falso_banco": [
        "Não clique no link e não ligue para números da mensagem.",
        "Abra o aplicativo do banco por conta própria ou ligue para o número atrás do seu cartão.",
        "O banco nunca pede senha, código ou token por mensagem.",
    ],
    "falso_governo": [
        "Não clique no link.",
        "Acesse você mesmo o site gov.br ou o aplicativo Meu INSS para conferir.",
        "Órgãos do governo não cobram taxas por mensagem de WhatsApp ou SMS.",
    ],
    "premio_falso": [
        "Não clique e não pague nenhuma taxa para 'liberar' prêmio.",
        "Se você não se inscreveu em sorteio, desconfie.",
    ],
    "emprego_falso": [
        "Não pague nada para conseguir uma vaga.",
        "Desconfie de ganhos altos por tarefas fáceis.",
    ],
    "cobranca_falsa": [
        "Não pague boletos recebidos por mensagem sem conferir.",
        "Consulte a dívida direto no site oficial da empresa ou do Serasa.",
    ],
    "entrega_falsa": [
        "Não pague taxas por link de mensagem.",
        "Confira o rastreio no site oficial dos Correios ou da loja.",
    ],
    "investimento_falso": [
        "Não existe lucro garantido. Não envie dinheiro.",
        "Converse com alguém de confiança antes de investir.",
    ],
    "link_suspeito": [
        "Não clique no link.",
        "Se quiser conferir, entre no site oficial digitando o endereço você mesmo.",
    ],
    "nenhuma": [
        "Não encontrei sinais fortes de golpe, mas fique atento.",
        "Na dúvida, confirme com a pessoa ou empresa por outro meio.",
    ],
}

GERAL_SEMPRE = "Nunca passe senhas ou códigos que chegam por SMS."

CONSELHOS_MEDIO = {
    "falso_parente": [
        "Pode ser a pessoa mesmo. Antes de enviar dinheiro, ligue para o número que você já conhece.",
        "Se ela não atender ou der desculpas para não falar, desconfie.",
    ],
}

PADRAO_NUMERO_NOVO = r"troquei de (numero|celular)|numero novo|novo numero|salva (esse|este|meu)|(celular|telefone) (quebrou|caiu|foi roubado)|perdi (meu |o )?celular"


PADRAO_PEDIDO_PESSOAL = r"\b(me )?(faz|faca|fazer|manda|mande|mandar|envia|enviar|empresta|transfere)\b.{0,25}\b(pix|dinheiro|reais|r\$)|me empresta|preciso de (\d+|r\$|um dinheiro|uma grana)"


def conselhos(risco: str, categoria: str) -> list[str]:
    if risco == "medio" and categoria in CONSELHOS_MEDIO:
        base = CONSELHOS_MEDIO[categoria]
    else:
        base = CONSELHOS[categoria]
    return list(base) + ([GERAL_SEMPRE] if risco != "baixo" else [])


def normalizar(texto: str) -> str:
    t = unicodedata.normalize("NFKD", (texto or "").lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def analisar_por_regras(texto: str) -> dict:
    t = normalizar(texto)
    sinais, ids, pontos = [], [], 0.0

    for nome, padrao, peso, explicacao in SINAIS_GERAIS:
        if re.search(padrao, t):
            sinais.append(explicacao)
            ids.append(nome)
            pontos += peso
    if re.search(PADRAO_NUMERO_NOVO, t):
        ids.append("numero_novo")
    if re.search(PADRAO_PEDIDO_PESSOAL, t):
        ids.append("pedido_pessoal")

    pontos_cat = {}
    for cat, padroes in PADROES_CATEGORIA.items():
        n = sum(1 for p in padroes if re.search(p, t))
        if n:
            pontos_cat[cat] = n
    if pontos_cat:
        pontos += min(max(pontos_cat.values()), 3) * 1.5

    if re.search(r"nao (compartilhe|passe|informe) (este|esse|o) codigo|nunca pede", t) and not re.search(r"me (passa|manda|envia|informe)", t):
        pontos -= 3

    info_links = analisar_links(texto)
    for l in info_links["links"]:
        sinais.extend(l["sinais"])
    pontos += info_links["pontos"]

    if pontos >= 5:
        risco = "alto"
    elif pontos >= 3:
        risco = "medio"
    else:
        risco = "baixo"

    if risco == "baixo":
        categoria = "nenhuma"
    elif pontos_cat:
        categoria = max(pontos_cat, key=pontos_cat.get)
    elif info_links["pontos"] > 0:
        categoria = "link_suspeito"
    else:
        categoria = "nenhuma"

    sinais = list(dict.fromkeys(sinais))
    return {
        "risco": risco,
        "categoria": categoria,
        "pontuacao": round(pontos, 1),
        "sinais": sinais,
        "sinais_ids": ids,
        "explicacao": montar_explicacao(risco, categoria, sinais),
        "o_que_fazer": conselhos(risco, categoria),
        "qtd_links": info_links["qtd_links"],
        "pontos_links": info_links["pontos"],
        "metodo": "regras",
    }


def montar_explicacao(risco: str, categoria: str, sinais: list[str]) -> str:
    if risco == "baixo":
        return "Esta mensagem não mostra os sinais mais comuns de golpe."
    inicio = {
        "alto": "Esta mensagem tem muitos sinais de golpe",
        "medio": "Esta mensagem pode ser verdadeira, mas tem sinais comuns em golpes",
    }[risco]
    tipo = CATEGORIAS.get(categoria, "")
    texto = f"{inicio}"
    if categoria not in ("nenhuma",):
        texto += f" (parece ser: {tipo.lower()})"
    if sinais:
        texto += ". Ela " + "; ".join(sinais[:3]) + "."
    else:
        texto += "."
    return texto
