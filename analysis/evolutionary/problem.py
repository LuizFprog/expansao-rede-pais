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
    minimizados: custo, impacto ambiental, -população atendida, -robustez."""

    NOMES_OBJ = ['custo', 'impacto_ambiental', 'populacao_atendida', 'robustez']
    SINAL = np.array([1.0, 1.0, -1.0, -1.0])   # F * SINAL devolve o sentido original

    def __init__(self, G_pais, E_cand, pop_cand, **kwargs):
        self.G_pais = objectives.rede_avaliavel(G_pais, None)
        self.E_cand = E_cand.reset_index(drop=True)
        self.pop_cand = dict(pop_cand)
        self._u = self.E_cand['u'].to_numpy()
        self._v = self.E_cand['v'].to_numpy()
        self._km = self.E_cand['km'].to_numpy(dtype=float)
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
            G.add_edge(self._u[g], self._v[g], km=self._km[g], origem='expansao')
        return G

    def _evaluate(self, x, out, *args, **kwargs):
        G = self.decode(np.asarray(x, dtype=bool))
        out['F'] = [objectives.custo(G),
                    objectives.impacto_ambiental(G),
                    -objectives.populacao_atendida(G),
                    -objectives.robustez_algebrica_norm(G)]


def montar_problema(alcance_km=150.0):
    """Grafo PAIS, propostas do TCC (outputs/pais_propostas_expansao.csv), enlaces
    candidatos até alcance_km e o PAISProblem pronto. Devolve (problem, df, E_cand)."""
    G, _, _ = build_graph(nos_pais, arestas_pais)
    df = pd.read_csv(config.output('pais_propostas_expansao.csv'))
    E_cand = build_candidate_edges(df, alcance_km)
    problem = PAISProblem(G, E_cand, dict(zip(df['Cidade_Candidata'], df['Populacao'])))
    return problem, df, E_cand
