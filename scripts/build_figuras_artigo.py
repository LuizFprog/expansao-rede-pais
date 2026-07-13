"""
Gera versões LIMPAS das figuras + tabelas em imagem, próprias para o artigo.

Diferença para as figuras do dashboard/slides: aqui as caixas de texto
embutidas (estatísticas, listas de nomes) são REMOVIDAS. Só o mapa e a
legenda ficam na imagem; os números vão para tabelas separadas (também
geradas aqui como PNG, para colar no Google Docs).

Saída: outputs/artigo/
Uso:   python scripts/build_figuras_artigo.py
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.lines as mlines
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle

import config
from data.nodes import nos_pais
from data.edges import arestas_pais
from data.rivers import build_river_graph, snap_pais_to_rivers, fluvial_path_pais_pair
from graph.builder import build_graph
from visualization.maps import (
    _draw_base_network, _draw_base_network_neutral, _estilo_eixos,
    COR_INFOVIA, COR_VIABILIDADE, COR_PAPEL_HS,
)

OUT = Path(config.OUTPUT_DIR) / "artigo"
OUT.mkdir(parents=True, exist_ok=True)


# ===========================================================================
# MAPAS LIMPOS (sem caixas de texto)
# ===========================================================================

def fig_rede_atual(G, rpf, path):
    fig, ax = plt.subplots(figsize=(24, 13))
    ax.set_facecolor('#1a3a2a'); fig.patch.set_facecolor('#0d1f14')
    _draw_base_network(G, ax, river_path_fn=rpf)

    infs = sorted({d.get('infovia') for _, _, d in G.edges(data=True)
                   if d.get('infovia') in COR_INFOVIA})
    leg_inf = [mlines.Line2D([], [], color=COR_INFOVIA[i], linewidth=2.8,
                             label=i.replace('_', ' ')) for i in infs]
    ax.legend(handles=leg_inf, loc='lower left', fontsize=9, ncol=2,
              framealpha=0.9, facecolor='#0a150e', labelcolor='white',
              title='Infovias (PERT)', title_fontsize=10)
    _estilo_eixos(ax,
        'Rede atual do PAIS sobre o curso real dos rios',
        'Localidades coloridas por infovia · cabos seguindo o thalweg')
    plt.tight_layout()
    plt.savefig(path, dpi=170, bbox_inches='tight', facecolor=fig.get_facecolor())
    plt.close()
    print(f"  ok  {path.name}")


def fig_comunidades(G, df, rpf, path):
    fig, ax = plt.subplots(figsize=(24, 13))
    ax.set_facecolor('#1a3a2a'); fig.patch.set_facecolor('#0d1f14')
    _draw_base_network(G, ax, alpha_edges=0.9, river_path_fn=rpf)

    n_por_inf = {}
    for _, r in df.iterrows():
        v = r['Viabilidade']
        if v not in COR_VIABILIDADE:
            continue
        inf = r['Infovia_Atendente']
        n_por_inf[inf] = n_por_inf.get(inf, 0) + 1
        pop = max(r.get('Populacao', 1000), 100)
        raio = 30 + min(85, np.log10(pop) * 25)
        ax.scatter([r['Lon']], [r['Lat']], s=raio,
                   c=COR_INFOVIA.get(inf, '#ffb84d'),
                   edgecolors=COR_VIABILIDADE[v], linewidths=2.0,
                   zorder=6, alpha=0.9)

    infs = sorted({d.get('infovia') for _, _, d in G.edges(data=True)
                   if d.get('infovia') in COR_INFOVIA})
    leg_inf = [mpatches.Patch(color=COR_INFOVIA[i], label=i.replace('_', ' '))
               for i in infs]
    leg_viab = [
        mpatches.Patch(facecolor='none', edgecolor=COR_VIABILIDADE['VIÁVEL'],
                       linewidth=2.5, label='Viável (< 5 km)'),
        mpatches.Patch(facecolor='none', edgecolor=COR_VIABILIDADE['INTERMEDIÁRIO'],
                       linewidth=2.5, label='Intermediária (5–30 km)'),
        mpatches.Patch(facecolor='none', edgecolor=COR_VIABILIDADE['DIFÍCIL'],
                       linewidth=2.5, label='Difícil (30–80 km)'),
        mpatches.Patch(facecolor='none', edgecolor=COR_VIABILIDADE['INVIÁVEL'],
                       linewidth=2.5, label='Inviável (> 80 km)'),
    ]
    l1 = ax.legend(handles=leg_inf, loc='lower left', fontsize=8, ncol=2,
                   framealpha=0.9, facecolor='#0a150e', labelcolor='white',
                   title='Preenchimento: infovia', title_fontsize=9)
    ax.legend(handles=leg_viab, loc='lower right', fontsize=8.5,
              framealpha=0.9, facecolor='#0a150e', labelcolor='white',
              title='Borda: viabilidade', title_fontsize=9)
    ax.add_artist(l1)
    _estilo_eixos(ax,
        'Comunidades candidatas à expansão',
        'Preenchimento = infovia atendente · Borda = viabilidade (distância ao rio)')
    plt.tight_layout()
    plt.savefig(path, dpi=170, bbox_inches='tight', facecolor=fig.get_facecolor())
    plt.close()
    print(f"  ok  {path.name}")


def fig_arvore(G, df, rpf, path, G_rivers, cand_snap, pais_snap, pais_coords):
    """Versão limpa do mapa hub-and-spoke para o artigo (sem a caixa de
    estatísticas), idêntica em lógica ao mapa principal."""
    from visualization.maps import plot_hub_spoke
    plot_hub_spoke(G, df, path, river_path_fn=rpf,
                   G_rivers=G_rivers, cand_snap=cand_snap,
                   pais_snap=pais_snap, pais_coords=pais_coords,
                   mostrar_caixa=False)


# ===========================================================================
# TABELAS EM IMAGEM
# ===========================================================================

def _tabela(titulo, headers, rows, path, col_w=None, destaque_ultima=False,
            left_cols=(0,), escala=1.6, fs=11):
    n_rows = len(rows) + 1
    fig_h = 0.55 * n_rows * (escala / 1.6) + 0.9
    fig, ax = plt.subplots(figsize=(9.6, fig_h))
    ax.axis('off'); fig.patch.set_facecolor('white')

    ax.set_title(titulo, fontsize=13, fontweight='bold', color='#0d4a3a',
                 pad=14, loc='left')

    tab = ax.table(cellText=rows, colLabels=headers, cellLoc='center',
                   loc='center', colWidths=col_w)
    tab.auto_set_font_size(False); tab.set_fontsize(fs)
    tab.scale(1, escala)

    for (r, c), cell in tab.get_celld().items():
        cell.set_edgecolor('#cbd5e1')
        if r == 0:  # cabeçalho
            cell.set_facecolor('#0d4a3a'); cell.set_text_props(
                color='white', fontweight='bold')
        else:
            cell.set_facecolor('#ffffff' if r % 2 else '#f0fdf4')
            if destaque_ultima and r == len(rows):
                cell.set_facecolor('#dcfce7')
                cell.set_text_props(fontweight='bold')
        if c in left_cols:
            cell.set_text_props(ha='left')
            cell.PAD = 0.03
    plt.savefig(path, dpi=170, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"  ok  {path.name}")


def tab_viabilidade(df, path):
    ordem = [('Viável', '< 5 km', 'VIÁVEL'),
             ('Intermediária', '5–30 km', 'INTERMEDIÁRIO'),
             ('Difícil', '30–80 km', 'DIFÍCIL'),
             ('Inviável', '> 80 km', 'INVIÁVEL')]
    rows = []
    for nome, faixa, chave in ordem:
        n = int((df['Viabilidade'] == chave).sum())
        rows.append([nome, faixa, str(n)])
    rows.append(['Total', '', str(len(df))])
    _tabela('Tabela 1 — Comunidades candidatas por nível de viabilidade',
            ['Viabilidade', 'Distância ao rio', 'Comunidades'],
            rows, path, col_w=[0.42, 0.34, 0.24], destaque_ultima=True)


def tab_ia(metricas, path):
    rep = metricas['classification_report']
    nomes = {'TOP': 'Alta', 'ALTO': 'Média-alta', 'MEDIO': 'Média', 'BAIXO': 'Baixa'}
    rows = []
    for c in ['TOP', 'ALTO', 'MEDIO', 'BAIXO']:
        rows.append([f'{nomes[c]} ({c})',
                     f"{rep[c]['f1-score']:.2f}",
                     str(int(rep[c]['support']))])
    _tabela('Tabela 2 — Desempenho do classificador por nível de prioridade',
            ['Nível de prioridade', 'F1', 'Comunidades'],
            rows, path, col_w=[0.5, 0.25, 0.25])


def tab_arvore(meta, path):
    hs = meta['hub_spoke']
    n_rio = hs['n_hubs'] + hs['n_diretos']
    rows = [
        ['Hub (concentra vizinhas, liga ao rio)', str(hs['n_hubs'])],
        ['Spoke (liga a um hub)', str(hs['n_terminais'])],
        ['Isolada (sem hub no alcance, liga ao rio)', str(hs['n_diretos'])],
        ['Comunidades que tocam o rio', str(n_rio)],
        ['Total conectado', f"{hs['n_candidatas']} (100%)"],
    ]
    _tabela('Papel das comunidades na topologia hub-and-spoke',
            ['Papel na rede', 'Comunidades'],
            rows, path, col_w=[0.68, 0.32], destaque_ultima=True)


# ===========================================================================
# ANÁLISE DE SENSIBILIDADE DOS PESOS DO SCORE
# ===========================================================================

def fig_sensibilidade(df, path):
    """Varia os pesos do Score de Expansão e mede a estabilidade do ranking
    de prioridade (correlação de Spearman com o ranking original)."""
    from scipy.stats import spearmanr

    pl = np.log1p(df['Populacao'])
    c_pop = (pl - pl.min()) / (pl.max() - pl.min() + 1e-9)
    c_snap = 1 - df['Snap_Rio_km'].clip(0, 100) / 100
    c_dist = 1 - df['Dist_Fluvial_km'].clip(0, 600) / 600

    def score(wp, ws, wd):
        return wp * c_pop + ws * c_snap + wd * c_dist

    base = score(0.45, 0.40, 0.15)
    n_top = int((df['Viabilidade'] == 'VIÁVEL').sum()) or 19
    base_top = set(base.sort_values(ascending=False).head(n_top).index)

    # (rótulo, pesos, moderado?) — dos mais parecidos ao base aos extremos
    cen = [
        ('Proximidade dominante\n(0,20 / 0,70 / 0,10)', (0.20, 0.70, 0.10), True),
        ('Pesos iguais\n(0,33 / 0,33 / 0,33)', (1/3, 1/3, 1/3), True),
        ('População dominante\n(0,70 / 0,20 / 0,10)', (0.70, 0.20, 0.10), True),
        ('Só proximidade ao rio\n(0 / 1 / 0)', (0, 1, 0), False),
        ('Só população\n(1 / 0 / 0)', (1, 0, 0), False),
        ('Só distância fluvial\n(0 / 0 / 1)', (0, 0, 1), False),
    ]
    nomes, rhos, ovs, mod = [], [], [], []
    for nome, (wp, ws, wd), m in cen:
        s = score(wp, ws, wd)
        rho = spearmanr(base, s).correlation
        ov = len(base_top & set(s.sort_values(ascending=False)
                                 .head(n_top).index))
        nomes.append(nome); rhos.append(rho); ovs.append(ov); mod.append(m)

    fig, ax = plt.subplots(figsize=(9.6, 5.2)); fig.patch.set_facecolor('white')
    y = list(range(len(nomes)))[::-1]
    cores = ['#1f6b45' if m else '#a9761a' for m in mod]
    ax.barh(y, rhos, color=cores, edgecolor='white', height=0.66, zorder=3)
    for yi, r, ov in zip(y, rhos, ovs):
        ax.text(r + 0.015, yi, f'{r:.2f}   ({ov}/{n_top} no topo)',
                va='center', fontsize=10, color='#1c2b24')
    ax.axvline(0.8, color='#64748b', linestyle='--', linewidth=1, zorder=2)
    ax.text(0.8, len(nomes) - 0.35, ' concordância alta (0,8)',
            fontsize=8.5, color='#64748b', va='bottom')
    ax.set_yticks(y); ax.set_yticklabels(nomes, fontsize=9.5)
    ax.set_xlim(0, 1.28); ax.set_xlabel(
        'Concordância do ranking com os pesos adotados (correlação de Spearman)',
        fontsize=10.5)
    ax.set_title('Sensibilidade da priorização aos pesos do Score de Expansão',
                 fontsize=13, fontweight='bold', color='#0d4a3a', loc='left',
                 pad=12)
    leg = [mpatches.Patch(color='#1f6b45', label='Variação moderada dos pesos'),
           mpatches.Patch(color='#a9761a', label='Peso concentrado em um fator')]
    ax.legend(handles=leg, loc='lower right', fontsize=9, framealpha=0.9)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    ax.set_axisbelow(True)
    ax.grid(axis='x', color='#e2e8f0', linewidth=0.8)
    plt.tight_layout()
    plt.savefig(path, dpi=170, facecolor='white', bbox_inches='tight')
    plt.close()
    print(f"  ok  {path.name}")


# ===========================================================================
# FLUXOGRAMA DA METODOLOGIA + TABELAS DE MÉTODO
# ===========================================================================

def fig_metodologia(path):
    """Fluxograma do pipeline: fontes de dados -> etapas -> resultados."""
    AZUL_B, AZUL_F = '#2c5f8a', '#e8f1f8'
    VERDE_B, VERDE_F = '#1f6b45', '#e6f2ea'
    AMBAR_B, AMBAR_F = '#a9761a', '#fbf2df'
    CINZA, TXT = '#3a3a3a', '#1c2b24'

    fig, ax = plt.subplots(figsize=(8.6, 11.0))
    ax.set_xlim(0, 100); ax.set_ylim(0, 100); ax.axis('off')
    fig.patch.set_facecolor('white')

    def caixa(x, y, w, h, texto, fc, ec, fs=11, lw=1.6):
        ax.add_patch(FancyBboxPatch(
            (x - w / 2, y - h / 2), w, h,
            boxstyle='round,pad=0.6,rounding_size=1.4',
            facecolor=fc, edgecolor=ec, linewidth=lw, zorder=3))
        ax.text(x, y, texto, ha='center', va='center', fontsize=fs,
                color=TXT, zorder=4, linespacing=1.25)

    def seta(x, y1, y2):
        ax.add_patch(FancyArrowPatch((x, y1), (x, y2), arrowstyle='-|>',
                     mutation_scale=20, linewidth=2.0, color=CINZA, zorder=2))

    def badge(x, y, n):
        ax.add_patch(Circle((x, y), 2.4, facecolor=VERDE_B, edgecolor='white',
                     linewidth=1.5, zorder=5))
        ax.text(x, y, str(n), ha='center', va='center', color='white',
                fontsize=11, weight='bold', zorder=6)

    # entrada
    ax.text(50, 98.2, 'FONTES DE DADOS', ha='center', va='center',
            fontsize=12, weight='bold', color=AZUL_B)
    fontes = [
        'Rede PAIS\n(PERT, Ministério\ndas Comunicações)',
        'Hidrografia\n(Natural Earth 10m)',
        'Cidades ≥ 25 mil\n(Natural Earth)',
        'Comunidades ≥ 5 mil\n(GeoNames)',
    ]
    xs = [15.5, 38.5, 61.5, 84.5]
    for xc, t in zip(xs, fontes):
        caixa(xc, 91.5, 21, 8.6, t, AZUL_F, AZUL_B, fs=9.2)
    for xc in xs:
        ax.add_patch(FancyArrowPatch((xc, 87.0), (50, 81.6), arrowstyle='-|>',
                     mutation_scale=13, linewidth=1.3, color=CINZA,
                     zorder=1, alpha=0.75))

    # processamento
    etapas = [
        'Construção do grafo da hidrografia e cálculo\ndas distâncias fluviais reais (algoritmo de Dijkstra)',
        'Filtragem das comunidades candidatas\n(população, distância mínima e sobreposição de rota)',
        'Classificação de viabilidade e cálculo do\nScore de Expansão de cada candidata',
        'Predição do nível de prioridade de cada\ncandidata (classificador Random Forest)',
        'Organização em topologia hub-and-spoke\ndefinida pelo modelo gravitacional',
    ]
    ys = [77.0, 65.4, 53.8, 42.2, 30.6]
    for i, (yc, t) in enumerate(zip(ys, etapas), start=1):
        caixa(50, yc, 62, 8.8, t, VERDE_F, VERDE_B, fs=10)
        badge(21.5, yc, i)
        if i < len(etapas):
            seta(50, yc - 4.9, ys[i] + 4.9)
    seta(50, ys[-1] - 4.9, 24.0)

    # saída
    ax.text(50, 22.4, 'RESULTADOS', ha='center', va='center',
            fontsize=12, weight='bold', color=AMBAR_B)
    saidas = ['Mapas\ngeorreferenciados', 'Propostas\npriorizadas (CSV)',
              'Dashboard\ninterativo']
    xs2 = [22, 50, 78]
    for xc, t in zip(xs2, saidas):
        caixa(xc, 13.5, 25, 8.4, t, AMBAR_F, AMBAR_B, fs=9.6)
    for xc in xs2:
        ax.add_patch(FancyArrowPatch((50, 20.8), (xc, 17.9), arrowstyle='-|>',
                     mutation_scale=12, linewidth=1.2, color=CINZA,
                     zorder=1, alpha=0.75))

    fig.subplots_adjust(left=0.02, right=0.98, top=0.99, bottom=0.01)
    plt.savefig(path, dpi=200, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"  ok  {path.name}")


def tab_trabalhos_relacionados(path):
    headers = ['Trabalho', 'Tecnologia', 'Região',
               'Modela rede\nfluvial', 'Planeja\nexpansão']
    rows = [
        ['De Guzman et al. (2019)', 'Boia relay Wi-Fi', 'Litoral (Filipinas)', 'Não', 'Não'],
        ['Cavalcante et al. (2021)', '5G / rádio', 'Áreas remotas (Brasil)', 'Não', 'Não'],
        ['De Souza et al. (2021)', 'Fibra / rádio', 'Faro, AM (Brasil)', 'Parcial', 'Não'],
        ['Ahmmed et al. (2022)', 'Satélite LEO', 'Norte do Canadá', 'Não', 'Não'],
        ['Santos (2023)', 'IoT / LoRa', 'Solimões, AM (Brasil)', 'Não', 'Não'],
        ['Kurrapati et al. (2025)', 'Cabo submarino', 'Oceânico (global)', 'Não', 'Roteamento'],
        ['Este trabalho', 'Fibra subfluvial', 'Amazônia (PAIS)', 'Sim', 'Sim'],
    ]
    _tabela('Comparação com trabalhos relacionados', headers, rows, path,
            col_w=[0.25, 0.20, 0.24, 0.155, 0.155],
            destaque_ultima=True, left_cols=(0,), escala=1.7, fs=10)


def tab_parametros(path):
    headers = ['Parâmetro', 'Valor', 'Justificativa']
    rows = [
        ['População mínima\n(Natural Earth)', '25.000 hab.',
         'Limiar de cidade média na base; abaixo disso\na cobertura da fonte fica incompleta'],
        ['População mínima\n(GeoNames)', '5.000 hab.',
         'Inclui povoados ribeirinhos relevantes e mantém\npopulação positiva, exigida pelo modelo gravitacional'],
        ['Distância mínima de\nlocalidade da rede', '30 km',
         'Abaixo disso a comunidade já está no raio\nde atendimento da rede atual'],
        ['Distância fluvial\nmáxima', '600 km',
         'Alcance realista de um lançamento de cabo\na partir de um ponto da rede PAIS'],
        ['Sobreposição máxima\nde rota', '30 %',
         'Acima disso a proposta apenas duplica um\ncabo existente no mesmo trecho de rio'],
        ['Tolerância de\nancoragem ao rio', '300 km',
         'Distância máxima entre a localidade e o\nvértice de rio mais próximo'],
        ['Alcance máximo\nspoke → hub', '150 km',
         'Distância máxima de uma ligação ao hub; além dela\na comunidade vira um hub e liga ao rio'],
        ['Pesos do Score\nde Expansão', '0,45 / 0,40 / 0,15',
         'População, proximidade ao rio e distância fluvial;\nos dois primeiros pesam mais no benefício e no custo'],
    ]
    _tabela('Parâmetros do modelo e suas justificativas', headers, rows, path,
            col_w=[0.24, 0.20, 0.56],
            destaque_ultima=False, left_cols=(0, 2), escala=2.1, fs=10.5)


# ===========================================================================
# MAIN
# ===========================================================================

def main():
    print("Carregando dados e construindo grafos...")
    G, _, _ = build_graph(nos_pais, arestas_pais)
    pais_coords = {n: (d['lat'], d['lon']) for n, d in G.nodes(data=True)}
    G_rivers, _ = build_river_graph(precision=3)
    snap_map = snap_pais_to_rivers(G_rivers, pais_coords, max_snap_km=config.RIVER_SNAP_KM)

    def rpf(u, v):
        return fluvial_path_pais_pair(G_rivers, snap_map, pais_coords, u, v)

    df = pd.read_csv(config.output('pais_propostas_expansao.csv'))
    metricas = json.load(open(config.output('pais_modelo_ia_metricas.json'), encoding='utf-8'))
    meta = json.load(open(config.output('pais_pipeline_metadata.json'), encoding='utf-8'))

    cand_coords = {r['Cidade_Candidata']: (float(r['Lat']), float(r['Lon']))
                   for _, r in df.iterrows()}
    cand_snap = snap_pais_to_rivers(G_rivers, cand_coords,
                                    max_snap_km=config.RIVER_SNAP_KM)

    print("Gerando figuras limpas...")
    fig_rede_atual(G, rpf, OUT / 'fig_rede_atual.png')
    fig_comunidades(G, df, rpf, OUT / 'fig_comunidades.png')
    fig_arvore(G, df, rpf, OUT / 'fig_arvore_conexoes.png',
               G_rivers, cand_snap, snap_map, pais_coords)
    fig_metodologia(OUT / 'fig_metodologia.png')

    print("Gerando tabelas...")
    tab_viabilidade(df, OUT / 'tabela_viabilidade.png')
    tab_ia(metricas, OUT / 'tabela_desempenho_ia.png')
    tab_arvore(meta, OUT / 'tabela_arvore.png')
    tab_trabalhos_relacionados(OUT / 'tabela_trabalhos_relacionados.png')
    tab_parametros(OUT / 'tabela_parametros.png')
    fig_sensibilidade(df, OUT / 'fig_sensibilidade.png')

    print(f"\nTudo salvo em: {OUT}")


if __name__ == '__main__':
    main()
