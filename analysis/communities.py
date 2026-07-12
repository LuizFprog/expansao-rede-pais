import networkx as nx
import community as community_louvain


def detect_communities(G: nx.Graph, seed: int = 42) -> tuple[dict, list]:
    """
    Aplica Louvain para detectar sub-regiões do corredor amazônico.
    Retorna:
        partition — dict {node: community_id}
        pontes    — lista de arestas que conectam comunidades distintas
    """
    partition = community_louvain.best_partition(G, random_state=seed)
    num_com   = len(set(partition.values()))

    print(f"Sub-regiões (comunidades Louvain): {num_com}")

    for cid in sorted(set(partition.values())):
        membros    = [n for n, c in partition.items() if c == cid]
        pop_c      = sum(G.nodes[n]['populacao_atendida'] for n in membros)
        infovias_c = set(G.nodes[n]['infovia'] for n in membros)
        print(f"\nComunidade {cid}: {len(membros)} localidades | Pop: {pop_c:,} mil | Infovias: {infovias_c}")
        for m in membros:
            status = G.nodes[m]['status_infovia']
            tipo   = G.nodes[m]['tipo']
            print(f"   {'*' if tipo == 'Hub_Regional' else '.'} {m:<30} [{status}]")

    pontes = [(u, v) for u, v in G.edges() if partition[u] != partition[v]]

    print(f"\nPontes críticas ({len(pontes)}):")
    for u, v in pontes:
        print(
            f"   {u} (R{partition[u]}) -- {v} (R{partition[v]}) "
            f"| status: {G[u][v].get('status')}"
        )

    return partition, pontes
