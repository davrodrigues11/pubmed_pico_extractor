# =============================================================================
# reavaliar.py — Medir uma melhoria nos MESMOS artigos (mudar -> medir -> comparar)
# =============================================================================
#
# Problema: se corrermos o main.py outra vez, o PubMed pode devolver outros
# artigos (a "relevância" muda com o tempo) e a amostra deixa de ser a mesma.
# Comparar 71% numa amostra com 80% noutra amostra não prova nada!
#
# Solução: este script
#   1. lê a avaliação antiga (dados/para_avaliar.xlsx) -> os mesmos 10 PMIDs
#   2. volta a descarregá-los e corre o extrator ATUAL (com as melhorias)
#   3. para cada campo:
#        - valor IGUAL ao antigo  -> copia a tua nota antiga (não precisas de reavaliar)
#        - valor DIFERENTE        -> deixa a célula vazia, para avaliares só isso
#   4. grava dados/para_avaliar_<nome>.xlsx
#
# Correr:   python reavaliar.py iter1
# Depois:   preenche as células ok_* vazias e corre  python avaliar.py para_avaliar_iter1.xlsx
# =============================================================================

import sys
from pathlib import Path

from openpyxl import load_workbook

from extrator import extrair
from main import CAMPOS_PICO, PASTA, guardar_excel  # reutilizar, não copiar código
from pubmed import buscar_artigos


def normalizar(valor):
    """Para comparar valores do Excel com valores novos: None, "" e espaços
    contam todos como "vazio"; números passam a texto (7 == "7")."""
    return "" if valor is None else str(valor).strip()


def main():
    nome = sys.argv[1] if len(sys.argv) > 1 else "nova"
    destino = PASTA / f"para_avaliar_{nome}.xlsx"
    if destino.exists():
        print(f"{destino.name} já existe: escolhe outro nome para não perderes notas.")
        return

    # 1) Ler a avaliação antiga: uma lista de dicionários, um por artigo
    ws = load_workbook(PASTA / "para_avaliar.xlsx").active
    linhas = list(ws.iter_rows(values_only=True))
    cabecalho = linhas[0]
    antigos = [dict(zip(cabecalho, l)) for l in linhas[1:] if l[0]]
    pmids = [str(a["pmid"]) for a in antigos]
    print(f"{len(pmids)} artigos da avaliação anterior.")

    # 2) Voltar a descarregar os mesmos artigos e extrair com o código ATUAL
    novos = {a["pmid"]: a for a in buscar_artigos(pmids)}

    saida = []
    mudancas = 0
    for i, antigo in enumerate(antigos, 1):
        pmid = str(antigo["pmid"])
        art = novos[pmid]
        print(f"[{i}/{len(antigos)}] {art['titulo'][:70]}...")
        pico = extrair(art)

        linha = {"pmid": pmid, "link": antigo["link"], "titulo": art["titulo"],
                 "study_type_fonte": pico["study_type_fonte"],
                 "abstract": art["abstract"]}

        # 3) Campo a campo: igual -> copia a nota; diferente -> vazio para avaliares
        for c in CAMPOS_PICO:
            linha[c] = pico.get(c)
            if normalizar(pico.get(c)) == normalizar(antigo[c]):
                linha[f"ok_{c}"] = antigo[f"ok_{c}"]
            else:
                linha[f"ok_{c}"] = ""
                mudancas += 1
                print(f"   MUDOU {c}: {antigo[c]!r} -> {pico.get(c)!r}")
        saida.append(linha)

    # 4) Gravar, com o mesmo formato do para_avaliar.xlsx
    colunas_alternadas = [x for c in CAMPOS_PICO for x in (c, f"ok_{c}")]
    guardar_excel(destino, saida, ["pmid", "link", "titulo"] + colunas_alternadas
                  + ["study_type_fonte", "abstract"])

    print(f"\n{mudancas} valores mudaram -> só essas células ok_* estão vazias.")
    print(f"Avalia-as em dados/{destino.name} e corre:  python avaliar.py {destino.name}")


if __name__ == "__main__":
    main()
