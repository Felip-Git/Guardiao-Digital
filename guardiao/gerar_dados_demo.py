
import random
import sys
from datetime import datetime, timedelta

import pandas as pd

import banco
from analisador import analisar, ajustar_por_contexto, deve_perguntar_contexto
from avaliacao import CONJUNTOS

ACERTO_QUIZ = {"falso_parente": 0.55, "falso_banco": 0.68, "falso_governo": 0.62, "cobranca_falsa": 0.7,
               "entrega_falsa": 0.66, "emprego_falso": 0.8, "investimento_falso": 0.85, "premio_falso": 0.9,
               "link_suspeito": 0.6, "nenhuma": 0.78}
HORAS = [1, 1, 1, 1, 1, 2, 4, 6, 8, 10, 11, 10, 8, 7, 7, 8, 9, 10, 11, 10, 7, 4, 2, 1]


def _registrar(linha, quando, usuarios):
    r = analisar(linha["texto"], usar_ia=False)
    aid = banco.registrar_analise(r, linha["texto"], random.choice(["telegram"] * 4 + ["web"]),
                                  usuario=random.choice(usuarios), origem="demo",
                                  criado_em=quando.isoformat(timespec="seconds"))
    if deve_perguntar_contexto(r) and random.random() < 0.8:
        ctx = "novo" if random.random() < 0.6 else "conhecido"
        novo_risco, _ = ajustar_por_contexto(r, ctx)
        banco.registrar_contexto(aid, ctx, novo_risco)
        r["risco"] = novo_risco
    if r["risco"] == "alto" and random.random() < 0.45:
        banco.marcar_alerta(aid)
    if random.random() < 0.5:
        banco.registrar_feedback(aid, "ajudou" if random.random() < 0.88 else "discordo")


def gerar(n: int = 400, dias: int = 30, semente: int = 42):
    random.seed(semente)
    msgs = pd.concat([pd.read_csv(CONJUNTOS["treino"]), pd.read_csv(CONJUNTOS["teste"])], ignore_index=True)
    pesos = msgs["categoria"].map({"falso_parente": 3, "falso_banco": 3, "falso_governo": 1.5,
                                   "entrega_falsa": 2}).fillna(1).tolist()
    registros = msgs.to_dict("records")
    usuarios = [f"usuario_demo_{i}" for i in range(35)]
    agora = datetime.now()

    for _ in range(n):
        linha = random.choices(registros, weights=pesos)[0]
        hora = random.choices(range(24), weights=HORAS)[0]
        quando = (agora - timedelta(days=random.randint(1, dias - 1))).replace(
            hour=hora, minute=random.randint(0, 59), second=0)
        _registrar(linha, quando, usuarios)

    hoje = [r for r in registros if r["categoria"] in ("falso_parente", "falso_banco", "nenhuma")]
    for _ in range(10):
        _registrar(random.choice(hoje), agora - timedelta(minutes=random.randint(5, 1400)), usuarios)
    inss = [r for r in registros if r["categoria"] == "falso_governo"]
    for _ in range(9):
        _registrar(random.choice(inss), agora - timedelta(minutes=random.randint(5, 1000)), usuarios)

    for _ in range(260):
        linha = random.choice(registros)
        acerta = random.random() < ACERTO_QUIZ.get(linha["categoria"], 0.7)
        resposta = linha["rotulo"] if acerta else ("legitima" if linha["rotulo"] == "golpe" else "golpe")
        quando = agora - timedelta(days=random.randint(0, dias - 1), minutes=random.randint(0, 1400))
        banco.registrar_quiz(random.choice(["telegram", "web"]), random.choice(usuarios), linha["categoria"],
                             linha["rotulo"], resposta, origem="demo",
                             criado_em=quando.isoformat(timespec="seconds"))
    print(f"Dados de demonstração criados em {banco.config.DB_PATH}")


if __name__ == "__main__":
    if "--apagar" in sys.argv:
        banco.apagar_demo()
        print("Registros de demonstração apagados.")
    else:
        gerar()
