"""
Objetivos da rede (problema multiobjetivo). Cada função recebe um grafo e
devolve um float. Custo e impacto: minimizar; robustez e população: maximizar.
"""

import networkx as nx
import numpy as np

import config


def rede_avaliavel(G_pais, df_hs=None):
    """Une a malha PAIS e a expansão hub-and-spoke num grafo único: marca cada
    aresta com 'km' e 'origem' ('pais'/'expansao') e cada nó com 'pop' em
    habitantes. df_hs=None avalia apenas a rede PAIS atual."""
    G = G_pais.copy()
    for _, _, d in G.edges(data=True):
        d['km'] = float(d.get('extensao_km', 0.0))
        d.setdefault('origem', 'pais')
    for _, d in G.nodes(data=True):
        d['pop'] = float(d.get('populacao_atendida', 0.0)) * 1000.0  # milhares -> hab.
        d['papel'] = 'pais'
    if df_hs is None or len(df_hs) == 0:
        return G
    for _, r in df_hs.iterrows():
        G.add_node(r['Cidade_Candidata'], papel=r['Tipo_No'],
                   pop=float(r['Populacao']))
    for _, r in df_hs.iterrows():
        if r['Parent'] in G:
            G.add_edge(r['Cidade_Candidata'], r['Parent'],
                       km=float(r['Dist_Conexao_km']), origem='expansao')
    return G


def km_fibra(G, origem=None):
    """Soma dos km de fibra; origem='expansao' restringe ao cabo novo."""
    return float(sum(d.get('km', 0.0) for _, _, d in G.edges(data=True)
                     if origem is None or d.get('origem') == origem))


def custo(G):
    """ALPHA * km de fibra + BETA * número de nós. Minimizar."""
    return (config.ALPHA_CUSTO_KM * km_fibra(G)
            + config.BETA_CUSTO_NO * G.number_of_nodes())


def impacto_ambiental(G):
    """GAMMA * km de cabo novo ponderado pela sensibilidade do corredor (atributo km_amb;
    sem ele, km simples). Minimizar."""
    return config.GAMMA_AMBIENTAL * float(sum(d.get('km_amb', d.get('km', 0.0))
                                              for _, _, d in G.edges(data=True)
                                              if d.get('origem') == 'expansao'))


def servida(G):
    """Componente conexa que contém a malha PAIS: a rede que de fato atende
    alguém. Nós e enlaces fora dela foram construídos, mas não servem."""
    raiz = next((n for n, d in G.nodes(data=True) if d.get('papel') == 'pais'), None)
    if raiz is None:
        return G
    return G.subgraph(nx.node_connected_component(G, raiz))


def populacao_atendida(G):
    """Soma da população (habitantes) com caminho até a malha PAIS. Maximizar."""
    return float(sum(d.get('pop', 0.0) for _, d in servida(G).nodes(data=True)))


def robustez_algebrica_norm(G):
    """Robustez adotada: conectividade algébrica normalizada (lambda_2 do
    Laplaciano normalizado, em [0, 2], robusta ao tamanho) da rede servida.
    Maximizar."""
    S = servida(G)
    if S.number_of_nodes() < 2:
        return 0.0
    return float(np.sort(nx.normalized_laplacian_spectrum(S))[1])


def robustez_algebrica(G):
    """Conectividade algébrica do Laplaciano combinatório (referência; sensível
    ao tamanho do grafo)."""
    if G.number_of_nodes() < 2 or not nx.is_connected(G):
        return 0.0
    return float(nx.algebraic_connectivity(G, seed=config.SEED))


def robustez_backbone(G):
    """Conectividade por arestas do 2-core, ou seja, a redundância da malha sem
    as folhas (referência)."""
    core = nx.k_core(G, k=2)
    if core.number_of_nodes() >= 2:
        core = core.subgraph(max(nx.connected_components(core), key=len))
    return float(nx.edge_connectivity(core)) if core.number_of_nodes() >= 2 else 0.0


def robustez_global(G):
    """Conectividade por arestas da rede inteira (referência; tende a 1 com
    folhas)."""
    if G.number_of_nodes() < 2 or not nx.is_connected(G):
        return 0.0
    return float(nx.edge_connectivity(G))


def caracterizar(G):
    """Calcula os 4 objetivos, as variantes de robustez e medidas de apoio."""
    return {
        'custo':                    custo(G),
        'impacto_ambiental':        impacto_ambiental(G),
        'robustez':                 robustez_algebrica_norm(G),
        'populacao_atendida':       populacao_atendida(G),
        'robustez_algebrica_bruta': robustez_algebrica(G),
        'robustez_backbone':        robustez_backbone(G),
        'robustez_global':          robustez_global(G),
        'km_fibra_total':           km_fibra(G),
        'km_fibra_expansao':        km_fibra(G, origem='expansao'),
        'n_nos':                    float(G.number_of_nodes()),
    }


_LINHAS_OBJ = [
    ('custo',              'Custo (R$)                 [min]', '{:,.0f}'),
    ('impacto_ambiental',  'Impacto ambiental (proxy)  [min]', '{:,.0f}'),
    ('robustez',           'Robustez algébrica norm.   [max]', '{:.4f}'),
    ('populacao_atendida', 'População atendida (hab.)  [max]', '{:,.0f}'),
]
_LINHAS_REF = [
    ('robustez_backbone',        '  robustez backbone (2-core)', '{:.0f}'),
    ('robustez_algebrica_bruta', '  robustez algébrica bruta',   '{:.4f}'),
    ('km_fibra_total',           '  km de fibra (total)',        '{:,.0f}'),
    ('km_fibra_expansao',        '  km de fibra (expansão)',     '{:,.0f}'),
    ('n_nos',                    '  nº de nós',                  '{:.0f}'),
]


def print_objetivos_report(obj_pais, obj_exp=None):
    """Imprime a caracterização; com obj_exp, compara PAIS vs PAIS+expansão."""
    def linha(k, rot, fmt):
        if obj_exp is None:
            print(f"  {rot:<35} {fmt.format(obj_pais[k]):>16}")
        else:
            print(f"  {rot:<35} {fmt.format(obj_pais[k]):>16} "
                  f"{fmt.format(obj_exp[k]):>16}")

    if obj_exp is not None:
        print(f"  {'':<35} {'PAIS atual':>16} {'PAIS+expansão':>16}")
        print("  " + "-" * 68)
    for k, rot, fmt in _LINHAS_OBJ:
        linha(k, rot, fmt)
    print("  " + "." * 68)
    print("  (referência, não são objetivos)")
    for k, rot, fmt in _LINHAS_REF:
        linha(k, rot, fmt)
