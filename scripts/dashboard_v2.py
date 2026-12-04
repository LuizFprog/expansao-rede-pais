"""
Dashboard de Pareto do problema v2 (enlaces pelo rio, impacto ponderado): front da
união das execuções semeadas e aleatórias a 150 km e abas de evolução das execuções
semeadas. Pré-requisito: exportar_front.py --estagio v2_semeada v2_aleatoria
--out outputs/pareto_v2 --saida outputs/pareto_v2/front_principal_150km.npz

Uso: python scripts/dashboard_v2.py [--saida docs/pais_pareto.html]
"""

import argparse
import glob
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

import numpy as np

import build_pareto_dashboard as bpd
import pareto_evolucao as evo
from analysis.evolutionary.seeds import genes_da_topologia

V2 = os.path.join(ROOT, 'outputs', 'pareto_v2')
ALCANCE = 150


def ligar_execucoes(destino):
    """Expõe as execuções semeadas a 150 km no formato de pareto_evolucao (runs/<alg>_s<semente>.npz)."""
    os.makedirs(destino, exist_ok=True)
    for f in glob.glob(os.path.join(V2, 'runs', f'alcance{ALCANCE}', '*_uniforme_semeada_s*.npz')):
        d = np.load(f)
        alvo = os.path.join(destino, f"{d['algoritmo']}_s{int(d['semente'])}.npz")
        if not os.path.exists(alvo):
            try:
                os.link(f, alvo)
            except OSError:
                shutil.copyfile(f, alvo)


def tcc_original_na_evolucao(arq):
    """Troca, no JSON da evolução, o TCC adaptado ao alcance pelo TCC original (mesma
    referência do front e do artigo)."""
    prob, df, _ = bpd.problema_com_tcc(ALCANCE)
    f = prob.originais(prob.objetivos_brutos(genes_da_topologia(prob.E_cand, df, adaptar=False)))[0]
    with open(arq, encoding='utf-8') as fh:
        dados = json.load(fh)
    dados['refs']['tcc'] = [float(v) for v in f]
    with open(arq, 'w', encoding='utf-8') as fh:
        json.dump(dados, fh, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--saida', default=bpd.SAIDA)
    args = ap.parse_args()
    out_evo = os.path.join(V2, 'evolucao')
    ligar_execucoes(os.path.join(out_evo, 'runs'))
    evo.estrategias = lambda _: {a: ('uniforme', 'semeada') for a in evo.NOMES}
    evo.consolidar(out_evo, V2, ALCANCE, 30, pagina=False)
    tcc_original_na_evolucao(os.path.join(out_evo, 'evolucao_dados.json'))
    bpd.construir(os.path.join(V2, f'front_principal_{ALCANCE}km.npz'), float(ALCANCE),
                  saida=args.saida, evolucao=os.path.join(out_evo, 'evolucao_dados.json'))


if __name__ == '__main__':
    main()
