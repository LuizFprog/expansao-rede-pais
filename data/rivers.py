"""
Grafo da rede hidrográfica da bacia amazônica para cálculo de distância fluvial.

Fonte: data/shapes/hidrografia.shp — Natural Earth 10m, recortado e filtrado
       pelo scripts/download_basemap.py.

API principal:
  build_river_graph(precision=3)
      → (G_rivers, node_id_to_coord)
  snap_pais_to_rivers(G_rivers, pais_coords)
      → dict {nome_pais: (river_node_id, snap_dist_km)}
  compute_fluvial_distance_matrix(G_rivers, snap_map, pais_names)
      → np.ndarray (N, N) de distâncias fluviais em km
  fluvial_path_coords(G_rivers, src_river_node, dst_river_node)
      → lista [(lon, lat), …] ou None se não há caminho

Limitações conhecidas:
  - Natural Earth 10m representa apenas os ~25 maiores rios da bacia.
    Cidades distantes desses rios terão snap_dist > 50 km e suas distâncias
    fluviais serão estimativas grosseiras.
  - Para precisão maior, considerar bases como HydroSHEDS/HydroRIVERS.
"""

import math
from pathlib import Path
from typing import Optional

import numpy as np
import networkx as nx
import geopandas as gpd

ROOT = Path(__file__).resolve().parent.parent
SHAPES_DIR = ROOT / "data" / "shapes"

R_EARTH_KM = 6371.0


# ---------------------------------------------------------------------------
# Distância haversine (great-circle) — usada como fallback e para pesos
# ---------------------------------------------------------------------------

def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Distância geodésica em km entre dois pontos (lat/lon em graus)."""
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2) ** 2
         + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2))
         * math.sin(dlon / 2) ** 2)
    return R_EARTH_KM * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


# ---------------------------------------------------------------------------
# Construção do grafo de rios
# ---------------------------------------------------------------------------

def build_river_graph(precision: int = 3) -> tuple[nx.Graph, dict]:
    """
    Lê hidrografia.shp e produz grafo NetworkX:
      - nós = vértices únicos das LineStrings (arredondados a `precision` casas)
      - arestas = segmentos consecutivos da mesma LineString
      - peso da aresta = distância haversine em km

    `precision=3` corresponde a ~111 m de resolução; vértices mais próximos que
    isso são fundidos automaticamente — bom para garantir conectividade onde
    rios se encontram com pequena imprecisão cartográfica.

    Retorna:
      G_rivers           — grafo
      node_id_to_coord   — dict {node_id: (lon, lat)} para lookup rápido
    """
    shp_path = SHAPES_DIR / "hidrografia.shp"
    if not shp_path.exists():
        raise FileNotFoundError(
            f"{shp_path} não encontrado. "
            "Execute: python scripts/download_basemap.py"
        )

    rivers = gpd.read_file(shp_path).to_crs(epsg=4326)

    G = nx.Graph()
    node_id_to_coord: dict = {}

    def _round_key(lon: float, lat: float) -> tuple:
        return (round(lon, precision), round(lat, precision))

    for _, row in rivers.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue
        # cada feature pode ser LineString ou MultiLineString
        lines = list(geom.geoms) if geom.geom_type == "MultiLineString" else [geom]
        for line in lines:
            coords = list(line.coords)
            prev_key = None
            for lon, lat in coords:
                key = _round_key(lon, lat)
                if key not in G:
                    G.add_node(key, lon=lon, lat=lat)
                    node_id_to_coord[key] = (lon, lat)
                if prev_key is not None and prev_key != key:
                    p_lon, p_lat = node_id_to_coord[prev_key]
                    w = haversine_km(p_lat, p_lon, lat, lon)
                    if w > 0:
                        # se já existe aresta, manter a de menor peso
                        if G.has_edge(prev_key, key):
                            if G[prev_key][key]["weight"] > w:
                                G[prev_key][key]["weight"] = w
                        else:
                            G.add_edge(prev_key, key, weight=w)
                prev_key = key

    n_comp_pre = nx.number_connected_components(G)
    largest_pre = max(nx.connected_components(G), key=len)
    print(f"River graph (bruto): {G.number_of_nodes()} nós, "
          f"{G.number_of_edges()} arestas, "
          f"{n_comp_pre} componentes (maior: {len(largest_pre)} nós)")

    # ----- conectar componentes próximos -----
    # Natural Earth não compartilha vértices nas confluências de rios.
    # Para cada par de componentes (Ci, Cj), se houver vértices a < tol_km,
    # adicionamos uma aresta artificial conectando-os.
    G = _connect_close_components(G, node_id_to_coord, tol_km=15.0)
    n_comp_pos = nx.number_connected_components(G)
    largest_pos = max(nx.connected_components(G), key=len)
    print(f"River graph (após conexão de componentes): "
          f"{G.number_of_edges()} arestas, "
          f"{n_comp_pos} componentes (maior: {len(largest_pos)} nós)")
    return G, node_id_to_coord


def _connect_close_components(
    G: nx.Graph,
    node_id_to_coord: dict,
    tol_km: float = 5.0,
) -> nx.Graph:
    """
    Conecta componentes distintos de G adicionando arestas entre vértices
    cuja distância é < tol_km. Estratégia: para cada componente "pequeno"
    (menos de 200 nós), procurar o vértice de outro componente mais próximo
    e conectar se < tol_km. Usa KDTree (via scipy) para eficiência.
    """
    try:
        from scipy.spatial import cKDTree
    except ImportError:
        print("  scipy não disponível — pulando conexão de componentes")
        return G

    components = list(nx.connected_components(G))
    if len(components) <= 1:
        return G

    nodes = list(G.nodes())
    node_idx = {n: i for i, n in enumerate(nodes)}
    coords = np.array([[node_id_to_coord[n][0], node_id_to_coord[n][1]] for n in nodes])
    tree = cKDTree(coords)

    # mapeia cada nó ao seu componente
    node_to_comp = {}
    for ci, comp in enumerate(components):
        for n in comp:
            node_to_comp[n] = ci

    # tol em graus (~1° lat ≈ 111 km)
    tol_deg = tol_km / 111.0

    added = 0
    for src_node in nodes:
        i = node_idx[src_node]
        # candidatos a tol_deg
        idxs = tree.query_ball_point(coords[i], r=tol_deg)
        for j in idxs:
            tgt_node = nodes[j]
            if src_node == tgt_node:
                continue
            if node_to_comp[src_node] == node_to_comp[tgt_node]:
                continue
            # distância haversine real
            lon1, lat1 = node_id_to_coord[src_node]
            lon2, lat2 = node_id_to_coord[tgt_node]
            d = haversine_km(lat1, lon1, lat2, lon2)
            if d <= tol_km and not G.has_edge(src_node, tgt_node):
                G.add_edge(src_node, tgt_node, weight=d, artificial=True)
                added += 1
                # atualiza componentes — fusão
                old_c = node_to_comp[tgt_node]
                new_c = node_to_comp[src_node]
                for n, c in list(node_to_comp.items()):
                    if c == old_c:
                        node_to_comp[n] = new_c

    print(f"  +{added} arestas artificiais entre componentes (tol={tol_km} km)")
    return G


# ---------------------------------------------------------------------------
# Snap das localidades PAIS aos rios mais próximos
# ---------------------------------------------------------------------------

def snap_pais_to_rivers(
    G_rivers: nx.Graph,
    pais_coords: dict,
    max_snap_km: float = 60.0,
) -> dict:
    """
    Para cada localidade do PAIS, encontra o vértice de rio mais próximo.

    pais_coords: dict {nome: (lat, lon)}
    max_snap_km: limite acima do qual a localidade é considerada
                 "fora da rede hidrográfica conhecida".

    Retorna:
      dict {nome_pais: (river_node_id, snap_dist_km)}.
      Para localidades além de max_snap_km, river_node_id é None.
    """
    river_nodes = list(G_rivers.nodes(data=True))
    snap_map: dict = {}
    longe = []

    for nome, (lat, lon) in pais_coords.items():
        best_id = None
        best_d = float('inf')
        for nid, ndata in river_nodes:
            d = haversine_km(lat, lon, ndata['lat'], ndata['lon'])
            if d < best_d:
                best_d = d
                best_id = nid
        if best_d > max_snap_km:
            snap_map[nome] = (None, best_d)
            longe.append((nome, best_d))
        else:
            snap_map[nome] = (best_id, best_d)

    n_ok = sum(1 for v in snap_map.values() if v[0] is not None)
    print(f"Snap: {n_ok}/{len(pais_coords)} localidades a ≤ {max_snap_km:.0f} km de rio NE")
    if longe:
        print(f"  Fora da rede ({len(longe)} localidades, fallback haversine):")
        for nome, d in sorted(longe, key=lambda x: -x[1])[:10]:
            print(f"    {nome:<30} a {d:6.1f} km do rio NE mais próximo")
    return snap_map


# ---------------------------------------------------------------------------
# Distâncias fluviais por par
# ---------------------------------------------------------------------------

def compute_fluvial_distance_matrix(
    G_rivers: nx.Graph,
    snap_map: dict,
    pais_coords: dict,
    pais_names: list,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Calcula matriz simétrica (N, N) de distâncias fluviais em km.

    Para um par (A, B):
      dist = snap_dist(A) + dijkstra(river_A, river_B) + snap_dist(B)

    Se A ou B estão fora da rede (snap_id == None) ou se não há caminho
    fluvial conectando os dois vértices, dist é preenchida com haversine
    direta (fallback) e has_path[i, j] = False.

    Retorna:
      dist_km   — (N, N) float, sempre preenchida
      has_path  — (N, N) bool — True se há caminho fluvial real (não-fallback)
    """
    N = len(pais_names)
    dist = np.zeros((N, N), dtype=float)
    has_path = np.zeros((N, N), dtype=bool)

    snap_ids = {name: snap_map[name][0] for name in pais_names}
    snap_dist = {name: snap_map[name][1] for name in pais_names}

    unique_river_nodes = {nid for nid in snap_ids.values() if nid is not None}
    sssp_cache: dict = {}
    print(f"Computando Dijkstra a partir de {len(unique_river_nodes)} vértices…")
    for nid in unique_river_nodes:
        try:
            sssp_cache[nid] = nx.single_source_dijkstra_path_length(
                G_rivers, nid, weight='weight',
            )
        except Exception:
            sssp_cache[nid] = {}

    n_fluvial = n_fallback = 0
    for i, a in enumerate(pais_names):
        ra, sa = snap_ids[a], snap_dist[a]
        for j, b in enumerate(pais_names):
            if i == j:
                continue
            rb, sb = snap_ids[b], snap_dist[b]

            if ra is not None and rb is not None and ra in sssp_cache:
                d_river = sssp_cache[ra].get(rb)
                if d_river is not None:
                    dist[i, j] = sa + d_river + sb
                    has_path[i, j] = True
                    n_fluvial += 1
                    continue

            # fallback haversine
            la1, lo1 = pais_coords[a]
            la2, lo2 = pais_coords[b]
            dist[i, j] = haversine_km(la1, lo1, la2, lo2)
            n_fallback += 1

    total = N * (N - 1)
    print(f"Pares processados: {total}")
    print(f"  Com caminho fluvial: {n_fluvial} ({100*n_fluvial/total:.1f}%)")
    print(f"  Fallback haversine:  {n_fallback} ({100*n_fallback/total:.1f}%)")
    return dist, has_path


# ---------------------------------------------------------------------------
# Caminho fluvial para visualização
# ---------------------------------------------------------------------------

def fluvial_path_node_ids(
    G_rivers: nx.Graph,
    src_river_node,
    dst_river_node,
) -> Optional[list]:
    """
    Retorna a lista de node_ids (vértices do grafo de rios) do menor caminho.
    None se não há caminho.

    Útil para análise de sobreposição entre caminhos (compare conjuntos de
    node_ids de duas rotas ou de uma rota vs. uma aresta PAIS existente).
    """
    try:
        return nx.shortest_path(
            G_rivers, src_river_node, dst_river_node, weight='weight',
        )
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None


def fluvial_path_coords(
    G_rivers: nx.Graph,
    src_river_node,
    dst_river_node,
) -> Optional[list]:
    """
    Retorna lista [(lon, lat), …] do menor caminho fluvial entre dois vértices.
    None se não há caminho.
    """
    nids = fluvial_path_node_ids(G_rivers, src_river_node, dst_river_node)
    if nids is None:
        return None
    return [(G_rivers.nodes[n]['lon'], G_rivers.nodes[n]['lat']) for n in nids]


def fluvial_path_pais_pair(
    G_rivers: nx.Graph,
    snap_map: dict,
    pais_coords: dict,
    name_a: str,
    name_b: str,
) -> Optional[list]:
    """
    Caminho fluvial completo entre duas localidades PAIS:
    [coord_A, ponto_de_snap_A, …vértices_de_rio…, ponto_de_snap_B, coord_B]
    Retorna None se algum dos extremos está fora da rede ou se não há caminho.
    """
    ra = snap_map[name_a][0]
    rb = snap_map[name_b][0]
    if ra is None or rb is None:
        return None
    river_path = fluvial_path_coords(G_rivers, ra, rb)
    if river_path is None:
        return None
    la_a, lo_a = pais_coords[name_a]
    la_b, lo_b = pais_coords[name_b]
    # encadeia: cidade A → snap A → ... → snap B → cidade B
    return [(lo_a, la_a)] + river_path + [(lo_b, la_b)]


def fluvial_path_between(
    G_rivers: nx.Graph,
    snap_a: tuple,
    coord_a: tuple,
    snap_b: tuple,
    coord_b: tuple,
) -> Optional[list]:
    """
    Caminho fluvial entre dois pontos já ancorados ao rio.
      snap_a/snap_b = (river_node_id, dist_km); coord_a/coord_b = (lat, lon).
    Retorna [ (lon,lat) de A, …vértices de rio…, (lon,lat) de B ] ou None.
    Útil para ligar uma candidata a uma localidade PAIS pelo leito do rio.
    """
    ra = snap_a[0]
    rb = snap_b[0]
    if ra is None or rb is None:
        return None
    river_path = fluvial_path_coords(G_rivers, ra, rb)
    if river_path is None:
        return None
    la_a, lo_a = coord_a
    la_b, lo_b = coord_b
    return [(lo_a, la_a)] + river_path + [(lo_b, la_b)]


def fluvial_path_pais_pair_node_ids(
    G_rivers: nx.Graph,
    snap_map: dict,
    name_a: str,
    name_b: str,
) -> Optional[list]:
    """
    Versão que retorna a sequência de node_ids do grafo de rios entre dois
    nós PAIS — útil para detectar sobreposição entre caminhos.
    """
    ra = snap_map[name_a][0]
    rb = snap_map[name_b][0]
    if ra is None or rb is None:
        return None
    return fluvial_path_node_ids(G_rivers, ra, rb)


# ---------------------------------------------------------------------------
# Sobreposição entre caminhos: identifica rotas cujo trajeto fluvial real
# coincide com leito de rio já coberto pela infraestrutura PAIS.
# ---------------------------------------------------------------------------

def compute_pais_edge_paths(
    G_rivers: nx.Graph,
    snap_map: dict,
    arestas_pais: list,
) -> dict:
    """
    Para cada aresta existente do PAIS, computa o conjunto de node_ids
    do grafo de rios que estão em sua rota fluvial.

    Retorna dict {(u, v): set[node_id]}. Preserva a identidade de cada
    aresta, permitindo medir a sobreposição com uma aresta específica (e
    não com a malha PAIS como um todo).
    """
    edge_paths: dict = {}
    n_com_caminho = 0
    for u, v, _attrs in arestas_pais:
        nids = fluvial_path_pais_pair_node_ids(G_rivers, snap_map, u, v)
        if nids is not None:
            edge_paths[(u, v)] = set(nids)
            n_com_caminho += 1
        else:
            edge_paths[(u, v)] = set()
    print(f"  Caminhos fluviais das arestas PAIS: {n_com_caminho}/{len(arestas_pais)} "
          f"computados")
    return edge_paths


def overlap_max_single_edge(
    rota_node_ids: Optional[list],
    edge_paths: dict,
) -> tuple[float, Optional[tuple]]:
    """
    Sobreposição máxima da rota com UMA aresta PAIS específica.

    Para cada aresta PAIS (u, v) com seu conjunto de vértices, computa:
        overlap_pct = 100 * |rota ∩ aresta| / |rota|
    Retorna o MÁXIMO entre todas as arestas e o par (u, v) responsável.

    Interpretação: se a rota (X, Y) tem 80% de sobreposição com a aresta
    (A, B), então 80% do caminho fluvial X→Y coincide com o leito de rio
    que (A, B) já ocupa: duplicação de infraestrutura no mesmo trecho.

    Retorna (0.0, None) se a rota não tem caminho fluvial.
    """
    if not rota_node_ids:
        return 0.0, None

    rota_set = set(rota_node_ids)
    n_rota = len(rota_set)
    best_pct = 0.0
    best_edge = None

    for edge_key, edge_set in edge_paths.items():
        if not edge_set:
            continue
        common = rota_set & edge_set
        pct = 100.0 * len(common) / n_rota
        if pct > best_pct:
            best_pct = pct
            best_edge = edge_key

    return best_pct, best_edge
