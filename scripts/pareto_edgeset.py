"""Compara a representação edge-set com o cromossomo binário no alcance de 150 km
(NSGA-II, NSGA-III e MOEA/D, sementes 100-129).
Uso: python scripts/pareto_edgeset.py [--procs N] [--consolidar]"""

# Representação edge-set (árvores de H, ver analysis/evolutionary/edgeset.py) contra
# o cromossomo binário do estágio principal, no alcance de 150 km.
#
# Roda NSGA-II, NSGA-III e MOEA/D com os operadores edge-set (mesma inicialização,
# população, orçamento e direções de referência do estágio principal, lidos de
# triagem_melhores.json) nas sementes 100-129 e grava cada execução em
# <out>/runs/alcance150/<algoritmo>_edgeset_<inicializacao>_s<semente>.npz
# (retomável). Depois compara com as execuções binárias de outputs/pareto/runs:
# front de referência = união das duas representações + TCC + PAIS puro; HV, IGD+,
# spacing, max spread e coverage; Mann-Whitney com A12 e Holm; fração das soluções
# binárias que precisaram de reparo. O tempo gravado depende da carga da máquina;
# a comparação justa de tempo vai em notas_edgeset.md (execuções pareadas).
#
# Uso: python scripts/pareto_edgeset.py [--procs N] [--consolidar]
#      teste curto: --n-evals 600 --sementes 1 --out <pasta descartável>

import argparse
import glob
import os
import sys
import time
from multiprocessing import Pool

for _v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_v] = '1'   # antes do numpy: os workers herdam e importam com 1 thread

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
sys.path.insert(0, AQUI)

import numpy as np
import pandas as pd
from pymoo.optimize import minimize
from pymoo.termination.max_eval import MaximumFunctionCallTermination
from scipy import stats

import config
import pareto_experimento as pe
from analysis.evolutionary import indicators as ind
from analysis.evolutionary.edgeset import GrafoH, montar_algoritmo_edgeset
from analysis.evolutionary.experiment import front_da_populacao, limpar_front
from analysis.evolutionary.seeds import genes_da_topologia, genes_mst

ALCANCE = 150
SEMENTE_INICIAL, N_SEMENTES = 100, 30
DIR_PARETO = config.output('pareto')   # execuções binárias; --pareto troca (só no processo principal)
ESTAGIO = 'principal'                  # estágio binário de referência; --estagio troca
METRICAS = ['hv', 'igd_plus', 'spacing', 'max_spread']
NOMES = {'nsga2': 'NSGA-II', 'nsga3': 'NSGA-III', 'moead': 'MOEA/D'}


def estrategias():
    """(algoritmo, cruzamento binário, inicialização) do estágio principal."""
    return pe.configs_do_estagio(ESTAGIO, DIR_PARETO)


def caminho_edgeset(out_dir, algo, init, seed):
    return os.path.join(out_dir, 'runs', f'alcance{ALCANCE}', f'{algo}_edgeset_{init}_s{seed}.npz')


def rodar_um(tarefa):
    """Worker: uma execução edge-set; pula se o arquivo já existe."""
    algo, init, seed, out_dir, n_evals = tarefa
    destino = caminho_edgeset(out_dir, algo, init, seed)
    if os.path.exists(destino):
        return destino, 0.0
    prob, df, E = pe.problema(ALCANCE)
    sementes = None
    if init == 'semeada':
        sementes = np.array([genes_da_topologia(E, df), np.zeros(prob.n_var, dtype=bool),
                             genes_mst(E)])
    alg, H = montar_algoritmo_edgeset(algo, prob, sementes, pe.POP)
    t0 = time.perf_counter()
    res = minimize(prob, alg, MaximumFunctionCallTermination(n_evals), seed=seed)
    X_bruto, F_bruto = front_da_populacao(res.pop)
    X, F, n_alt = limpar_front(prob, X_bruto, F_bruto)
    tempo = time.perf_counter() - t0
    arvores = float(np.mean([H.eh_arvore(x) for x in X_bruto]))
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    np.savez_compressed(destino, X=X, F=F, X_bruto=X_bruto, F_bruto=F_bruto, tempo=tempo,
                        n_gen=int(res.algorithm.n_gen), algoritmo=algo, inicializacao=init,
                        semente=seed, alcance=ALCANCE, n_evals=n_evals,
                        frac_arvore=arvores, n_alterados_limpeza=n_alt)
    return destino, tempo


def rodar(out_dir, procs, n_evals, n_sementes):
    """Dispara em paralelo as execuções edge-set pendentes."""
    tarefas = [(a, i, s, out_dir, n_evals) for a, _, i in estrategias()
               for s in range(SEMENTE_INICIAL, SEMENTE_INICIAL + n_sementes)]
    pendentes = [t for t in tarefas if not os.path.exists(caminho_edgeset(out_dir, *t[:3]))]
    print(f'[edgeset] {len(tarefas)} execuções ({n_evals} avaliações), '
          f'{len(pendentes)} pendentes, {procs} processos', flush=True)
    t0 = time.perf_counter()
    with Pool(procs) as pool:
        for k, (destino, tempo) in enumerate(pool.imap_unordered(rodar_um, pendentes), 1):
            dec = (time.perf_counter() - t0) / 60
            print(f'  {k:3d}/{len(pendentes)}  {os.path.basename(destino):36s} {tempo / 60:4.1f} min'
                  f' | decorrido {dec:5.1f} min, restam ~{dec / k * (len(pendentes) - k):5.1f} min',
                  flush=True)


def carregar(out_dir, sementes, prob, H):
    """Execuções das duas representações com objetivos recalculados de X e o
    diagnóstico de reparo do front bruto (antes de limpar_front)."""
    runs = []
    for algo, cruz, init in estrategias():
        fontes = [('binario', pe.caminho_run(DIR_PARETO, ALCANCE, pe.nome_config(algo, cruz, init), '*')),
                  ('edgeset', caminho_edgeset(out_dir, algo, init, '*'))]
        for rep, padrao in fontes:
            for f in sorted(glob.glob(padrao)):
                d = np.load(f)
                if int(d['semente']) not in sementes:
                    continue
                diag = np.array([H.diagnostico(x) for x in d['X_bruto']])
                ciclo_limpo = np.mean([H.diagnostico(x)[1] for x in d['X']])
                runs.append(dict(algoritmo=algo, representacao=rep, semente=int(d['semente']),
                                 X=d['X'], F=prob.avaliar_bruto(d['X']),
                                 tempo=float(d['tempo']), n_gen=int(d['n_gen']),
                                 frac_soltos=diag[:, 0].mean(), frac_ciclo=diag[:, 1].mean(),
                                 frac_reparo=(diag[:, 0] | diag[:, 1]).mean(),
                                 frac_ciclo_limpo=float(ciclo_limpo)))
    return runs


def mann_whitney(tab, metrica, maior_melhor):
    """Edge-set contra binário em cada algoritmo: p bilateral e A12 (edge-set melhor)."""
    linhas = []
    for algo in tab['algoritmo'].unique():
        sub = tab[tab['algoritmo'] == algo]
        e = sub.loc[sub['representacao'] == 'edgeset', metrica].to_numpy(float)
        b = sub.loc[sub['representacao'] == 'binario', metrica].to_numpy(float)
        if len(e) == 0 or len(b) == 0:
            continue
        constante = np.all(np.concatenate([e, b]) == e[0])
        p = 1.0 if constante else stats.mannwhitneyu(e, b, alternative='two-sided').pvalue
        linhas.append(dict(algoritmo=algo, metrica=metrica, mediana_edgeset=np.median(e),
                           mediana_binario=np.median(b), p=float(p),
                           A12_edgeset_melhor=ind.a12(e, b) if maior_melhor else ind.a12(b, e)))
    return linhas


def fmt(v, casas=3):
    return f'{v:.{casas}f}'.replace('.', ',')


def fmt_p(p):
    return f'{p:.1e}'.replace('.', ',') if p < 1e-3 else fmt(p)


def consolidar(out_dir, n_sementes):
    """Indicadores, testes, coverage e o resumo em Markdown."""
    prob, df, _ = pe.problema(ALCANCE)
    H = GrafoH(prob.E_cand)
    sementes = set(range(SEMENTE_INICIAL, SEMENTE_INICIAL + n_sementes))
    runs = carregar(out_dir, sementes, prob, H)
    refs = [prob.avaliar_bruto(genes_da_topologia(prob.E_cand, df)),
            prob.avaliar_bruto(np.zeros(prob.n_var, dtype=bool))]
    Fref = ind.front_referencia([r['F'] for r in runs] + refs)
    normalizar = ind.normalizador(Fref)
    Fref_n = normalizar(Fref)
    campos = ('algoritmo', 'representacao', 'semente', 'tempo', 'n_gen', 'frac_soltos',
              'frac_ciclo', 'frac_reparo', 'frac_ciclo_limpo')
    tab = pd.DataFrame([{**{k: r[k] for k in campos},
                         **ind.indicadores(r['F'], normalizar, Fref_n),
                         'custo_min': r['F'][:, 0].min(), 'pop_max': -r['F'][:, 2].min(),
                         'rob_max': -r['F'][:, 3].min()}
                        for r in runs])
    tab.to_csv(os.path.join(out_dir, 'edgeset_indicadores.csv'), index=False)
    cols = METRICAS + ['n_solucoes', 'tempo', 'frac_reparo', 'frac_soltos', 'frac_ciclo',
                       'frac_ciclo_limpo', 'pop_max', 'rob_max']
    resumo = tab.groupby(['algoritmo', 'representacao'])[cols].median()
    resumo.round(5).to_csv(os.path.join(out_dir, 'edgeset_resumo.csv'))

    testes = []
    for m, maior in [('hv', True), ('igd_plus', False), ('spacing', False),
                     ('max_spread', True)]:   # tempo gravado depende da carga da máquina
        testes += mann_whitney(tab, m, maior)
    testes = pd.DataFrame(testes)
    testes['p_holm'] = ind.holm(testes['p'])
    testes['significativo'] = testes['p_holm'] < 0.05
    testes.to_csv(os.path.join(out_dir, 'edgeset_testes.csv'), index=False)

    cov = []
    por = {(r['algoritmo'], r['representacao'], r['semente']): r['F'] for r in runs}
    for (a, rep, s), F in por.items():
        if rep == 'edgeset' and (a, 'binario', s) in por:
            Fb = por[(a, 'binario', s)]
            cov.append(dict(algoritmo=a, semente=s, C_edgeset_binario=ind.coverage(F, Fb),
                            C_binario_edgeset=ind.coverage(Fb, F)))
    cov = pd.DataFrame(cov)
    cov.to_csv(os.path.join(out_dir, 'edgeset_coverage.csv'), index=False)
    cov_t = []
    for a, sub in cov.groupby('algoritmo', sort=False):
        x, y = sub['C_edgeset_binario'].to_numpy(), sub['C_binario_edgeset'].to_numpy()
        p = stats.wilcoxon(x, y, zero_method='zsplit').pvalue if np.any(x != y) else 1.0
        cov_t.append(dict(algoritmo=a, C_edgeset_binario=x.mean(), C_binario_edgeset=y.mean(),
                          p_wilcoxon=float(p), A12_edgeset_melhor=ind.a12(x, y)))
    cov_t = pd.DataFrame(cov_t)
    cov_t.to_csv(os.path.join(out_dir, 'edgeset_coverage_testes.csv'), index=False)

    print(f'{len(runs)} execuções; front de referência com {len(Fref)} pontos')
    print(resumo.round(4).to_string())
    print(testes.round(5).to_string())
    print(cov_t.round(4).to_string())
    escrever_resumo(out_dir, tab, resumo, testes, cov_t, len(Fref))


def escrever_resumo(out_dir, tab, resumo, testes, cov_t, n_ref):
    """resumo_edgeset.md: medianas, testes, coverage, o que melhorou e piorou."""
    n = tab.groupby(['algoritmo', 'representacao']).size()
    L = ['# Edge-set vs cromossomo binário (alcance 150 km)', '',
         f'Sementes {SEMENTE_INICIAL} a {SEMENTE_INICIAL + N_SEMENTES - 1}, 30 mil avaliações, '
         'população 100, mesma inicialização e direções de referência do estágio principal. '
         'O binário é medido depois de `limpar_front`; o edge-set não precisa (a limpeza não '
         'altera nenhuma solução). Front de referência = união das duas representações mais TCC '
         f'e PAIS puro ({n_ref} pontos). HV com ponto (1,1, ..., 1,1) no espaço normalizado pelo '
         'ideal e nadir dessa referência, como no protocolo. Execuções por grupo: '
         + ', '.join(f'{NOMES[a]} {r} {v}' for (a, r), v in n.items()) + '.', '',
         '## Medianas', '',
         '| Algoritmo | Representação | HV | IGD+ | Spacing | Max spread | Soluções '
         '| Reparo (%) | Pop. máx. (mil) | Robustez máx. |',
         '|---|---|---|---|---|---|---|---|---|---|']
    for (a, r), v in resumo.iterrows():
        L.append(f'| {NOMES[a]} | {r} | {fmt(v.hv)} | {fmt(v.igd_plus, 4)} | {fmt(v.spacing, 4)} '
                 f'| {fmt(v.max_spread)} | {v.n_solucoes:.0f} '
                 f'| {fmt(100 * v.frac_reparo, 1)} | {fmt(v.pop_max / 1e3, 1)} | {fmt(v.rob_max, 5)} |')
    L += ['', 'Reparo = fração das soluções do front bruto que não são árvore de H (enlaces '
          'soltos ou ciclo com a malha PAIS contraída). No binário, '
          + '; '.join(f'{NOMES[a]}: soltos {fmt(100 * resumo.loc[(a, "binario"), "frac_soltos"], 1)}%, '
                      f'ciclo {fmt(100 * resumo.loc[(a, "binario"), "frac_ciclo"], 1)}%, ciclo '
                      f'ainda presente depois da limpeza {fmt(100 * resumo.loc[(a, "binario"), "frac_ciclo_limpo"], 1)}%'
                      for a in NOMES if (a, 'binario') in resumo.index) + '.', '',
          '## Mann-Whitney (edge-set vs binário)', '',
          'A12 = probabilidade de uma execução edge-set ser melhor que uma binária '
          f'(0,5 = empate; acima de 0,5 favorece o edge-set). Holm sobre os {len(testes)} testes.', '',
          '| Algoritmo | Métrica | Mediana edge-set | Mediana binário | p | p Holm | A12 |',
          '|---|---|---|---|---|---|---|']
    for t in testes.itertuples():
        L.append(f'| {NOMES[t.algoritmo]} | {t.metrica} | {fmt(t.mediana_edgeset, 4)} '
                 f'| {fmt(t.mediana_binario, 4)} | {fmt_p(t.p)} | {fmt_p(t.p_holm)} '
                 f'| {fmt(t.A12_edgeset_melhor, 2)} |')
    L += ['', '## Coverage (mesma semente, média dos pares)', '',
          '| Algoritmo | C(edge-set, binário) | C(binário, edge-set) | p Wilcoxon | A12 |',
          '|---|---|---|---|---|']
    for t in cov_t.itertuples():
        L.append(f'| {NOMES[t.algoritmo]} | {fmt(t.C_edgeset_binario)} | {fmt(t.C_binario_edgeset)} '
                 f'| {fmt_p(t.p_wilcoxon)} | {fmt(t.A12_edgeset_melhor, 2)} |')
    melhor, pior, empate = [], [], []
    for t in testes.itertuples():
        txt = f'{NOMES[t.algoritmo]} {t.metrica} (A12 {fmt(t.A12_edgeset_melhor, 2)})'
        (empate if not t.significativo else melhor if t.A12_edgeset_melhor > 0.5 else pior).append(txt)
    L += ['', '## O que melhorou e o que piorou com o edge-set', '',
          '- Melhorou (Holm < 0,05): ' + (', '.join(melhor) or 'nada') + '.',
          '- Piorou (Holm < 0,05): ' + (', '.join(pior) or 'nada') + '.',
          '- Sem diferença significativa: ' + (', '.join(empate) or 'nenhum') + '.', '']
    notas = os.path.join(out_dir, 'notas_edgeset.md')
    if os.path.exists(notas):
        with open(notas, encoding='utf-8') as fh:
            L += [fh.read().strip(), '']
    with open(os.path.join(out_dir, 'resumo_edgeset.md'), 'w', encoding='utf-8', newline='') as fh:
        fh.write('\n'.join(L))


def main():
    global DIR_PARETO, ESTAGIO
    ap = argparse.ArgumentParser()
    ap.add_argument('--procs', type=int, default=3)
    ap.add_argument('--consolidar', action='store_true', help='só consolida, sem rodar')
    ap.add_argument('--n-evals', type=int, default=pe.N_EVALS)
    ap.add_argument('--sementes', type=int, default=N_SEMENTES)
    ap.add_argument('--pareto', default=DIR_PARETO, help='pasta das execuções binárias')
    ap.add_argument('--estagio', default=ESTAGIO, help='estágio binário de referência')
    ap.add_argument('--out', default=None, help='padrão: <pareto>/edgeset')
    args = ap.parse_args()
    DIR_PARETO, ESTAGIO = args.pareto, args.estagio
    args.out = args.out or os.path.join(DIR_PARETO, 'edgeset')
    os.makedirs(args.out, exist_ok=True)
    if not args.consolidar:
        for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
            os.environ[v] = '1'
        rodar(args.out, args.procs, args.n_evals, args.sementes)
    consolidar(args.out, args.sementes)


if __name__ == '__main__':
    main()
