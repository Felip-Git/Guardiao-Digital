
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import banco
import comunidade
import config
import n8n
import quiz
from analisador import EMOJI, TITULO, ajustar_por_contexto, analisar, deve_perguntar_contexto
from avaliacao import avaliar
from regras import CATEGORIAS
from relatorio import gerar_relatorio

st.set_page_config(page_title="Guardião Digital", page_icon="🛡️", layout="wide")

AZUL = "#257de0"
CORES_RISCO = {"alto": "#dc3c3d", "medio": "#fbb315", "baixo": "#0aac23"}
NOMES_RISCO = {"alto": "Alto", "medio": "Médio", "baixo": "Baixo"}
EXEMPLOS = [
    "Oi mãe, troquei de número. Salva esse aqui. Consegue me fazer um Pix de 800 urgente? Depois te devolvo",
    "INSS: seu benefício será suspenso por falta de prova de vida. Regularize em inss-provadevida.com",
    "Correios: sua encomenda está retida. Pague a taxa de R$ 37,40 em correios-rastreio.top",
    "Vó, sábado passo aí pra te ajudar a aumentar a letra do celular",
]


def estilo(fig, altura=320):
    fig.update_layout(
        template="plotly_white", height=altura, margin=dict(l=10, r=10, t=10, b=10),
        font=dict(size=14, color="#191919"), bargap=0.25, legend_title_text="",
        xaxis=dict(gridcolor="#efefef"), yaxis=dict(gridcolor="#efefef"),
    )
    fig.update_traces(marker_line_color="#ffffff", marker_line_width=2, selector=dict(type="bar"))
    return fig


st.sidebar.title("🛡️ Guardião Digital")
pagina = st.sidebar.radio("Ir para", ["Analisar mensagem", "Treino anti-golpe", "Painel de dados",
                                     "Avaliação do modelo", "Sobre"])
ia_ok = config.llm_configurado()
st.sidebar.caption(f"IA: **{config.LLM_PROVIDER} ({config.modelo_ativo()})**" if ia_ok
                   else "IA: desligada (usando apenas regras). Configure no arquivo .env.")
st.sidebar.caption("n8n: **ligado**" if config.N8N_WEBHOOK_URL else "n8n: desligado")

if pagina == "Analisar mensagem":
    st.title("Recebeu uma mensagem estranha?")
    st.write("Cole a mensagem abaixo. O Guardião diz se parece golpe e o que fazer.")
    exemplo = st.selectbox("Ou escolha um exemplo:", ["(nenhum)"] + EXEMPLOS)
    texto = st.text_area("Mensagem", value="" if exemplo == "(nenhum)" else exemplo, height=140)
    usar_ia = st.toggle("Usar IA", value=ia_ok, disabled=not ia_ok)

    if st.button("Verificar mensagem", type="primary", width="stretch") and texto.strip():
        with st.spinner("Analisando..."):
            r = analisar(texto, usar_ia=usar_ia)
        aid = banco.registrar_analise(r, texto, "web")
        st.session_state["ultima"] = (r, aid)
        st.session_state.pop("contexto", None)
        n8n.notificar("analise", **n8n.dados_analise(r, aid, "web", None))

    if "ultima" in st.session_state:
        r, aid = st.session_state["ultima"]
        caixa = {"alto": st.error, "medio": st.warning, "baixo": st.success}[r["risco"]]
        caixa(f"### {EMOJI[r['risco']]} {TITULO[r['risco']]}")
        if r["risco"] != "baixo" and r["categoria"] != "nenhuma":
            st.markdown(f"**Tipo:** {r['categoria_nome']}")
        st.markdown(f"<p style='font-size:1.25rem'>{r['explicacao']}</p>", unsafe_allow_html=True)
        st.markdown("#### O que fazer")
        for i, p in enumerate(r["o_que_fazer"], 1):
            st.markdown(f"<p style='font-size:1.15rem'>{i}. {p}</p>", unsafe_allow_html=True)
        if deve_perguntar_contexto(r):
            st.markdown("#### 📱 Essa mensagem veio de qual número?")
            b1, b2 = st.columns(2)
            escolha = None
            if b1.button("Do número que já tenho salvo", width="stretch"):
                escolha = "conhecido"
            if b2.button("De um número novo ou desconhecido", width="stretch"):
                escolha = "novo"
            if escolha:
                novo_risco, msg = ajustar_por_contexto(r, escolha)
                banco.registrar_contexto(aid, escolha, novo_risco)
                n8n.notificar("contexto_numero", analise_id=aid, contexto=escolha, risco=novo_risco,
                              categoria=r["categoria"], usuario=None)
                st.session_state["contexto"] = (novo_risco, msg)
            if "contexto" in st.session_state:
                novo_risco, msg = st.session_state["contexto"]
                {"alto": st.error, "medio": st.warning, "baixo": st.success}[novo_risco](msg.replace("*", "**"))
        c1, c2, _ = st.columns([1, 1, 3])
        if c1.button("👍 Ajudou"):
            banco.registrar_feedback(aid, "ajudou"); st.toast("Obrigado!")
        if c2.button("👎 Não concordo"):
            banco.registrar_feedback(aid, "discordo"); st.toast("Obrigado, vamos melhorar.")
        with st.expander("Detalhes técnicos"):
            st.json({k: r[k] for k in ("metodo", "pontuacao", "qtd_links", "sinais", "tempo_ms", "erro_ia")})

elif pagina == "Treino anti-golpe":
    st.title("🎯 Treino anti-golpe")
    st.write("Leia a mensagem e responda: **é golpe ou é normal?** Treinar ajuda a reconhecer os golpes no dia a dia.")
    if "quiz_idx" not in st.session_state:
        st.session_state.quiz_idx, _ = quiz.sortear()
        st.session_state.quiz_res = None
        st.session_state.placar = [0, 0]
    m = quiz.mensagens().loc[st.session_state.quiz_idx]
    st.markdown(f"<div style='font-size:1.3rem;padding:1.2rem;border-radius:12px;background:#f3f6fa;"
                f"border-left:6px solid #257de0'>“{m['texto']}”</div>", unsafe_allow_html=True)
    st.write("")
    if st.session_state.quiz_res is None:
        c1, c2 = st.columns(2)
        resp = None
        if c1.button("🚨 É golpe", width="stretch", type="primary"):
            resp = "golpe"
        if c2.button("✅ É normal", width="stretch"):
            resp = "legitima"
        if resp:
            res = quiz.corrigir(st.session_state.quiz_idx, resp)
            banco.registrar_quiz("web", None, res["categoria"], res["rotulo"], resp)
            n8n.notificar("quiz", categoria=res["categoria"], acertou=res["acertou"], usuario=None)
            st.session_state.quiz_res = res
            st.session_state.placar[0] += res["acertou"]
            st.session_state.placar[1] += 1
            st.rerun()
    else:
        res = st.session_state.quiz_res
        (st.success if res["acertou"] else st.error)(f"### {res['titulo']}")
        st.markdown(f"<p style='font-size:1.15rem'>{res['explicacao'].replace(chr(10), '<br>')}</p>",
                    unsafe_allow_html=True)
        if st.button("➡️ Próxima mensagem", type="primary"):
            st.session_state.quiz_idx, _ = quiz.sortear({st.session_state.quiz_idx})
            st.session_state.quiz_res = None
            st.rerun()
    acertos, total = st.session_state.placar
    if total:
        st.caption(f"Seu placar: {acertos} de {total}")

elif pagina == "Painel de dados":
    st.title("Painel de dados")
    df = banco.carregar_analises()
    c1, c2, c3 = st.columns([2, 1, 1])
    incluir_demo = c1.toggle("Incluir dados de demonstração (fictícios)", value=True)
    if c2.button("Gerar dados de demonstração"):
        from gerar_dados_demo import gerar
        gerar(); st.rerun()
    if c3.button("Apagar dados de demonstração"):
        banco.apagar_demo(); st.rerun()
    if not incluir_demo and not df.empty:
        df = df[df["origem"] == "real"]
    if df.empty:
        st.info("Ainda não há análises. Teste algumas mensagens ou gere dados de demonstração.")
        st.stop()
    if incluir_demo and (df["origem"] == "demo").any():
        st.caption("⚠️ Parte dos dados exibidos é simulada (origem = demo).")

    ondas = comunidade.detectar_ondas(df)
    for _, o in ondas.iterrows():
        st.error(f"📈 **Golpe em alta agora: {CATEGORIAS[o.categoria]}**: {o.casos_24h} casos nas últimas 24h, "
                 f"{o.fator:.0f}x a média diária ({o.media_diaria}). O bot envia um aviso preventivo aos usuários.")

    total = len(df)
    fb = df["feedback"].dropna()
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Mensagens analisadas", total)
    k2.metric("Alto risco", f"{(df.risco == 'alto').mean():.0%}")
    k3.metric("Alertas a familiares", int(df.alerta_enviado.sum()))
    k4.metric("Disseram que ajudou", f"{(fb == 'ajudou').mean():.0%}" if len(fb) else "—")

    g1, g2 = st.columns(2)
    with g1:
        st.subheader("Golpes mais comuns")
        cat = (df[df.categoria != "nenhuma"].categoria.map(CATEGORIAS).value_counts()
               .sort_values().reset_index())
        cat.columns = ["Tipo", "Mensagens"]
        fig = px.bar(cat, x="Mensagens", y="Tipo", orientation="h", color_discrete_sequence=[AZUL])
        fig.update_yaxes(title="")
        st.plotly_chart(estilo(fig), width="stretch")
    with g2:
        st.subheader("Mensagens por dia e nível de risco")
        por_dia = (df.assign(dia=df.criado_em.dt.date, Risco=df.risco.map(NOMES_RISCO))
                   .groupby(["dia", "Risco"]).size().reset_index(name="Mensagens"))
        fig = px.bar(por_dia, x="dia", y="Mensagens", color="Risco",
                     color_discrete_map={NOMES_RISCO[k]: v for k, v in CORES_RISCO.items()},
                     category_orders={"Risco": ["Alto", "Médio", "Baixo"]})
        fig.update_xaxes(title="", tickformat="%d/%m")
        st.plotly_chart(estilo(fig), width="stretch")

    g3, g4 = st.columns(2)
    with g3:
        st.subheader("Horário em que as mensagens chegam")
        horas = df.criado_em.dt.hour.value_counts().reindex(range(24), fill_value=0).reset_index()
        horas.columns = ["Hora", "Mensagens"]
        fig = px.bar(horas, x="Hora", y="Mensagens", color_discrete_sequence=[AZUL])
        fig.update_xaxes(dtick=2)
        st.plotly_chart(estilo(fig, 280), width="stretch")
    with g4:
        st.subheader("Mensagens com link")
        lk = df.assign(**{"Tem link": (df.qtd_links > 0).map({True: "Com link", False: "Sem link"}),
                          "Risco": df.risco.map(NOMES_RISCO)})
        tab = (pd.crosstab(lk["Tem link"], lk["Risco"], normalize="index") * 100).round(0)
        tab = tab.reindex(columns=[c for c in ["Alto", "Médio", "Baixo"] if c in tab.columns])
        st.caption("% de cada nível de risco entre mensagens com e sem link")
        st.dataframe(tab.astype(int).astype(str) + "%", width="stretch")

    g5, g6 = st.columns(2)
    with g5:
        st.subheader("Treino: quais golpes mais enganam")
        qz = banco.carregar_quiz(incluir_demo=incluir_demo)
        if qz.empty:
            st.info("Ainda não há respostas do treino.")
        else:
            erro = (qz.assign(Tipo=qz.categoria.map(CATEGORIAS).str.replace(r" \(.*\)", "", regex=True)
                              .replace({"Nenhum golpe identificado": "Mensagem normal (achou que era golpe)"}))
                    .groupby("Tipo").agg(Erro=("acertou", lambda x: 100 * (1 - x.mean())), Respostas=("acertou", "size"))
                    .reset_index().sort_values("Erro"))
            fig = px.bar(erro, x="Erro", y="Tipo", orientation="h", color_discrete_sequence=["#f47230"],
                         hover_data={"Respostas": True, "Erro": ":.0f"})
            fig.update_xaxes(title="% de pessoas que erraram", range=[0, 100], ticksuffix="%")
            fig.update_yaxes(title="")
            st.plotly_chart(estilo(fig, 340), width="stretch")
            st.caption(f"{len(qz)} respostas · acerto geral de {qz.acertou.mean():.0%}")
    with g6:
        st.subheader("Pedidos de dinheiro: de qual número?")
        ctx = df["contexto_numero"].dropna() if "contexto_numero" in df else pd.Series(dtype=str)
        if ctx.empty:
            st.info("Ainda não há respostas sobre o número.")
        else:
            cont = ctx.map({"novo": "Número novo", "conhecido": "Número já salvo"}).value_counts().reset_index()
            cont.columns = ["Origem", "Mensagens"]
            fig = px.bar(cont, x="Origem", y="Mensagens", color_discrete_sequence=[AZUL])
            fig.update_xaxes(title="")
            st.plotly_chart(estilo(fig, 300), width="stretch")
            st.caption(f"{(ctx == 'novo').mean():.0%} dos pedidos de dinheiro vieram de número novo, "
                       "o principal sinal do golpe do falso parente.")

    st.subheader("Relatório automático (últimos 7 dias)")
    st.code(gerar_relatorio(7, incluir_demo=incluir_demo), language=None)

    with st.expander("Ver tabela de dados (anônimos)"):
        st.dataframe(df.drop(columns=["texto"]), width="stretch")
        st.download_button("Baixar CSV", df.drop(columns=["texto"]).to_csv(index=False).encode(),
                           "analises.csv", "text/csv")

elif pagina == "Avaliação do modelo":
    st.title("Avaliação do modelo")
    st.write("Testamos o analisador com mensagens já rotuladas como **golpe** ou **legítima**. "
             "O conjunto de **teste** nunca foi usado para ajustar as regras.")
    c1, c2 = st.columns(2)
    conjunto = c1.radio("Conjunto", ["teste", "treino"], horizontal=True)
    metodo = c2.radio("Método", ["Regras", "IA"] if ia_ok else ["Regras"], horizontal=True)
    if st.button("Rodar avaliação", type="primary"):
        barra = st.progress(0.0)
        df, m = avaliar(usar_ia=(metodo == "IA"), progresso=barra.progress, conjunto=conjunto)
        barra.empty()
        k = st.columns(5)
        k[0].metric("Acurácia", f"{m['acuracia']:.0%}")
        k[1].metric("Precisão", f"{m['precisao']:.0%}", help="Dos alertas dados, quantos eram golpe mesmo")
        k[2].metric("Recall", f"{m['recall']:.0%}", help="Dos golpes reais, quantos foram detectados")
        k[3].metric("F1", f"{m['f1']:.0%}")
        k[4].metric("Acerto do tipo", f"{m['acerto_categoria']:.0%}")

        st.subheader("Matriz de confusão")
        z = [[m["vp"], m["fn"]], [m["fp"], m["vn"]]]
        fig = go.Figure(go.Heatmap(
            z=z, x=["Previsto: golpe", "Previsto: legítima"], y=["Real: golpe", "Real: legítima"],
            colorscale=[[0, "#cce3fd"], [1, "#1757ac"]], showscale=False,
            text=z, texttemplate="%{text}", textfont=dict(size=22),
            hovertemplate="%{y} / %{x}: %{z}<extra></extra>"))
        fig.update_yaxes(autorange="reversed")
        st.plotly_chart(estilo(fig, 300), width="stretch")

        erros = df[~df.acertou]
        st.subheader(f"Erros ({len(erros)})")
        if len(erros):
            st.dataframe(erros[["rotulo", "risco_previsto", "categoria", "texto"]], width="stretch")
        else:
            st.success("Nenhum erro neste conjunto.")

else:
    st.title("Sobre o projeto")
    st.markdown("""
O **Guardião Digital** ajuda pessoas idosas e pessoas com pouca familiaridade com tecnologia a
identificar golpes em mensagens de WhatsApp, SMS e e-mail.

**Como funciona**
1. A pessoa encaminha a mensagem para o bot do Telegram ou cola aqui.
2. Um analisador por regras e uma verificação de links rodam primeiro (rápido e sem internet).
3. Se houver IA configurada, um modelo de linguagem analisa o contexto e explica em linguagem simples.
4. Se a mensagem pede dinheiro, o Guardião pergunta se veio de um número conhecido ou novo e ajusta o risco.
5. Se o risco for alto, um familiar cadastrado recebe um alerta automático.
6. Cada análise vira um registro **anônimo** usado neste painel e enviado ao n8n.
7. Quando um tipo de golpe dispara, todos os usuários recebem um **aviso preventivo**.
8. O **Treino anti-golpe** ensina a reconhecer golpes e mostra quais enganam mais.

**Privacidade:** por padrão o texto das mensagens não é guardado, só metadados (tipo, risco, horário).
O sistema nunca pede senhas, códigos ou dados bancários.

*Projeto acadêmico. Não substitui a orientação do seu banco ou dos canais oficiais.*
""")
