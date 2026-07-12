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


def fig_arvore(G, df, rpf, path):
    fig, ax = plt.subplots(figsize=(24, 13))
    ax.set_facecolor('#1a3a2a'); fig.patch.set_facecolor('#0d1f14')
    _draw_base_network(G, ax, alpha_edges=0.65, river_path_fn=rpf)

    coords = {r['Cidade_Candidata']: (float(r['Lon']), float(r['Lat']))
              for _, r in df.iterrows()}
    papel = {r['Cidade_Candidata']: r['Tipo_No'] for _, r in df.iterrows()}

    # ligações
    for _, no in df[df['Parent'] != 'RIO'].iterrows():
        pai = no['Parent']
        if pai not in coords:
            continue
        px, py = coords[pai]
        cx, cy = coords[no['Cidade_Candidata']]
        if papel.get(pai) == 'gateway':
            cor, dash = COR_PAPEL_HS['gateway'], (0, (6, 4))
        else:
            cor, dash = COR_PAPEL_HS['terminal'], 'solid'
        ax.plot([cx, px], [cy, py], color=cor, linewidth=1.5,
                linestyle=dash, alpha=0.9, zorder=5, solid_capstyle='round')

    # pontos por papel
    est = {'direto': (16, 'none', 0.0, 7), 'terminal': (24, 'none', 0.0, 8),
           'gateway': (46, 'white', 0.9, 8), 'hub': (70, 'white', 1.2, 9)}
    for tp, (s, ec, lw, z) in est.items():
        sub = df[df['Tipo_No'] == tp]
        if len(sub):
            ax.scatter(sub['Lon'].astype(float), sub['Lat'].astype(float),
                       s=s, c=COR_PAPEL_HS[tp], edgecolors=ec, linewidths=lw,
                       alpha=0.95, zorder=z)

    leg = [
        mlines.Line2D([], [], marker='o', linestyle='', markersize=5,
                      markerfacecolor=COR_PAPEL_HS['direto'], markeredgecolor='none',
                      label='Ligação direta ao rio'),
        mlines.Line2D([], [], marker='o', linestyle='', markersize=7,
                      markerfacecolor=COR_PAPEL_HS['gateway'],
                      markeredgecolor='white', markeredgewidth=0.8,
                      label='Porta de entrada no rio (gateway)'),
        mlines.Line2D([], [], marker='o', linestyle='', markersize=9,
                      markerfacecolor=COR_PAPEL_HS['hub'],
                      markeredgecolor='white', markeredgewidth=1.0,
                      label='Concentrador (hub)'),
        mlines.Line2D([], [], marker='o', linestyle='', markersize=6,
                      markerfacecolor=COR_PAPEL_HS['terminal'], markeredgecolor='none',
                      label='Ponta de cadeia (terminal)'),
        mlines.Line2D([], [], color=COR_PAPEL_HS['terminal'], linewidth=1.8,
                      label='Ligação entre comunidades'),
        mlines.Line2D([], [], color=COR_PAPEL_HS['gateway'], linewidth=1.8,
                      linestyle=(0, (6, 4)), label='Entrada no rio via gateway'),
    ]
    ax.legend(handles=leg, loc='lower left', fontsize=8.5,
              framealpha=0.9, facecolor='#0a150e', labelcolor='white',
              title='Árvore de conexões', title_fontsize=9.5)
    _estilo_eixos(ax,
        'Rede de conexões proposta',
        'Comunidades distantes ligam-se ao vizinho de maior atração gravitacional · 100% conectadas')
    plt.tight_layout()
    plt.savefig(path, dpi=170, bbox_inches='tight', facecolor=fig.get_facecolor())
    plt.close()
    print(f"  ok  {path.name}")


# ===========================================================================
# TABELAS EM IMAGEM
# ===========================================================================

def _tabela(titulo, headers, rows, path, col_w=None, destaque_ultima=False):
    n_rows = len(rows) + 1
    fig_h = 0.55 * n_rows + 0.9
    fig, ax = plt.subplots(figsize=(9.5, fig_h))
    ax.axis('off'); fig.patch.set_facecolor('white')

    ax.set_title(titulo, fontsize=13, fontweight='bold', color='#0d4a3a',
                 pad=14, loc='left')

    tab = ax.table(cellText=rows, colLabels=headers, cellLoc='center',
                   loc='center', colWidths=col_w)
    tab.auto_set_font_size(False); tab.set_fontsize(11)
    tab.scale(1, 1.6)

    n_cols = len(headers)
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
        if c == 0:
            cell.set_text_props(ha='left')
            cell.PAD = 0.04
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
    rows = [
        ['Ligação direta ao rio', str(hs['n_diretos'])],
        ['Concentrador (hub)', str(hs['n_hubs'])],
        ['Porta de entrada (gateway)', str(hs['n_gateways'])],
        ['Ponta de cadeia (terminal)', str(hs['n_terminais'])],
        ['Total conectado', f"{hs['n_candidatas']} (100%)"],
    ]
    _tabela('Tabela 3 — Papel das comunidades na rede de conexões',
            ['Papel na rede', 'Comunidades'],
            rows, path, col_w=[0.62, 0.38], destaque_ultima=True)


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

    print("Gerando figuras limpas...")
    fig_rede_atual(G, rpf, OUT / 'fig_rede_atual.png')
    fig_comunidades(G, df, rpf, OUT / 'fig_comunidades.png')
    fig_arvore(G, df, rpf, OUT / 'fig_arvore_conexoes.png')

    print("Gerando tabelas...")
    tab_viabilidade(df, OUT / 'tabela_viabilidade.png')
    tab_ia(metricas, OUT / 'tabela_desempenho_ia.png')
    tab_arvore(meta, OUT / 'tabela_arvore.png')

    print(f"\nTudo salvo em: {OUT}")


if __name__ == '__main__':
    main()
