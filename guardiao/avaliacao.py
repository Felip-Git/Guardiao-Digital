
import sys
from pathlib import Path

import pandas as pd

from analisador import analisar

PASTA = Path(__file__).parent / "dados"
CONJUNTOS = {
    "treino": PASTA / "mensagens_rotuladas.csv",
    "teste": PASTA / "mensagens_teste.csv",
}


def avaliar(usar_ia: bool = False, progresso=None, conjunto: str = "teste") -> tuple[pd.DataFrame, dict]:
    df = pd.read_csv(CONJUNTOS[conjunto])
    saidas = []
    for i, row in df.iterrows():
        r = analisar(row["texto"], usar_ia=usar_ia)
        tentativas = 0
        while usar_ia and r["metodo"].startswith("regras") and tentativas < 4:
            import time; time.sleep(15)
            r = analisar(row["texto"], usar_ia=True); tentativas += 1
        saidas.append({"risco_previsto": r["risco"], "categoria_prevista": r["categoria"],
                       "metodo": r["metodo"], "pontuacao": r["pontuacao"]})
        if progresso:
            progresso((i + 1) / len(df))
    df = pd.concat([df, pd.DataFrame(saidas)], axis=1)
    df["previsto"] = df["risco_previsto"].map(lambda x: "golpe" if x in ("alto", "medio") else "legitima")
    df["acertou"] = df["previsto"] == df["rotulo"]

    vp = ((df.previsto == "golpe") & (df.rotulo == "golpe")).sum()
    fp = ((df.previsto == "golpe") & (df.rotulo == "legitima")).sum()
    fn = ((df.previsto == "legitima") & (df.rotulo == "golpe")).sum()
    vn = ((df.previsto == "legitima") & (df.rotulo == "legitima")).sum()
    precisao = vp / (vp + fp) if vp + fp else 0
    recall = vp / (vp + fn) if vp + fn else 0
    f1 = 2 * precisao * recall / (precisao + recall) if precisao + recall else 0
    golpes_detectados = df[(df.rotulo == "golpe") & (df.previsto == "golpe")]
    acc_cat = (golpes_detectados.categoria == golpes_detectados.categoria_prevista).mean() if len(golpes_detectados) else 0

    metricas = {
        "total": len(df), "acuracia": df.acertou.mean(), "precisao": precisao, "recall": recall, "f1": f1,
        "vp": int(vp), "fp": int(fp), "fn": int(fn), "vn": int(vn), "acerto_categoria": acc_cat,
    }
    return df, metricas


if __name__ == "__main__":
    usar_ia = "--ia" in sys.argv
    conjunto = "treino" if "--treino" in sys.argv else "teste"
    df, m = avaliar(usar_ia, conjunto=conjunto)
    print(f"Método: {'IA' if usar_ia else 'regras'} | conjunto: {conjunto} | {m['total']} mensagens")
    print(f"Acurácia: {m['acuracia']:.1%} | Precisão: {m['precisao']:.1%} | Recall: {m['recall']:.1%} | F1: {m['f1']:.1%}")
    print("Analisadas por:", df["metodo"].value_counts().to_dict())
    print(f"Matriz: VP={m['vp']} FP={m['fp']} FN={m['fn']} VN={m['vn']}")
    print(f"Acerto da categoria (golpes detectados): {m['acerto_categoria']:.1%}")
    erros = df[~df.acertou]
    if len(erros):
        print("\nErros:")
        for _, r in erros.iterrows():
            print(f"  [{r.rotulo} -> {r.risco_previsto} {r.pontuacao}] {r.texto[:90]}")
    cat_err = df[(df.rotulo == "golpe") & (df.previsto == "golpe") & (df.categoria != df.categoria_prevista)]
    if len(cat_err):
        print("\nCategoria errada:")
        for _, r in cat_err.iterrows():
            print(f"  [{r.categoria} -> {r.categoria_prevista}] {r.texto[:80]}")
