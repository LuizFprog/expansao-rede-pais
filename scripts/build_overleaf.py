"""
Gera um pacote LaTeX pronto para o Overleaf a partir do conteúdo do short
paper (mesmo texto do short_paper.pdf), no formato IEEE (IEEEtran).

Saída: outputs/overleaf/
    main.tex              -> documento principal (classe IEEEtran)
    fig_comunidades.png   -> Fig. 1
    fig_arvore_conexoes.png -> Fig. 2
    fig_sensibilidade.png -> Fig. 3
    LEIA-ME.txt           -> instruções de importação

Uso:  python scripts/build_overleaf.py
"""

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_short_paper import (TITULO, AUTOR, ORIENT, INST, RESUMO, PALAVRAS,
                               ABSTRACT, KEYWORDS, CONTENT, REFS)

OUT = ROOT / "outputs" / "overleaf"
FIGDIR = ROOT / "outputs" / "artigo"
OUT.mkdir(parents=True, exist_ok=True)

# títulos limpos das seções (o IEEEtran numera sozinho em romanos)
SECOES = {
    'I. INTRODUÇÃO': 'Introdução',
    'II. FUNDAMENTAÇÃO E TRABALHOS RELACIONADOS':
        'Fundamentação e Trabalhos Relacionados',
    'III. METODOLOGIA': 'Metodologia',
    'IV. RESULTADOS E DISCUSSÃO': 'Resultados e Discussão',
    'V. CONCLUSÃO': 'Conclusão',
}


def esc(t: str) -> str:
    """Escapa os poucos caracteres especiais do LaTeX presentes no texto."""
    for a, b in (('&', r'\&'), ('%', r'\%'), ('#', r'\#'), ('_', r'\_')):
        t = t.replace(a, b)
    return t


def body(t: str) -> str:
    """Escapa e converte as citações [n] em \\cite{refn}."""
    return re.sub(r'\[(\d+)\]', r'\\cite{ref\1}', esc(t))


def montar_corpo() -> str:
    linhas = []
    for kind, payload in CONTENT:
        if kind == 'h1':
            titulo = SECOES.get(payload, re.sub(r'^[IVX]+\.\s*', '', payload))
            linhas.append(f"\n\\section{{{titulo}}}")
        elif kind == 'body':
            linhas.append(body(payload) + "\n")
        elif kind == 'fig':
            fname, caption = payload
            base = fname.rsplit('.', 1)[0]
            cap = re.sub(r'^Fig\.\s*\d+\.\s*', '', caption)  # o \caption já numera
            linhas.append(
                "\\begin{figure}[t]\n\\centering\n"
                f"\\includegraphics[width=\\columnwidth]{{{base}}}\n"
                f"\\caption{{{body(cap)}}}\n\\label{{fig:{base}}}\n"
                "\\end{figure}")
        elif kind == 'tab':
            fname, caption = payload
            base = fname.rsplit('.', 1)[0]
            cap = re.sub(r'^Tabela\s+[IVX]+\.\s*', '', caption)  # \caption numera
            linhas.append(
                "\\begin{table}[t]\n\\centering\n"
                f"\\includegraphics[width=\\columnwidth]{{{base}}}\n"
                f"\\caption{{{body(cap)}}}\n\\label{{tab:{base}}}\n"
                "\\end{table}")
        # blocos 'gap' (placeholders) são ignorados; já não existem
    return "\n".join(linhas)


def montar_refs() -> str:
    itens = "\n".join(f"\\bibitem{{ref{i+1}}} {esc(r)}"
                      for i, r in enumerate(REFS))
    return ("\\begin{thebibliography}{00}\n" + itens +
            "\n\\end{thebibliography}")


TEX = r"""\documentclass[conference]{IEEEtran}
\IEEEoverridecommandlockouts
\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage[brazil]{babel}
\usepackage{graphicx}
\usepackage{amsmath}
\usepackage{cite}

\begin{document}

\title{%(titulo)s}

\author{\IEEEauthorblockN{%(autor)s}
\IEEEauthorblockA{%(inst)s\\ %(orient)s}}

\maketitle

\begin{abstract}
%(resumo)s
\end{abstract}

\begin{IEEEkeywords}
%(palavras)s
\end{IEEEkeywords}

\vspace{4pt}
\noindent\textit{\textbf{Abstract}---%(abstract)s}

\vspace{2pt}
\noindent\textit{\textbf{Keywords}---%(keywords)s}

%(corpo)s

%(refs)s

\end{document}
"""


def main():
    tex = TEX % {
        'titulo': esc(TITULO),
        'autor': esc(AUTOR),
        'inst': esc(INST),
        'orient': esc(ORIENT),
        'resumo': esc(RESUMO),
        'palavras': esc(PALAVRAS),
        'abstract': esc(ABSTRACT),
        'keywords': esc(KEYWORDS),
        'corpo': montar_corpo(),
        'refs': montar_refs(),
    }
    (OUT / "main.tex").write_text(tex, encoding='utf-8')
    print("  ok  main.tex")

    # copia as figuras referenciadas
    for fig in ('fig_metodologia.png', 'fig_comunidades.png',
                'fig_arvore_conexoes.png', 'fig_sensibilidade.png',
                'tabela_trabalhos_relacionados.png'):
        src = FIGDIR / fig
        if src.exists():
            shutil.copy(src, OUT / fig)
            print(f"  ok  {fig}")
        else:
            print(f"  FALTA  {fig} (rode scripts/build_figuras_artigo.py)")

    leia = (
        "PACOTE OVERLEAF — Short paper PAIS\n"
        "==================================\n\n"
        "Como importar no Overleaf:\n"
        "1. Compacte esta pasta (outputs/overleaf) em um .zip.\n"
        "2. No Overleaf: New Project > Upload Project > selecione o .zip.\n"
        "3. Em Menu > Compiler, deixe 'pdfLaTeX'. Documento principal: main.tex.\n"
        "4. Compile. A classe IEEEtran já vem instalada no Overleaf.\n\n"
        "Conteúdo:\n"
        "  main.tex                 documento (classe IEEEtran, 2 colunas)\n"
        "  fig_metodologia.png      Fig. 1 (fluxograma)\n"
        "  fig_comunidades.png      Fig. 2\n"
        "  fig_arvore_conexoes.png  Fig. 3\n"
        "  fig_sensibilidade.png    Fig. 4\n"
        "  tabela_trabalhos_relacionados.png  Tabela I\n\n"
        "Observações:\n"
        "  - As citacoes no texto usam \\cite{refN}; as referencias estao\n"
        "    em thebibliography, na ordem de aparicao.\n"
        "  - O Resumo (PT) esta em \\begin{abstract}; o Abstract (EN) segue\n"
        "    logo abaixo das palavras-chave.\n"
        "  - Se preferir gerar a bibliografia por .bib, peca a versao BibTeX.\n"
    )
    (OUT / "LEIA-ME.txt").write_text(leia, encoding='utf-8')
    print("  ok  LEIA-ME.txt")
    print(f"\nPacote pronto em: {OUT}")


if __name__ == '__main__':
    main()
