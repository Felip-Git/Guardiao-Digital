# 🛡️ Guardião Digital

**Assistente com Inteligência Artificial que ajuda pessoas idosas a identificar golpes em mensagens.**

A pessoa encaminha uma mensagem suspeita para um bot no Telegram e recebe, em linguagem simples, se aquilo
parece golpe e o que fazer. Quando o risco é alto, um familiar é avisado automaticamente. Todas as
análises viram dados anônimos que alimentam um painel e uma planilha, e detectam quando um golpe está
se espalhando.

> Projeto acadêmico da área de **Inteligência Artificial e Dados**.

---

## Sumário
1. [O problema](#1-o-problema)
2. [A solução](#2-a-solução)
3. [Funcionalidades](#3-funcionalidades)
4. [Arquitetura](#4-arquitetura)
5. [Tecnologias](#5-tecnologias)
6. [Estrutura do projeto](#6-estrutura-do-projeto)
7. [Como executar](#7-como-executar)
8. [Integração com o n8n](#8-integração-com-o-n8n)
9. [Avaliação do modelo](#9-avaliação-do-modelo)
10. [Privacidade e segurança](#10-privacidade-e-segurança)
11. [Limitações e decisões de projeto](#11-limitações-e-decisões-de-projeto)
12. [Problemas comuns](#12-problemas-comuns)
13. [Próximos passos](#13-próximos-passos)

---

## 1. O problema

Pessoas idosas e com pouca familiaridade com tecnologia são alvos frequentes de golpes digitais: falso
parente pedindo Pix, falsa central do banco, falso INSS, falsa taxa dos Correios, entre outros. Muitas
dessas mensagens são idênticas a pedidos verdadeiros, o que torna difícil identificá-las sozinho.

## 2. A solução

O Guardião Digital combina três pilares:

| Pilar | Como aparece no projeto |
|---|---|
| **Inteligência Artificial** | Um modelo de linguagem (Gemini) classifica a mensagem, identifica o tipo de golpe e explica o motivo em linguagem simples. Um analisador por regras funciona como base de comparação e como reserva quando a IA não responde. |
| **Automação** | O bot analisa sozinho, avisa familiares, detecta golpes em alta e manda avisos preventivos, envia dicas e relatórios semanais e integra com o n8n (planilha, alertas da equipe e boletim). |
| **Análise de dados** | Registro anônimo em SQLite, painel com indicadores e gráficos, detecção estatística de picos de golpes e avaliação do modelo (acurácia, precisão, recall, F1 e matriz de confusão). |

## 3. Funcionalidades

| Funcionalidade | Descrição |
|---|---|
| 🔍 **Análise de mensagens** | Classifica a mensagem em 🔴 alto, 🟡 médio ou 🟢 baixo risco, identifica o tipo de golpe, explica o motivo e orienta o que fazer. |
| 📱 **Pergunta sobre o número** | Quando a mensagem pede dinheiro, o bot pergunta se veio do número já salvo ou de um número novo e ajusta o risco. Um pedido real de um filho não vira "golpe", mas a pessoa é orientada a confirmar com uma ligação. |
| 🔔 **Alerta ao familiar** | O idoso gera um código (`/convidar`), e o familiar se cadastra (`/familiar CÓDIGO`). Em caso de risco alto, o familiar recebe o tipo de golpe, nunca o conteúdo da mensagem. |
| 🎯 **Treino anti-golpe** | Um quiz (`/treino` ou no painel) com mensagens de exemplo. Ensina a reconhecer os sinais e gera dados sobre quais golpes mais enganam. |
| 📈 **Golpes em alta** | A cada hora, compara as últimas 24h com a média dos 14 dias anteriores. Se um tipo de golpe dispara, todos os usuários recebem um aviso preventivo. |
| 💡 **Dica semanal** | Toda segunda-feira, uma dica de segurança digital (`/dica` a qualquer momento, `/parar` para sair). |
| 📊 **Relatório semanal** | Resumo automático da semana (`/relatorio` e envio para a equipe). |
| 🔗 **Integração com o n8n** | Cada evento vai para o n8n, que grava no Google Sheets, alerta a equipe no Telegram e envia um boletim semanal. |
| 🖥️ **Painel de dados** | Interface web (Streamlit) com análise, treino, indicadores e avaliação. Há também uma versão em HTML estático. |

### Comandos do bot

| Comando | O que faz |
|---|---|
| `/start` | Boas-vindas e inscrição nas dicas e avisos |
| *(qualquer texto)* | Analisa a mensagem |
| `/treino` | Inicia o treino anti-golpe |
| `/dica` | Envia uma dica de segurança |
| `/convidar` | Gera um código para um familiar receber alertas |
| `/familiar CÓDIGO` | (para o familiar) ativa os alertas |
| `/relatorio` | Números dos últimos 7 dias |
| `/parar` e `/avisos` | Sai e volta a receber dicas e avisos |

## 4. Arquitetura

```
 Usuário (Telegram ou painel web)
        │  mensagem suspeita
        ▼
 ┌─────────────────────────────┐
 │ Regras + verificação de links│  rápido, sem internet
 └──────────────┬──────────────┘
                ▼
 ┌─────────────────────────────┐   se a IA falhar,
 │ IA (Gemini): classifica e    │── usa o resultado
 │ explica em linguagem simples │   das regras
 └──────────────┬──────────────┘
                ▼
 Trava de segurança: link com sinal forte de site falso ⇒ risco mínimo "alto"
                │
 Pede dinheiro? → "veio do número salvo ou de número novo?" → ajusta o risco
                │
   ┌────────────┼───────────────┬──────────────────┬────────────────────┐
   ▼            ▼               ▼                  ▼                    ▼
 Resposta    Registro        Alerta ao          Evento anônimo      A cada hora:
 ao usuário  anônimo         familiar           para o n8n          golpe em alta?
             (SQLite)        (se risco alto)    ├─ Google Sheets    → aviso preventivo
                │                               ├─ alerta da equipe    a todos
                ▼                               └─ boletim semanal
        Painel de dados
```

## 5. Tecnologias

| Camada | Tecnologia |
|---|---|
| Linguagem | Python 3.10+ |
| IA | Google Gemini (API REST). Também suporta OpenAI e Anthropic |
| Bot | API do Telegram (long polling com `requests`) |
| Banco de dados | SQLite |
| Análise de dados | pandas |
| Interface e gráficos | Streamlit e Plotly |
| Automação externa | n8n (webhook, Google Sheets, Telegram, agendamento) |

## 6. Estrutura do projeto

```
guardiao/
├── analisador.py          # orquestra regras + IA + contexto do número
├── regras.py              # analisador por regras, categorias e conselhos
├── links.py               # verificação de links (encurtadores, domínios falsos etc.)
├── llm.py                 # chamada à IA e prompt
├── banco.py               # SQLite: análises, familiares, treino, assinantes
├── bot_telegram.py        # bot + automações (alertas, ondas, dicas, relatórios)
├── comunidade.py          # detecção de golpes em alta e dicas semanais
├── quiz.py                # treino anti-golpe
├── n8n.py                 # envio de eventos anônimos ao n8n
├── relatorio.py           # relatório semanal
├── app.py                 # painel web (Streamlit)
├── painel_html.py         # painel em HTML estático (alternativa ao Streamlit)
├── avaliacao.py           # métricas do modelo
├── gerar_dados_demo.py    # dados fictícios para demonstração
├── config.py              # leitura do .env
├── requirements.txt
├── .env.example           # modelo de configuração
├── n8n/
│   ├── 1_guardiao_ocorrencias.json      # webhook → planilha + alerta da equipe
│   └── 2_guardiao_boletim_semanal.json  # segunda 9h → boletim no Telegram
└── dados/
    ├── mensagens_rotuladas.csv   # conjunto de treino (90 mensagens)
    └── mensagens_teste.csv       # conjunto de teste (30 mensagens)
```

## 7. Como executar

Os comandos abaixo são para **Mac/Linux**. No Windows, use `python` no lugar de `python3` e
`.venv\Scripts\activate` para ativar o ambiente.

### 7.1 Instalação
```bash
cd guardiao
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### 7.2 Configuração do `.env`
Edite com `nano .env` (salve com **Ctrl+O**, **Enter** e **Ctrl+X**):

```env
# IA
LLM_PROVIDER=gemini
LLM_MODEL=gemini-3.5-flash-lite
GEMINI_API_KEY=sua-chave            # aistudio.google.com → Get API key

# Telegram
TELEGRAM_TOKEN=seu-token            # @BotFather → /newbot
ADMIN_CHAT_ID=seu-chat-id           # opcional: recebe o relatório semanal

# n8n (opcional)
N8N_WEBHOOK_URL=https://seu-n8n/webhook/guardiao

# Proteção comunitária e privacidade
ALERTAS_PREVENTIVOS=1
GUARDAR_TEXTO=0
SALT=uma-frase-secreta
```

> ⚠️ Sem aspas, sem espaços em volta do `=` e com o nome completo do modelo (por exemplo, `gemini-3.5-flash-lite`).
> Se o modelo deixar de existir, consulte a lista em ai.google.dev/gemini-api/docs/models.

### 7.3 Verificação rápida
```bash
# o .env foi lido?
python3 -c "import config; print(config.LLM_PROVIDER, bool(config.GEMINI_API_KEY), config.modelo_ativo())"

# a IA responde? (esperado: "ia" e "None")
python3 -c "from analisador import analisar; r=analisar('Sua conta Inter será desativada. Reative em inter-reativar.click'); print(r['metodo']); print(r['erro_ia'])"

# o token do Telegram é válido?
python3 -c "import config, requests; print(requests.get(f'https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/getMe').json()['ok'])"
```

### 7.4 Executar
Use **dois terminais**, com o ambiente ativado nos dois:

```bash
# Terminal 1: bot (deixe aberto)
python3 bot_telegram.py
# esperado: "IA: gemini" e "n8n: ligado"

# Terminal 2: painel web
streamlit run app.py          # abre em http://localhost:8501
```

### 7.5 Outros comandos

| Comando | O que faz |
|---|---|
| `python3 analisador.py "texto"` | Analisa uma mensagem no terminal |
| `python3 avaliacao.py` | Métricas das regras no conjunto de teste |
| `python3 avaliacao.py --ia` | Métricas da IA (leva alguns minutos por causa do limite de chamadas) |
| `python3 gerar_dados_demo.py` | Cria um histórico fictício para o painel |
| `python3 gerar_dados_demo.py --apagar` | Remove os dados fictícios |
| `python3 painel_html.py` | Gera o `painel.html` (abre em qualquer navegador) |
| `python3 painel_html.py --real` | Mesmo painel, só com dados reais |
| `python3 relatorio.py` | Mostra o relatório semanal |

## 8. Integração com o n8n

### 8.1 O que os fluxos fazem

| Fluxo | Funcionamento |
|---|---|
| **1. Ocorrências** | Webhook → monta a linha → **Google Sheets (Append Row)**. Em paralelo, decide se avisa a equipe → **Telegram**. Avisa em casos de golpe de alto risco, pedido de dinheiro de número novo, familiar avisado ou golpe em alta. |
| **2. Boletim semanal** | Toda segunda às 9h → **Google Sheets (Get Rows)** → calcula os números da semana → **Telegram**. |

Eventos enviados pelo Guardião: `analise`, `contexto_numero`, `alerta_familiar`, `golpe_em_alta` e `quiz`.

### 8.2 Configuração

1. **Planilha:** crie uma planilha com uma aba chamada **`Ocorrencias`** e, na linha 1, estes cabeçalhos,
   **em minúsculas e sem acento**:
   ```
   data | evento | risco | tipo_golpe | canal | metodo | contexto_numero | pede_dinheiro | quiz_acertou | casos_24h | usuario_anonimo
   ```
2. **Importar:** no n8n, use *Import from File* e importe os dois arquivos da pasta `n8n/`.
3. **Google Sheets:** crie a credencial *Google Sheets OAuth2 API*. Em um n8n próprio (por exemplo, no
   Easypanel), é preciso criar um Client ID no Google Cloud:
   - ative a **Google Sheets API** e a **Google Drive API**;
   - na tela de consentimento OAuth, adicione o seu e-mail em **Usuários de teste**;
   - crie um **ID do cliente OAuth (Aplicativo da Web)** com a *OAuth Redirect URL* do n8n.
4. **Nós da planilha:** escolha a planilha e a aba `Ocorrencias`.
   - Fluxo 1: **Operation = Append Row**, **Mapping = Map Automatically**.
   - Fluxo 2: **Operation = Get Rows**.
5. **Telegram:** crie a credencial com o token do bot e coloque o seu chat_id (obtenha com o **@userinfobot**
   no Telegram). Envie pelo menos uma mensagem ao seu bot antes de testar.
6. **Conectar:** copie a **Production URL** do nó *Evento do Guardião* para `N8N_WEBHOOK_URL` no `.env`,
   **ative** o fluxo 1 e reinicie o bot.

### 8.3 Teste
```bash
python3 -c "import config, requests; from datetime import datetime; r = requests.post(config.N8N_WEBHOOK_URL, json={'evento':'analise','criado_em':datetime.now().isoformat(timespec='seconds'),'risco':'alto','categoria':'falso_governo','categoria_nome':'Falso órgão do governo','canal':'teste','metodo':'ia','qtd_links':1,'pede_dinheiro':False,'usuario':'teste'}); print(r.status_code, r.text[:100])"
```
Esperado: `200`, uma linha nova na planilha e o alerta *🚨 Golpe de alto risco analisado* no Telegram.

## 9. Avaliação do modelo

Dois conjuntos de mensagens rotuladas (golpe ou legítima), escritos pelo grupo com base em golpes típicos
divulgados por bancos e órgãos públicos:

- **Treino** (90 mensagens): usado para ajustar as regras.
- **Teste** (30 mensagens): não usado para ajustar as regras. Mede o desempenho.

### Resultados no conjunto de teste

| Método | Acurácia | Precisão | Recall | F1 |
|---|---|---|---|---|
| Regras | 93% | 100% | 87% | 93% |
| **IA (Gemini)** | **100%** | **100%** | **100%** | **100%** |

**Leitura dos resultados:**
- As regras deixaram passar 2 golpes que não usam palavras-chave conhecidas, como um site falso
  `bb-seguranca-online.com` ("bb" não estava na lista de marcas). A IA entende o contexto e acertou os dois.
- Na primeira rodada, a IA classificou como suspeito um SMS legítimo do gov.br que apenas informava um
  código. O prompt foi ajustado para diferenciar **informar** um código de **pedir** um código.
- **Ressalva:** o conjunto é pequeno, e o ajuste do prompt foi feito depois de ver esse erro no próprio
  conjunto de teste. O 100% é um resultado otimista. Para uma medida mais robusta, é preciso acrescentar
  mensagens novas e reais (sem dados pessoais).
- **Decisão de projeto:** o sistema prioriza o **recall**, ou seja, não deixar golpe passar. Um alerta a
  mais custa uma ligação de confirmação. Um golpe que passa pode custar as economias de alguém.

## 10. Privacidade e segurança

- **O texto das mensagens não é armazenado** por padrão (`GUARDAR_TEXTO=0`), só metadados: tipo, risco e horário.
- Os usuários são identificados por um **hash anônimo**, nunca pelo nome ou pelo telefone.
- O n8n e a planilha recebem **apenas dados anônimos**.
- O alerta ao familiar informa o **tipo** de golpe, não o conteúdo da mensagem.
- O bot **nunca pede** senhas, códigos ou dados bancários e sempre orienta a conferir por canais oficiais.
- No treino, os links dos golpes são **desarmados** (não ficam clicáveis).
- As chaves de API ficam no `.env`, que está no `.gitignore` e não deve ser compartilhado.

## 11. Limitações e decisões de projeto

- **O bot só analisa o que a pessoa envia.** O WhatsApp tem criptografia de ponta a ponta e não oferece uma
  forma oficial de ler conversas pessoais. Essa limitação também é uma escolha de **privacidade por design**:
  o Guardião só vê o que a pessoa decide mostrar.
- **O texto sozinho não distingue um pedido real de um golpe.** Por isso existe a pergunta sobre o número
  e a orientação de sempre confirmar por ligação.
- **Áudios e imagens** ainda não são analisados.
- **Plano gratuito da IA:** há limite de chamadas por minuto. Quando a IA falha, o sistema usa as regras.
- **Dados de demonstração** são fictícios e aparecem identificados no painel.

## 12. Problemas comuns

| Problema | Solução |
|---|---|
| A IA não é usada (`regras` / `None`) | O `.env` não foi lido. Confira se ele está na pasta `guardiao`, com esse nome exato (não `.env.txt`), e se tem `LLM_PROVIDER=gemini` |
| Erro `404` na IA | Nome do modelo errado. Use o nome completo, como `gemini-3.5-flash-lite` |
| Erro `400`/`403` na IA | Chave inválida. Copie de novo, sem aspas nem espaços |
| `regras (IA indisponível)` em parte das mensagens | Limite de chamadas do plano gratuito. Espere e tente de novo |
| Mudei o `.env` e nada mudou | Pare com **Ctrl+C** e rode o programa de novo |
| Bot não responde | Confira o token e mantenha só **uma** cópia do bot rodando (duas dão "Conflict") |
| Streamlit em branco no Safari | Safari antigo. Use `python3 painel_html.py` e abra o `painel.html` |
| n8n devolve `404` | O fluxo não está **Active**, ou a URL copiada foi a *Test URL* |
| n8n responde, mas a planilha não grava | O nó deve estar em **Append Row**, e os cabeçalhos da planilha em minúsculas |
| Google: "Erro 403: access_denied" | Adicione o seu e-mail em **Usuários de teste** no Google Cloud |
| Não sei meu chat_id | No Telegram, fale com o **@userinfobot** |

## 13. Próximos passos

- Transcrever **áudios** (Whisper) e ler **prints** de tela (OCR ou modelo com visão).
- Analisar uma **conversa inteira** (várias mensagens encaminhadas juntas).
- Consultar a **idade do domínio**, porque sites falsos costumam ter poucos dias de vida.
- **Base de conhecimento (RAG)** com cartilhas oficiais de bancos e do gov.br.
- Versão para **WhatsApp** e aplicativo Android com aviso em notificações suspeitas, com consentimento explícito.
- Ampliar o conjunto de teste com mensagens reais, para uma avaliação mais robusta.

---

*Projeto acadêmico. Não substitui as orientações oficiais do seu banco ou dos órgãos públicos.*
