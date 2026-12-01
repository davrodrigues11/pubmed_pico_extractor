# =============================================================================
# main.py — O pipeline completo (o "maestro" do projeto)
# =============================================================================
#
# Este ficheiro NÃO faz o trabalho pesado sozinho. Ele CHAMA os outros
# ficheiros pela ordem certa e guarda os resultados:
#
#   pubmed.py   -> sabe COMO pesquisar e descarregar artigos do PubMed
#   extrator.py -> sabe COMO pedir ao LLM para extrair o PICO
#   main.py     -> sabe a ORDEM: pesquisar -> extrair -> guardar -> preparar avaliação
#
# Fluxo:
#   TEMA -> PubMed (pubmed.py) -> abstracts -> LLM (extrator.py) -> PICO
#        -> dados/resultados.csv / .xlsx  (todos os artigos)
#        -> dados/para_avaliar.xlsx       (10 aleatórios para verificares à mão)
#
# Correr:   python main.py
# Depois:   abre dados/para_avaliar.xlsx no Excel, preenche as colunas ok_*
#           e corre   python avaliar.py
# =============================================================================


# -----------------------------------------------------------------------------
# IMPORTS: ir buscar as ferramentas de que precisamos
# -----------------------------------------------------------------------------
# Bibliotecas que já vêm com o Python:
import csv               # escrever ficheiros CSV
import random            # escolher artigos ao acaso para a avaliação
import time              # medir quanto tempo demora a extração
from pathlib import Path # lidar com pastas e caminhos de ficheiros

# openpyxl: biblioteca para criar ficheiros Excel a partir de Python
# (vem com o Anaconda; noutro PC: pip install openpyxl)
from openpyxl import Workbook                               # um ficheiro Excel novo
from openpyxl.styles import Alignment, Font, PatternFill    # formatação (texto, negrito, cor)
from openpyxl.utils import get_column_letter                # 1 -> "A", 2 -> "B", ...

# As NOSSAS funções, que estão nos outros ficheiros desta pasta.
# É assim que se divide um projeto: cada ficheiro tem uma responsabilidade.
from extrator import extrair
from pubmed import buscar_artigos, pesquisar


# -----------------------------------------------------------------------------
# CONFIGURAÇÃO: o que podes mudar sem mexer no resto do código
# -----------------------------------------------------------------------------
# Em MAIÚSCULAS por convenção: são valores fixos, ajustados aqui no topo.
#
# TEMA aceita a sintaxe de pesquisa do PubMed, ex.:
#   'atrial fibrillation AND smartwatch'
#   'deep learning AND chest x-ray'
#   'EEG AND seizure detection'
TEMA = "EEG AND seizure detection"
N_ARTIGOS = 20   # quantos artigos pedir ao PubMed (alguns vêm sem abstract)
N_AVALIAR = 10   # quantos vão para a tua avaliação manual

# Pasta onde se guardam os resultados: "dados", AO LADO deste ficheiro.
#   __file__  = o caminho deste ficheiro (main.py)
#   .parent   = a pasta onde ele está
#   / "dados" = a subpasta dados
# Assim funciona venha o script de onde vier.
PASTA = Path(__file__).parent / "dados"

# Os campos que o LLM extrai (têm de bater certo com o SCHEMA do extrator.py).
# O avaliar.py também importa esta lista.
CAMPOS_PICO = ["study_type", "population", "sample_size", "intervention",
               "comparison", "outcome", "main_result"]


# -----------------------------------------------------------------------------
# FUNÇÃO AUXILIAR 1: guardar em CSV
# -----------------------------------------------------------------------------
# CSV = texto simples, com os campos separados por ";". Ótimo para OUTROS
# PROGRAMAS lerem (Python, R, bases de dados...). Mau para abrir no Excel.
#
# Recebe:
#   caminho -> onde guardar
#   linhas  -> lista de dicionários (um por artigo)
#   colunas -> que campos guardar, e por que ordem
def guardar_csv(caminho, linhas, colunas):
    # "with open(...)" abre o ficheiro e FECHA-O sozinho no fim, mesmo com erro.
    #   "w"                -> modo escrita (substitui o ficheiro se já existir)
    #   newline=""         -> evita linhas em branco extra no Windows
    #   encoding utf-8-sig -> guarda bem os acentos e símbolos (≥, µ, ...)
    with open(caminho, "w", newline="", encoding="utf-8-sig") as f:
        # DictWriter escreve dicionários: cada chave vai para a sua coluna.
        # extrasaction="ignore" -> campos que não estão em "colunas" são ignorados
        w = csv.DictWriter(f, fieldnames=colunas, delimiter=";", extrasaction="ignore")
        w.writeheader()      # 1.ª linha: os nomes das colunas
        w.writerows(linhas)  # uma linha por artigo


# -----------------------------------------------------------------------------
# FUNÇÃO AUXILIAR 2: guardar em Excel (.xlsx)
# -----------------------------------------------------------------------------
# Porquê .xlsx e não só CSV? Ao abrir um CSV, o Excel ADIVINHA o separador
# (vírgula ou ponto e vírgula, depende das definições do Windows) e
# baralha-se com as mudanças de linha dentro dos abstracts. Resultado: tudo
# partido em colunas e linhas erradas (foi o que aconteceu da 1.ª vez).
# Um .xlsx guarda cada célula no sítio certo: não há nada para adivinhar.
def guardar_excel(caminho, linhas, colunas):
    # 1) Criar um livro Excel novo e ir buscar a folha ativa (a primeira)
    wb = Workbook()
    ws = wb.active

    # 2) Escrever os dados
    ws.append(colunas)  # ws.append(lista) acrescenta uma linha; a 1.ª = cabeçalhos
    for linha in linhas:
        # Para cada artigo, uma lista com os valores pela ordem das colunas.
        # .get(c) devolve None se o campo não existir (célula fica vazia).
        ws.append([linha.get(c) for c in colunas])

    # 3) Formatação, para ser fácil de ler e avaliar
    larguras = {"pmid": 11, "link": 14, "titulo": 40, "abstract": 100}
    amarelo = PatternFill("solid", fgColor="FFF2CC")  # cor de fundo (código hex)

    # enumerate(colunas, 1) -> (1, "pmid"), (2, "link"), ... (Excel conta a partir de 1)
    for i, nome in enumerate(colunas, 1):
        letra = get_column_letter(i)  # 1 -> "A", 2 -> "B", ...

        # Largura: a do dicionário; se não estiver lá, 8 para ok_* e 30 para o resto
        ws.column_dimensions[letra].width = larguras.get(
            nome, 8 if nome.startswith("ok_") else 30)

        ws[f"{letra}1"].font = Font(bold=True)  # cabeçalho a negrito

        if nome.startswith("ok_"):  # as colunas que TU preenches ficam a amarelo
            for celula in ws[letra]:
                celula.fill = amarelo

    # Texto com quebra automática e alinhado ao topo (da linha 2 para baixo)
    for fila in ws.iter_rows(min_row=2):
        for celula in fila:
            celula.alignment = Alignment(wrap_text=True, vertical="top")

    # "Congelar painéis" em B2: a linha 1 (cabeçalho) e a coluna A (PMID)
    # ficam sempre visíveis quando fazes scroll.
    ws.freeze_panes = "B2"

    # 4) Gravar o ficheiro
    # (Se o ficheiro estiver aberto no Excel, isto dá PermissionError: fecha-o.)
    wb.save(caminho)


# -----------------------------------------------------------------------------
# A FUNÇÃO PRINCIPAL: o pipeline, em 4 passos
# -----------------------------------------------------------------------------
def main():
    # Criar a pasta "dados" (exist_ok=True -> não dá erro se já existir)
    PASTA.mkdir(exist_ok=True)

    # ---------------------------------------------------------------
    # PASSO 1: PESQUISAR NO PUBMED (sem LLM)
    # ---------------------------------------------------------------
    # Lê-se de DENTRO para FORA:
    #   pesquisar(TEMA, N_ARTIGOS) -> devolve os IDs (PMIDs) dos artigos
    #   buscar_artigos(ids)        -> devolve os artigos: título, ano, abstract...
    # Artigos sem abstract são descartados (por isso podem vir menos de 20).
    print(f"A pesquisar no PubMed: '{TEMA}'...")
    artigos = buscar_artigos(pesquisar(TEMA, N_ARTIGOS))
    print(f"{len(artigos)} artigos com abstract.\n")

    # ---------------------------------------------------------------
    # PASSO 2: EXTRAIR O PICO DE CADA ABSTRACT (é aqui que entra o LLM)
    # ---------------------------------------------------------------
    resultados = []         # aqui vamos juntando uma linha por artigo
    inicio = time.time()    # hora de início, para medir a duração

    # enumerate(artigos, 1) dá o número (1, 2, 3...) e o artigo -> "[3/17]"
    for i, art in enumerate(artigos, 1):
        print(f"[{i}/{len(artigos)}] {art['titulo'][:70]}...")  # [:70] = só 70 caracteres

        # try / except: se UM artigo der erro (o Ollama falha, sai um JSON
        # estranho...), o programa NÃO para. Regista o erro, preenche os campos
        # com None e segue para o próximo. Com 1000 artigos, não queres perder
        # tudo por causa de um.
        try:
            pico = extrair(art)  # <- UMA chamada ao LLM por artigo (+ PubMed p/ study_type)
        except Exception as erro:
            print(f"   ERRO: {erro}")
            pico = {c: None for c in CAMPOS_PICO}  # todos os campos vazios

        # Juntar tudo numa linha (um dicionário):
        resultados.append({
            "pmid": art["pmid"],
            "link": f"https://pubmed.ncbi.nlm.nih.gov/{art['pmid']}/",  # para abrir o artigo
            "titulo": art["titulo"],
            "ano": art["ano"],
            **pico,  # "despeja" aqui os campos do PICO (study_type, population, ...)
            "abstract": art["abstract"],
        })

    print(f"\nExtração feita em {time.time() - inicio:.0f} s.")  # :.0f = sem casas decimais

    # ---------------------------------------------------------------
    # PASSO 3: GUARDAR TODOS OS RESULTADOS
    # ---------------------------------------------------------------
    # A mesma informação em dois formatos: CSV para programas, Excel para pessoas.
    colunas = (["pmid", "link", "titulo", "ano"] + CAMPOS_PICO
               + ["study_type_fonte", "abstract"])
    guardar_csv(PASTA / "resultados.csv", resultados, colunas)
    guardar_excel(PASTA / "resultados.xlsx", resultados, colunas)

    # ---------------------------------------------------------------
    # PASSO 4: PREPARAR A AVALIAÇÃO MANUAL
    # ---------------------------------------------------------------
    # Porquê ao acaso? Se fosses tu a escolher, sem querer escolhias os casos
    # mais fáceis, e a taxa de acerto ficava inflacionada.
    # Porquê seed(42)? Fixa o "acaso": sempre que corres, sai a MESMA amostra
    # (reprodutível). O 42 é só um número qualquer, por tradição.
    random.seed(42)
    amostra = random.sample(resultados, min(N_AVALIAR, len(resultados)))
    # min(...) -> se houver menos de 10 artigos, usa os que houver

    # Acrescentar a cada artigo as colunas vazias que TU vais preencher:
    #   ok_study_type, ok_population, ... -> 1 = certo, 0 = errado
    colunas_ok = [f"ok_{c}" for c in CAMPOS_PICO]
    for linha in amostra:
        for c in colunas_ok:
            linha[c] = ""

    # Ordem das colunas no Excel: cada campo SEGUIDO da sua coluna ok_,
    # para comparares lado a lado:
    #   study_type, ok_study_type, population, ok_population, ...
    # zip junta as duas listas aos pares; o "for x in par" desfaz os pares.
    colunas_alternadas = [x for par in zip(CAMPOS_PICO, colunas_ok) for x in par]

    # PROTEÇÃO: nunca escrever por cima de uma avaliação que já existe!
    # Se para_avaliar.xlsx já existir (talvez com as tuas notas), gravamos a
    # nova amostra com outro nome, com data e hora: para_avaliar_20261201_1430.xlsx
    # Útil nas iterações de melhoria: avalias a versão nova num ficheiro novo
    # e comparas com a antiga.
    destino = PASTA / "para_avaliar.xlsx"
    if destino.exists():
        destino = PASTA / f"para_avaliar_{time.strftime('%Y%m%d_%H%M')}.xlsx"
        print(f"\nAVISO: para_avaliar.xlsx já existe; não foi alterado. "
              f"Nova amostra gravada em {destino.name}")
    guardar_excel(destino, amostra,
                  ["pmid", "link", "titulo"] + colunas_alternadas + ["abstract"])

    # ---------------------------------------------------------------
    # FIM: dizer ao utilizador o que foi criado e o que fazer a seguir
    # ---------------------------------------------------------------
    print(f"\nGuardado na pasta {PASTA}:")
    print("  resultados.csv / resultados.xlsx  (todos os artigos)")
    print(f"  {destino.name:<33} (amostra para avaliares)")
    print("\nPróximo passo: abre para_avaliar.xlsx, preenche as colunas amarelas ok_* "
          "com 1 (certo) ou 0 (errado), grava, e corre:  python avaliar.py")


# -----------------------------------------------------------------------------
# PONTO DE ENTRADA
# -----------------------------------------------------------------------------
# "Só corre o main() se ESTE ficheiro for executado diretamente."
#   python main.py              -> __name__ == "__main__" -> corre o pipeline
#   from main import CAMPOS_PICO (no avaliar.py) -> NÃO corre o pipeline
# Sem isto, o avaliar.py ia correr o pipeline todo só para ir buscar uma lista.
if __name__ == "__main__":
    main()
