"""
Evolução da busca ao longo das gerações: repete execuções do estágio principal
(mesmas sementes e estratégias) gravando o front de cada geração e produz:

  outputs/pareto/evolucao/evolucao_metricas.csv   uma linha por execução x geração
  outputs/pareto/evolucao/evolucao_curvas.csv     mediana e IQR por algoritmo x geração
  outputs/pareto/evolucao/*.png                   curvas, trilha 3D, 3D unificado,
                                                  matriz de dispersão, Spearman x geração
  outputs/pareto/evolucao/evolucao_dados.json     dados das abas de evolução do dashboard
                                                  de Pareto (docs/pais_pareto.html), que é
                                                  regravado ao final via build_pareto_dashboard

Uso: python scripts/pareto_evolucao.py [--sementes 10] [--procs 8] [--alcance 150]
                                       [--consolidar] [--out outputs/pareto/evolucao] [--sem-pagina]
"""

import argparse
import datetime
import glob
import json
import os
import sys
import time
from multiprocessing import Pool

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

import numpy as np
import pandas as pd

import config
import pareto_experimento as pe
from analysis.evolutionary import history as H
from analysis.evolutionary import indicators as ind
from analysis.evolutionary.experiment import executar
from analysis.evolutionary.problem import PAISProblem, montar_problema
from analysis.evolutionary.seeds import genes_da_topologia, genes_mst, populacao_inicial
from visualization.evolucao_charts import (plot_evolucao_3d, plot_evolucao_curvas,
                                           plot_relacao_evolucao, plot_relacao_objetivos,
                                           plot_unificado_3d)

SEMENTE_INICIAL = 100
N_EVALS, POP = 30_000, 100
NOMES = {'nsga2': 'NSGA-II', 'nsga3': 'NSGA-III', 'moead': 'MOEA/D'}
CORES = {'nsga2': '#0f6b5c', 'nsga3': '#6d4fa3', 'moead': '#b86f14'}
METRICAS = ['hv', 'hv2', 'custo_50', 'custo_90', 'n_nd']
ROTULO_OBJ = {'custo': 'custo', 'impacto_ambiental': 'impacto',
              'populacao_atendida': 'população', 'robustez': 'conectividade'}
_cache = {}


def problema(alcance):
    """Monta (uma vez por processo) o problema normalizado da instância."""
    if alcance not in _cache:
        _cache[alcance] = montar_problema(float(alcance))
    return _cache[alcance]


def estrategias(out_pareto):
    """Melhor estratégia por algoritmo, escolhida na triagem."""
    with open(os.path.join(out_pareto, 'triagem_melhores.json'), encoding='utf-8') as fh:
        return {a: (m['cruzamento'], m['inicializacao']) for a, m in json.load(fh).items()}


def caminho_run(out_dir, algo, seed):
    return os.path.join(out_dir, 'runs', f'{algo}_s{seed}.npz')


def rodar_um(tarefa):
    """Worker: uma execução com histórico; pula se o arquivo já existe."""
    algo, cruz, init, seed, alcance, out_dir, n_evals = tarefa
    destino = caminho_run(out_dir, algo, seed)
    if os.path.exists(destino):
        return destino, 0.0
    prob, df, E = problema(alcance)
    X0 = populacao_inicial(E, df, POP, seed, semeada=(init == 'semeada'))
    r = executar(prob, X0, algo, cruz, n_evals, seed, historico=True)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    np.savez_compressed(destino, X=r['X'], F=r['F'], X_bruto=r['X_bruto'], F_bruto=r['F_bruto'],
                        tempo=r['tempo'], n_gen=r['n_gen'], algoritmo=algo, cruzamento=cruz,
                        inicializacao=init, semente=seed, alcance=alcance, n_evals=n_evals,
                        **H.empacotar(r['hist']))
    return destino, r['tempo']


def rodar(out_dir, out_pareto, procs, n_sementes, alcance, n_evals):
    """Dispara em paralelo as execuções pendentes (3 algoritmos x sementes)."""
    tarefas = [(a, c, i, s, alcance, out_dir, n_evals)
               for a, (c, i) in estrategias(out_pareto).items()
               for s in range(SEMENTE_INICIAL, SEMENTE_INICIAL + n_sementes)]
    pendentes = [t for t in tarefas if not os.path.exists(caminho_run(out_dir, t[0], t[3]))]
    print(f'[evolucao] {len(tarefas)} execuções com histórico, {len(pendentes)} pendentes, '
          f'{procs} processos', flush=True)
    t0, feitas = time.perf_counter(), 0
    with Pool(procs) as pool:
        for destino, tempo in pool.imap_unordered(rodar_um, pendentes):
            feitas += 1
            dec = (time.perf_counter() - t0) / 60
            print(f'  {feitas:3d}/{len(pendentes)}  {os.path.basename(destino):22s} '
                  f'{tempo / 60:4.1f} min | decorrido {dec:5.1f} min, '
                  f'restam ~{dec / feitas * (len(pendentes) - feitas):5.1f} min', flush=True)


def geracoes_amostradas(gens):
    """Gerações guardadas na página: todas até 30, depois de 5 em 5, e a última."""
    gens = list(gens)
    return [g for k, g in enumerate(gens) if g <= 30 or g % 5 == 0 or k == len(gens) - 1]


def verificar_com_principal(runs, out_pareto, alcance, est):
    """Quantas execuções reproduziram exatamente o front do estágio principal
    (mesma semente e estratégia): o histórico não deve alterar a busca."""
    iguais, comparadas = 0, 0
    for r in runs:
        cruz, init = est[r['algoritmo']]
        f = pe.caminho_run(out_pareto, alcance, pe.nome_config(r['algoritmo'], cruz, init), r['semente'])
        if not os.path.exists(f):
            continue
        comparadas += 1
        Xp = np.load(f)['X']
        a = {tuple(x) for x in np.atleast_2d(r['X']).astype(bool)}
        b = {tuple(x) for x in np.atleast_2d(Xp).astype(bool)}
        iguais += (a == b)
    return iguais, comparadas


def consolidar(out_dir, out_pareto, alcance, n_sementes, pagina=True):
    """Métricas por geração, curvas agregadas, figuras estáticas e o JSON das abas
    de evolução; com pagina=True regrava o dashboard de Pareto com essas abas."""
    prob, df, E = problema(alcance)
    est = estrategias(out_pareto)
    sementes = set(range(SEMENTE_INICIAL, SEMENTE_INICIAL + n_sementes))
    runs = []
    for f in sorted(glob.glob(os.path.join(out_dir, 'runs', '*.npz'))):
        d = np.load(f)
        if int(d['semente']) not in sementes:
            continue
        runs.append(dict(algoritmo=str(d['algoritmo']), semente=int(d['semente']),
                         X=d['X'], hist=H.desempacotar(d), tempo=float(d['tempo'])))
    if not runs:
        print('[evolucao] sem execuções gravadas')
        return
    iguais, comparadas = verificar_com_principal(runs, out_pareto, alcance, est)
    print(f'[evolucao] {len(runs)} execuções; fronts finais idênticos aos do estágio '
          f'principal: {iguais}/{comparadas}')

    # referência: o front do estágio principal (mesma régua do relatório)
    ref_path = os.path.join(out_pareto, f'front_principal_{alcance}km.npz')
    refs_x = {'pais': np.zeros(prob.n_var, dtype=bool),
              'tcc': genes_da_topologia(E, df), 'mst': genes_mst(E)}
    refs_F = {k: prob.objetivos_brutos(x) for k, x in refs_x.items()}
    if os.path.exists(ref_path):
        F_total = np.load(ref_path)['F_total']
        origem_total = np.load(ref_path)['origem_total'].astype(str)
    else:
        F_total = np.vstack([r['hist']['F'][-1] for r in runs])
        origem_total = np.array([r['algoritmo'] for r in runs for _ in r['hist']['F'][-1]])
    Fref = ind.front_referencia([F_total, refs_F['tcc'][None, :], refs_F['pais'][None, :]])
    normalizar = ind.normalizador(Fref)
    pop_base = -refs_F['pais'][2]
    ganho_tcc = (-refs_F['tcc'][2]) - pop_base

    # métricas por execução x geração
    partes = []
    for r in runs:
        m = H.metricas_por_geracao(r['hist'], normalizar, pop_base, ganho_tcc)
        m.insert(0, 'semente', r['semente'])
        m.insert(0, 'algoritmo', r['algoritmo'])
        partes.append(m)
    met = pd.concat(partes, ignore_index=True)
    met.to_csv(os.path.join(out_dir, 'evolucao_metricas.csv'), index=False)

    rho_cols = [c for c in met.columns if c.startswith('rho_')]
    g = met.groupby(['algoritmo', 'gen'])
    curvas = pd.concat([g[METRICAS + rho_cols].median().add_suffix('_med'),
                        g[METRICAS].quantile(0.25).add_suffix('_q1'),
                        g[METRICAS].quantile(0.75).add_suffix('_q3')], axis=1).reset_index()
    curvas['algoritmo'] = curvas['algoritmo'].map(NOMES)
    curvas.to_csv(os.path.join(out_dir, 'evolucao_curvas.csv'), index=False)

    # execução representativa por algoritmo: HV final mediano
    fim = met.sort_values('gen').groupby(['algoritmo', 'semente']).tail(1)
    rep = {}
    for a, sub in fim.groupby('algoritmo'):
        rep[a] = int(sub.iloc[(sub['hv'] - sub['hv'].median()).abs().argsort().iloc[0]]['semente'])
    frames = {}
    for r in runs:
        if r['semente'] != rep[r['algoritmo']]:
            continue
        gens = [int(g) for g in r['hist']['gen']]
        keep = set(geracoes_amostradas(gens))
        frames[r['algoritmo']] = dict(
            semente=r['semente'], gens=[g for g in gens if g in keep],
            F=[F * PAISProblem.SINAL for g, F in zip(gens, r['hist']['F']) if g in keep])

    # figuras estáticas
    sem = met['semente'].nunique()
    frames_nome = {NOMES[a]: fr for a, fr in frames.items()}
    plot_evolucao_curvas(curvas, os.path.join(out_dir, 'evolucao_curvas.png'),
                         f'Evolução da busca ({sem} sementes, mediana e IQR, orçamento fixo)')
    plot_evolucao_3d(frames_nome, os.path.join(out_dir, 'evolucao_3d.png'),
                     'Trilha do front ao longo das gerações (execução de HV mediano)')
    plot_unificado_3d({NOMES[a]: fr['F'][-1] for a, fr in frames.items()},
                      os.path.join(out_dir, 'evolucao_3d_unificado.png'),
                      'Front final com os 4 objetivos: eixos custo, população e conectividade espectral; cor = impacto ambiental')
    plot_relacao_objetivos(F_total * PAISProblem.SINAL, [NOMES.get(o, o) for o in origem_total],
                           os.path.join(out_dir, 'relacao_objetivos.png'),
                           f'Relação entre os objetivos no front de referência ({len(F_total)} soluções)')
    pares = [(f'rho_{a}_{b}_med', f'{ROTULO_OBJ[a]} × {ROTULO_OBJ[b]}') for a, b in H.PARES]
    plot_relacao_evolucao(curvas, pares, os.path.join(out_dir, 'relacao_objetivos_evolucao.png'),
                          'Correlação entre objetivos ao longo das gerações (mediana entre sementes)')

    # dados das abas de evolução do dashboard
    F_orig = F_total * PAISProblem.SINAL
    rho = np.array([[1.0 if i == j else ind.stats.spearmanr(F_orig[:, i], F_orig[:, j]).correlation
                     for j in range(4)] for i in range(4)])
    dados = {
        'meta': {'titulo': 'Evolução do front de Pareto da expansão do PAIS',
                 'gerado_em': datetime.datetime.now().strftime('%d/%m/%Y %H:%M'),
                 'alcance_km': alcance, 'n_sementes': sem, 'n_evals': int(met['evals'].max()),
                 'pop': POP, 'n_ref': int(len(F_total))},
        'algoritmos': [{'id': a, 'nome': NOMES[a], 'cor': CORES[a],
                        'estrategia': f'{est[a][0]} + {est[a][1]}', 'semente_rep': rep.get(a)}
                       for a in NOMES if a in rep],
        'curvas': {a: {'gen': sub['gen'].tolist(),
                       **{m: {k: sub[f'{m}_{k}'].round(6).tolist() for k in ('med', 'q1', 'q3')}
                          for m in METRICAS},
                       'rho': {rot: sub[col].round(4).tolist() for col, rot in pares}}
                   for a, sub in ((a, curvas[curvas['algoritmo'] == NOMES[a]].sort_values('gen'))
                                  for a in rep)},
        'frames': {a: {'semente': fr['semente'], 'gens': fr['gens'],
                       'F': [np.column_stack([F[:, 0].round(0), F[:, 1].round(1),
                                              F[:, 2].round(0), F[:, 3].round(6)]).tolist()
                             for F in fr['F']]}
                   for a, fr in frames.items()},
        'final': {'F': np.column_stack([F_orig[:, 0].round(0), F_orig[:, 1].round(1),
                                        F_orig[:, 2].round(0), F_orig[:, 3].round(6)]).tolist(),
                  'origem': [str(o) for o in origem_total],
                  'rho': rho.round(3).tolist(),
                  'nomes': ['Custo (R$ bi)', 'Impacto (mil km pond.)', 'População (mi)', 'Conectividade λ₂']},
        'refs': {k: (v * PAISProblem.SINAL).tolist() for k, v in refs_F.items()},
    }
    para_json = lambda o: o.item() if hasattr(o, 'item') else str(o)
    dados_json = os.path.join(out_dir, 'evolucao_dados.json')
    with open(dados_json, 'w', encoding='utf-8') as fh:
        json.dump(dados, fh, ensure_ascii=False, default=para_json)
    print(f'[evolucao] representativas: ' + ', '.join(f'{NOMES[a]} s{s}' for a, s in rep.items()))
    print(f'[evolucao] figuras e {os.path.basename(dados_json)} em {os.path.relpath(out_dir, ROOT)}')
    if pagina:
        import build_pareto_dashboard as bpd
        front = os.path.join(out_pareto, f'front_principal_{alcance}km.npz')
        bpd.construir(front if os.path.exists(front) else None, float(alcance),
                      reusar_dados=True, evolucao=dados_json)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sementes', type=int, default=10)
    ap.add_argument('--procs', type=int, default=max(1, (os.cpu_count() or 2) - 4))
    ap.add_argument('--alcance', type=int, default=150)
    ap.add_argument('--n-evals', type=int, default=N_EVALS)
    ap.add_argument('--consolidar', action='store_true', help='só consolida, sem rodar')
    ap.add_argument('--out', default=config.output(os.path.join('pareto', 'evolucao')))
    ap.add_argument('--pareto', default=config.output('pareto'),
                    help='pasta com triagem_melhores.json e o front do estágio principal')
    ap.add_argument('--sem-pagina', action='store_true',
                    help='não regrava docs/pais_pareto.html (testes curtos)')
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    if not args.consolidar:
        for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
            os.environ[v] = '1'
        rodar(args.out, args.pareto, args.procs, args.sementes, args.alcance, args.n_evals)
    consolidar(args.out, args.pareto, args.alcance, args.sementes, pagina=not args.sem_pagina)


if __name__ == '__main__':
    main()
