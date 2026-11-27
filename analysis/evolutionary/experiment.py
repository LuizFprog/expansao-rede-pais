"""
Execução dos algoritmos evolucionários (NSGA-II, NSGA-III, MOEA/D) sobre o
PAISProblem, limpeza e leitura do front.
"""

import time

import numpy as np
import pandas as pd
from pymoo.algorithms.moo.moead import MOEAD
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.algorithms.moo.nsga3 import NSGA3
from pymoo.decomposition.tchebicheff import Tchebicheff
from pymoo.operators.crossover.pntx import TwoPointCrossover
from pymoo.operators.crossover.ux import UniformCrossover
from pymoo.operators.mutation.bitflip import BitflipMutation
from pymoo.optimize import minimize
from pymoo.termination.max_eval import MaximumFunctionCallTermination
from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting
from pymoo.util.ref_dirs import get_reference_directions

from analysis import objectives

ALGORITMOS = ('nsga2', 'nsga3', 'moead')
CRUZAMENTOS = {'uniforme': UniformCrossover, 'dois_pontos': TwoPointCrossover}
INICIALIZACOES = ('aleatoria', 'semeada')

_DIRECOES = {}


def direcoes_referencia(n_obj, n_pontos):
    """Direções de referência bem espalhadas (Riesz s-energy), uma por indivíduo,
    para NSGA-III e MOEA/D; calculadas uma vez por tamanho."""
    chave = (n_obj, n_pontos)
    if chave not in _DIRECOES:
        _DIRECOES[chave] = get_reference_directions('energy', n_obj, n_pontos, seed=1)
    return _DIRECOES[chave]


def montar_algoritmo(nome, problem, X0, cruzamento='dois_pontos', p_cross=0.8):
    """NSGA-II, NSGA-III ou MOEA/D com os mesmos operadores binários: cruzamento
    escolhido (prob. 0,8) e bit-flip com 1/L por gene. População = len(X0)."""
    ops = dict(sampling=X0, crossover=CRUZAMENTOS[cruzamento](prob=p_cross),
               mutation=BitflipMutation(prob=1.0, prob_var=1.0 / problem.n_var))
    if nome == 'nsga2':
        return NSGA2(pop_size=len(X0), eliminate_duplicates=True, **ops)
    dirs = direcoes_referencia(problem.n_obj, len(X0))
    if nome == 'nsga3':
        return NSGA3(dirs, pop_size=len(X0), eliminate_duplicates=True, **ops)
    if nome == 'moead':
        return MOEAD(dirs, n_neighbors=20, prob_neighbor_mating=0.9,
                     decomposition=Tchebicheff(), **ops)
    raise ValueError(f'algoritmo desconhecido: {nome}')


def executar(problem, X0, algoritmo='nsga2', cruzamento='dois_pontos',
             n_evals=30_000, seed=42, verbose=False, historico=False):
    """Uma execução completa com orçamento fixo de avaliações: roda, limpa o
    front e devolve dict com X, F (limpos), X_bruto, F_bruto, tempo e n_gen.
    Com historico=True inclui 'hist': o front de cada geração (ver history.py)."""
    alg = montar_algoritmo(algoritmo, problem, X0, cruzamento)
    extras = {}
    if historico:
        from analysis.evolutionary.history import HistoricoFront
        extras['callback'] = HistoricoFront()
    t0 = time.perf_counter()
    res = minimize(problem, alg, MaximumFunctionCallTermination(n_evals),
                   seed=seed, verbose=verbose, **extras)
    X_bruto, F_bruto = front_da_populacao(res.pop)
    X, F, _ = limpar_front(problem, X_bruto, F_bruto)
    out = dict(X=X, F=F, X_bruto=X_bruto, F_bruto=F_bruto,
               tempo=time.perf_counter() - t0, n_gen=int(res.algorithm.n_gen))
    if historico:
        out['hist'] = res.algorithm.callback.data
    return out


def run_nsga2(problem, X0, n_gen=300, seed=42, p_cross=0.8, verbose=False):
    """Compatibilidade com a Fase 1: NSGA-II parado por número de gerações.
    Devolve o Result do pymoo."""
    alg = montar_algoritmo('nsga2', problem, X0, 'dois_pontos', p_cross)
    return minimize(problem, alg, ('n_gen', n_gen), seed=seed, verbose=verbose)


def limpar(problem, x):
    """Desliga os enlaces fora da rede servida (construídos, mas sem caminho até
    o PAIS): população e robustez não mudam; custo e impacto só podem cair."""
    S = objectives.servida(problem.decode(x))
    x = np.array(x, dtype=bool)
    for g in np.flatnonzero(x):
        if not (S.has_node(problem._u[g]) and S.has_node(problem._v[g])):
            x[g] = False
    return x


def nao_dominadas(F):
    """Índices das soluções não dominadas de F (minimização)."""
    return NonDominatedSorting().do(np.atleast_2d(F), only_non_dominated_front=True)


def front_da_populacao(pop):
    """Soluções não dominadas da população final (X, F). Não usar res.X/res.F:
    no NSGA-III do pymoo `opt` guarda só o indivíduo mais próximo de cada direção
    de referência, o que encolhe o front (22 vs ~95 soluções) e penaliza o HV."""
    X, F = np.atleast_2d(pop.get('X')), np.atleast_2d(pop.get('F'))
    idx = nao_dominadas(F)
    return X[idx].astype(bool), F[idx]


def limpar_front(problem, X, F):
    """Limpa cada solução do front e refiltra as não dominadas. Devolve
    (X, F, nº de soluções alteradas)."""
    X = np.atleast_2d(np.asarray(X, dtype=bool))
    Xl = np.array([limpar(problem, x) for x in X])
    Fl = problem.evaluate(Xl)
    idx = nao_dominadas(Fl)
    return Xl[idx], Fl[idx], int((Xl.sum(1) != X.sum(1)).sum())


def front_para_df(problem, X):
    """Front como tabela: objetivos recalculados de X na escala e sentido
    originais, nº de enlaces, km novo e comunidades servidas, por custo."""
    X = np.atleast_2d(np.asarray(X, dtype=bool))
    df = pd.DataFrame(problem.originais(problem.avaliar_bruto(X)), columns=problem.NOMES_OBJ)
    df['n_enlaces'] = X.sum(axis=1)
    df['km_novo'] = X.astype(float) @ problem._km
    df['comunidades_servidas'] = [
        sum(d.get('papel') == 'candidata'
            for _, d in objectives.servida(problem.decode(x)).nodes(data=True))
        for x in X]
    return df.sort_values('custo').reset_index(drop=True)


def dominada(f, F):
    """True se algum ponto de F domina f (minimização em todos os objetivos)."""
    F = np.atleast_2d(F)
    return bool(np.any(np.all(F <= f, axis=1) & np.any(F < f, axis=1)))
