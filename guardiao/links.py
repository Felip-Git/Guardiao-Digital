
import ipaddress
import re
from urllib.parse import urlparse

REGEX_URL = re.compile(
    r"((?:https?://|www\.)[^\s<>\"']+|\b[a-z0-9][a-z0-9\-\.]*\.(?:com|net|org|br|xyz|top|click|online|site|info|live|shop|buzz|app|link|me|io|co|ly|gd|gy|at|cc|vip|icu)(?:/[^\s<>\"']*)?)",
    re.IGNORECASE,
)

ENCURTADORES = {
    "bit.ly", "tinyurl.com", "cutt.ly", "is.gd", "t.co", "rb.gy", "abre.ai",
    "encurtador.com.br", "shorturl.at", "ow.ly", "tiny.cc", "s.id", "l1nk.dev",
}

TLDS_SUSPEITOS = {
    "xyz", "top", "click", "online", "site", "info", "live", "shop", "buzz",
    "vip", "icu", "link", "cc",
}

MARCAS_OFICIAIS = {
    "caixa": ["caixa.gov.br"],
    "bradesco": ["bradesco.com.br", "bradesco"],
    "itau": ["itau.com.br"],
    "santander": ["santander.com.br"],
    "nubank": ["nubank.com.br"],
    "bancodobrasil": ["bb.com.br"],
    "inss": ["gov.br"],
    "gov": ["gov.br"],
    "receita": ["gov.br"],
    "correios": ["correios.com.br"],
    "serasa": ["serasa.com.br"],
    "detran": ["gov.br"],
    "mercadolivre": ["mercadolivre.com.br", "mercadopago.com.br"],
    "picpay": ["picpay.com"],
    "whatsapp": ["whatsapp.com"],
    "netflix": ["netflix.com"],
}


def extrair_urls(texto: str) -> list[str]:
    urls = []
    for m in REGEX_URL.finditer(texto or ""):
        u = m.group(0).rstrip(".,;:!?)")
        if "@" in u:
            continue
        urls.append(u)
    return list(dict.fromkeys(urls))


def _dominio(url: str) -> str:
    if not url.lower().startswith(("http://", "https://")):
        url = "http://" + url
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def _eh_oficial(dominio: str, oficiais: list[str]) -> bool:
    return any(dominio == o or dominio.endswith("." + o) for o in oficiais if "." in o)


def analisar_url(url: str) -> dict:

    dominio = _dominio(url)
    sinais, pontos = [], 0.0
    if not dominio:
        return {"url": url, "dominio": "", "sinais": [], "pontos": 0.0}

    oficial_gov = dominio == "gov.br" or dominio.endswith(".gov.br")

    if dominio in ENCURTADORES:
        sinais.append("link encurtado, que esconde o endereço verdadeiro")
        pontos += 3
    try:
        ipaddress.ip_address(dominio)
        sinais.append("o link é só um número (endereço IP), não um site conhecido")
        pontos += 3
    except ValueError:
        pass
    if dominio.startswith("xn--") or ".xn--" in dominio:
        sinais.append("endereço com letras disfarçadas")
        pontos += 3
    tld = dominio.rsplit(".", 1)[-1]
    if tld in TLDS_SUSPEITOS:
        sinais.append(f"terminação '.{tld}', muito usada em sites falsos")
        pontos += 2
    if dominio.count("-") >= 2:
        sinais.append("endereço com muitos hífens")
        pontos += 1

    compacto = dominio.replace("-", "").replace(".", "")
    for marca, oficiais in MARCAS_OFICIAIS.items():
        if marca in compacto and not oficial_gov and not _eh_oficial(dominio, oficiais):
            sinais.append(f"usa o nome '{marca}' mas não é o site oficial")
            pontos += 3
            break

    if url.lower().startswith("http://"):
        sinais.append("site sem conexão segura (http)")
        pontos += 0.5

    return {"url": url, "dominio": dominio, "sinais": sinais, "pontos": pontos}


def analisar_links(texto: str) -> dict:
    resultados = [analisar_url(u) for u in extrair_urls(texto)]
    return {
        "qtd_links": len(resultados),
        "links": resultados,
        "pontos": max((r["pontos"] for r in resultados), default=0.0),
    }
