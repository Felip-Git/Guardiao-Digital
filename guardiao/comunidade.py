
from datetime import datetime, timedelta

import pandas as pd

from regras import CATEGORIAS, CONSELHOS

MIN_OCORRENCIAS = 3
FATOR_ALTA = 2.0

DICAS = [
    "🔐 *Código que chega por SMS é como a chave de casa.* Ninguém de verdade vai pedir: nem banco, nem WhatsApp, nem parente.",
    "📞 *Pediram dinheiro por mensagem?* Ligue para a pessoa no número que você já conhece antes de fazer qualquer Pix.",
    "🏦 *O banco não liga pedindo para você fazer transferência \"de segurança\".* Desligue e ligue você mesmo para o número do cartão.",
    "🔗 *Não clique em links de mensagens de cobrança.* Abra o aplicativo oficial ou digite o endereço do site você mesmo.",
    "🎁 *Ganhou um prêmio sem ter participado de sorteio?* É golpe. Ninguém cobra taxa para entregar prêmio.",
    "🛡️ *Ative a verificação em duas etapas do WhatsApp:* Configurações → Conta → Confirmação em duas etapas. Isso dificulta que roubem sua conta.",
    "🏛️ *O INSS e o gov.br não mandam link por WhatsApp para prova de vida ou benefício.* Confira pelo aplicativo Meu INSS ou ligue 135.",
    "⏰ *Pressa é o maior sinal de golpe.* Se a mensagem diz \"urgente\" ou \"só hoje\", pare e converse com alguém de confiança.",
    "📦 *Os Correios não cobram taxa por mensagem com link.* Confira o rastreio no site oficial ou no app.",
    "💬 *Na dúvida, encaminhe para o Guardião Digital ou mostre para um familiar.* Perguntar nunca é vergonha.",
]


def dica_da_semana(data: datetime | None = None) -> str:
    semana = int((data or datetime.now()).strftime("%V"))
    return DICAS[semana % len(DICAS)]


def detectar_ondas(df: pd.DataFrame, agora: datetime | None = None) -> pd.DataFrame:

    colunas = ["categoria", "casos_24h", "media_diaria", "fator"]
    if df.empty:
        return pd.DataFrame(columns=colunas)
    agora = agora or datetime.now()
    golpes = df[(df["categoria"] != "nenhuma") & (df["risco"] != "baixo")]
    ult = golpes[golpes["criado_em"] >= agora - timedelta(hours=24)]
    ant = golpes[(golpes["criado_em"] < agora - timedelta(hours=24)) &
                 (golpes["criado_em"] >= agora - timedelta(days=15))]
    linhas = []
    for cat, n in ult["categoria"].value_counts().items():
        media = (ant["categoria"] == cat).sum() / 14
        fator = n / media if media > 0 else float(n)
        if n >= MIN_OCORRENCIAS and fator >= FATOR_ALTA:
            linhas.append({"categoria": cat, "casos_24h": int(n), "media_diaria": round(media, 1),
                           "fator": round(fator, 1)})
    return pd.DataFrame(linhas, columns=colunas).sort_values("fator", ascending=False)


def mensagem_onda(categoria: str, casos: int) -> str:
    conselhos = CONSELHOS.get(categoria, CONSELHOS["link_suspeito"])
    return (f"⚠️ *Aviso preventivo do Guardião Digital*\n\n"
            f"Nas últimas 24 horas, muitas pessoas receberam o golpe: *{CATEGORIAS[categoria]}* "
            f"({casos} casos analisados).\n\nSe receber algo parecido:\n"
            + "\n".join(f"• {c}" for c in conselhos[:3])
            + "\n\n_Para parar de receber avisos, envie /parar._")
