
from datetime import datetime, timedelta

import banco
from regras import CATEGORIAS


def gerar_relatorio(dias: int = 7, incluir_demo: bool = False) -> str:
    df = banco.carregar_analises(incluir_demo=incluir_demo)
    limite = datetime.now() - timedelta(days=dias)
    if not df.empty:
        df = df[df["criado_em"] >= limite]
    if df.empty:
        return f"📊 Relatório dos últimos {dias} dias\n\nNenhuma mensagem analisada no período."

    total = len(df)
    altos = int((df["risco"] == "alto").sum())
    medios = int((df["risco"] == "medio").sum())
    alertas = int(df["alerta_enviado"].sum())
    golpes = df[df["categoria"] != "nenhuma"]
    top = golpes["categoria"].value_counts().head(3)
    com_fb = df["feedback"].notna().sum()
    ajudou = (df["feedback"] == "ajudou").sum()

    linhas = [
        f"📊 Relatório dos últimos {dias} dias",
        "",
        f"Mensagens analisadas: {total}",
        f"Alto risco: {altos} ({altos / total:.0%})",
        f"Risco médio: {medios} ({medios / total:.0%})",
        f"Alertas enviados a familiares: {alertas}",
    ]
    if len(top):
        linhas += ["", "Golpes mais comuns:"]
        linhas += [f"{i}. {CATEGORIAS[c]}: {n}" for i, (c, n) in enumerate(top.items(), 1)]
    if com_fb:
        linhas += ["", f"Avaliações dos usuários: {ajudou / com_fb:.0%} disseram que a análise ajudou ({com_fb} respostas)"]
    return "\n".join(linhas)


if __name__ == "__main__":
    print(gerar_relatorio(incluir_demo=True))
