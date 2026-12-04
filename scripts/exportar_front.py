"""
Exporta o front de referência de um estágio (união não dominada das execuções
dos três algoritmos) como .npz para o dashboard de Pareto: todas as topologias
não dominadas em X_total/F_total e um subconjunto representativo de até --n-max
em X/F (amostragem do ponto mais distante no espaço normalizado dos objetivos,
preservando os extremos), com a origem (algoritmo) de cada uma.

Uso: python scripts/exportar_front.py [--estagio principal [outro ...]] [--alcance 150]
         [--n-max 200] [--out outputs/pareto] [--saida outputs/pareto/front_principal.npz]
"""

import argparse
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

import numpy as np

import config
import pareto_experimento as pe
from analysis.evolutionary import indicators as ind
from analysis.evolutionary.experiment import nao_dominadas


def carregar_X(out_dir, alcance, configs, sementes):
    """Cromossomos de todas as execuções do estágio e o algoritmo de origem."""
    Xs, origens = [], []
    for (a, c, i) in configs:
        for f in sorted(glob.glob(pe.caminho_run(out_dir, alcance, pe.nome_config(a, c, i), '*'))):
            d = np.load(f)
            if int(d['semente']) not in sementes:
                continue
            X = np.atleast_2d(d['X']).astype(bool)
            Xs.append(X)
            origens += [a] * len(X)
    return np.vstack(Xs), np.array(origens)


def amostra_representativa(Fn, n_max):
    """Índices de até n_max pontos: os extremos de cada objetivo e, depois, sempre
    o ponto mais distante dos já escolhidos (espaço normalizado)."""
    if len(Fn) <= n_max:
        return np.arange(len(Fn))
    sel = list(dict.fromkeys(Fn.argmin(0).tolist()))
    dist = np.min([np.linalg.norm(Fn - Fn[i], axis=1) for i in sel], axis=0)
    while len(sel) < n_max:
        j = int(dist.argmax())
        sel.append(j)
        dist = np.minimum(dist, np.linalg.norm(Fn - Fn[j], axis=1))
    return np.array(sel)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--estagio', nargs='+', default=['principal'], choices=list(pe.ESTAGIOS))
    ap.add_argument('--alcance', type=int, default=150)
    ap.add_argument('--n-max', type=int, default=200)
    ap.add_argument('--out', default=config.output('pareto'), help='pasta com runs/ do estágio')
    ap.add_argument('--saida', default=None)
    args = ap.parse_args()
    out_dir = args.out
    saida = args.saida or os.path.join(out_dir, f'front_{"_".join(args.estagio)}_{args.alcance}km.npz')
    partes, configs, n_cfg = [], [], 0
    for est in args.estagio:
        e = pe.ESTAGIOS[est]
        sementes = set(range(e['semente_inicial'], e['semente_inicial'] + e['sementes']))
        cfg = pe.configs_do_estagio(est, out_dir)
        partes.append(carregar_X(out_dir, args.alcance, cfg, sementes))
        n_cfg += len(cfg) * len(sementes)

    prob, _, _ = pe.problema(args.alcance)
    X, origem = np.vstack([p[0] for p in partes]), np.concatenate([p[1] for p in partes])
    n_exec = len(X)
    _, idx = np.unique(X, axis=0, return_index=True)
    idx = np.sort(idx)
    X, origem = X[idx], origem[idx]
    F = prob.avaliar_bruto(X)
    nd = nao_dominadas(F)
    X, F, origem = X[nd], F[nd], origem[nd]
    sel = amostra_representativa(ind.normalizador(F)(F), args.n_max)
    np.savez_compressed(saida, X=X[sel], F=F[sel], origem=origem[sel], n_total=len(X),
                        X_total=X, F_total=F, origem_total=origem)
    por_alg = {str(a): int((origem == a).sum()) for a in sorted(set(origem))}
    print(f'{n_exec} soluções em {n_cfg} execuções -> {len(idx)} distintas '
          f'-> {len(X)} não dominadas {por_alg} -> {len(sel)} representativas')
    print(f'salvo em {os.path.relpath(saida, ROOT)}')


if __name__ == '__main__':
    main()
