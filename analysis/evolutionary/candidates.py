"""
Enlaces candidatos da expansão: o espaço de busca do algoritmo evolucionário.
Cada linha vira um gene binário (construir ou não o enlace).
"""

import itertools

import pandas as pd

from data.rivers import haversine_km


def build_candidate_edges(df_propostas, alcance_km=150.0):
    """Tabela de enlaces candidatos: cada comunidade até sua cidade PAIS de
    origem (distância fluvial real) e cada par de comunidades a até alcance_km
    em linha reta. Colunas: u, v, km, tipo ('cand_pais' | 'cand_cand')."""
    linhas = [(r.Cidade_Candidata, r.Cidade_PAIS_Origem,
               float(r.Dist_Fluvial_km), 'cand_pais')
              for r in df_propostas.itertuples(index=False)]
    cand = list(df_propostas[['Cidade_Candidata', 'Lat', 'Lon']]
                .itertuples(index=False))
    for a, b in itertools.combinations(cand, 2):
        d = haversine_km(a.Lat, a.Lon, b.Lat, b.Lon)
        if d <= alcance_km:
            linhas.append((a.Cidade_Candidata, b.Cidade_Candidata,
                           round(d, 2), 'cand_cand'))
    df = pd.DataFrame(linhas, columns=['u', 'v', 'km', 'tipo'])
    df.index.name = 'gene'
    return df
