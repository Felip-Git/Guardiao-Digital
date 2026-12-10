
import time
from datetime import datetime

import requests

import banco
import comunidade
import config
import n8n
import quiz
from analisador import ajustar_por_contexto, analisar, deve_perguntar_contexto, formatar_resposta, PERGUNTA_CONTEXTO
from regras import CATEGORIAS
from relatorio import gerar_relatorio

API = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}"

BOAS_VINDAS = """Olá! Eu sou o *Guardião Digital* 🛡️

Recebeu uma mensagem estranha? *Encaminhe para mim* ou copie e cole aqui.
Eu digo se parece golpe e o que fazer.

*Outros comandos*
/treino - treinar para reconhecer golpes
/dica - receber uma dica de segurança
/convidar - um familiar recebe alertas quando você receber algo perigoso
/familiar CÓDIGO - (para o familiar) ativar os alertas
/relatorio - números da semana
/parar - não receber mais dicas e avisos

⚠️ Eu nunca peço senhas, códigos ou dados bancários."""

AVISO_ASSINATURA = ("_Uma vez por semana mando uma dica de segurança e, quando um golpe estiver se espalhando, "
                    "um aviso. Para não receber, envie /parar._")

_cache_analises: dict[int, dict] = {}


def enviar(chat_id, texto, botoes=None):
    dados = {"chat_id": chat_id, "text": texto, "parse_mode": "Markdown"}
    if botoes:
        dados["reply_markup"] = {"inline_keyboard": botoes}
    r = requests.post(f"{API}/sendMessage", json=dados, timeout=20)
    if not r.ok:
        dados.pop("parse_mode")
        r = requests.post(f"{API}/sendMessage", json=dados, timeout=20)
    return r.ok


def responder_callback(cb_id, texto=""):
    requests.post(f"{API}/answerCallbackQuery", json={"callback_query_id": cb_id, "text": texto}, timeout=20)


def tirar_botoes(msg):

    requests.post(f"{API}/editMessageReplyMarkup",
                  json={"chat_id": msg["chat"]["id"], "message_id": msg["message_id"],
                        "reply_markup": {"inline_keyboard": []}}, timeout=20)


def alertar_familiares(chat_id, nome, categoria_nome, analise_id):
    familiares = banco.familiares_de(chat_id)
    for fam in familiares:
        enviar(fam, f"🔔 *Alerta do Guardião Digital*\n\n{nome} recebeu uma mensagem com *alto risco de golpe* "
                    f"({categoria_nome}).\n\nJá orientei a não clicar e não pagar nada. "
                    "Vale a pena ligar para conversar com calma.")
    if familiares:
        banco.marcar_alerta(analise_id)
        n8n.notificar("alerta_familiar", analise_id=analise_id, categoria_nome=categoria_nome,
                      qtd_familiares=len(familiares), usuario=banco.anonimizar(chat_id))


def enviar_pergunta_quiz(chat_id):
    idx, m = quiz.sortear()
    enviar(chat_id, f"🎯 *Treino anti-golpe*\n\nVocê recebeu esta mensagem:\n\n_\"{quiz.texto_seguro(m['texto'])}\"_\n\n*É golpe?*",
           [[{"text": "🚨 É golpe", "callback_data": f"qz:{idx}:golpe"},
             {"text": "✅ É normal", "callback_data": f"qz:{idx}:legitima"}]])


def analisar_e_responder(chat_id, nome, texto):
    r = analisar(texto)
    aid = banco.registrar_analise(r, texto, "telegram", usuario=chat_id)
    _cache_analises[aid] = r
    if len(_cache_analises) > 500:
        _cache_analises.pop(next(iter(_cache_analises)))
    n8n.notificar("analise", **n8n.dados_analise(r, aid, "telegram", banco.anonimizar(chat_id)))

    enviar(chat_id, formatar_resposta(r), [[
        {"text": "👍 Ajudou", "callback_data": f"fb:{aid}:ajudou"},
        {"text": "👎 Não concordo", "callback_data": f"fb:{aid}:discordo"},
    ]])
    if deve_perguntar_contexto(r):
        enviar(chat_id, PERGUNTA_CONTEXTO, [
            [{"text": "📱 Do número que já tenho salvo", "callback_data": f"ctx:{aid}:conhecido"}],
            [{"text": "🆕 De um número novo ou desconhecido", "callback_data": f"ctx:{aid}:novo"}],
        ])
    elif r["risco"] == "alto":
        alertar_familiares(chat_id, nome, r["categoria_nome"], aid)


def tratar_mensagem(msg):
    chat_id = msg["chat"]["id"]
    nome = msg.get("from", {}).get("first_name", "A pessoa")
    texto = msg.get("text") or msg.get("caption") or ""
    comando = texto.split()[0].split("@")[0].lower() if texto.startswith("/") else ""

    if comando in ("/start", "/ajuda"):
        enviar(chat_id, BOAS_VINDAS)
        if comando == "/start" and config.ALERTAS_PREVENTIVOS:
            banco.assinar(chat_id)
            enviar(chat_id, AVISO_ASSINATURA)
        return
    if comando == "/parar":
        banco.cancelar_assinatura(chat_id)
        return enviar(chat_id, "Pronto, você não vai mais receber dicas e avisos. Para voltar, envie /avisos.")
    if comando == "/avisos":
        banco.assinar(chat_id)
        return enviar(chat_id, "✅ Você voltará a receber dicas e avisos de golpes em alta.")
    if comando == "/dica":
        return enviar(chat_id, comunidade.dica_da_semana())
    if comando == "/treino":
        return enviar_pergunta_quiz(chat_id)
    if comando == "/convidar":
        codigo = banco.criar_convite(chat_id, nome)
        return enviar(chat_id, f"Peça para seu familiar abrir este bot e enviar:\n\n`/familiar {codigo}`\n\n"
                               "Assim ele recebe um aviso quando você receber uma mensagem perigosa.")
    if comando == "/familiar":
        partes = texto.split()
        if len(partes) < 2:
            return enviar(chat_id, "Envie o código junto. Exemplo: /familiar A1B2C3")
        res = banco.aceitar_convite(partes[1], chat_id, nome)
        if not res:
            return enviar(chat_id, "Código não encontrado. Confira e tente de novo.")
        enviar(res[0], f"✅ {nome} agora recebe seus alertas de golpe.")
        return enviar(chat_id, f"✅ Pronto! Você vai receber alertas quando {res[1]} receber mensagens perigosas.")
    if comando == "/relatorio":
        return enviar(chat_id, gerar_relatorio(7))
    if comando:
        return enviar(chat_id, "Não conheço esse comando. Envie /ajuda para ver as opções.")

    if msg.get("voice") or msg.get("audio"):
        return enviar(chat_id, "Ainda não consigo ouvir áudios. Pode escrever ou encaminhar a mensagem de texto?")
    if not texto.strip():
        return enviar(chat_id, "Não encontrei texto nessa mensagem. Pode encaminhar ou colar o texto?")
    analisar_e_responder(chat_id, nome, texto)


def tratar_callback(cb):
    msg = cb["message"]
    chat_id = msg["chat"]["id"]
    nome = cb.get("from", {}).get("first_name", "A pessoa")
    tipo, *partes = cb["data"].split(":")

    if tipo == "fb":
        banco.registrar_feedback(int(partes[0]), partes[1])
        responder_callback(cb["id"], "Obrigado pela resposta!")

    elif tipo == "ctx":
        aid, contexto = int(partes[0]), partes[1]
        r = _cache_analises.get(aid)
        if r is None:
            linha = banco.obter_analise(aid) or {}
            r = {"risco": linha.get("risco", "medio"), "categoria": linha.get("categoria", "nenhuma"),
                 "sinais_ids": [], "pontos_links": 0}
        novo_risco, texto = ajustar_por_contexto(r, contexto)
        banco.registrar_contexto(aid, contexto, novo_risco)
        responder_callback(cb["id"])
        tirar_botoes(msg)
        enviar(chat_id, texto)
        n8n.notificar("contexto_numero", analise_id=aid, contexto=contexto, risco=novo_risco,
                      categoria=r["categoria"], usuario=banco.anonimizar(chat_id))
        if novo_risco == "alto":
            alertar_familiares(chat_id, nome, CATEGORIAS.get(r["categoria"], "golpe"), aid)

    elif tipo == "qz":
        idx, resposta = int(partes[0]), partes[1]
        res = quiz.corrigir(idx, resposta)
        banco.registrar_quiz("telegram", chat_id, res["categoria"], res["rotulo"], resposta)
        n8n.notificar("quiz", categoria=res["categoria"], acertou=res["acertou"], usuario=banco.anonimizar(chat_id))
        responder_callback(cb["id"])
        tirar_botoes(msg)
        enviar(chat_id, f"*{res['titulo']}*\n\n{res['explicacao']}",
               [[{"text": "➡️ Próxima", "callback_data": "qn"}, {"text": "Parar", "callback_data": "qs"}]])

    elif tipo == "qn":
        responder_callback(cb["id"])
        tirar_botoes(msg)
        enviar_pergunta_quiz(chat_id)

    elif tipo == "qs":
        responder_callback(cb["id"], "Bom treino!")
        tirar_botoes(msg)


def enviar_para_assinantes(texto):
    n = 0
    for chat_id in banco.assinantes_ativos():
        n += enviar(chat_id, texto)
        time.sleep(0.05)
    return n


def verificar_golpes_em_alta():

    agora = datetime.now()
    chave_hora = agora.strftime("%Y-%m-%d %H")
    if banco.get_meta("ultima_verificacao_ondas") == chave_hora:
        return
    banco.set_meta("ultima_verificacao_ondas", chave_hora)
    ondas = comunidade.detectar_ondas(banco.carregar_analises(incluir_demo=False), agora)
    for _, o in ondas.iterrows():
        chave = f"onda_{o.categoria}"
        ultimo = banco.get_meta(chave)
        if ultimo and (agora - datetime.fromisoformat(ultimo)).days < 3:
            continue
        banco.set_meta(chave, agora.isoformat(timespec="seconds"))
        enviados = enviar_para_assinantes(comunidade.mensagem_onda(o.categoria, o.casos_24h)) \
            if config.ALERTAS_PREVENTIVOS else 0
        n8n.notificar("golpe_em_alta", categoria=o.categoria, categoria_nome=CATEGORIAS[o.categoria],
                      casos_24h=int(o.casos_24h), media_diaria=float(o.media_diaria), fator=float(o.fator),
                      avisos_enviados=enviados)
        print(f"Golpe em alta: {o.categoria} ({o.casos_24h} casos). Avisos enviados: {enviados}")


def tarefas_semanais():
    agora = datetime.now()
    semana = agora.strftime("%G-%V")
    if agora.weekday() != 0:
        return
    if config.ADMIN_CHAT_ID and agora.hour >= 9 and banco.get_meta("ultimo_relatorio") != semana:
        enviar(config.ADMIN_CHAT_ID, gerar_relatorio(7))
        banco.set_meta("ultimo_relatorio", semana)
    if config.ALERTAS_PREVENTIVOS and agora.hour >= 10 and banco.get_meta("ultima_dica") != semana:
        banco.set_meta("ultima_dica", semana)
        enviar_para_assinantes("💡 *Dica da semana*\n\n" + comunidade.dica_da_semana(agora))


def main():
    if not config.TELEGRAM_TOKEN:
        raise SystemExit("Defina TELEGRAM_TOKEN no arquivo .env")
    print("🛡️  Guardião Digital rodando.")
    print("   IA:", config.LLM_PROVIDER if config.llm_configurado() else "desligada (só regras)")
    print("   n8n:", "ligado" if config.N8N_WEBHOOK_URL else "desligado")
    offset = None
    while True:
        try:
            tarefas_semanais()
            verificar_golpes_em_alta()
            r = requests.get(f"{API}/getUpdates", params={"timeout": 30, "offset": offset}, timeout=40)
            dados = r.json()
            if not dados.get("ok"):
                print("Erro do Telegram:", dados.get("description"))
                time.sleep(5)
                continue
            for upd in dados.get("result", []):
                offset = upd["update_id"] + 1
                try:
                    if "message" in upd:
                        tratar_mensagem(upd["message"])
                    elif "callback_query" in upd:
                        tratar_callback(upd["callback_query"])
                except Exception as e:
                    print("Erro ao tratar mensagem:", e)
        except requests.RequestException as e:
            print("Falha de conexão, tentando de novo em 5s:", type(e).__name__)
            time.sleep(5)


if __name__ == "__main__":
    main()
