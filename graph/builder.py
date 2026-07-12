import numpy as np
import networkx as nx


def build_graph(nos: dict, arestas: list) -> tuple[nx.Graph, list, dict]:
    G = nx.Graph()
    for nome, attrs in nos.items():
        G.add_node(nome, **attrs)
    for origem, destino, attrs in arestas:
        G.add_edge(origem, destino, **attrs)

    node_list     = list(G.nodes())
    index_to_node = {i: n for i, n in enumerate(node_list)}

    print("=" * 50)
    print("   MÉTRICAS DO GRAFO PAIS REAL")
    print("=" * 50)
    print(f"Localidades (nós):      {G.number_of_nodes()}")
    print(f"Trechos (arestas):      {G.number_of_edges()}")
    print(f"Grafo conectado:        {'Sim' if nx.is_connected(G) else 'NAO — ha ilhas isoladas!'}")
    print(f"Densidade:              {nx.density(G):.4f}")
    print(f"Diâmetro:               {nx.diameter(G) if nx.is_connected(G) else 'N/A'}")
    print(f"Coef. de Agrupamento:   {nx.average_clustering(G):.4f}")
    print(f"Grau médio:             {np.mean([d for _, d in G.degree()]):.2f}")

    return G, node_list, index_to_node
