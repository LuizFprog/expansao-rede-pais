"""
Histórico de uma execução: o front não dominado a cada geração, na escala
original dos objetivos, e as métricas de evolução derivadas dele.
"""

import warnings

import numpy as np
import pandas as pd
from pymoo.core.callback import Callback
from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting
from scipy import stats

from analysis.evolutionary import indicators as ind
from analysis.evolutionary.problem import PAISProblem

OBJ = PAISProblem.NOMES_OBJ
PARES = [(a, b) for i, a in enumerate(OBJ) for b in OBJ[i + 1:]]


class HistoricoFront(Callback):
    """Guarda, a cada geração, o front não dominado da população (F na escala
    original, desfazendo a normalização do problema) e o nº de avaliações.
    Lê a população, não `algorithm.opt`: no NSGA-III `opt` é só um subconjunto."""

    def __init__(self):
        super().__init__()
        self.data['gen'], self.data['evals'], self.data['F'] = [], [], []

    def notify(self, algorithm):
        pop = algorithm.pop
        if pop is None or len(pop) == 0:
            return
        F = np.atleast_2d(pop.get('F')).astype(float)
        F = F[NonDominatedSorting().do(F, only_non_dominated_front=True)]
        escala = getattr(algorithm.problem, 'escala', None)
        if escala is not None:
            F = F * escala[1] + escala[0]
        self.data['gen'].append(int(algorithm.n_gen))
        self.data['evals'].append(int(algorithm.evaluator.n_eval))
        self.data['F'].append(F)


def empacotar(hist):
    """Listas do callback em arrays planos para o .npz: hist_F concatenado e
    hist_idx com o início de cada geração."""
    F = hist['F']
    idx = np.cumsum([0] + [len(f) for f in F])
    return dict(hist_gen=np.array(hist['gen'], dtype=int),
                hist_evals=np.array(hist['evals'], dtype=int),
                hist_F=np.vstack(F) if F else np.zeros((0, len(OBJ))), hist_idx=idx)


def desempacotar(d):
    """Inverso de empacotar, a partir de um np.load. Lê hist_F uma vez só: num
    NpzFile cada acesso descompacta o array inteiro de novo e as fatias manteriam
    milhares de cópias vivas (estourava a memória com 3.000 gerações)."""
    idx, F = d['hist_idx'], d['hist_F']
    return dict(gen=d['hist_gen'], evals=d['hist_evals'],
                F=[F[idx[i]:idx[i + 1]] for i in range(len(idx) - 1)])


def custo_para_ganho(F, pop_base, ganho_tcc, fracao):
    """Menor custo entre os pontos do front cuja população alcança a fração dada
    do ganho de população do TCC; NaN se nenhum ponto chega lá."""
    pop = -F[:, 2]
    ok = pop >= pop_base + fracao * ganho_tcc - 1e-6
    return float(F[ok, 0].min()) if ok.any() else np.nan


def spearman_pares(F_orig):
    """Correlação de Spearman entre os objetivos (sentido original) no front,
    um valor por par; NaN quando há menos de 3 pontos ou um objetivo constante."""
    out = {}
    for a, b in PARES:
        x, y = F_orig[:, OBJ.index(a)], F_orig[:, OBJ.index(b)]
        if len(x) < 3 or np.ptp(x) == 0 or np.ptp(y) == 0:
            out[f'rho_{a}_{b}'] = np.nan
            continue
        with warnings.catch_warnings():
            warnings.simplefilter('ignore')
            out[f'rho_{a}_{b}'] = float(stats.spearmanr(x, y).correlation)
    return out


def metricas_por_geracao(hist, normalizar, pop_base, ganho_tcc, hv_ref=1.1):
    """Uma linha por geração: hipervolume dos 4 objetivos, hipervolume só de
    custo x população, custo para 50% e 90% do ganho do TCC, nº de não dominadas
    e Spearman de cada par de objetivos."""
    linhas = []
    for g, ev, F in zip(hist['gen'], hist['evals'], hist['F']):
        Fn = normalizar(F)
        linha = dict(gen=int(g), evals=int(ev), n_nd=int(len(F)),
                     hv=ind.hipervolume(Fn, hv_ref), hv2=ind.hipervolume(Fn[:, [0, 2]], hv_ref),
                     custo_50=custo_para_ganho(F, pop_base, ganho_tcc, 0.5),
                     custo_90=custo_para_ganho(F, pop_base, ganho_tcc, 0.9))
        linha.update(spearman_pares(F * PAISProblem.SINAL))
        linhas.append(linha)
    return pd.DataFrame(linhas)
