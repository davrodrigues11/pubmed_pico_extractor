# =============================================================================
# extrator.py — Usar o LLM para extrair PICO de um abstract
# =============================================================================
#
# PICO é o formato usado em medicina baseada na evidência para resumir estudos:
#   P - Population    (quem foi estudado)
#   I - Intervention  (o que foi testado)
#   C - Comparison    (contra o quê)
#   O - Outcome       (o que se mediu / o resultado)
#
# É exatamente o exercício 4 (JSON estruturado), com 3 lições aplicadas:
#   - schema com "null" permitido  -> o modelo pode dizer "não está no texto"
#     (lembra-te: sem null, ele inventou FC = 100)
#   - temperature 0                -> extração estável e reprodutível
#   - prompt em INGLÊS             -> os abstracts estão em inglês, e em inglês
#     o modelo percebe melhor e gasta menos tokens (exercícios 1 e 5)
# =============================================================================

import json

import requests

MODELO = "llama3.2:3b"

# Lista de tipos de estudo possíveis (enum = só pode ser um destes)
TIPOS_ESTUDO = ["RCT", "observational", "diagnostic_accuracy", "systematic_review",
                "meta_analysis", "narrative_review", "other"]

SCHEMA = {
    "type": "object",
    "properties": {
        "study_type": {"type": "string", "enum": TIPOS_ESTUDO},
        "population": {"type": ["string", "null"]},
        "sample_size": {"type": ["integer", "null"]},
        "intervention": {"type": ["string", "null"]},
        "comparison": {"type": ["string", "null"]},
        "outcome": {"type": ["string", "null"]},
        "main_result": {"type": ["string", "null"]},
    },
    "required": ["study_type", "population", "sample_size", "intervention",
                 "comparison", "outcome", "main_result"],
}

# O system prompt diz ao modelo O QUE fazer em cada campo e QUANDO usar null.
# Instruções claras e específicas = melhores resultados (curso de prompt engineering).
SYSTEM_PROMPT = """You extract PICO information from biomedical abstracts.
Rules:
- Use ONLY information written in the abstract. Never invent.
- If a field is not mentioned, use null.
- population: who was studied (short phrase).
- sample_size: total number of participants as an integer, or null.
- intervention: what was tested (device, drug, method).
- comparison: what it was compared against, or null if there is no comparison.
- outcome: what was measured.
- main_result: the key finding in one sentence, with numbers if given.
- Keep each field short (under 25 words)."""


def extrair_pico(abstract):
    """Recebe o texto de um abstract e devolve um dicionário com os campos PICO."""
    r = requests.post(
        "http://localhost:11434/api/chat",
        json={
            "model": MODELO,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Abstract:\n\"\"\"\n{abstract}\n\"\"\""},
            ],
            "format": SCHEMA,
            "stream": False,
            "options": {"temperature": 0},
        },
        timeout=300,
    )
    r.raise_for_status()
    dados = json.loads(r.json()["message"]["content"])
    return limpar(dados)


def limpar(dados):
    """Corrige um erro típico de modelos pequenos: escrever o TEXTO "null"
    em vez do valor null verdadeiro. Para o schema, "null" entre aspas é uma
    string válida, por isso o format não o impede. Corrigimos no código.
    (Lição: nunca confies 100% no output do LLM; valida e limpa.)"""
    vazios = {"null", "none", "n/a", "na", "not mentioned", "not reported", ""}
    for campo, valor in dados.items():
        if isinstance(valor, str) and valor.strip().lower() in vazios:
            dados[campo] = None
    return dados


# =============================================================================
# ITERAÇÃO 1: study_type a partir dos METADADOS do PubMed
# =============================================================================
# Problema medido: study_type acertou só 4/10. O LLM reage à PALAVRA "review"
# e chama "systematic_review" a revisões narrativas.
#
# Ideia: não pedir ao LLM o que já existe em dados estruturados e fiáveis.
# O PubMed já classifica os artigos (Publication Type). Usamos isso quando
# o tipo é específico; quando só diz "Journal Article" (não diz nada), fica
# a resposta do LLM. Isto chama-se uma abordagem HÍBRIDA: regras/dados onde
# são fiáveis, LLM onde são precisos.
#
# A ORDEM importa: uma meta-análise também costuma ter "Review", por isso
# verificamos primeiro os tipos mais específicos.
MAPA_PUBMED = [
    ("Meta-Analysis", "meta_analysis"),
    ("Systematic Review", "systematic_review"),
    ("Randomized Controlled Trial", "RCT"),
    ("Observational Study", "observational"),
    ("Review", "narrative_review"),  # "Review" sem "Systematic" = revisão narrativa
]


def tipo_pelo_pubmed(tipos_publicacao):
    """Devolve o study_type segundo o PubMed, ou None se o PubMed não for
    específico (ex.: só "Journal Article")."""
    for tipo_pubmed, tipo_nosso in MAPA_PUBMED:
        if tipo_pubmed in tipos_publicacao:
            return tipo_nosso
    return None


def extrair(artigo):
    """O extrator completo: LLM para tudo + correção do study_type pelo PubMed.
    Recebe um artigo (dicionário do pubmed.py) e devolve os campos PICO,
    mais "study_type_fonte" a dizer de onde veio o tipo (para analisares)."""
    pico = extrair_pico(artigo["abstract"])
    tipo = tipo_pelo_pubmed(artigo.get("tipos_publicacao", []))
    if tipo:
        pico["study_type"] = tipo
        pico["study_type_fonte"] = "pubmed"
    else:
        pico["study_type_fonte"] = "llm"
    return pico


# Teste rápido:  python extrator.py
if __name__ == "__main__":
    exemplo = ("BACKGROUND: Smartwatches can detect irregular pulse. METHODS: 419,297 "
               "participants used a smartwatch app; those notified of an irregular pulse "
               "received an ECG patch. RESULTS: 0.52% received notifications; the positive "
               "predictive value was 0.84.")
    print(json.dumps(extrair_pico(exemplo), indent=2, ensure_ascii=False))
