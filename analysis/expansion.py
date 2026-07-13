"""
Análise geográfica de expansão da rede PAIS.

Identifica:
  - Cidades brasileiras NÃO atendidas pelo PAIS
  - Comunidades ribeirinhas em rios sem cabo PAIS
  - Possíveis conexões internacionais (Pan-Amazônia, marcadas como
    "trabalho futuro")

Classificação:
  - Por INFOVIA atendente (a infovia da cidade PAIS mais próxima)
  - Por VIABILIDADE (distância da candidata ao rio mais próximo)

API principal:
    analyze_expansion(...) → DataFrame com colunas categorizadas
"""

from pathlib import Path
import math
import pandas as pd
import geopandas as gpd
import networkx as nx
import numpy as np

from data.nodes import nos_pais
from data.edges import arestas_pais
from data.rivers import (
    snap_pais_to_rivers, compute_pais_edge_paths, overlap_max_single_edge,
    fluvial_path_node_ids, haversine_km,
)

ROOT   = Path(__file__).resolve().parent.parent
SHAPES = ROOT / "data" / "shapes"

# ---------------------------------------------------------------------------
# Parâmetros default — sobrescritos pelo config se chamado de main.py
# ---------------------------------------------------------------------------

DEFAULTS = {
    'DIST_MIN_PAIS_KM':       30,
    'MAX_DIST_FLUVIAL_KM':    600,
    'MIN_OVERLAP_PCT_LIMITE': 30,
    'MIN_POP_NE':             25000,
    'MIN_POP_GEONAMES':       5000,
}

VIABILIDADE_FAIXAS = [
    ('VIÁVEL',        0,   5,   'Comunidade ribeirinha direta no rio'),
    ('INTERMEDIÁRIO', 5,  30,   'Próxima ao rio; pequeno trecho terrestre'),
    ('DIFÍCIL',      30,  80,   'Distante do rio; trecho terrestre considerável'),
    ('INVIÁVEL',     80, 300,   'Muito distante para cabo subfluvial puro'),
]

PAISES_INTERNACIONAL = {'Peru', 'Colombia', 'Bolivia', 'Venezuela',
                         'Guyana', 'Suriname', 'France'}

GEONAMES_UF = {
    '01': 'AC', '03': 'AP', '04': 'AM', '13': 'MA', '14': 'MT',
    '16': 'PA', '24': 'RO', '25': 'RR', '31': 'TO',
}

NOMES_EXCLUIDOS = {'Vila Velha'}  # NE confunde Vila Velha-AP com Vila Velha-ES


def classificar_viabilidade(snap_km: float) -> str:
    for nome, lo, hi, _ in VIABILIDADE_FAIXAS:
        if lo <= snap_km < hi:
            return nome
    return 'INVIÁVEL'


def _carregar_natural_earth(min_pop: int) -> pd.DataFrame:
    csv = SHAPES / "cidades.shp"
    if not csv.exists():
        return pd.DataFrame()
    gdf = gpd.read_file(csv).to_crs(epsg=4326)
    gdf['pop']  = gdf.get('POP_MAX', 0).fillna(0).astype(int)
    name_col   = 'NAME' if 'NAME' in gdf.columns else 'NAMEASCII'
    gdf['nome'] = gdf[name_col]
    gdf['lat']  = gdf.geometry.y
    gdf['lon']  = gdf.geometry.x
    gdf['pais'] = gdf.get('ADM0NAME', '')
    gdf['uf']   = gdf.get('ADM1NAME', '')
    gdf['fonte'] = 'NaturalEarth'
    df = gdf[['nome', 'lat', 'lon', 'pop', 'pais', 'uf', 'fonte']]
    return df[df['pop'] >= min_pop].copy()


def _carregar_geonames(min_pop: int) -> pd.DataFrame:
    csv = SHAPES / "geonames_br_amazonia.csv"
    if not csv.exists():
        return pd.DataFrame()
    df = pd.read_csv(csv)
    df['nome'] = df['name']
    df['pais'] = 'Brazil'
    df['uf']   = df['admin1'].astype(str).str.zfill(2).map(GEONAMES_UF).fillna(df['admin1'].astype(str))
    df['fonte'] = 'GeoNames'
    df = df[df['pop'] >= min_pop].copy()
    return df[['nome', 'lat', 'lon', 'pop', 'pais', 'uf', 'fonte']]


def _excluir_proximos_pais(cand_df: pd.DataFrame, dist_min_km: float):
    pais_coords = [(d['lat'], d['lon']) for d in nos_pais.values()]
    mask = []
    for _, row in cand_df.iterrows():
        proximo = any(
            haversine_km(row['lat'], row['lon'], la, lo) < dist_min_km
            for (la, lo) in pais_coords
        )
        mask.append(not proximo)
    mask = np.array(mask, dtype=bool)
    return cand_df[mask].reset_index(drop=True), cand_df[~mask].reset_index(drop=True)


def _excluir_duplicatas_geonames(geonames_df: pd.DataFrame,
                                 ne_df: pd.DataFrame) -> pd.DataFrame:
    if len(ne_df) == 0:
        return geonames_df
    ne_coords = [(r['lat'], r['lon']) for _, r in ne_df.iterrows()]
    mask = []
    for _, row in geonames_df.iterrows():
        dup = any(
            haversine_km(row['lat'], row['lon'], la, lo) < 10
            for (la, lo) in ne_coords
        )
        mask.append(not dup)
    return geonames_df[mask].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Função principal
# ---------------------------------------------------------------------------

def analyze_expansion(
    G_rivers: nx.Graph,
    pais_snap_map: dict,
    pais_coords: dict,
    cfg=None,
    verbose: bool = True,
) -> pd.DataFrame:
    """
    Identifica candidatas de expansão geográfica.

    Args:
      G_rivers: grafo da rede hidrográfica (já construído)
      pais_snap_map: dict {cidade_pais: (river_node_id, snap_dist)}
      pais_coords: dict {cidade_pais: (lat, lon)}
      cfg: módulo de config (com DIST_MIN_PAIS_KM, etc.) — opcional
      verbose: imprime progresso

    Returns:
      DataFrame com colunas:
        Cidade_Candidata, UF, Pais, Fonte, Populacao,
        Cidade_PAIS_Origem, Infovia_Atendente, Viabilidade,
        Snap_Rio_km, Dist_Fluvial_km, Sobreposicao_pct,
        Lat, Lon, Score_Expansao
    """
    # parâmetros (cfg sobrescreve defaults)
    par = dict(DEFAULTS)
    if cfg is not None:
        for k in par:
            if hasattr(cfg, k):
                par[k] = getattr(cfg, k)

    if verbose:
        print("=" * 72)
        print(" Análise de expansão geográfica")
        print("=" * 72)

    # 1. Carregar candidatas
    ne_df = _carregar_natural_earth(par['MIN_POP_NE'])
    gn_df = _carregar_geonames(par['MIN_POP_GEONAMES'])
    gn_df = _excluir_duplicatas_geonames(gn_df, ne_df)
    if verbose:
        print(f"  NE (≥{par['MIN_POP_NE']/1000:.0f}k): {len(ne_df)}  |  "
              f"GeoNames (≥{par['MIN_POP_GEONAMES']}): {len(gn_df)}")

    todas = pd.concat([ne_df, gn_df], ignore_index=True)
    todas['nome'] = todas['nome'].astype(str)
    nomes_pais_set = {n.lower().strip() for n in nos_pais.keys()}
    todas = todas[~todas['nome'].str.lower().str.strip().isin(nomes_pais_set)].copy()
    todas = todas[~todas['nome'].isin(NOMES_EXCLUIDOS)].copy()

    kept, removed = _excluir_proximos_pais(todas, par['DIST_MIN_PAIS_KM'])
    if verbose:
        print(f"  após exclusões (nomes PAIS + dist <{par['DIST_MIN_PAIS_KM']}km): "
              f"{len(kept)} candidatas ({len(removed)} descartadas)")

    # 2. Snap + Dijkstra
    cand_coords = {f"{r['nome']}__{i}": (r['lat'], r['lon'])
                   for i, r in kept.iterrows()}
    snap_cand = snap_pais_to_rivers(G_rivers, cand_coords, max_snap_km=300)

    pais_edge_paths = compute_pais_edge_paths(G_rivers, pais_snap_map, arestas_pais)

    sssp_cache = {}
    for nome_p, (rid, _) in pais_snap_map.items():
        if rid is None or rid in sssp_cache:
            continue
        try:
            sssp_cache[rid] = nx.single_source_dijkstra_path_length(
                G_rivers, rid, weight='weight',
            )
        except Exception:
            sssp_cache[rid] = {}

    # 3. Para cada candidata
    propostas = []
    for i, row in kept.iterrows():
        chave = f"{row['nome']}__{i}"
        rid_c, sd_c = snap_cand.get(chave, (None, None))
        if rid_c is None:
            continue

        melhor_d = float('inf')
        melhor_p = None
        for nome_p, (rid_p, sd_p) in pais_snap_map.items():
            if rid_p is None or rid_p not in sssp_cache:
                continue
            d_river = sssp_cache[rid_p].get(rid_c)
            if d_river is None:
                continue
            d_total = sd_p + d_river + sd_c
            if d_total < melhor_d:
                melhor_d = d_total
                melhor_p = nome_p

        if melhor_p is None or melhor_d > par['MAX_DIST_FLUVIAL_KM']:
            continue

        nids = fluvial_path_node_ids(
            G_rivers, pais_snap_map[melhor_p][0], snap_cand[chave][0],
        )
        overlap_pct, _ = overlap_max_single_edge(nids, pais_edge_paths)
        if overlap_pct >= par['MIN_OVERLAP_PCT_LIMITE']:
            continue

        e_internacional = row['pais'] in PAISES_INTERNACIONAL
        infovia_pais = nos_pais[melhor_p]['infovia']
        viab = classificar_viabilidade(sd_c)

        # coordenadas do vértice de rio onde a candidata ancora (para
        # desenhar a ligação da comunidade ao rio nos mapas)
        no_rio = G_rivers.nodes[rid_c]

        propostas.append({
            'Cidade_Candidata':     row['nome'],
            'UF':                   row.get('uf', ''),
            'Pais':                 row.get('pais', ''),
            'Fonte':                row['fonte'],
            'Populacao':            int(row['pop']),
            'Cidade_PAIS_Origem':   melhor_p,
            'Infovia_Atendente':    'PAN_AMAZONIA' if e_internacional else infovia_pais,
            'Viabilidade':          viab,
            'Snap_Rio_km':          round(sd_c, 1),
            'Dist_Fluvial_km':      round(melhor_d, 1),
            'Sobreposicao_pct':     round(overlap_pct, 1),
            'Lat':                  row['lat'],
            'Lon':                  row['lon'],
            'Snap_Lat':             round(float(no_rio['lat']), 4),
            'Snap_Lon':             round(float(no_rio['lon']), 4),
        })

    df = pd.DataFrame(propostas)
    if len(df) == 0:
        return df

    # 4. Score composto
    pop_log = np.log1p(df['Populacao'])
    pop_norm = (pop_log - pop_log.min()) / (pop_log.max() - pop_log.min() + 1e-9)
    snap_norm = df['Snap_Rio_km'].clip(0, 100) / 100
    dist_norm = df['Dist_Fluvial_km'].clip(0, par['MAX_DIST_FLUVIAL_KM']) / par['MAX_DIST_FLUVIAL_KM']
    df['Score_Expansao'] = (
        0.45 * pop_norm
        + 0.40 * (1 - snap_norm)
        + 0.15 * (1 - dist_norm)
    )
    df = df.sort_values(
        ['Infovia_Atendente', 'Viabilidade', 'Score_Expansao'],
        ascending=[True, True, False],
    ).reset_index(drop=True)

    if verbose:
        print(f"  total de propostas: {len(df)}")
    return df


def print_resumo_expansao(df: pd.DataFrame) -> None:
    """Imprime resumo agrupado por infovia × viabilidade."""
    if len(df) == 0:
        print("Nenhuma proposta de expansão.")
        return
    print("\n" + "=" * 72)
    print(" RESUMO POR INFOVIA × VIABILIDADE")
    print("=" * 72)
    ordem = ['VIÁVEL', 'INTERMEDIÁRIO', 'DIFÍCIL', 'INVIÁVEL']
    tabela = df.groupby(['Infovia_Atendente', 'Viabilidade']).size().unstack(fill_value=0)
    cols = [c for c in ordem if c in tabela.columns]
    tabela = tabela[cols]
    tabela['Total'] = tabela.sum(axis=1)
    print(tabela.to_string())

    print("\n" + "=" * 72)
    print(" TOP VIÁVEIS por infovia (snap < 5 km, ranking por Score)")
    print("=" * 72)
    viaveis = df[df['Viabilidade'] == 'VIÁVEL']
    for inf, sub in viaveis.groupby('Infovia_Atendente'):
        if len(sub) == 0:
            continue
        print(f"\n▸ {inf}")
        for _, row in sub.head(5).iterrows():
            print(f"  {row['Cidade_Candidata'][:28]:<28} {row['UF']:>3} "
                  f"| pop {row['Populacao']:>7,} "
                  f"| snap {row['Snap_Rio_km']:>4.1f} km "
                  f"| via {row['Cidade_PAIS_Origem'][:20]}")
