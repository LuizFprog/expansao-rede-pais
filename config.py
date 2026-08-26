import os

# --- Reprodutibilidade ---
SEED = 42

# --- Grafo da rede hidrográfica ---
# Distância máxima para ancorar (snap) uma localidade ao vértice de rio mais próximo.
RIVER_SNAP_KM = 300

# --- Análise de expansão geográfica ---
# Candidata deve estar a pelo menos esta distância de qualquer localidade PAIS.
DIST_MIN_PAIS_KM       = 30
# Distância fluvial máxima da candidata à localidade PAIS de origem.
MAX_DIST_FLUVIAL_KM    = 600
# Sobreposição máxima da rota com um cabo PAIS existente; acima disso a
# proposta apenas duplica infraestrutura no mesmo trecho de rio.
MIN_OVERLAP_PCT_LIMITE = 30
# Populações mínimas das fontes de dados.
MIN_POP_NE             = 25000   # Natural Earth: cidades médias/grandes
MIN_POP_GEONAMES       = 5000    # GeoNames: comunidades menores (filtra ruído)

# --- Topologia hub-and-spoke ---
# Alcance máximo de uma ligação spoke→hub. Dentro dele a atração
# gravitacional escolhe o hub; fora dele a comunidade vira um hub e liga
# ao rio. Alcance maior concentra mais em hubs, mas alonga as ligações.
ALCANCE_HUB_KM         = 150

# --- Objetivos da rede (analysis/objectives.py) ---
# PROVISÓRIO: valores ilustrativos, a validar com o orientador. Servem apenas
# de ordem de grandeza para o framework; trocar aqui recalcula tudo.
#   custo = ALPHA_CUSTO_KM · km_fibra + BETA_CUSTO_NO · nº_nós
ALPHA_CUSTO_KM  = 50_000.0     # custo por km de cabo subfluvial (R$/km)
BETA_CUSTO_NO   = 2_000_000.0  # custo por nó/POP (R$/nó)
#   impacto = GAMMA_AMBIENTAL · km de cabo NOVO (expansão, terrestre + fluvial)
GAMMA_AMBIENTAL = 1.0          # índice de impacto por km de cabo novo (proxy)

# --- Caminhos de saída ---
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)


def output(filename: str) -> str:
    return os.path.join(OUTPUT_DIR, filename)
