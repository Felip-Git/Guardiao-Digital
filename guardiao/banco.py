"""Banco de dados SQLite: registros anônimos das análises e vínculos com familiares."""
import hashlib
import secrets
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

import config

ESQUEMA = """
CREATE TABLE IF NOT EXISTS analises (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    criado_em      TEXT NOT NULL,
    origem         TEXT NOT NULL DEFAULT 'real',   -- 'real' ou 'demo'
    canal          TEXT NOT NULL,                  -- 'telegram' ou 'web'
    usuario_hash   TEXT,                           -- identificador anônimo
    risco          TEXT NOT NULL,
    categoria      TEXT NOT NULL,
    metodo         TEXT NOT NULL,
    pontuacao      REAL,
    qtd_links      INTEGER,
    qtd_sinais     INTEGER,
    tamanho_texto  INTEGER,
    tempo_ms       INTEGER,
    alerta_enviado INTEGER DEFAULT 0,
    feedback       TEXT,                           -- 'ajudou', 'discordo' ou NULL
    texto          TEXT                            -- só preenchido se GUARDAR_TEXTO=1
);
CREATE TABLE IF NOT EXISTS familiares (
    idoso_chat_id    TEXT NOT NULL,
    familiar_chat_id TEXT NOT NULL,
    familiar_nome    TEXT,
    criado_em        TEXT NOT NULL,
    PRIMARY KEY (idoso_chat_id, familiar_chat_id)
);
CREATE TABLE IF NOT EXISTS convites (
    codigo        TEXT PRIMARY KEY,
    idoso_chat_id TEXT NOT NULL,
    idoso_nome    TEXT,
    criado_em     TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (chave TEXT PRIMARY KEY, valor TEXT);
CREATE TABLE IF NOT EXISTS assinantes (            -- quem aceitou receber dicas e alertas preventivos
    chat_id   TEXT PRIMARY KEY,
    criado_em TEXT NOT NULL,
    ativo     INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS quiz (                  -- respostas do Treino anti-golpe
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    criado_em    TEXT NOT NULL,
    origem       TEXT NOT NULL DEFAULT 'real',
    canal        TEXT NOT NULL,
    usuario_hash TEXT,
    categoria    TEXT NOT NULL,                    -- tipo real da mensagem
    rotulo       TEXT NOT NULL,                    -- golpe / legitima
    resposta     TEXT NOT NULL,                    -- golpe / legitima
    acertou      INTEGER NOT NULL
);
"""

MIGRACOES = {
    "analises": {"contexto_numero": "TEXT", "pede_dinheiro": "INTEGER DEFAULT 0", "risco_inicial": "TEXT"},
}


def conectar() -> sqlite3.Connection:
    Path(config.DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.DB_PATH)
    con.executescript(ESQUEMA)
    for tabela, colunas in MIGRACOES.items():
        existentes = {r[1] for r in con.execute(f"PRAGMA table_info({tabela})")}
        for col, tipo in colunas.items():
            if col not in existentes:
                con.execute(f"ALTER TABLE {tabela} ADD COLUMN {col} {tipo}")
    return con


def anonimizar(identificador) -> str:
    return hashlib.sha256(f"{config.SALT}:{identificador}".encode()).hexdigest()[:12]


def registrar_analise(r: dict, texto: str, canal: str, usuario=None, origem="real",
                      criado_em: str | None = None) -> int:
    with conectar() as con:
        cur = con.execute(
            """INSERT INTO analises (criado_em, origem, canal, usuario_hash, risco, categoria, metodo,
               pontuacao, qtd_links, qtd_sinais, tamanho_texto, tempo_ms, texto, pede_dinheiro, risco_inicial)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                criado_em or datetime.now().isoformat(timespec="seconds"),
                origem, canal,
                anonimizar(usuario) if usuario is not None else None,
                r["risco"], r["categoria"], r["metodo"], r.get("pontuacao"),
                r.get("qtd_links", 0), len(r.get("sinais", [])), len(texto or ""),
                r.get("tempo_ms"),
                texto if config.GUARDAR_TEXTO else None,
                int(bool(r.get("pede_dinheiro"))), r["risco"],
            ),
        )
        return cur.lastrowid


def marcar_alerta(analise_id: int):
    with conectar() as con:
        con.execute("UPDATE analises SET alerta_enviado=1 WHERE id=?", (analise_id,))


def registrar_contexto(analise_id: int, contexto: str, novo_risco: str):
    with conectar() as con:
        con.execute("UPDATE analises SET contexto_numero=?, risco=? WHERE id=?", (contexto, novo_risco, analise_id))


def obter_analise(analise_id: int) -> dict | None:
    with conectar() as con:
        con.row_factory = sqlite3.Row
        row = con.execute("SELECT * FROM analises WHERE id=?", (analise_id,)).fetchone()
    return dict(row) if row else None


def registrar_feedback(analise_id: int, feedback: str):
    with conectar() as con:
        con.execute("UPDATE analises SET feedback=? WHERE id=?", (feedback, analise_id))


def carregar_analises(incluir_demo=True) -> pd.DataFrame:
    with conectar() as con:
        df = pd.read_sql_query("SELECT * FROM analises", con)
    if not incluir_demo:
        df = df[df["origem"] == "real"]
    if not df.empty:
        df["criado_em"] = pd.to_datetime(df["criado_em"])
    return df


def apagar_demo():
    with conectar() as con:
        con.execute("DELETE FROM analises WHERE origem='demo'")
        con.execute("DELETE FROM quiz WHERE origem='demo'")


def registrar_quiz(canal, usuario, categoria, rotulo, resposta, origem="real", criado_em=None):
    with conectar() as con:
        con.execute(
            "INSERT INTO quiz (criado_em, origem, canal, usuario_hash, categoria, rotulo, resposta, acertou) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (criado_em or datetime.now().isoformat(timespec="seconds"), origem, canal,
             anonimizar(usuario) if usuario is not None else None,
             categoria, rotulo, resposta, int(rotulo == resposta)))


def carregar_quiz(incluir_demo=True) -> pd.DataFrame:
    with conectar() as con:
        df = pd.read_sql_query("SELECT * FROM quiz", con)
    if not incluir_demo:
        df = df[df["origem"] == "real"]
    if not df.empty:
        df["criado_em"] = pd.to_datetime(df["criado_em"])
    return df


def assinar(chat_id):
    with conectar() as con:
        con.execute("INSERT OR REPLACE INTO assinantes VALUES (?,?,1)",
                    (str(chat_id), datetime.now().isoformat(timespec="seconds")))


def cancelar_assinatura(chat_id):
    with conectar() as con:
        con.execute("UPDATE assinantes SET ativo=0 WHERE chat_id=?", (str(chat_id),))


def assinantes_ativos() -> list[str]:
    with conectar() as con:
        return [r[0] for r in con.execute("SELECT chat_id FROM assinantes WHERE ativo=1")]


def criar_convite(idoso_chat_id, idoso_nome: str) -> str:
    codigo = secrets.token_hex(3).upper()
    with conectar() as con:
        con.execute("INSERT INTO convites VALUES (?,?,?,?)",
                    (codigo, str(idoso_chat_id), idoso_nome, datetime.now().isoformat()))
    return codigo


def aceitar_convite(codigo: str, familiar_chat_id, familiar_nome: str):
    """Devolve (idoso_chat_id, idoso_nome) ou None se o código não existir."""
    with conectar() as con:
        row = con.execute("SELECT idoso_chat_id, idoso_nome FROM convites WHERE codigo=?",
                          (codigo.upper().strip(),)).fetchone()
        if not row:
            return None
        con.execute("INSERT OR REPLACE INTO familiares VALUES (?,?,?,?)",
                    (row[0], str(familiar_chat_id), familiar_nome, datetime.now().isoformat()))
        con.execute("DELETE FROM convites WHERE codigo=?", (codigo.upper().strip(),))
        return row


def familiares_de(idoso_chat_id) -> list[str]:
    with conectar() as con:
        rows = con.execute("SELECT familiar_chat_id FROM familiares WHERE idoso_chat_id=?",
                           (str(idoso_chat_id),)).fetchall()
    return [r[0] for r in rows]


def get_meta(chave: str):
    with conectar() as con:
        row = con.execute("SELECT valor FROM meta WHERE chave=?", (chave,)).fetchone()
    return row[0] if row else None


def set_meta(chave: str, valor: str):
    with conectar() as con:
        con.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (chave, valor))

