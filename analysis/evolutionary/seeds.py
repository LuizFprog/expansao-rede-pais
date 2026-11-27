"""
População inicial: soluções conhecidas (topologia hub-and-spoke do TCC, árvore
geradora mínima e rede PAIS sem expansão) mais indivíduos aleatórios esparsos.
"""

import warnings

import networkx as nx
import numpy as np


def genes_da_topologia(E_cand, df_hs, adaptar=True):
    """Vetor binário que reproduz uma topologia hub-and-spoke (coluna Parent):
    hubs e isoladas ativam o enlace até a cidade PAIS; spokes, o enlace até o hub.
    Um enlace fora do espaço de busca (alcance menor que o da topologia) vira,
    com adaptar=True, o acesso direto da comunidade ao PAIS; senão é erro."""
    idx = {frozenset((u, v)): g for g, u, v in E_cand[['u', 'v']].itertuples()}
    direto = {u: g for g, u, tipo in E_cand[['u', 'tipo']].itertuples() if tipo == 'cand_pais'}
    x = np.zeros(len(E_cand), dtype=bool)
    adaptados = []
    for r in df_hs.itertuples(index=False):
        g = idx.get(frozenset((r.Cidade_Candidata, r.Parent)))
        if g is None and adaptar:
            g = direto[r.Cidade_Candidata]
            adaptados.append(f'{r.Cidade_Candidata} - {r.Parent}')
        if g is None:
            raise KeyError(f'enlace {r.Cidade_Candidata} - {r.Parent} '
                           'não está entre os candidatos')
        x[g] = True
    if adaptados:
        warnings.warn(f'{len(adaptados)} enlace(s) da topologia fora do alcance trocados '
                      f'por acesso direto ao PAIS: {", ".join(adaptados)}', stacklevel=2)
    return x


def genes_mst(E_cand):
    """Árvore geradora mínima sobre os enlaces candidatos com a malha PAIS
    contraída num único nó: a forma mais barata, em km novo, de ligar todas as
    comunidades dentro do espaço de busca."""
    G = nx.Graph()
    for g, r in E_cand.iterrows():
        v = 'PAIS' if r['tipo'] == 'cand_pais' else r['v']
        G.add_edge(r['u'], v, km=float(r['km']), gene=int(g))
    x = np.zeros(len(E_cand), dtype=bool)
    for _, _, d in nx.minimum_spanning_tree(G, weight='km').edges(data=True):
        x[d['gene']] = True
    return x


def amostra_esparsa(n, n_genes, p_min=0.03, p_max=0.25, seed=None):
    """n indivíduos aleatórios, cada um com uma fração de genes ativos sorteada
    em [p_min, p_max] (0,5 daria redes com metade dos enlaces, caras demais)."""
    rng = np.random.default_rng(seed)
    p = rng.uniform(p_min, p_max, size=(n, 1))
    return rng.random((n, n_genes)) < p


def populacao_inicial(E_cand, df_hs, pop_size=100, seed=42, semeada=True):
    """Aleatórios esparsos no tamanho da população; com semeada=True, os três
    primeiros indivíduos são a solução do TCC, o PAIS puro e a árvore mínima."""
    L = len(E_cand)
    sementes = np.zeros((0, L), dtype=bool)
    if semeada:
        sementes = np.array([genes_da_topologia(E_cand, df_hs),
                             np.zeros(L, dtype=bool),
                             genes_mst(E_cand)])
    aleatorios = amostra_esparsa(pop_size - len(sementes), L, seed=seed)
    return np.vstack([sementes, aleatorios])
