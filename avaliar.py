# =============================================================================
# avaliar.py — Calcular a taxa de acerto a partir da tua avaliação manual
# =============================================================================
#
# PORQUÊ AVALIAR?
# ---------------
# Avaliar é o que separa "fiz uma demo" de "construí um sistema". Sem números:
#   - não sabes se o sistema funciona (parecer bem em 2 exemplos não chega)
#   - não sabes se uma mudança (outro prompt, outro modelo) MELHOROU ou PIOROU
#   - não sabes QUAIS campos falham mais (e onde vale a pena trabalhar)
# Em entrevistas, "tive 85% de acerto no campo X e o erro típico era Y" vale
# muito mais do que "funciona bem".
#
# COMO USAR
# ---------
#   1. Abre dados/para_avaliar.xlsx no Excel
#   2. Para cada artigo, lê o abstract e compara com cada campo extraído
#   3. Nas colunas amarelas ok_<campo>, escreve 1 (certo) ou 0 (errado)
#      Dica: se o campo está vazio (null) e o abstract de facto não tem essa
#      informação, isso é CERTO (1). Se está vazio mas a informação está lá,
#      é ERRADO (0).
#   4. Grava (Ctrl+S), FECHA o Excel e corre:  python avaliar.py
#
# O QUE ESTE SCRIPT FAZ
# ---------------------
#   para_avaliar.xlsx -> ler as tuas notas (0/1) -> contar certos por campo
#   -> imprimir uma tabela com a percentagem de acerto de cada campo + total
#
# Repara: este ficheiro NÃO usa o LLM. É só Python a contar as tuas notas.
# =============================================================================


# -----------------------------------------------------------------------------
# IMPORTS
# -----------------------------------------------------------------------------
import sys                           # para ler argumentos da linha de comandos
from pathlib import Path             # para construir o caminho do ficheiro

from openpyxl import load_workbook   # para LER um Excel que já existe

# Vamos buscar a lista de campos ao main.py, para não a escrever duas vezes.
# Se um dia acrescentares um campo ao main.py, este script apanha-o sozinho.
# (Graças ao "if __name__ == '__main__'" do main.py, este import NÃO corre
#  o pipeline: só traz a lista.)
from main import CAMPOS_PICO


# -----------------------------------------------------------------------------
# PASSO 1: LER O EXCEL
# -----------------------------------------------------------------------------
# O ficheiro está na pasta "dados", ao lado deste script.
# Por defeito lê para_avaliar.xlsx. Para avaliar OUTRO ficheiro (ex.: o de
# uma iteração de melhoria), passa o nome a seguir ao comando:
#     python avaliar.py para_avaliar_20261201_1430.xlsx
# sys.argv é a lista de palavras do comando: ["avaliar.py", "para_avaliar_...xlsx"]
nome = sys.argv[1] if len(sys.argv) > 1 else "para_avaliar.xlsx"
CAMINHO = Path(__file__).parent / "dados" / nome
print(f"Ficheiro: {nome}")

# load_workbook abre o ficheiro; .active é a primeira folha.
# (Se o Excel ainda estiver aberto com alterações por gravar, o Python lê
#  a versão antiga: grava antes de correr!)
ws = load_workbook(CAMINHO).active

# iter_rows(values_only=True) dá cada linha como um tuplo só com os valores:
#   ("pmid", "link", "titulo", "study_type", "ok_study_type", ...)   <- linha 1
#   ("38328946", "https://...", "Wearable...", "RCT", 1, ...)        <- linha 2
#   ...
filas = list(ws.iter_rows(values_only=True))

# Separar a 1.ª linha (cabeçalhos) das restantes (os artigos):
#   filas[0]  -> a primeira
#   filas[1:] -> da segunda até ao fim
cabecalhos, artigos = filas[0], filas[1:]

# Transformar cada linha num dicionário, para acedermos por NOME e não por
# posição:  linha["ok_population"]  em vez de  linha[6]
# zip junta cabeçalhos e valores aos pares: ("pmid", "38328946"), ...
linhas = [dict(zip(cabecalhos, fila)) for fila in artigos]


# -----------------------------------------------------------------------------
# PASSO 2: CABEÇALHO DA TABELA
# -----------------------------------------------------------------------------
# Formatação de texto com f-strings:
#   {'Campo':<15}  -> texto alinhado à ESQUERDA, ocupando 15 caracteres
#   {'Certos':>8}  -> texto alinhado à DIREITA, ocupando 8 caracteres
# Assim as colunas ficam alinhadas no terminal.
print(f"Avaliação de {len(linhas)} artigos\n")
print(f"{'Campo':<15}{'Certos':>8}{'Avaliados':>11}{'Acerto':>9}")
print("-" * 43)  # "-" repetido 43 vezes = uma linha separadora


# -----------------------------------------------------------------------------
# PASSO 3: CONTAR CERTOS POR CAMPO
# -----------------------------------------------------------------------------
total_certos = total_avaliados = 0  # contadores para o total geral

for campo in CAMPOS_PICO:
    # a) Ir buscar a nota deste campo em cada artigo.
    #    str(...).strip() porque o Excel pode guardar o 1 como NÚMERO (1) ou
    #    como TEXTO ("1 "), e uma célula vazia vem como None. Convertendo tudo
    #    para texto sem espaços, tratamos todos os casos da mesma forma.
    notas = [str(l[f"ok_{campo}"]).strip() for l in linhas]

    # b) Ficar só com as notas válidas ("0" ou "1").
    #    Células vazias ("None") ou com outra coisa são ignoradas, por isso
    #    podes correr o script a meio da avaliação: conta só o que já fizeste.
    notas = [n for n in notas if n in ("0", "1")]

    # c) Contar
    certos = notas.count("1")        # quantos "1"
    total_certos += certos           # somar ao total geral
    total_avaliados += len(notas)

    # d) Percentagem: certos / avaliados.
    #    :.0%  -> formata como percentagem sem casas decimais (0.8 -> "80%")
    #    Se não houver notas, mostra "-" (evita dividir por zero).
    acerto = f"{certos / len(notas):.0%}" if notas else "-"

    print(f"{campo:<15}{certos:>8}{len(notas):>11}{acerto:>9}")


# -----------------------------------------------------------------------------
# PASSO 4: TOTAL GERAL
# -----------------------------------------------------------------------------
print("-" * 43)
if total_avaliados:  # se avaliaste pelo menos uma célula
    print(f"{'TOTAL':<15}{total_certos:>8}{total_avaliados:>11}"
          f"{total_certos / total_avaliados:>9.0%}")
else:
    print("Ainda não preencheste nenhuma coluna ok_* (usa 1 ou 0).")


# =============================================================================
# DEPOIS DE TERES OS NÚMEROS
# =============================================================================
# 1. Copia a tabela para a secção "Results" do README.md do projeto.
# 2. Olha para os campos com MENOS acerto e pergunta: porquê?
#    - O modelo confunde categorias? (ex.: review narrativa vs. sistemática)
#    - Inventa valores? (ex.: sample_size que não está no abstract)
#    - Resume demais ou de menos?
#    Escreve isso na "Error analysis" do README: é a parte que mais impressiona.
# 3. Experimenta UMA melhoria (ex.: explicar melhor esse campo no SYSTEM_PROMPT
#    do extrator.py), corre outra vez o main.py e reavalia. Melhorou?
#    Isto é o ciclo real de trabalho com LLMs: mudar -> medir -> comparar.
# =============================================================================
