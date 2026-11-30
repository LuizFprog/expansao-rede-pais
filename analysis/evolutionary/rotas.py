"""Rotas dos enlaces candidatos pelo leito dos rios: distância fluvial entre comunidades
e sensibilidade ambiental média do corredor (pesos de areas_protegidas.gpkg).
Calculadas uma vez e guardadas em outputs/pareto/rotas_candidatas.json."""

import itertools
import json
from pathlib import Path

import geopandas as gpd
import networkx as nx
from shapely.geometry import LineString
from shapely import STRtree
from shapely.ops import unary_union

import config
from data.nodes import nos_pais
from data.rivers import (SHAPES_DIR, build_river_graph, fluvial_path_coords,
                         haversine_km, snap_pais_to_rivers)

ARQ = Path(config.output("pareto/rotas_candidatas.json"))
PRE_FILTRO_KM = 300.0   # pares mais distantes que isso em linha reta nem são roteados
CRS_METRICO = 5880      # SIRGAS 2000 / Brazil Polyconic


def _camadas_peso():
    """Áreas de peso 3 e 2 (sem sobreposição) em EPSG:5880, indexadas: {peso: (STRtree, partes)}."""
    a = gpd.read_file(SHAPES_DIR / 'areas_protegidas.gpkg').to_crs(CRS_METRICO)
    g3 = unary_union(a.loc[a.peso == 3, 'geometry'].values)
    g2 = unary_union(a.loc[a.peso == 2, 'geometry'].values).difference(g3)
    camadas = {}
    for p, g in ((3.0, g3), (2.0, g2)):
        partes = list(getattr(g, 'geoms', [g]))
        camadas[p] = (STRtree(partes), partes)
    return camadas


def sensibilidade(coords, camadas):
    """Peso médio (ponderado pelo comprimento) e fração em cada classe de uma polilinha
    [(lon, lat), ...]; fora das áreas o peso é 1."""
    if len(coords) < 2:
        return 1.0, {}
    linha = gpd.GeoSeries([LineString(coords)], crs=4326).to_crs(CRS_METRICO).iloc[0]
    total = linha.length
    if total == 0:
        return 1.0, {}
    fr = {p: sum(linha.intersection(partes[i]).length for i in arv.query(linha)) / total
          for p, (arv, partes) in camadas.items()}
    resto = max(0.0, 1.0 - sum(fr.values()))
    return resto + sum(p * f for p, f in fr.items()), {str(int(p)): round(f, 4) for p, f in fr.items()}


def _decimar(c, n=200):
    """No máximo n vértices, mantendo as pontas."""
    if len(c) <= n:
        return c
    passo = (len(c) - 1) / (n - 1)
    return [c[round(i * passo)] for i in range(n)]


def calcular(df_propostas):
    """Rotas de todos os acessos comunidade→PAIS e dos pares de comunidades a até
    PRE_FILTRO_KM em linha reta: km_reta, km_fluvial (None sem caminho), pesos e traçado."""
    G, _ = build_river_graph(precision=3)
    camadas = _camadas_peso()
    coord = {n: (d['lat'], d['lon']) for n, d in nos_pais.items()}
    cand = {r.Cidade_Candidata: (float(r.Lat), float(r.Lon)) for r in df_propostas.itertuples()}
    coord.update(cand)
    snap = snap_pais_to_rivers(G, coord, max_snap_km=config.RIVER_SNAP_KM)

    def rota(a, b):
        """Traçado [(lon, lat)] e km fluvial de a até b (snap + rio + snap)."""
        ra, sa = snap[a]
        rb, sb = snap[b]
        if ra is None or rb is None:
            return None, None
        try:
            d = nx.dijkstra_path_length(G, ra, rb, weight='weight')
        except nx.NetworkXNoPath:
            return None, None
        (la, lo), (lb, lob) = coord[a], coord[b]
        return [(lo, la)] + fluvial_path_coords(G, ra, rb) + [(lob, lb)], sa + d + sb

    def registro(a, b, tipo, km_ref=None):
        (la, lo), (lb, lob) = coord[a], coord[b]
        km_reta = haversine_km(la, lo, lb, lob)
        tr, km_fl = rota(a, b)
        p_reta, _ = sensibilidade([(lo, la), (lob, lb)], camadas)
        p_fl, fr = sensibilidade(tr, camadas) if tr else (None, {})
        km_fl = km_ref if km_ref is not None else km_fl
        return dict(u=a, v=b, tipo=tipo, km_reta=round(km_reta, 2),
                    km_fluvial=round(km_fl, 2) if km_fl is not None else None,
                    peso_reta=round(p_reta, 4), peso_fluvial=round(p_fl, 4) if p_fl else None,
                    frac=fr, pts=[[round(y, 4), round(x, 4)] for x, y in _decimar(tr)] if tr else None)

    rotas = [registro(r.Cidade_Candidata, r.Cidade_PAIS_Origem, 'cand_pais', float(r.Dist_Fluvial_km))
             for r in df_propostas.itertuples()]
    for a, b in itertools.combinations(cand, 2):
        if haversine_km(*cand[a], *cand[b]) <= PRE_FILTRO_KM:
            rotas.append(registro(a, b, 'cand_cand'))
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    with open(ARQ, 'w', encoding='utf-8') as fh:
        json.dump(rotas, fh, ensure_ascii=False)
    return rotas


def carregar(df_propostas):
    """Rotas do cache; calcula e grava na primeira chamada."""
    if ARQ.exists():
        with open(ARQ, encoding='utf-8') as fh:
            return json.load(fh)
    return calcular(df_propostas)
