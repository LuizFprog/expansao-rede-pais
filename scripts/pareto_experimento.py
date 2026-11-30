"""
Protocolo experimental do mestrado (desenho B, em dois estágios).

  triagem     3 algoritmos x 2 cruzamentos x 2 inicializações x 10 sementes
              (alcance 150 km); escolhe a melhor estratégia por algoritmo pela
              mediana do hipervolume -> outputs/pareto/triagem_melhores.json
  principal   3 algoritmos, cada um na melhor estratégia, x 30 sementes (150 km)
  instancias  idem nas instâncias de 100 e 200 km

Cada execução vai para <out>/runs/alcance<R>/<algoritmo>_<cruzamento>_
<inicializacao>_s<semente>.npz; execuções já gravadas são puladas (retomável).
Ao fim (ou com --consolidar), calcula HV, IGD+, spacing, maximum spread e
coverage contra o front de referência do estágio e roda os testes estatísticos.

Uso: python scripts/pareto_experimento.py --estagio triagem [--procs N] [--consolidar]
     opções de teste: --n-evals 600 --sementes 2 --out <pasta descartável>
"""

import argparse
import glob
import itertools
import json
import os
import sys
import time
from multiprocessing import Pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np
import pandas as pd

import config
from analysis.evolutionary import history as H
from analysis.evolutionary import indicators as ind
from analysis.evolutionary.experiment import (ALGORITMOS, CRUZAMENTOS,
                                              INICIALIZACOES, executar)
from analysis.evolutionary.problem import montar_problema
from analysis.evolutionary.seeds import genes_da_topologia, populacao_inicial

N_EVALS = 30_000
POP = 100
ESTAGIOS = {   # as sementes da triagem (0-9) ficam fora dos estágios de comparação
    'triagem':    dict(alcances=(150,), sementes=10, semente_inicial=0, configs='todas'),
    'principal':  dict(alcances=(150,), sementes=30, semente_inicial=100, configs='melhores'),
    'instancias': dict(alcances=(100, 200), sementes=30, semente_inicial=100, configs='melhores'),
    # protocolo v2 (fluvial + impacto ponderado): mesma inicialização para os três
    'v2_semeada':   dict(alcances=(150, 100, 200), sementes=30, semente_inicial=100, configs='semeada'),
    'v2_aleatoria': dict(alcances=(150,), sementes=30, semente_inicial=100, configs='aleatoria'),
}
INDICADORES = ['hv', 'igd_plus', 'spacing', 'max_spread']
MAIOR_MELHOR = {'hv': True, 'igd_plus': False, 'spacing': False, 'max_spread': True}

_cache = {}


def problema(alcance):
    """Monta (uma vez por processo) o problema de uma instância."""
    if alcance not in _cache:
        _cache[alcance] = montar_problema(float(alcance))
    return _cache[alcance]


def nome_config(algo, cruz, init):
    return f'{algo}_{cruz}_{init}'


def caminho_run(out_dir, alcance, cfg, seed):
    return os.path.join(out_dir, 'runs', f'alcance{alcance}', f'{cfg}_s{seed}.npz')


def configs_do_estagio(estagio, out_dir):
    """(algoritmo, cruzamento, inicialização) de cada configuração do estágio."""
    if ESTAGIOS[estagio]['configs'] == 'todas':
        return list(itertools.product(ALGORITMOS, CRUZAMENTOS, INICIALIZACOES))
    if ESTAGIOS[estagio]['configs'] in INICIALIZACOES:
        return [(a, 'uniforme', ESTAGIOS[estagio]['configs']) for a in ALGORITMOS]
    with open(os.path.join(out_dir, 'triagem_melhores.json'), encoding='utf-8') as fh:
        melhores = json.load(fh)
    return [(a, m['cruzamento'], m['inicializacao']) for a, m in melhores.items()]


def rodar_um(tarefa):
    """Worker: uma execução; pula se o arquivo já existe."""
    algo, cruz, init, seed, alcance, out_dir, n_evals = tarefa
    destino = caminho_run(out_dir, alcance, nome_config(algo, cruz, init), seed)
    if os.path.exists(destino):
        return destino, 0.0
    prob, df, E = problema(alcance)
    X0 = populacao_inicial(E, df, POP, seed, semeada=(init == 'semeada'))
    r = executar(prob, X0, algo, cruz, n_evals, seed, historico=True)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    np.savez_compressed(destino, X=r['X'], F=r['F'], X_bruto=r['X_bruto'],
                        F_bruto=r['F_bruto'], tempo=r['tempo'], n_gen=r['n_gen'],
                        algoritmo=algo, cruzamento=cruz, inicializacao=init,
                        semente=seed, alcance=alcance, n_evals=n_evals,
                        **H.empacotar(r['hist']))
    return destino, r['tempo']


def rodar_estagio(estagio, out_dir, procs, n_evals, n_sementes):
    """Dispara em paralelo todas as execuções pendentes do estágio."""
    e = ESTAGIOS[estagio]
    tarefas = [(a, c, i, s, alc, out_dir, n_evals)
               for alc in e['alcances']
               for (a, c, i) in configs_do_estagio(estagio, out_dir)
               for s in range(e['semente_inicial'], e['semente_inicial'] + n_sementes)]
    pendentes = [t for t in tarefas
                 if not os.path.exists(caminho_run(out_dir, t[4], nome_config(*t[:3]), t[3]))]
    print(f'[{estagio}] {len(tarefas)} execuções ({n_evals} avaliações cada), '
          f'{len(pendentes)} pendentes, {procs} processos', flush=True)
    t0, feitas = time.perf_counter(), 0
    with Pool(procs) as pool:
        for destino, tempo in pool.imap_unordered(rodar_um, pendentes):
            feitas += 1
            decorrido = (time.perf_counter() - t0) / 60
            eta = decorrido / feitas * (len(pendentes) - feitas)
            print(f'  {feitas:4d}/{len(pendentes)}  {os.path.basename(destino):42s} '
                  f'{tempo / 60:4.1f} min | decorrido {decorrido:5.1f} min, '
                  f'restam ~{eta:5.1f} min', flush=True)
    print(f'[{estagio}] concluído em {(time.perf_counter() - t0) / 60:.1f} min', flush=True)


def carregar_runs(out_dir, alcance, configs, prob, sementes=None):
    """Lê as execuções gravadas de uma instância (só as sementes pedidas). Os
    objetivos são recalculados de X na escala original, para comparar execuções
    feitas com escalas diferentes."""
    runs = []
    for (a, c, i) in configs:
        for f in sorted(glob.glob(caminho_run(out_dir, alcance, nome_config(a, c, i), '*'))):
            d = np.load(f)
            if sementes is not None and int(d['semente']) not in sementes:
                continue
            runs.append(dict(config=nome_config(a, c, i), algoritmo=a, cruzamento=c,
                             inicializacao=i, semente=int(d['semente']),
                             F=prob.avaliar_bruto(d['X']),
                             tempo=float(d['tempo']), n_gen=int(d['n_gen'])))
    return runs


def coverage_pareado(runs):
    """Matriz C(A, B) média sobre as sementes comuns a cada par de algoritmos."""
    por = {}
    for r in runs:
        por.setdefault(r['algoritmo'], {})[r['semente']] = r['F']
    algos = sorted(por)
    M = pd.DataFrame(index=algos, columns=algos, dtype=float)
    for a in algos:
        for b in algos:
            comuns = set(por[a]) & set(por[b])
            M.loc[a, b] = (np.mean([ind.coverage(por[a][s], por[b][s]) for s in comuns])
                           if comuns else np.nan)
    return M


def consolidar(estagio, out_dir, n_sementes=None):
    """Indicadores por execução, resumo por configuração, testes estatísticos e,
    na triagem, a escolha da melhor estratégia por algoritmo."""
    e = ESTAGIOS[estagio]
    configs = configs_do_estagio(estagio, out_dir)
    ini = e['semente_inicial']
    sementes = set(range(ini, ini + (n_sementes or e['sementes'])))
    melhores = {}
    for alcance in e['alcances']:
        prob, df, _ = problema(alcance)
        runs = carregar_runs(out_dir, alcance, configs, prob, sementes)
        if not runs:
            print(f'[{estagio}] sem execuções gravadas para alcance {alcance}')
            continue
        refs = [prob.avaliar_bruto(genes_da_topologia(prob.E_cand, df)),
                prob.avaliar_bruto(np.zeros(prob.n_var, dtype=bool))]
        Fref = ind.front_referencia([r['F'] for r in runs] + refs)
        normalizar = ind.normalizador(Fref)
        Fref_n = normalizar(Fref)
        campos = ('config', 'algoritmo', 'cruzamento', 'inicializacao', 'semente', 'tempo', 'n_gen')
        tab = pd.DataFrame([{**{k: r[k] for k in campos},
                             **ind.indicadores(r['F'], normalizar, Fref_n)} for r in runs])
        pref = os.path.join(out_dir, f'{estagio}_alcance{alcance}')
        tab.to_csv(pref + '_indicadores.csv', index=False)
        resumo = (tab.groupby(['algoritmo', 'cruzamento', 'inicializacao'])
                     [INDICADORES + ['n_solucoes', 'tempo']].median().round(4))
        resumo.to_csv(pref + '_resumo.csv')
        print(f'\n[{estagio}] alcance {alcance} km: {len(runs)} execuções; '
              f'front de referência com {len(Fref)} pontos. Medianas:')
        print(resumo.to_string())

        testes = []
        for m in INDICADORES:
            blocos = ([tab[tab['algoritmo'] == a] for a in ALGORITMOS]
                      if estagio == 'triagem' else [tab])
            grupo = 'config' if estagio == 'triagem' else 'algoritmo'
            for sub in blocos:
                if sub[grupo].nunique() < 2:
                    continue
                kw, par = ind.comparar_grupos(sub, m, grupo, 'semente', MAIOR_MELHOR[m])
                par.insert(0, 'metrica', m)
                par.insert(1, 'kruskal_p', kw.pvalue if kw is not None else np.nan)
                testes.append(par)
        if testes:
            pd.concat(testes, ignore_index=True).to_csv(pref + '_testes.csv', index=False)

        if estagio != 'triagem':
            cov = coverage_pareado(runs)
            cov.to_csv(pref + '_coverage.csv')
            print('\nCoverage C(linha, coluna), média sobre as sementes:')
            print(cov.round(3).to_string())
        else:
            for a in ALGORITMOS:
                med = (tab[tab['algoritmo'] == a]
                       .groupby(['cruzamento', 'inicializacao'])['hv'].median())
                if len(med):
                    c, i = med.idxmax()
                    melhores[a] = {'cruzamento': c, 'inicializacao': i,
                                   'hv_mediano': float(med.max())}

    if estagio == 'triagem' and melhores:
        with open(os.path.join(out_dir, 'triagem_melhores.json'), 'w', encoding='utf-8') as fh:
            json.dump(melhores, fh, indent=2, ensure_ascii=False)
        print('\nMelhor estratégia por algoritmo (mediana do hipervolume):')
        for a, m in melhores.items():
            print(f'  {a:6s} -> {m["cruzamento"]} + {m["inicializacao"]}  '
                  f'(HV mediano {m["hv_mediano"]:.4f})')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--estagio', choices=list(ESTAGIOS), required=True)
    ap.add_argument('--procs', type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument('--consolidar', action='store_true', help='só consolida, sem rodar')
    ap.add_argument('--n-evals', type=int, default=N_EVALS, help='orçamento por execução')
    ap.add_argument('--sementes', type=int, default=None, help='sobrescreve o nº de sementes')
    ap.add_argument('--out', default=config.output('pareto'), help='pasta de saída')
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    n_sementes = args.sementes or ESTAGIOS[args.estagio]['sementes']
    if not args.consolidar:
        for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
            os.environ[v] = '1'
        rodar_estagio(args.estagio, args.out, args.procs, args.n_evals, n_sementes)
    consolidar(args.estagio, args.out, n_sementes)


if __name__ == '__main__':
    main()
