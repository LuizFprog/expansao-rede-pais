import os

# --- Reprodutibilidade ---
SEED = 42

# --- Modelo GAE ---
DIM_HIDDEN    = 64
DIM_EMBEDDING = 16        # reduzido de 24 → 16 (anti-overfit em grafo pequeno)
EPOCAS        = 400        # reduzido de 800 → 400 (curva estabiliza antes; menos overfit)
LR            = 0.003
LR_MIN        = 0.0001     # floor do scheduler (evita LR → 0, que causava piora no final)
DROPOUT       = 0.15
WEIGHT_DECAY  = 5e-5

# --- Split train/val/test em arestas (Sprint 2) ---
VAL_RATIO  = 0.10   # 10% das arestas para validação (~7 arestas)
TEST_RATIO = 0.15   # 15% para teste (~10 arestas)

# --- Análise de topologia ---
LIMIAR_GAE = 0.65   # threshold mais conservador para adj. ideal (era 0.5 → gerava 5x mais arestas)

# --- Filtros de gap ---
# Somente gaps geograficamente viáveis e com alta confiança do modelo
SCORE_GAE_MINIMO   = 0.50   # era 0.30 — exige confiança mínima do GAE
SCORE_FINAL_MINIMO = 0.38   # score composto mínimo para constar na análise
MAX_DIST_KM        = 700    # Sprint 3: distância FLUVIAL máxima (era 500 haversine).
                            # Razão fluvial/haversine típica ~1.3-1.5 → 500 hav ≈ 650-750 fluv.

# --- Sprint 3: parâmetros do grafo de rios ---
RIVER_SNAP_KM      = 300    # máxima distância para snap de localidade ao rio mais próximo
RIVER_MERGE_KM     = 15     # tolerância para conectar componentes do grafo de rios

# --- Sprint 3.4: filtro de duplicação de infraestrutura ---
# Se o caminho fluvial real de um gap sobrepõe >= X% do leito de rio de UMA
# aresta PAIS existente, ele é descartado: construir o cabo significaria
# duplicar infraestrutura no mesmo trecho de rio, sem ganho real de
# redundância (mesma vulnerabilidade ambiental). 75% é conservador.
MAX_SOBREPOSICAO_PCT = 75   # gaps com sobreposição >= 75% são descartados

# --- Sprint 4: análise geográfica de expansão (rios sem cabo PAIS) ---
# Cidades candidatas devem estar a pelo menos esta distância de qualquer
# cidade PAIS (em haversine), senão são extensões terrestres triviais.
DIST_MIN_PAIS_KM        = 30
# Distância fluvial máxima da candidata à cidade PAIS de origem
MAX_DIST_FLUVIAL_KM     = 600
# Sobreposição máxima com leito PAIS (Sprint 3.4 já se aplica aqui também)
MIN_OVERLAP_PCT_LIMITE  = 30
# Populações mínimas das fontes de dados
MIN_POP_NE              = 25000   # Natural Earth: cidades médias/grandes
MIN_POP_GEONAMES        = 5000    # GeoNames: filtra ruído, mantém comunidades

# --- Pesos do score de gap (devem somar 1.0) ---
PESO_GAE         = 0.35    # confiança do modelo
PESO_SOCIAL      = 0.20    # impacto em população e capacidade
PESO_TOPOLOGICO  = 0.20    # importância topológica dos nós
PESO_REDUNDANCIA = 0.10    # benefício de redundância
PESO_PROXIMIDADE = 0.15    # viabilidade geográfica (novo — penaliza distâncias longas)

# --- Sprint 7 (rev. 3): pós-processamento hub-and-spoke — árvore de conexões ---
# Árvore geradora mínima (Prim) enraizada no RIO, garantindo 100% das
# candidatas conectadas:
#   - PRÓXIMAS do rio (VIÁVEL/INTERMEDIÁRIO, snap < 30 km): ligam direto ao
#     rio; podem virar GATEWAY se uma cadeia de distantes se pendurar nelas.
#   - DISTANTES (DIFÍCIL/INVIÁVEL): cada uma liga ao nó mais próximo já
#     conectado OU ao rio pelo próprio snap — o que for MENOR.
# Não há teto de distância: a regra min(vizinho, rio) é autolimitada
# (nenhuma ligação custa mais que o snap do próprio nó). Papéis emergem da
# árvore: direto / gateway / hub / terminal.

# --- Visualização ---
TOP_N_GAPS = 15             # gaps exibidos no mapa de prioridade

# --- Caminhos de saída ---
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)

def output(filename: str) -> str:
    return os.path.join(OUTPUT_DIR, filename)
