"""
Fase 1 do mestrado: primeiro front de Pareto da expansão com NSGA-II, limpeza
dos enlaces soltos e posição da heurística do TCC (hub-and-spoke) no front.
Saídas em outputs/pareto/.

Uso: python scripts/pareto_fase1.py [--gen 300] [--pop 100] [--seed 42] [--alcance 150]
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np

import config
from analysis.evolutionary.problem import montar_problema
from analysis.evolutionary.seeds import genes_da_topologia, populacao_inicial
from analysis.evolutionary.experiment import (run_nsga2, front_para_df, dominada,
                                              limpar_front)
from visualization.pareto_charts import plot_front_2d

FRACOES = (0.25, 0.5, 0.75, 0.9, 1.0)


def referencia(problem, x, rotulo, marker, color):
    """Avalia uma solução conhecida e devolve o dict usado como marcador no gráfico
    (objetivos no sentido original) mais F no sentido do pymoo, para dominância."""
    f = problem.evaluate(x[None, :])[0]
    m = dict(zip(problem.NOMES_OBJ, f * problem.SINAL))
    m.update(rotulo=rotulo, marker=marker, color=color, F=f)
    return m


def extremos(front, nomes):
    """A solução do front que é a melhor em cada objetivo."""
    cols = nomes + ['n_enlaces', 'km_novo', 'comunidades_servidas']
    melhor = {'custo': front['custo'].idxmin(),
              'impacto_ambiental': front['impacto_ambiental'].idxmin(),
              'populacao_atendida': front['populacao_atendida'].idxmax(),
              'robustez': front['robustez'].idxmax()}
    return {k: front.loc[i, cols].to_dict() for k, i in melhor.items()}


def custo_beneficio(front, pais, tcc, fracoes=FRACOES):
    """Para cada fração do ganho de população do TCC, a solução mais barata do
    front que a alcança, com o custo extra como % do custo extra do TCC."""
    ganho_tcc = tcc['populacao_atendida'] - pais['populacao_atendida']
    extra_tcc = tcc['custo'] - pais['custo']
    linhas = []
    for q in fracoes:
        ok = front[front['populacao_atendida'] - pais['populacao_atendida']
                   >= q * ganho_tcc - 1e-6]
        if ok.empty:
            continue
        s = ok.loc[ok['custo'].idxmin()]
        linhas.append({'fracao_ganho_pop': q,
                       'populacao_atendida': float(s['populacao_atendida']),
                       'comunidades_servidas': int(s['comunidades_servidas']),
                       'custo': float(s['custo']),
                       'custo_extra_pct_do_tcc': float(100 * (s['custo'] - pais['custo'])
                                                       / extra_tcc),
                       'km_novo': float(s['km_novo'])})
    return linhas


def salvar_e_reportar(problem, df, X_bruto, F_bruto, dt, args, out_dir):
    """Limpa o front, grava CSV/NPZ/PNG/JSON e imprime o resumo."""
    tcc = referencia(problem, genes_da_topologia(problem.E_cand, df),
                     'TCC (hub-and-spoke)', '*', 'red')
    pais = referencia(problem, np.zeros(problem.n_var, dtype=bool),
                      'PAIS sem expansão', 's', 'orange')
    X, F, n_alt = limpar_front(problem, X_bruto, F_bruto)
    front = front_para_df(problem, X, F)
    front_bruto = front_para_df(problem, X_bruto, F_bruto)
    print(f"NSGA-II: pop {args.pop} x {args.gen} gerações em {dt / 60:.1f} min -> "
          f"{len(front_bruto)} não dominadas; após limpar enlaces soltos: "
          f"{len(front)} ({n_alt} soluções alteradas)")

    front.to_csv(os.path.join(out_dir, 'front_fase1.csv'), index=False)
    front_bruto.to_csv(os.path.join(out_dir, 'front_fase1_bruto.csv'), index=False)
    np.savez_compressed(os.path.join(out_dir, 'front_fase1.npz'), X=X, F=F,
                        X_bruto=np.atleast_2d(X_bruto), F_bruto=np.atleast_2d(F_bruto))
    problem.E_cand.to_csv(os.path.join(out_dir, 'enlaces_candidatos.csv'))
    plot_front_2d(front, [tcc, pais], os.path.join(out_dir, 'pais_pareto_fase1.png'),
                  f'Front de Pareto da expansão (NSGA-II, {args.pop} x {args.gen}, '
                  f'semente {args.seed}, enlaces soltos removidos)')

    resumo = {
        'n_solucoes_bruto': int(len(front_bruto)),
        'n_solucoes': int(len(front)),
        'solucoes_alteradas_na_limpeza': n_alt,
        'km_desperdicado_removido': float(front_bruto['km_novo'].sum()
                                          - front['km_novo'].sum()),
        'tempo_min': round(dt / 60, 2),
        'tcc': {k: tcc[k] for k in problem.NOMES_OBJ},
        'tcc_dominada_pelo_front': dominada(tcc['F'], F),
        'custo_beneficio': custo_beneficio(front, pais, tcc),
        'extremos': extremos(front, problem.NOMES_OBJ),
    }
    with open(os.path.join(out_dir, 'resumo_fase1.json'), 'w', encoding='utf-8') as fh:
        json.dump(resumo, fh, indent=2, ensure_ascii=False, default=float)
    print(json.dumps(resumo, indent=2, ensure_ascii=False, default=float))
    return resumo


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--gen', type=int, default=300)
    ap.add_argument('--pop', type=int, default=100)
    ap.add_argument('--seed', type=int, default=config.SEED)
    ap.add_argument('--alcance', type=float, default=150.0)
    args = ap.parse_args()
    out_dir = config.output('pareto')
    os.makedirs(out_dir, exist_ok=True)

    problem, df, E_cand = montar_problema(args.alcance)
    print(f"Enlaces candidatos (alcance {args.alcance:.0f} km): {len(E_cand)} genes "
          f"{E_cand['tipo'].value_counts().to_dict()}")
    X0 = populacao_inicial(E_cand, df, args.pop, args.seed)
    t0 = time.perf_counter()
    res = run_nsga2(problem, X0, n_gen=args.gen, seed=args.seed)
    salvar_e_reportar(problem, df, res.X, res.F, time.perf_counter() - t0, args, out_dir)


if __name__ == '__main__':
    main()
