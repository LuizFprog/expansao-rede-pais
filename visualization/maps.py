import os
import numpy as np
import pandas as pd
import networkx as nx
import matplotlib.pyplot as plt
import matplotlib.lines as mlines
import matplotlib.patches as mpatches
import matplotlib.cm as cm

# Geopandas é opcional — usado apenas para desenhar fronteiras de estados,
# rios e bacia amazônica. Se não estiver instalado, os mapas caem para o
# fundo verde sólido original sem quebrar a pipeline.
try:
    import geopandas as gpd
    _HAS_GEOPANDAS = True
except ImportError:
    _HAS_GEOPANDAS = False

# Caminho padrão para shapefiles de contexto (estados IBGE, hidrografia ANA).
# Não obrigatório — se o diretório não existir, o basemap é silenciosamente omitido.
_SHAPES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    'data', 'shapes',
)

# ---------------------------------------------------------------------------
# Constantes visuais — idênticas ao mapa PERT
# ---------------------------------------------------------------------------

COR_INFOVIA = {
    'INF_00':       '#f5c518',
    'INF_01':       '#e91e8c',
    'INF_02':       '#e53935',
    'INF_03':       '#ff6d00',
    'INF_04':       '#f48fb1',
    'INF_PAC01':    '#66bb6a',
    'INF_PAC02_07': '#ce93d8',
    'INF_05':       '#ffffff',
    'INF_06':       '#29b6f6',
    'INF_08':       '#1565c0',
}

ESTILO_STATUS = {
    'operacional':   ('solid',  3.5),
    'implementacao': ('dashed', 2.0),
    'planejamento':  ('dotted', 1.5),
}

COR_NO = {'Hub_Regional': '#ffffff', 'Ponto_Passagem': '#cccccc'}


# ---------------------------------------------------------------------------
# Helpers internos
# ---------------------------------------------------------------------------

def _pos(G: nx.Graph) -> dict:
    return {n: (d['lon'], d['lat']) for n, d in G.nodes(data=True)}


def _river_curve(p1, p2, curvature: float = 0.07, n_points: int = 60, sign: int = 1):
    """
    Bezier cúbico com dois pontos de controle em terços opostos do segmento,
    gerando uma S-curva sutil que evoca o serpentear de um rio.

    A intenção é puramente visual — comunicar que a malha é subfluvial e
    segue um traçado sinuoso. NÃO representa o thalweg real.

    Parâmetros:
      curvature: amplitude da curva como fração do comprimento (0.07 ≈ 7%).
      sign:      +1 ou -1, inverte a direção da curvatura.
                 Pode ser determinístico por par de nós para evitar oscilação.
    """
    p1 = np.array(p1)
    p2 = np.array(p2)
    diff = p2 - p1
    length = float(np.linalg.norm(diff))
    if length < 1e-9:
        return np.array([[p1[0], p2[0]], [p1[1], p2[1]]])

    perp = np.array([-diff[1], diff[0]]) / length  # unitário perpendicular

    # dois pontos de controle em t=1/3 e t=2/3, deslocados em direções opostas
    ctrl1 = p1 + diff * 0.33 + perp * curvature * length * sign
    ctrl2 = p1 + diff * 0.67 - perp * curvature * length * sign

    t = np.linspace(0.0, 1.0, n_points)
    bx = ((1 - t) ** 3 * p1[0]
          + 3 * (1 - t) ** 2 * t * ctrl1[0]
          + 3 * (1 - t) * t ** 2 * ctrl2[0]
          + t ** 3 * p2[0])
    by = ((1 - t) ** 3 * p1[1]
          + 3 * (1 - t) ** 2 * t * ctrl1[1]
          + 3 * (1 - t) * t ** 2 * ctrl2[1]
          + t ** 3 * p2[1])
    return np.array([bx, by])


def _curve_sign(u: str, v: str) -> int:
    """Sinal determinístico (±1) por par de nós — evita que arestas adjacentes
    alternem caoticamente de lado a cada execução."""
    h = hash(tuple(sorted([u, v]))) & 0xFFFF
    return 1 if (h % 2 == 0) else -1


def _draw_geographic_basemap(ax, bbox: tuple | None = None):
    """
    Desenha contornos de contexto geográfico (estados, hidrografia) atrás da
    malha. Procura shapefiles em `data/shapes/`. Se geopandas não estiver
    instalado ou os arquivos não existirem, retorna silenciosamente.

    Arquivos esperados (opcionais):
      - data/shapes/uf_2022.shp       (limites estaduais — IBGE 2022)
      - data/shapes/hidrografia.shp   (rios principais — ANA / HydroSHEDS)
      - data/shapes/bacia_amazonica.shp (contorno da bacia)
    """
    if not _HAS_GEOPANDAS or not os.path.isdir(_SHAPES_DIR):
        return

    candidatos = {
        'bacia':       ('bacia_amazonica.shp', {'edgecolor': '#3a6048', 'facecolor': '#1e4030',
                                                'linewidth': 0.8, 'alpha': 0.45, 'zorder': 0}),
        'hidrografia': ('hidrografia.shp',     {'edgecolor': '#5a8fb8', 'linewidth': 0.5,
                                                'alpha': 0.55, 'zorder': 1}),
        'estados':     ('uf_2022.shp',         {'edgecolor': '#5a6a5a', 'facecolor': 'none',
                                                'linewidth': 0.6, 'alpha': 0.7, 'zorder': 1}),
    }
    for nome, (arquivo, kwargs) in candidatos.items():
        caminho = os.path.join(_SHAPES_DIR, arquivo)
        if not os.path.isfile(caminho):
            continue
        try:
            gdf = gpd.read_file(caminho)
            if bbox is not None:
                # recorta para evitar plotar Brasil inteiro
                minx, miny, maxx, maxy = bbox
                gdf = gdf.cx[minx:maxx, miny:maxy]
            if nome == 'hidrografia':
                gdf.plot(ax=ax, **kwargs)
            else:
                gdf.plot(ax=ax, **kwargs)
        except Exception as e:
            print(f"[basemap] falha ao carregar {arquivo}: {e}")


def _bbox_from_graph(G: nx.Graph, padding: float = 1.5) -> tuple:
    """Bounding box (minx, miny, maxx, maxy) em graus, com folga para o recorte."""
    lons = [d['lon'] for _, d in G.nodes(data=True)]
    lats = [d['lat'] for _, d in G.nodes(data=True)]
    return (min(lons) - padding, min(lats) - padding,
            max(lons) + padding, max(lats) + padding)


def _draw_curved_edges(G: nx.Graph, pos: dict, ax,
                       alpha_edges: float = 0.85,
                       curvature: float = 0.07):
    """Desenha cada aresta como uma S-curva colorida por infovia/status."""
    for u, v, d in G.edges(data=True):
        if u not in pos or v not in pos:
            continue
        infovia = d.get('infovia')
        status  = d.get('status')
        cor     = COR_INFOVIA.get(infovia, '#888888')
        estilo, larg = ESTILO_STATUS.get(status, ('solid', 1.5))
        curve = _river_curve(pos[u], pos[v], curvature=curvature,
                             sign=_curve_sign(u, v))
        ax.plot(curve[0], curve[1], color=cor, linewidth=larg, linestyle=estilo,
                alpha=alpha_edges, zorder=2, solid_capstyle='round')


# ---------------------------------------------------------------------------
# Paleta CINZA NEUTRA para a rede existente quando NÃO queremos competir com
# cores categóricas dos gaps. Status diferenciado por largura/estilo, não cor.
# ---------------------------------------------------------------------------

COR_REDE_NEUTRA = {
    'operacional':   '#e0e0e0',  # cinza claro — visível mas neutro
    'implementacao': '#a0a0a0',  # cinza médio
    'planejamento':  '#707070',  # cinza escuro
}


def _draw_edges_via_rios(G: nx.Graph, pos: dict, ax,
                         river_path_fn,
                         alpha_edges: float = 0.85,
                         neutral: bool = False):
    """
    Sprint 6: desenha cabos PAIS seguindo o thalweg real dos rios
    (mesmo helper que o dashboard usa). Substitui a Bezier estilística.

    Se neutral=True usa paleta cinza (para o mapa de comunidades);
    caso contrário usa cor da infovia.
    """
    for u, v, d in G.edges(data=True):
        if u not in pos or v not in pos:
            continue
        infovia = d.get('infovia')
        status  = d.get('status')
        if neutral:
            cor = COR_REDE_NEUTRA.get(status, '#808080')
        else:
            cor = COR_INFOVIA.get(infovia, '#888888')
        estilo, larg = ESTILO_STATUS.get(status, ('solid', 1.5))

        # caminho fluvial real
        caminho = river_path_fn(u, v) if river_path_fn else None
        if caminho and len(caminho) >= 2:
            xs = [c[0] for c in caminho]
            ys = [c[1] for c in caminho]
            ax.plot(xs, ys, color=cor, linewidth=larg, linestyle=estilo,
                    alpha=alpha_edges, zorder=2, solid_capstyle='round')
        else:
            # fallback: Bezier estilística
            curve = _river_curve(pos[u], pos[v], curvature=0.07,
                                 sign=_curve_sign(u, v))
            ax.plot(curve[0], curve[1], color=cor, linewidth=larg,
                    linestyle=estilo, alpha=alpha_edges, zorder=2,
                    solid_capstyle='round')


def _draw_edges_neutral(G: nx.Graph, pos: dict, ax,
                        alpha_edges: float = 0.55,
                        curvature: float = 0.07):
    """
    Desenha arestas em paleta CINZA NEUTRA (sem cores de infovia).
    Status é codificado por COR cinza (claro/médio/escuro) + linewidth/estilo.

    Usado no mapa de gaps para que as 4 cores categóricas (vermelho/laranja/
    amarelo/azul) dos gaps não competam visualmente com as 10 cores das
    infovias originais.
    """
    for u, v, d in G.edges(data=True):
        if u not in pos or v not in pos:
            continue
        status  = d.get('status')
        cor     = COR_REDE_NEUTRA.get(status, '#808080')
        estilo, larg = ESTILO_STATUS.get(status, ('solid', 1.5))
        curve = _river_curve(pos[u], pos[v], curvature=curvature,
                             sign=_curve_sign(u, v))
        ax.plot(curve[0], curve[1], color=cor, linewidth=larg, linestyle=estilo,
                alpha=alpha_edges, zorder=2, solid_capstyle='round')


def _draw_base_network_neutral(G: nx.Graph, ax, alpha_edges: float = 0.55):
    """Versão neutra: arestas em cinza por status (não por infovia)."""
    pos = _pos(G)
    _draw_geographic_basemap(ax, bbox=_bbox_from_graph(G))
    _draw_edges_neutral(G, pos, ax, alpha_edges=alpha_edges)

    cap_max = max(d['capacidade_gbps'] for _, d in G.nodes(data=True))
    for tipo in ['Hub_Regional', 'Ponto_Passagem']:
        nos = [n for n, d in G.nodes(data=True) if d['tipo'] == tipo]
        sizes = [
            max(80, G.nodes[n]['capacidade_gbps'] / cap_max * 700)
            if tipo == 'Hub_Regional'
            else max(40, G.nodes[n]['capacidade_gbps'] / cap_max * 180)
            for n in nos
        ]
        coll = nx.draw_networkx_nodes(G, pos, nodelist=nos, node_color=COR_NO[tipo],
                                      node_size=sizes, ax=ax, alpha=0.95)
        coll.set_zorder(3)

    hubs = {n: n for n, d in G.nodes(data=True) if d['tipo'] == 'Hub_Regional'}
    labels = nx.draw_networkx_labels(G, pos, labels=hubs, font_size=7.5,
                                     font_color='white', font_weight='bold', ax=ax)
    for txt in labels.values():
        txt.set_zorder(4)
    return pos


def _draw_base_network(G: nx.Graph, ax, alpha_edges: float = 0.85,
                       river_path_fn=None):
    """
    Desenha basemap geográfico (se disponível), arestas curvas e nós.

    Sprint 6: se river_path_fn for fornecido, cabos PAIS seguem thalweg
    real dos rios em vez da Bezier estilística.
    """
    pos = _pos(G)

    # 1. basemap geográfico (estados, hidrografia) — silencioso se ausente
    _draw_geographic_basemap(ax, bbox=_bbox_from_graph(G))

    # 2. arestas: thalweg real quando disponível, senão Bezier estilística
    if river_path_fn is not None:
        _draw_edges_via_rios(G, pos, ax, river_path_fn,
                             alpha_edges=alpha_edges)
    else:
        _draw_curved_edges(G, pos, ax, alpha_edges=alpha_edges)

    cap_max = max(d['capacidade_gbps'] for _, d in G.nodes(data=True))
    for tipo in ['Hub_Regional', 'Ponto_Passagem']:
        nos = [n for n, d in G.nodes(data=True) if d['tipo'] == tipo]
        sizes = [
            max(80, G.nodes[n]['capacidade_gbps'] / cap_max * 700)
            if tipo == 'Hub_Regional'
            else max(40, G.nodes[n]['capacidade_gbps'] / cap_max * 180)
            for n in nos
        ]
        coll = nx.draw_networkx_nodes(G, pos, nodelist=nos, node_color=COR_NO[tipo],
                                      node_size=sizes, ax=ax, alpha=0.95)
        coll.set_zorder(3)

    hubs = {n: n for n, d in G.nodes(data=True) if d['tipo'] == 'Hub_Regional'}
    labels = nx.draw_networkx_labels(G, pos, labels=hubs, font_size=7.5,
                                     font_color='white', font_weight='bold', ax=ax)
    for txt in labels.values():
        txt.set_zorder(4)
    return pos










def _estilo_eixos(ax, title: str, subtitle: str = ''):
    full_title = title if not subtitle else f'{title}\n{subtitle}'
    ax.set_title(full_title, fontsize=13, fontweight='bold', color='white', pad=12)
    ax.set_xlabel('Longitude', color='white', fontsize=9)
    ax.set_ylabel('Latitude',  color='white', fontsize=9)
    ax.tick_params(colors='white', labelsize=7)
    for spine in ax.spines.values():
        spine.set_color('#555555')
    ax.grid(True, linestyle='--', alpha=0.15, color='white')


def _add_curve_disclaimer(ax):
    """Nota de rodapé indicando que as curvas são estilísticas, não thalweg real."""
    ax.text(
        0.5, -0.06,
        'Linhas suavizadas para sugerir traçado fluvial — não representam o thalweg real do rio.',
        transform=ax.transAxes, fontsize=7.5, color='#aaaaaa',
        ha='center', va='top', style='italic',
    )


# ---------------------------------------------------------------------------
# Plot 1 — Mapa da topologia atual por infovia
# ---------------------------------------------------------------------------

def plot_infovias(G: nx.Graph, output_path: str, river_path_fn=None):
    """
    Sprint 6: aceita river_path_fn para traçar cabos PAIS seguindo
    o thalweg real dos rios.
    """
    fig, ax = plt.subplots(figsize=(26, 14))
    ax.set_facecolor('#1a3a2a')
    fig.patch.set_facecolor('#0d1f14')

    _draw_base_network(G, ax, river_path_fn=river_path_fn)

    leg_inf = [
        mlines.Line2D([], [], color=cor, linewidth=2.5, label=inf.replace('_', ' '))
        for inf, cor in COR_INFOVIA.items()
    ]
    leg_st = [
        mlines.Line2D(
            [], [], color='white', linewidth=2.5, linestyle=est,
            label=f'{st.capitalize()} ({sum(1 for _,_,d in G.edges(data=True) if d.get("status")==st)} trechos)',
        )
        for st, (est, _) in ESTILO_STATUS.items()
    ]

    l1 = ax.legend(handles=leg_inf, loc='lower left', fontsize=7.5,
                   framealpha=0.85, facecolor='#0d1f14', labelcolor='white',
                   title='Infovias', title_fontsize=8.5)
    ax.legend(handles=leg_st, loc='lower center', fontsize=8,
              framealpha=0.85, facecolor='#0d1f14', labelcolor='white',
              title='Status dos Trechos', title_fontsize=8.5)
    ax.add_artist(l1)

    km_oper   = sum(d.get('extensao_km', 0) for _, _, d in G.edges(data=True) if d.get('status') == 'operacional')
    km_impl   = sum(d.get('extensao_km', 0) for _, _, d in G.edges(data=True) if d.get('status') == 'implementacao')
    km_plan   = sum(d.get('extensao_km', 0) for _, _, d in G.edges(data=True) if d.get('status') == 'planejamento')
    pop_total = sum(d['populacao_atendida'] for _, d in G.nodes(data=True))
    stats_txt = (
        f"Localidades: {G.number_of_nodes()}\n"
        f"Trechos:     {G.number_of_edges()}\n"
        f"Operacional: {km_oper:,} km\n"
        f"Implement.:  {km_impl:,} km\n"
        f"Planejado:   {km_plan:,} km\n"
        f"Pop. est.:   {pop_total:,} mil"
    )
    ax.text(0.99, 0.99, stats_txt, transform=ax.transAxes, fontsize=8,
            color='white', va='top', ha='right', family='monospace',
            bbox=dict(boxstyle='round,pad=0.5', facecolor='#0d1f14', alpha=0.85))

    _estilo_eixos(ax,
        'PAIS — Programa Amazônia Integrada e Sustentável',
        '9 Infovias | Corredor Subfluvial Amazônico | Dados: PERT/MinCom Mai/2024',
    )
    _add_curve_disclaimer(ax)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor=fig.get_facecolor())
    plt.close()
    print(f"Mapa de infovias salvo em '{output_path}'")


# ---------------------------------------------------------------------------
# Plot 2 — Mapa de gaps prioritários (curvas bezier sobre rede existente)
# ---------------------------------------------------------------------------



# ---------------------------------------------------------------------------
# Plot 2.5 — Comparação direta "Atual vs. Atual+Sugerido" (Sprint 3.1)
# ---------------------------------------------------------------------------

COR_VIABILIDADE = {
    'VIÁVEL':         '#22c55e',
    'INTERMEDIÁRIO':  '#eab308',
    'DIFÍCIL':        '#f97316',
    'INVIÁVEL':       '#ef4444',
}

# Sprint 7 — cores dos tipos de spur (hub-and-spoke)
COR_SPUR = {
    'fluvial':   '#22d3ee',  # ciano: extensão pelo rio
    'terrestre': '#f97316',  # laranja: ramal terrestre curto
}


def plot_propostas_expansao(
    G: nx.Graph,
    df_propostas,
    output_path: str,
    river_path_fn=None,
    pais_coords: dict = None,
    snap_pais_fn=None,
    G_rivers=None,
    top_per_infovia: int = 5,   # mantido para compatibilidade, não usado
):
    """
    Sprint 6 (revisado em 2 iterações):

    Layout em 3 colunas (mapas mais respiráveis):
      ┌──────────────────┬──────────────────┬─────────────┐
      │  REDE PAIS ATUAL │  REDE + PROPOSTAS │  PAINEL DE  │
      │  (cores infovia, │  (75 candidatas:  │  ESTATÍSTI- │
      │  thalweg real)   │  preenchim=inf,   │  CAS+NOMES  │
      │                  │  borda=viab.)     │             │
      └──────────────────┴──────────────────┴─────────────┘

    Mudanças vs. versão anterior:
      - 3 colunas: mapas não competem mais com caixas grandes de texto
      - "Base de dados" + "Top viáveis" agora num painel lateral dedicado
      - Mapas mais largos, marcadores ficam visíveis sem sobreposição
    """
    if df_propostas is None or len(df_propostas) == 0:
        print('  ⚠ Sem propostas para plotar (df_propostas vazio)')
        return

    # ----- layout: 3 colunas com larguras 6:6:3 -----
    fig = plt.figure(figsize=(36, 14))
    fig.patch.set_facecolor('#0d1f14')
    gs = fig.add_gridspec(1, 3, width_ratios=[6, 6, 2.2],
                          wspace=0.15)
    ax_atual = fig.add_subplot(gs[0, 0])
    ax_sug   = fig.add_subplot(gs[0, 1])
    ax_info  = fig.add_subplot(gs[0, 2])
    for ax in (ax_atual, ax_sug):
        ax.set_facecolor('#1a3a2a')
    ax_info.set_facecolor('#0d1f14')
    ax_info.axis('off')

    # =====================================================================
    # PAINEL 1 (ESQUERDA) — REDE PAIS ATUAL
    # =====================================================================
    pos_atual = _draw_base_network(G, ax_atual, alpha_edges=0.95,
                                   river_path_fn=river_path_fn)
    _estilo_eixos(ax_atual,
        'Rede PAIS Atual — cabos seguindo o thalweg real dos rios',
        f'{G.number_of_nodes()} localidades · {G.number_of_edges()} trechos · 9 infovias',
    )

    infovias_no_grafo = sorted({d.get('infovia') for _, _, d in G.edges(data=True)
                                 if d.get('infovia') in COR_INFOVIA})
    leg_inf_atual = [
        mlines.Line2D([], [], color=COR_INFOVIA[inf], linewidth=2.8,
                      label=inf.replace('_', ' '))
        for inf in infovias_no_grafo
    ]
    ax_atual.legend(handles=leg_inf_atual, loc='lower left', fontsize=8,
                    framealpha=0.90, facecolor='#0a150e', labelcolor='white',
                    title='Infovias PAIS (cores PERT)', title_fontsize=9,
                    ncol=2)

    # =====================================================================
    # PAINEL 2 (CENTRO) — TODAS AS 75 PROPOSTAS
    # =====================================================================
    pos_sug = _draw_base_network_neutral(G, ax_sug, alpha_edges=0.50)

    df_top = df_propostas.copy()
    n_viaveis = (df_top['Viabilidade'] == 'VIÁVEL').sum()
    n_interm  = (df_top['Viabilidade'] == 'INTERMEDIÁRIO').sum()
    n_dif     = (df_top['Viabilidade'] == 'DIFÍCIL').sum()
    n_inv     = (df_top['Viabilidade'] == 'INVIÁVEL').sum()

    for _, row in df_top.iterrows():
        nome   = row['Cidade_Candidata']
        origem = row['Cidade_PAIS_Origem']
        lat_c, lon_c = row['Lat'], row['Lon']
        viab     = row['Viabilidade']
        infovia  = row['Infovia_Atendente']
        cor_via  = COR_INFOVIA.get(infovia, '#ffb84d')
        cor_borda = COR_VIABILIDADE.get(viab, '#cccccc')

        # rota tracejada (cor da infovia) — só para VIÁVEL e INTERMEDIÁRIO
        caminho = None
        if viab in ('VIÁVEL', 'INTERMEDIÁRIO') and river_path_fn and pais_coords and origem in pais_coords:
            caminho = _path_from_pais_to_candidata(
                G_rivers, snap_pais_fn, pais_coords, origem, nome, lat_c, lon_c,
            )
        if caminho is None and origem in pos_sug and viab in ('VIÁVEL', 'INTERMEDIÁRIO'):
            caminho = [(pos_sug[origem][0], pos_sug[origem][1]), (lon_c, lat_c)]
        if caminho and len(caminho) >= 2:
            xs = [c[0] for c in caminho]
            ys = [c[1] for c in caminho]
            ax_sug.plot(xs, ys, color=cor_via, linewidth=1.4,
                        alpha=0.75 if viab == 'VIÁVEL' else 0.40,
                        linestyle='--', zorder=5)

        # marcador: preenchimento = infovia | borda = viabilidade
        pop_c = max(row.get('Populacao', 1000), 100)
        radius = 40 + min(95, np.log10(pop_c) * 32)
        ax_sug.scatter([lon_c], [lat_c], s=radius,
                       c=cor_via, edgecolors=cor_borda, linewidths=2.4,
                       zorder=7, alpha=0.93)

    _estilo_eixos(ax_sug,
        'Propostas de Expansão da IA — 75 candidatas',
        'Preenchimento = INFOVIA atendente · Borda = viabilidade (dist. ao rio)',
    )

    # legendas COMPACTAS dentro do painel 2 — focando viabilidade no canto inferior
    leg_viab = [
        mpatches.Patch(facecolor='#777777', edgecolor=COR_VIABILIDADE['VIÁVEL'],
                       linewidth=2.5, label=f'VIÁVEL (<5 km)  ·  {n_viaveis}'),
        mpatches.Patch(facecolor='#777777', edgecolor=COR_VIABILIDADE['INTERMEDIÁRIO'],
                       linewidth=2.5, label=f'INTERMEDIÁRIO (5–30)  ·  {n_interm}'),
        mpatches.Patch(facecolor='#777777', edgecolor=COR_VIABILIDADE['DIFÍCIL'],
                       linewidth=2.5, label=f'DIFÍCIL (30–80)  ·  {n_dif}'),
        mpatches.Patch(facecolor='#777777', edgecolor=COR_VIABILIDADE['INVIÁVEL'],
                       linewidth=2.5, label=f'INVIÁVEL (>80)  ·  {n_inv}'),
    ]
    ax_sug.legend(handles=leg_viab, loc='lower left', fontsize=8,
                  framealpha=0.92, facecolor='#0a150e', labelcolor='white',
                  title='Borda: viabilidade fluvial', title_fontsize=9)

    # =====================================================================
    # PAINEL 3 (DIREITA) — BASE DE DADOS + NOMES (tudo texto)
    # =====================================================================
    n_ne  = (df_top['Fonte'] == 'NaturalEarth').sum()
    n_gn  = (df_top['Fonte'] == 'GeoNames').sum()
    n_pan = (df_top['Pais'] != 'Brazil').sum()

    km_oper = sum(d.get('extensao_km', 0) for _, _, d in G.edges(data=True) if d.get('status') == 'operacional')
    km_impl = sum(d.get('extensao_km', 0) for _, _, d in G.edges(data=True) if d.get('status') == 'implementacao')
    km_plan = sum(d.get('extensao_km', 0) for _, _, d in G.edges(data=True) if d.get('status') == 'planejamento')
    pop_pais = sum(d['populacao_atendida'] for _, d in G.nodes(data=True))

    # top 8 viáveis com nomes
    top_viaveis = df_top[df_top['Viabilidade'] == 'VIÁVEL'].nlargest(8, 'Score_Expansao')
    linhas_v = []
    for _, r in top_viaveis.iterrows():
        nome_cand = (r['Cidade_Candidata'][:20] + '…') if len(r['Cidade_Candidata']) > 21 else r['Cidade_Candidata']
        uf = str(r['UF'])[:6] if pd.notna(r['UF']) else ''
        pop_str = f"{int(r['Populacao']):>7,}"
        linhas_v.append(f"  {nome_cand:<21} {uf:<5}")
        linhas_v.append(f"     {pop_str} hab  ←  {r['Cidade_PAIS_Origem'][:20]}")
        linhas_v.append(f"     {r['Infovia_Atendente']}  ·  snap {r['Snap_Rio_km']:.1f} km")
        linhas_v.append('')

    # quantas candidatas por infovia
    contagem_inf = df_top['Infovia_Atendente'].value_counts()
    linhas_inf = []
    for inf in sorted(contagem_inf.index):
        n = contagem_inf[inf]
        bar = '█' * min(n, 22)
        linhas_inf.append(f"  {inf.replace('_', ' '):<14} {n:>2}  {bar}")

    texto = (
        f"REDE PAIS — INFRAESTRUTURA ATUAL\n"
        f"────────────────────────────────────\n"
        f"  Localidades:    {G.number_of_nodes():>6}\n"
        f"  Trechos:        {G.number_of_edges():>6}\n"
        f"  Operacional:    {km_oper:>5,} km\n"
        f"  Implementação:  {km_impl:>5,} km\n"
        f"  Planejamento:   {km_plan:>5,} km\n"
        f"  Pop. atendida:  {pop_pais:>5,} mil hab\n"
        f"\n"
        f"BASE DE DADOS DAS CANDIDATAS\n"
        f"────────────────────────────────────\n"
        f"  Natural Earth (≥25k):    {n_ne:>3}\n"
        f"  GeoNames Br  (≥5k):      {n_gn:>3}\n"
        f"  Pan-Amazônia (intern.):  {n_pan:>3}\n"
        f"  ────────────────────────\n"
        f"  TOTAL DE PROPOSTAS:      {len(df_top):>3}\n"
        f"\n"
        f"DISTRIBUIÇÃO POR VIABILIDADE\n"
        f"────────────────────────────────────\n"
        f"  VIÁVEL  (<5 km):         {n_viaveis:>3}\n"
        f"  INTERMEDIÁRIO (5–30):    {n_interm:>3}\n"
        f"  DIFÍCIL (30–80):         {n_dif:>3}\n"
        f"  INVIÁVEL (>80):          {n_inv:>3}\n"
        f"\n"
        f"DISTRIBUIÇÃO POR INFOVIA\n"
        f"────────────────────────────────────\n"
        + '\n'.join(linhas_inf) + '\n'
        f"\n"
        f"TOP 8 ROTAS VIÁVEIS\n"
        f"────────────────────────────────────\n"
        + '\n'.join(linhas_v)
    )

    ax_info.text(0.02, 0.99, texto, transform=ax_info.transAxes,
                 fontsize=8.2, color='white', va='top', ha='left',
                 family='monospace',
                 bbox=dict(boxstyle='round,pad=0.7', facecolor='#0a150e',
                           edgecolor='#1e7a5a', linewidth=1.2, alpha=0.96))

    plt.savefig(output_path, dpi=150, bbox_inches='tight',
                facecolor=fig.get_facecolor())
    plt.close()
    print(f"Mapa atual-vs-propostas salvo em '{output_path}'")


def _path_from_pais_to_candidata(G_rivers, snap_pais_fn, pais_coords,
                                  origem, cand_nome, cand_lat, cand_lon):
    """Helper para traçar caminho fluvial entre uma cidade PAIS e uma candidata."""
    if G_rivers is None or snap_pais_fn is None:
        return None
    try:
        from data.rivers import snap_pais_to_rivers, fluvial_path_pais_pair
        pais_coords_ext = dict(pais_coords)
        pais_coords_ext[cand_nome] = (cand_lat, cand_lon)
        cand_snap = snap_pais_to_rivers(G_rivers, {cand_nome: (cand_lat, cand_lon)},
                                         max_snap_km=300)
        snap_ext = dict(snap_pais_fn)
        snap_ext.update(cand_snap)
        return fluvial_path_pais_pair(G_rivers, snap_ext, pais_coords_ext,
                                       origem, cand_nome)
    except Exception:
        return None




# ---------------------------------------------------------------------------
# Plot 3 — Sub-regiões Louvain e pontes críticas
# ---------------------------------------------------------------------------

def plot_comunidades_descobertas(
    G: nx.Graph,
    df_propostas,
    output_path: str,
    river_path_fn=None,
):
    """
    Sprint 6 (revisado): mostra comunidades NÃO COBERTAS pelo PAIS
    sobre o mapa, com:
      - Rede PAIS atual COLORIDA por infovia (segue thalweg real)
      - Marcadores das candidatas: preenchimento = infovia atendente,
        borda = viabilidade (snap ao rio)
      - Caixa "Base de Dados" com totais por fonte
      - Caixa "Top viáveis com nomes" para a banca poder rastrear os exemplos
    """
    if df_propostas is None or len(df_propostas) == 0:
        print('  ⚠ Sem propostas para plotar')
        return

    fig, ax = plt.subplots(figsize=(26, 14))
    ax.set_facecolor('#1a3a2a')
    fig.patch.set_facecolor('#0d1f14')

    # rede PAIS atual COM CORES DAS INFOVIAS (não cinza)
    pos = _draw_base_network(G, ax, alpha_edges=0.92,
                             river_path_fn=river_path_fn)

    # candidatas
    contagem  = {k: 0 for k in COR_VIABILIDADE}
    pop_total = {k: 0 for k in COR_VIABILIDADE}
    n_por_inf = {}

    for _, row in df_propostas.iterrows():
        viab = row['Viabilidade']
        if viab not in COR_VIABILIDADE:
            continue
        contagem[viab]  += 1
        pop_total[viab] += row.get('Populacao', 0)
        infovia = row['Infovia_Atendente']
        n_por_inf[infovia] = n_por_inf.get(infovia, 0) + 1

        cor_via   = COR_INFOVIA.get(infovia, '#ffb84d')
        cor_borda = COR_VIABILIDADE[viab]

        pop = max(row.get('Populacao', 1000), 100)
        radius = 30 + min(85, np.log10(pop) * 25)
        ax.scatter([row['Lon']], [row['Lat']], s=radius,
                   c=cor_via,
                   edgecolors=cor_borda,
                   linewidths=2.0,
                   zorder=6, alpha=0.88)

    # ----- LEGENDA 1: INFOVIAS (mesmas cores do mapa principal) -----
    infovias_no_grafo = sorted({d.get('infovia') for _, _, d in G.edges(data=True)
                                 if d.get('infovia') in COR_INFOVIA})
    leg_inf = []
    for inf in infovias_no_grafo:
        n_cand = n_por_inf.get(inf, 0)
        leg_inf.append(mpatches.Patch(
            color=COR_INFOVIA[inf],
            label=f"{inf.replace('_', ' ')}  ·  {n_cand} candidatas"
        ))
    if 'PAN_AMAZONIA' in n_por_inf:
        leg_inf.append(mpatches.Patch(
            color='#ffb84d',
            label=f"PAN-AMAZÔNIA  ·  {n_por_inf['PAN_AMAZONIA']} candidatas"
        ))

    # ----- LEGENDA 2: VIABILIDADE (borda) -----
    leg_viab = [
        mpatches.Patch(facecolor='none', edgecolor=COR_VIABILIDADE['VIÁVEL'],
                       linewidth=2.5,
                       label=f"VIÁVEL  (< 5 km)         {contagem['VIÁVEL']} comunidades  ·  {pop_total['VIÁVEL']/1e6:.2f}M hab."),
        mpatches.Patch(facecolor='none', edgecolor=COR_VIABILIDADE['INTERMEDIÁRIO'],
                       linewidth=2.5,
                       label=f"INTERMEDIÁRIO (5–30 km)  {contagem['INTERMEDIÁRIO']} comunidades  ·  {pop_total['INTERMEDIÁRIO']/1e6:.2f}M hab."),
        mpatches.Patch(facecolor='none', edgecolor=COR_VIABILIDADE['DIFÍCIL'],
                       linewidth=2.5,
                       label=f"DIFÍCIL (30–80 km)       {contagem['DIFÍCIL']} comunidades  ·  {pop_total['DIFÍCIL']/1e6:.2f}M hab."),
        mpatches.Patch(facecolor='none', edgecolor=COR_VIABILIDADE['INVIÁVEL'],
                       linewidth=2.5,
                       label=f"INVIÁVEL (> 80 km)       {contagem['INVIÁVEL']} comunidades  ·  {pop_total['INVIÁVEL']/1e6:.2f}M hab."),
    ]

    l1 = ax.legend(handles=leg_inf, loc='lower left', fontsize=8,
                   framealpha=0.92, facecolor='#0a150e', labelcolor='white',
                   title='PREENCHIMENTO: Infovia atendente (mesmas cores da PERT)',
                   title_fontsize=9, ncol=2)
    ax.legend(handles=leg_viab, loc='lower right', fontsize=8,
              framealpha=0.92, facecolor='#0a150e', labelcolor='white',
              title='BORDA: Viabilidade fluvial (distância ao rio)',
              title_fontsize=9)
    ax.add_artist(l1)

    # ----- CAIXA: BASE DE DADOS + TOP VIÁVEIS COM NOMES -----
    n_ne  = (df_propostas['Fonte'] == 'NaturalEarth').sum()
    n_gn  = (df_propostas['Fonte'] == 'GeoNames').sum()
    n_pan = (df_propostas['Pais'] != 'Brazil').sum()

    top_viaveis = df_propostas[df_propostas['Viabilidade'] == 'VIÁVEL'] \
        .nlargest(8, 'Score_Expansao')

    linhas_exemplos = []
    for _, r in top_viaveis.iterrows():
        nome_cand = (r['Cidade_Candidata'][:18] + '…') if len(r['Cidade_Candidata']) > 19 else r['Cidade_Candidata']
        uf = str(r['UF'])[:6] if pd.notna(r['UF']) else ''
        pop_str = f"{int(r['Populacao']):>7,}"
        linhas_exemplos.append(f"  {nome_cand:<19} {uf:<5} {pop_str} hab")
        linhas_exemplos.append(f"     ←→ {r['Cidade_PAIS_Origem'][:24]}  ({r['Infovia_Atendente']})")

    total_n = sum(contagem.values())
    total_pop = sum(pop_total.values())

    txt = (
        f"BASE DE DADOS DAS CANDIDATAS\n"
        f"───────────────────────────────────────────\n"
        f"Natural Earth (≥ 25k hab):        {n_ne:>3} cidades\n"
        f"GeoNames Brasil (≥ 5k hab):       {n_gn:>3} povoações\n"
        f"Pan-Amazônia (internacional):     {n_pan:>3} cidades\n"
        f"───────────────────────────────────────────\n"
        f"Total não atendido pelo PAIS:     {total_n:>3} pontos\n"
        f"Pop. total não atendida:    {total_pop/1e6:>6.2f} M hab.\n"
        f"\n"
        f"TOP 8 ROTAS VIÁVEIS (snap < 5 km do rio)\n"
        f"───────────────────────────────────────────\n"
        + '\n'.join(linhas_exemplos)
    )
    ax.text(0.99, 0.99, txt, transform=ax.transAxes, fontsize=8,
            color='white', va='top', ha='right', family='monospace',
            bbox=dict(boxstyle='round,pad=0.6', facecolor='#0a150e', alpha=0.94))

    _estilo_eixos(ax,
        'Comunidades NÃO atendidas pelo PAIS — fontes: Natural Earth + GeoNames',
        'Cabos seguem thalweg real · Preenchimento = infovia atendente · Borda = viabilidade',
    )
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight',
                facecolor=fig.get_facecolor())
    plt.close()
    print(f"Mapa de comunidades não cobertas salvo em '{output_path}'")


def plot_communities(G: nx.Graph, partition: dict, pontes: list,
                     output_path: str, river_path_fn=None):
    """
    Sprint 6 (revisado): visualização puramente DESCRITIVA das sub-regiões
    Louvain do grafo PAIS.

    Mudanças vs. versão anterior:
      - REMOVIDO: pontes "críticas" desenhadas em linhas retas vermelhas —
        eram artefato do conceito GAE (vulnerabilidade topológica), e
        confundiam com os gaps obsoletos.
      - ADICIONADO: cabos PAIS seguem THALWEG REAL dos rios (river_path_fn),
        em cinza médio para não competir com as cores das comunidades.
      - PRESERVADO: agrupamento Louvain das localidades por cor.
      - PRESERVADO: hubs com label.
    """
    pos     = _pos(G)
    num_com = len(set(partition.values()))
    cmap    = cm.get_cmap('tab10', num_com)

    fig, ax = plt.subplots(figsize=(26, 14))
    ax.set_facecolor('#1a3a2a')
    fig.patch.set_facecolor('#0d1f14')

    # basemap geográfico atrás de tudo
    _draw_geographic_basemap(ax, bbox=_bbox_from_graph(G))

    # ----- arestas seguindo o thalweg real dos rios (cinza neutro) -----
    for u, v, d in G.edges(data=True):
        if u not in pos or v not in pos:
            continue
        status = d.get('status')
        cor_aresta = COR_REDE_NEUTRA.get(status, '#909090')
        estilo, larg = ESTILO_STATUS.get(status, ('solid', 1.5))
        larg = larg * 0.85  # leve atenuação

        caminho = river_path_fn(u, v) if river_path_fn else None
        if caminho and len(caminho) >= 2:
            xs = [c[0] for c in caminho]
            ys = [c[1] for c in caminho]
            ax.plot(xs, ys, color=cor_aresta, linewidth=larg,
                    linestyle=estilo, alpha=0.55, zorder=2,
                    solid_capstyle='round')
        else:
            # fallback: Bezier
            curve = _river_curve(pos[u], pos[v], curvature=0.06,
                                 sign=_curve_sign(u, v))
            ax.plot(curve[0], curve[1], color=cor_aresta, linewidth=larg,
                    linestyle=estilo, alpha=0.55, zorder=2,
                    solid_capstyle='round')

    # ----- nós coloridos POR COMUNIDADE -----
    cap_max = max(d['capacidade_gbps'] for _, d in G.nodes(data=True))
    for cid in sorted(set(partition.values())):
        membros  = [n for n, c in partition.items() if c == cid]
        pop_c    = sum(G.nodes[n]['populacao_atendida'] for n in membros)
        tamanhos = [max(70, G.nodes[n]['capacidade_gbps'] / cap_max * 800)
                    for n in membros]
        infs = sorted({G.nodes[n].get('infovia') for n in membros
                       if G.nodes[n].get('infovia')})
        coll = nx.draw_networkx_nodes(
            G, pos, nodelist=membros,
            node_color=[cmap(cid)] * len(membros),
            node_size=tamanhos, ax=ax, alpha=0.92,
            edgecolors='white', linewidths=1.0,
            label=f'Sub-região {cid}  ·  {len(membros)} loc  ·  {pop_c:,} mil hab  ·  {", ".join(i.replace("INF_","") for i in infs)}',
        )
        coll.set_zorder(4)

    # ----- labels só nos hubs -----
    hubs = {n: n for n, d in G.nodes(data=True) if d['tipo'] == 'Hub_Regional'}
    labels = nx.draw_networkx_labels(G, pos, labels=hubs, font_size=8,
                                     font_color='white', font_weight='bold', ax=ax)
    for txt in labels.values():
        txt.set_zorder(6)
        # halo escuro para legibilidade
        txt.set_bbox(dict(boxstyle='round,pad=0.15', facecolor='#0a150e',
                          alpha=0.65, edgecolor='none'))

    # ----- LEGENDA 1: comunidades Louvain (lower left) -----
    leg_comunidades = ax.legend(
        loc='lower left', fontsize=7.5, framealpha=0.92,
        facecolor='#0a150e', labelcolor='white',
        title=f'{num_com} sub-regiões detectadas (Louvain)',
        title_fontsize=9,
    )
    ax.add_artist(leg_comunidades)   # preserva antes de criar a 2ª

    # ----- LEGENDA 2: status dos trechos (lower center) -----
    leg_status = [
        mlines.Line2D([], [], color=COR_REDE_NEUTRA['operacional'],
                      linewidth=3.0, linestyle='solid',
                      label='Trecho operacional (thalweg real)'),
        mlines.Line2D([], [], color=COR_REDE_NEUTRA['implementacao'],
                      linewidth=2.0, linestyle='dashed',
                      label='Trecho em implementação'),
        mlines.Line2D([], [], color=COR_REDE_NEUTRA['planejamento'],
                      linewidth=1.5, linestyle='dotted',
                      label='Trecho em planejamento'),
    ]
    ax.legend(handles=leg_status, loc='lower center', fontsize=8,
              framealpha=0.92, facecolor='#0a150e', labelcolor='white',
              title='Status dos trechos (cinza neutro)', title_fontsize=9)

    # ----- texto explicativo -----
    exp_txt = (
        "ANÁLISE DESCRITIVA — LOUVAIN\n"
        "─────────────────────────────────\n"
        "O algoritmo Louvain agrupa\n"
        "localidades com mais conexões\n"
        "entre si do que com o resto.\n\n"
        "Cores = sub-regiões topológicas.\n"
        "Cabos seguem o thalweg real dos\n"
        "rios (não linha reta).\n\n"
        f"Sub-regiões detectadas:  {num_com}\n"
        f"Trechos totais:          {G.number_of_edges()}\n"
        f"Localidades:             {G.number_of_nodes()}"
    )
    ax.text(0.99, 0.99, exp_txt, transform=ax.transAxes, fontsize=8.5,
            color='#dddddd', va='top', ha='right', family='monospace',
            bbox=dict(boxstyle='round,pad=0.6', facecolor='#0a150e', alpha=0.92))

    _estilo_eixos(ax,
        f'PAIS — Sub-regiões do Corredor Amazônico  ({num_com} comunidades Louvain)',
        'Análise descritiva · Cabos seguindo thalweg real dos rios',
    )
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight',
                facecolor=fig.get_facecolor())
    plt.close()
    print(f"Mapa de comunidades salvo em '{output_path}'")


# ---------------------------------------------------------------------------
# Plot 5 — Topologia hub-and-spoke (Sprint 7 — rev. 3: árvore de conexões)
# ---------------------------------------------------------------------------

# Cores POR PAPEL na árvore (este mapa foca a estrutura, não as infovias)
COR_PAPEL_HS = {
    'direto':   '#8fa89a',   # cinza-esverdeado: ligado direto ao rio, sem filhos
    'gateway':  '#22d3ee',   # ciano: próxima do rio que dá entrada a uma cadeia
    'hub':      '#fbbf24',   # dourado: distante com filhos (hub local)
    'terminal': '#f97316',   # laranja: ponta de cadeia (liga a outro nó)
}


def plot_hub_spoke(
    G: nx.Graph,
    df_propostas,
    output_path: str,
    river_path_fn=None,
):
    """
    Sprint 7 rev. 3: mapa da árvore de conexões hub-and-spoke.

    Estrutura representada (Prim enraizado no rio — 100% conectadas):
      - DIRETO: ligado ao rio pelo próprio snap, sem filhos — ponto cinza.
      - GATEWAY: próxima do rio com cadeia pendurada — ponto ciano.
      - HUB: distante com filhos — ponto dourado com rótulo "nome (+n)".
      - TERMINAL: ponta de cadeia — ponto laranja.
      - Ligações nó→nó: laranja sólida (entre distantes) ou ciano
        tracejada (quando o pai é um gateway — trecho de entrada no rio).
      - Ligações ao RIO (snap próprio) não são desenhadas (implícitas).

    Marcadores pequenos de propósito: o foco do mapa são os CAMINHOS.
    """
    if df_propostas is None or len(df_propostas) == 0:
        print('  ⚠ Sem propostas para plotar hub-and-spoke')
        return
    if 'Tipo_No' not in df_propostas.columns:
        print('  ⚠ df_propostas sem coluna Tipo_No — rode cluster_hub_spoke antes')
        return

    fig, ax = plt.subplots(figsize=(26, 14))
    ax.set_facecolor('#1a3a2a')
    fig.patch.set_facecolor('#0d1f14')

    # rede PAIS atual (contexto, levemente atenuada)
    _draw_base_network(G, ax, alpha_edges=0.70, river_path_fn=river_path_fn)

    coords = {r['Cidade_Candidata']: (float(r['Lon']), float(r['Lat']))
              for _, r in df_propostas.iterrows()}
    papel  = {r['Cidade_Candidata']: r['Tipo_No']
              for _, r in df_propostas.iterrows()}

    # ---- 1. Ligações nó→nó (embaixo dos pontos) ----
    links_df = df_propostas[df_propostas['Parent'] != 'RIO']
    for _, row in links_df.iterrows():
        pai = row['Parent']
        if pai not in coords:
            continue
        px, py = coords[pai]
        cx, cy = coords[row['Cidade_Candidata']]
        if papel.get(pai) == 'gateway':
            cor, estilo = COR_PAPEL_HS['gateway'], '--'
        else:
            cor, estilo = COR_PAPEL_HS['terminal'], '-'
        ax.plot([cx, px], [cy, py], color=cor, linewidth=1.5,
                linestyle=estilo, alpha=0.90, zorder=5,
                solid_capstyle='round')

    # ---- 2. Pontos (pequenos, codificados por papel) ----
    estilo_pontos = {
        'direto':   dict(s=16, edgecolors='none',  lw=0.0, alpha=0.85, z=7),
        'terminal': dict(s=22, edgecolors='none',  lw=0.0, alpha=0.95, z=8),
        'gateway':  dict(s=42, edgecolors='white', lw=0.9, alpha=0.95, z=8),
        'hub':      dict(s=64, edgecolors='white', lw=1.2, alpha=0.98, z=9),
    }
    for tipo, st_p in estilo_pontos.items():
        sub = df_propostas[df_propostas['Tipo_No'] == tipo]
        if len(sub) == 0:
            continue
        ax.scatter(sub['Lon'].astype(float), sub['Lat'].astype(float),
                   s=st_p['s'], c=COR_PAPEL_HS[tipo],
                   edgecolors=st_p['edgecolors'], linewidths=st_p['lw'],
                   alpha=st_p['alpha'], zorder=st_p['z'])

    # rótulos: hubs e gateways (com nº de filhos diretos)
    for _, row in df_propostas[df_propostas['Tipo_No']
                                .isin(['hub', 'gateway'])].iterrows():
        nome = row['Cidade_Candidata']
        ax.annotate(f"{nome[:16]} (+{int(row['N_Filhos'])})",
                    coords[nome],
                    xytext=(7, 6), textcoords='offset points',
                    fontsize=7, color='white', fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.2',
                              facecolor='#0a150e', alpha=0.80,
                              edgecolor='none'),
                    zorder=10)

    # ---- 3. Legenda ----
    leg_topologia = [
        mlines.Line2D([], [], marker='o', linestyle='', markersize=5,
                      markerfacecolor=COR_PAPEL_HS['direto'],
                      markeredgecolor='none',
                      label='Direto — ligado ao rio pelo próprio acesso'),
        mlines.Line2D([], [], marker='o', linestyle='', markersize=7,
                      markerfacecolor=COR_PAPEL_HS['gateway'],
                      markeredgecolor='white', markeredgewidth=0.8,
                      label='Gateway — próxima do rio com cadeia pendurada'),
        mlines.Line2D([], [], marker='o', linestyle='', markersize=9,
                      markerfacecolor=COR_PAPEL_HS['hub'],
                      markeredgecolor='white', markeredgewidth=1.0,
                      label='Hub — distante que concentra vizinhas'),
        mlines.Line2D([], [], marker='o', linestyle='', markersize=6,
                      markerfacecolor=COR_PAPEL_HS['terminal'],
                      markeredgecolor='none',
                      label='Terminal — ponta da cadeia'),
        mlines.Line2D([], [], color=COR_PAPEL_HS['terminal'], linewidth=1.8,
                      linestyle='-',
                      label='Ligação nó→nó (sempre o vizinho mais próximo)'),
        mlines.Line2D([], [], color=COR_PAPEL_HS['gateway'], linewidth=1.8,
                      linestyle='--',
                      label='Entrada no rio via gateway'),
    ]
    ax.legend(handles=leg_topologia, loc='lower left', fontsize=8.5,
              framealpha=0.92, facecolor='#0a150e', labelcolor='white',
              title='Árvore de conexões (rev. 3)', title_fontsize=9.5)

    # ---- 4. Caixa de estatísticas ----
    vc = df_propostas['Tipo_No'].value_counts()
    liga_rio = df_propostas['Parent'] == 'RIO'
    km_links = df_propostas.loc[~liga_rio, 'Dist_Conexao_km'].sum()
    km_rio   = df_propostas.loc[liga_rio, 'Dist_Conexao_km'].sum()
    prof_max = int(df_propostas['Profundidade'].max())

    # descendentes totais por nó (para "maiores árvores")
    children = {}
    for _, r in links_df.iterrows():
        children.setdefault(r['Parent'], []).append(r['Cidade_Candidata'])

    def _desc(nome, memo={}):
        if nome in memo:
            return memo[nome]
        total = sum(1 + _desc(c, memo) for c in children.get(nome, []))
        memo[nome] = total
        return total

    raizes = df_propostas[liga_rio & (df_propostas['N_Filhos'] > 0)]
    arvores = sorted(
        ((r['Cidade_Candidata'], _desc(r['Cidade_Candidata']))
         for _, r in raizes.iterrows()),
        key=lambda x: -x[1],
    )

    linhas_arv = []
    for nome, nd in arvores[:8]:
        pap = papel.get(nome, '?')
        linhas_arv.append(f"  {nome[:22]:<22} ({pap[:7]})  +{nd}")
    if not linhas_arv:
        linhas_arv = ['  (nenhuma árvore com ≥ 2 nós)']

    txt = (
        f"ÁRVORE DE CONEXÕES (rev. 3)\n"
        f"──────────────────────────────────────\n"
        f"Candidatas conectadas:    {len(df_propostas):>3}  (100%)\n"
        f"  Diretos (rio):          {vc.get('direto', 0):>3}\n"
        f"  Gateways:               {vc.get('gateway', 0):>3}\n"
        f"  Hubs:                   {vc.get('hub', 0):>3}\n"
        f"  Terminais:              {vc.get('terminal', 0):>3}\n"
        f"\n"
        f"Grupos (árvores ≥ 2 nós):  {len(arvores):>3}\n"
        f"Profundidade máxima:       {prof_max:>3} níveis\n"
        f"Ligações nó→nó:       {km_links:>8.1f} km\n"
        f"Acessos diretos rio:  {km_rio:>8.1f} km\n"
        f"\n"
        f"MAIORES ÁRVORES (raiz · descendentes)\n"
        f"──────────────────────────────────────\n"
        + '\n'.join(linhas_arv)
    )
    ax.text(0.99, 0.99, txt, transform=ax.transAxes, fontsize=8.5,
            color='white', va='top', ha='right', family='monospace',
            bbox=dict(boxstyle='round,pad=0.6', facecolor='#0a150e',
                      edgecolor='#1e7a5a', linewidth=1.2, alpha=0.95))

    _estilo_eixos(ax,
        'Árvore de conexões hub-and-spoke das propostas de expansão (rev. 3)',
        'Cada nó liga ao vizinho mais próximo já conectado ou ao rio, o que for menor · 100% conectadas',
    )
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight',
                facecolor=fig.get_facecolor())
    plt.close()
    print(f"Mapa hub-and-spoke salvo em '{output_path}'")
