"""
Validação em benchmark (entrega da disciplina): NSGA-II, NSGA-III e MOEA/D em
DTLZ2 e DTLZ7 com 3 e 4 objetivos, no mesmo orçamento do problema real (30 mil
avaliações, população 100), 30 sementes. Indicadores contra o front verdadeiro
quando o pymoo o fornece, senão contra a união não dominada das execuções.
Cada execução vai para outputs/pareto/dtlz/runs/ (retomável).

Uso: python scripts/pareto_dtlz.py [--procs N] [--sementes 30] [--n-evals 30000]
"""

import argparse
import glob
import itertools
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd
from pymoo.algorithms.moo.moead import MOEAD
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.algorithms.moo.nsga3 import NSGA3
from pymoo.decomposition.tchebicheff import Tchebicheff
from pymoo.optimize import minimize
from pymoo.problems import get_problem
from pymoo.termination.max_eval import MaximumFunctionCallTermination
from pymoo.util.ref_dirs import get_reference_directions

import config
from analysis.evolutionary import indicators as ind
from analysis.evolutionary.experiment import ALGORITMOS, direcoes_referencia, front_da_populacao
from visualization.pareto_charts import plot_boxplots

PROBLEMAS = ('dtlz2', 'dtlz7')
N_OBJ = (3, 4)
POP = 100
INDICADORES = ['hv', 'igd_plus', 'spacing', 'max_spread']
MAIOR_MELHOR = {'hv': True, 'igd_plus': False, 'spacing': False, 'max_spread': True}


def montar(nome, n_obj):
    """Algoritmo com os operadores reais padrão do pymoo (SBX e mutação
    polinomial); NSGA-III e MOEA/D com 100 direções de referência."""
    if nome == 'nsga2':
        return NSGA2(pop_size=POP)
    dirs = direcoes_referencia(n_obj, POP)
    if nome == 'nsga3':
        return NSGA3(dirs, pop_size=POP)
    return MOEAD(dirs, n_neighbors=20, prob_neighbor_mating=0.9,
                 decomposition=Tchebicheff())


def caminho_run(out_dir, prob_nome, n_obj, algo, seed):
    return os.path.join(out_dir, 'runs', f'{prob_nome}_M{n_obj}_{algo}_s{seed}.npz')


def rodar_um(tarefa):
    """Worker: uma execução (problema, nº de objetivos, algoritmo, semente)."""
    prob_nome, n_obj, algo, seed, n_evals, out_dir = tarefa
    destino = caminho_run(out_dir, prob_nome, n_obj, algo, seed)
    if os.path.exists(destino):
        return destino, 0.0
    problem = get_problem(prob_nome, n_obj=n_obj)
    t0 = time.perf_counter()
    res = minimize(problem, montar(algo, n_obj), MaximumFunctionCallTermination(n_evals),
                   seed=seed, verbose=False)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    _, F = front_da_populacao(res.pop)   # não dominadas da população final, não res.F
    np.savez_compressed(destino, F=F, tempo=time.perf_counter() - t0,
                        problema=prob_nome, n_obj=n_obj, algoritmo=algo, semente=seed)
    return destino, time.perf_counter() - t0


def front_verdadeiro(prob_nome, n_obj):
    """Front verdadeiro do DTLZ2 (esfera unitária amostrada em direções Das-Dennis,
    fórmula fechada). Para o DTLZ7 o pymoo só fornece o front de 3 objetivos, por
    download, então ele usa a união das execuções (devolve None)."""
    if prob_nome != 'dtlz2':
        return None
    dirs = get_reference_directions('das-dennis', n_obj, n_partitions=20 if n_obj == 3 else 12)
    return np.atleast_2d(get_problem(prob_nome, n_obj=n_obj).pareto_front(dirs))


def consolidar(out_dir):
    """Indicadores por execução, medianas, testes pareados e boxplots."""
    linhas = []
    for prob_nome, n_obj in itertools.product(PROBLEMAS, N_OBJ):
        runs = []
        for f in sorted(glob.glob(caminho_run(out_dir, prob_nome, n_obj, '*', '*'))):
            d = np.load(f)
            runs.append(dict(algoritmo=str(d['algoritmo']), semente=int(d['semente']),
                             F=d['F'], tempo=float(d['tempo'])))
        if not runs:
            continue
        pf = front_verdadeiro(prob_nome, n_obj)
        Fref = pf if pf is not None else ind.front_referencia([r['F'] for r in runs])
        normalizar = ind.normalizador(Fref)
        Fref_n = normalizar(Fref)
        for r in runs:
            linhas.append({'problema': prob_nome, 'n_obj': n_obj, 'caso': f'{prob_nome} M={n_obj}',
                           'algoritmo': r['algoritmo'], 'semente': r['semente'],
                           'tempo': r['tempo'], 'referencia': 'verdadeiro' if pf is not None else 'uniao',
                           **ind.indicadores(r['F'], normalizar, Fref_n)})
    if not linhas:
        print('sem execuções gravadas')
        return
    tab = pd.DataFrame(linhas)
    tab.to_csv(os.path.join(out_dir, 'dtlz_indicadores.csv'), index=False)
    resumo = tab.groupby(['caso', 'algoritmo'])[INDICADORES + ['n_solucoes', 'tempo']].median().round(4)
    resumo.to_csv(os.path.join(out_dir, 'dtlz_resumo.csv'))
    print('\nMedianas por caso e algoritmo:')
    print(resumo.to_string())
    testes = []
    for caso, sub in tab.groupby('caso'):
        for m in INDICADORES:
            kw, par = ind.comparar_grupos(sub, m, 'algoritmo', 'semente', MAIOR_MELHOR[m])
            par.insert(0, 'metrica', m)
            par.insert(0, 'caso', caso)
            par.insert(2, 'kruskal_p', kw.pvalue if kw is not None else np.nan)
            testes.append(par)
    pd.concat(testes, ignore_index=True).to_csv(os.path.join(out_dir, 'dtlz_testes.csv'), index=False)
    for m in ('hv', 'igd_plus'):
        plot_boxplots(tab, m, 'algoritmo', 'caso', os.path.join(out_dir, f'dtlz_{m}.png'),
                      f'DTLZ: {m} por algoritmo ({tab["semente"].nunique()} sementes, '
                      f'{POP} indivíduos, orçamento fixo)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--procs', type=int, default=max(1, (os.cpu_count() or 2) // 2))
    ap.add_argument('--sementes', type=int, default=30)
    ap.add_argument('--n-evals', type=int, default=30_000)
    ap.add_argument('--consolidar', action='store_true')
    ap.add_argument('--out', default=config.output(os.path.join('pareto', 'dtlz')))
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    if not args.consolidar:
        for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
            os.environ[v] = '1'
        tarefas = [(p, m, a, s, args.n_evals, args.out)
                   for p, m, a, s in itertools.product(PROBLEMAS, N_OBJ, ALGORITMOS,
                                                       range(args.sementes))]
        pendentes = [t for t in tarefas if not os.path.exists(caminho_run(args.out, *t[:4]))]
        print(f'[dtlz] {len(tarefas)} execuções, {len(pendentes)} pendentes, '
              f'{args.procs} processos', flush=True)
        t0, feitas = time.perf_counter(), 0
        with Pool(args.procs) as pool:
            for destino, tempo in pool.imap_unordered(rodar_um, pendentes):
                feitas += 1
                dec = (time.perf_counter() - t0) / 60
                print(f'  {feitas:4d}/{len(pendentes)}  {os.path.basename(destino):32s} '
                      f'{tempo:5.1f} s | decorrido {dec:5.1f} min, '
                      f'restam ~{dec / feitas * (len(pendentes) - feitas):5.1f} min', flush=True)
    consolidar(args.out)


if __name__ == '__main__':
    main()
