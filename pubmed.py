# =============================================================================
# pubmed.py — Ir buscar artigos ao PubMed
# =============================================================================
#
# O PubMed tem uma API pública e gratuita chamada "E-utilities" (da NCBI).
# Não precisa de conta nem de chave (até 3 pedidos por segundo).
#
# São 2 passos:
#   1. ESEARCH  -> pesquisa um termo e devolve os IDs dos artigos (PMIDs)
#                  ex.: "atrial fibrillation smartwatch" -> [38512345, 38409876, ...]
#   2. EFETCH   -> recebe esses IDs e devolve os artigos completos (em XML):
#                  título, abstract, revista, ano...
#
# Este ficheiro NÃO usa LLM: é só ir buscar dados. O LLM entra no extrator.py.
# =============================================================================

import time
import xml.etree.ElementTree as ET  # para ler XML (o formato que o PubMed devolve)

import requests

URL_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"


def pesquisar(termo, n_artigos=20):
    """Passo 1: devolve uma lista com os PMIDs dos artigos mais relevantes."""
    r = requests.get(
        f"{URL_BASE}/esearch.fcgi",
        params={
            "db": "pubmed",          # base de dados
            "term": termo,           # o que procurar (aceita a sintaxe do PubMed)
            "retmax": n_artigos,     # quantos resultados
            "sort": "relevance",     # mais relevantes primeiro
            "retmode": "json",       # resposta em JSON
            "tool": "projeto_pico",  # a NCBI pede que identifiquemos a ferramenta
        },
        timeout=30,
    )
    r.raise_for_status()  # se o pedido falhar (ex.: sem internet), dá erro aqui
    return r.json()["esearchresult"]["idlist"]


def buscar_artigos(pmids):
    """Passo 2: recebe PMIDs e devolve uma lista de dicionários, um por artigo."""
    time.sleep(0.4)  # respeitar o limite de 3 pedidos por segundo
    r = requests.get(
        f"{URL_BASE}/efetch.fcgi",
        params={"db": "pubmed", "id": ",".join(pmids), "retmode": "xml",
                "tool": "projeto_pico"},
        timeout=60,
    )
    r.raise_for_status()

    raiz = ET.fromstring(r.content)
    artigos = []
    for art in raiz.findall(".//PubmedArticle"):
        # O abstract pode vir dividido em secções (BACKGROUND, METHODS, RESULTS...).
        # Juntamos tudo num só texto, mantendo o nome de cada secção.
        partes = []
        for sec in art.findall(".//Abstract/AbstractText"):
            texto = "".join(sec.itertext()).strip()  # itertext apanha texto com <i>, <sup>...
            rotulo = sec.get("Label")
            partes.append(f"{rotulo}: {texto}" if rotulo else texto)
        abstract = "\n".join(partes)

        if not abstract:  # há artigos sem abstract (cartas, editoriais) -> ignorar
            continue

        artigos.append({
            "pmid": art.findtext(".//PMID"),
            "titulo": "".join(art.find(".//ArticleTitle").itertext()).strip(),
            "revista": art.findtext(".//Journal/Title"),
            "ano": art.findtext(".//JournalIssue/PubDate/Year")
                   or art.findtext(".//JournalIssue/PubDate/MedlineDate"),
            "abstract": abstract,
            # ITERAÇÃO 1: o "Publication Type" oficial do PubMed. Bibliotecários
            # da NLM classificam cada artigo à mão: "Review", "Meta-Analysis",
            # "Randomized Controlled Trial"... É informação MAIS FIÁVEL do que
            # pedir ao LLM que adivinhe o tipo a partir do texto.
            "tipos_publicacao": [t.text for t in art.findall(".//PublicationType")],
        })
    return artigos


# Teste rápido: correr só este ficheiro ->  python pubmed.py
if __name__ == "__main__":
    ids = pesquisar("atrial fibrillation smartwatch", n_artigos=3)
    print("PMIDs:", ids)
    for a in buscar_artigos(ids):
        print(f"\n[{a['pmid']}] {a['titulo']} ({a['revista']}, {a['ano']})")
        print(a["abstract"][:300], "...")
