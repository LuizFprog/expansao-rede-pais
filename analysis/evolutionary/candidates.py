"""
Enlaces candidatos da expansão: o espaço de busca do algoritmo evolucionário.
Cada linha vira um gene binário (construir ou não o enlace).
"""

import pandas as pd

from analysis.evolutionary import rotas


def build_candidate_edges(df_propostas, alcance_km=150.0, distancia='fluvial'):
    """Acessos comunidade→cidade PAIS de origem e pares de comunidades a até alcance_km,
    medidos pelo rio (distancia='fluvial') ou em linha reta ('reta'). Colunas: u, v, km,
    tipo ('cand_pais' | 'cand_cand'), peso (sensibilidade média do corredor) e km_amb."""
    linhas = []
    for r in rotas.carregar(df_propostas):
        if distancia == 'fluvial':
            km, peso = r['km_fluvial'], r['peso_fluvial']
        else:
            km = r['km_fluvial'] if r['tipo'] == 'cand_pais' else r['km_reta']
            peso = r['peso_fluvial'] if r['tipo'] == 'cand_pais' else r['peso_reta']
        if km is None or (r['tipo'] == 'cand_cand' and km > alcance_km):
            continue
        linhas.append((r['u'], r['v'], km, r['tipo'], peso, round(km * peso, 2)))
    df = pd.DataFrame(linhas, columns=['u', 'v', 'km', 'tipo', 'peso', 'km_amb'])
    df.index.name = 'gene'
    return df
