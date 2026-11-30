"""
Problema multiobjetivo da expansão do PAIS para o pymoo: um gene por enlace
candidato; os 4 objetivos vêm de analysis/objectives.py.
"""

import numpy as np
import pandas as pd
from pymoo.core.problem import ElementwiseProblem

import config
from analysis import objectives
from analysis.evolutionary.candidates import build_candidate_edges
from data.edges import arestas_pais
from data.nodes import nos_pais
from graph.builder import build_graph


class PAISProblem(ElementwiseProblem):
    """x em {0,1}^L escolhe quais enlaces candidatos construir. Objetivos, todos
    minimizados: custo, impacto ambiental, -população atendida, -robustez.
    Com `escala` = (ideal, amplitude), o pymoo recebe (f - ideal) / amplitude:
    os quatro objetivos ficam na mesma ordem de grandeza, o que o MOEA/D exige."""

    NOMES_OBJ = ['custo', 'impacto_ambiental', 'populacao_atendida', 'robustez']
    SINAL = np.array([1.0, 1.0, -1.0, -1.0])   # devolve o sentido original

    def __init__(self, G_pais, E_cand, pop_cand, escala=None, **kwargs):
        self.G_pais = objectives.rede_avaliavel(G_pais, None)
        self.E_cand = E_cand.reset_index(drop=True)
        self.pop_cand = dict(pop_cand)
        self.escala = escala
        self._u = self.E_cand['u'].to_numpy()
        self._v = self.E_cand['v'].to_numpy()
        self._km = self.E_cand['km'].to_numpy(dtype=float)
        self._km_amb = (self.E_cand['km_amb'] if 'km_amb' in self.E_cand else self.E_cand['km']).to_numpy(dtype=float)
        super().__init__(n_var=len(self.E_cand), n_obj=4, n_ieq_constr=0,
                         xl=0, xu=1, vtype=bool, **kwargs)

    def decode(self, x):
        """Grafo da rede: malha PAIS fixa mais os enlaces com gene ativo e suas
        extremidades (cada comunidade entra com a própria população)."""
        G = self.G_pais.copy()
        for g in np.flatnonzero(x):
            for n in (self._u[g], self._v[g]):
                if n not in G:
                    G.add_node(n, pop=self.pop_cand[n], papel='candidata')
            G.add_edge(self._u[g], self._v[g], km=self._km[g], km_amb=self._km_amb[g],
                       origem='expansao')
        return G

    def objetivos_brutos(self, x):
        """Os 4 objetivos de uma solução em forma de minimização, escala original."""
        G = self.decode(np.asarray(x, dtype=bool))
        return np.array([objectives.custo(G),
                         objectives.impacto_ambiental(G),
                         -objectives.populacao_atendida(G),
                         -objectives.robustez_algebrica_norm(G)])

    def avaliar_bruto(self, X):
        """objetivos_brutos para uma matriz de soluções (n, L) -> (n, 4)."""
        return np.array([self.objetivos_brutos(x) for x in np.atleast_2d(X)])

    def originais(self, F_bruto):
        """Objetivos brutos no sentido original (população e robustez positivas)."""
        return np.atleast_2d(F_bruto) * self.SINAL

    def _evaluate(self, x, out, *args, **kwargs):
        f = self.objetivos_brutos(x)
        out['F'] = f if self.escala is None else (f - self.escala[0]) / self.escala[1]


def montar_problema(alcance_km=150.0, normalizar=True):
    """Grafo PAIS, propostas do TCC (outputs/pais_propostas_expansao.csv), enlaces
    candidatos até alcance_km e o PAISProblem pronto. Com normalizar=True, a
    escala vem das três referências (PAIS puro, TCC, MST): ideal = mínimo e
    amplitude = máximo - mínimo de cada objetivo. Devolve (problem, df, E_cand)."""
    from analysis.evolutionary.seeds import genes_da_topologia, genes_mst
    G, _, _ = build_graph(nos_pais, arestas_pais)
    df = pd.read_csv(config.output('pais_propostas_expansao.csv'))
    E_cand = build_candidate_edges(df, alcance_km)
    problem = PAISProblem(G, E_cand, dict(zip(df['Cidade_Candidata'], df['Populacao'])))
    if normalizar:
        refs = problem.avaliar_bruto(np.array([np.zeros(problem.n_var, dtype=bool),
                                               genes_da_topologia(E_cand, df),
                                               genes_mst(E_cand)]))
        ideal, amplitude = refs.min(0), refs.max(0) - refs.min(0)
        problem.escala = (ideal, np.where(amplitude > 0, amplitude, 1.0))
    return problem, df, E_cand
