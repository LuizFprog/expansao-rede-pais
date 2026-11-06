"""
Dashboard interativo (Sprint 6) — versão DARK THEME, UI limpa.

Sprint 6 (atual):
  - Popup das propostas mostra agora a predição da IA (Random Forest):
      Tier_Prioridade (real, quartil de Score_Expansao) + Tier_Predito + ✓/✗
  - Painel "Sobre" inclui as métricas do modelo (accuracy CV, F1, n amostras).

Histórico Sprint 5:
  - REMOVIDAS as 4 camadas GAE (Resiliência/Capacidade/Redundância/Cobertura)
    porque tratavam-se de atalhos topológicos no mesmo rio onde o PAIS já
    passa — duplicação, não expansão real.
  - Basemap escuro da Esri, sem chave de API (o CARTO passou a exigir chave);
    satélite e OpenStreetMap como alternativas no controle de camadas.
  - Cores das infovias adaptadas para alta visibilidade em fundo escuro.
  - Todas as camadas começam DESLIGADAS — usuário escolhe o que ver.
  - Legenda em painel COLAPSÁVEL com botão toggle (canto inferior esquerdo).
  - Controle de camadas começa COLAPSADO (canto superior direito).

Camadas disponíveis:
  - Contexto: estados da Amazônia Legal · rios principais · localidades PAIS
  - Rede atual: 3 status (operacional, implementação, planejamento)
  - Expansão por infovia: 1 camada por infovia atendente
  - Pan-Amazônia (trabalho futuro)

Uso:
    python scripts/build_dashboard.py

Saída:
    docs/pais_dashboard.html (HTML standalone, ~13 MB)
"""

import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import folium
import pandas as pd
import geopandas as gpd

from data.nodes import nos_pais
from data.edges import arestas_pais
from data.rivers import (
    build_river_graph, snap_pais_to_rivers, fluvial_path_pais_pair,
)

ROOT    = Path(__file__).resolve().parent.parent
SHAPES  = ROOT / "data" / "shapes"
OUTPUTS = ROOT / "outputs"
DOCS    = ROOT / "docs"


# ---------------------------------------------------------------------------
# Paleta DARK — alta saturação para visibilidade em fundo escuro
# ---------------------------------------------------------------------------

COR_INFOVIA_DARK = {
    'INF_00':        '#fbbf24',  # amarelo gold
    'INF_01':        '#f472b6',  # rosa magenta
    'INF_02':        '#ef4444',  # vermelho vivo
    'INF_03':        '#fb923c',  # laranja
    'INF_04':        '#fda4af',  # rosa suave
    'INF_PAC01':     '#22d3ee',  # ciano
    'INF_PAC02_07': '#c084fc',  # roxo claro
    'INF_05':        '#a3e635',  # lima
    'INF_06':        '#60a5fa',  # azul claro
    'INF_08':        '#818cf8',  # índigo
    'PAN_AMAZONIA': '#f59e0b',  # âmbar
}

# Rede atual em tons frios (não compete com cores categóricas das infovias)
COR_STATUS_DARK = {
    'operacional':   '#e5e7eb',  # quase branco
    'implementacao': '#9ca3af',  # cinza médio
    'planejamento':  '#4b5563',  # cinza escuro
}
WIDTH_STATUS = {
    'operacional':   4.0,
    'implementacao': 3.0,
    'planejamento':  2.0,
}
DASH_STATUS = {
    'operacional':   None,
    'implementacao': '8, 5',
    'planejamento':  '3, 4',
}

VIABILIDADE_COR = {
    'VIÁVEL':         '#22c55e',  # verde
    'INTERMEDIÁRIO':  '#eab308',  # amarelo
    'DIFÍCIL':        '#f97316',  # laranja
    'INVIÁVEL':       '#ef4444',  # vermelho
}
VIABILIDADE_DESC = {
    'VIÁVEL':         'Comunidade ribeirinha direta no rio (< 5 km)',
    'INTERMEDIÁRIO':  'Próxima ao rio (5–30 km)',
    'DIFÍCIL':        'Distante do rio (30–80 km)',
    'INVIÁVEL':       'Muito distante (> 80 km)',
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _esc(s) -> str:
    if s is None:
        return ''
    return (str(s)
            .replace('&', '&amp;')
            .replace('<', '&lt;')
            .replace('>', '&gt;'))


# ---------------------------------------------------------------------------
# Popups (HTML claro sobre tile escuro — bom contraste por contraste)
# ---------------------------------------------------------------------------

def popup_no(nome: str, d: dict) -> str:
    is_hub = d['tipo'] == 'Hub_Regional'
    color = '#b45309' if is_hub else '#374151'
    return f"""
    <div style="font-family: 'Segoe UI', Arial; min-width: 240px; max-width: 320px; color: #1f2937;">
      <div style="background: {color}; color: white; padding: 8px 12px;
                  margin: -10px -10px 8px -10px; border-radius: 4px 4px 0 0;">
        <h3 style="margin: 0; font-size: 14px;">{_esc(nome)}</h3>
        <p style="margin: 2px 0 0 0; font-size: 11px; opacity: 0.9;">
          {'Hub Regional' if is_hub else 'Ponto de Passagem'}
        </p>
      </div>
      <table style="font-size: 12px; width: 100%; border-collapse: collapse;">
        <tr><td style="padding: 2px 0; color: #6b7280;">Infovia:</td>
            <td><b>{_esc(d['infovia'])}</b></td></tr>
        <tr><td style="padding: 2px 0; color: #6b7280;">Status:</td>
            <td>{_esc(d['status_infovia'])}</td></tr>
        <tr><td style="padding: 2px 0; color: #6b7280;">Capacidade:</td>
            <td><b>{d['capacidade_gbps']} Gbps</b></td></tr>
        <tr><td style="padding: 2px 0; color: #6b7280;">População:</td>
            <td><b>{d['populacao_atendida']:,} mil hab.</b></td></tr>
        <tr><td style="padding: 2px 0; color: #6b7280;">Coordenadas:</td>
            <td>{d['lat']:.3f}, {d['lon']:.3f}</td></tr>
      </table>
    </div>
    """


def popup_aresta(u: str, v: str, attrs: dict) -> str:
    return f"""
    <div style="font-family: 'Segoe UI', Arial; min-width: 220px; color: #1f2937;">
      <h4 style="margin: 0 0 6px 0;">Trecho existente</h4>
      <p style="margin: 4px 0; font-size: 13px;"><b>{_esc(u)} ↔ {_esc(v)}</b></p>
      <table style="font-size: 12px; width: 100%;">
        <tr><td>Infovia:</td><td><b>{_esc(attrs['infovia'])}</b></td></tr>
        <tr><td>Status:</td><td>{_esc(attrs['status'])}</td></tr>
        <tr><td>Extensão:</td><td><b>{attrs['extensao_km']} km</b> (fluvial)</td></tr>
      </table>
    </div>
    """


# Sprint 6: cores por tier de prioridade do classificador IA
COR_TIER = {
    'TOP':   '#16a34a',
    'ALTO':  '#0891b2',
    'MEDIO': '#f59e0b',
    'BAIXO': '#dc2626',
}

# Cores da topologia hub-and-spoke gravitacional (100% conectadas à malha PAIS)
COR_PAPEL = {
    'hub':      '#fbbf24',  # concentra vizinhas e liga-se à malha PAIS pelo rio
    'direto':   '#8fa89a',  # isolada: sem hub no alcance, liga-se sozinha à malha
    'terminal': '#f97316',  # spoke: liga-se a um hub
    'gateway':  '#22d3ee',  # (não usado no modelo atual)
}
PAPEL_DESC = {
    'hub':      'concentra as vizinhas e liga-se à malha PAIS pelo rio',
    'direto':   'sem hub no alcance, liga-se sozinha à malha PAIS',
    'terminal': 'liga-se ao hub de maior atração gravitacional (spoke)',
    'gateway':  '(não usado)',
}


def popup_expansao(row, infovia: str, cor_via: str, cor_viab: str,
                    filhos_diretos: list = None) -> str:
    nome_c = _esc(row['Cidade_Candidata'])
    uf = _esc(row['UF'])
    pais = _esc(row.get('Pais', 'Brasil'))
    pop = int(row['Populacao'])
    origem = _esc(row['Cidade_PAIS_Origem'])
    dist_fluv = row['Dist_Fluvial_km']
    snap_km = row['Snap_Rio_km']
    viab = row['Viabilidade']
    overlap_pct = row['Sobreposicao_pct']
    fonte = _esc(row.get('Fonte', '?'))
    pop_str = f"{pop:,} hab." if pop > 0 else "n/d"

    # ----- Sprint 6: predição do classificador IA -----
    # Colunas adicionadas ao CSV: Tier_Prioridade, Tier_Predito, Acertou
    tier_real    = row.get('Tier_Prioridade')
    tier_pred    = row.get('Tier_Predito')
    score_exp    = row.get('Score_Expansao')
    bloco_ia = ''
    if tier_real and tier_pred:
        acertou = (tier_real == tier_pred)
        cor_pred = COR_TIER.get(tier_pred, '#6b7280')
        cor_real = COR_TIER.get(tier_real, '#6b7280')
        icone = '✓' if acertou else '✗'
        cor_icone = '#16a34a' if acertou else '#dc2626'
        bloco_ia = f"""
      <div style="margin: 6px 0; padding: 8px 10px; background: #f3f4f6;
                  border-left: 4px solid #6366f1; font-size: 11px;
                  border-radius: 3px;">
        <b style="color: #4338ca; font-size: 11.5px;">PREDIÇÃO DA IA (Random Forest)</b>
        <table style="width:100%; font-size: 11px; margin-top: 4px;">
          <tr>
            <td style="color: #6b7280;">Tier real (quartil de Score):</td>
            <td style="text-align:right;">
              <b style="color: {cor_real};">{tier_real}</b>
            </td>
          </tr>
          <tr>
            <td style="color: #6b7280;">Tier predito pelo modelo:</td>
            <td style="text-align:right;">
              <b style="color: {cor_pred};">{tier_pred}</b>
              <span style="color: {cor_icone}; font-weight: bold; margin-left: 4px;">{icone}</span>
            </td>
          </tr>
          <tr>
            <td style="color: #6b7280;">Score de Expansão:</td>
            <td style="text-align:right;"><b>{float(score_exp):.3f}</b></td>
          </tr>
        </table>
      </div>"""

    # ----- Sprint 7 rev.3: árvore de conexões hub-and-spoke -----
    # Papéis: 'direto' | 'gateway' | 'hub' | 'terminal'
    tipo_no = row.get('Tipo_No')
    bloco_hs = ''
    if isinstance(tipo_no, str):
        parent    = row.get('Parent')
        dist_con  = float(row.get('Dist_Conexao_km', 0) or 0)
        gravidade = float(row.get('Gravidade_Conexao', 0) or 0)
        n_filhos  = int(row.get('N_Filhos', 0) or 0)
        prof      = int(row.get('Profundidade', 0) or 0)
        filhos_txt = ''
        if filhos_diretos:
            lista = ', '.join(_esc(f) for f in filhos_diretos[:6])
            extra = f" (+{len(filhos_diretos) - 6})" if len(filhos_diretos) > 6 else ''
            filhos_txt = f"<br>Spokes ligados: <b>{lista}{extra}</b>."

        cor_p = COR_PAPEL.get(tipo_no, '#6b7280')

        if tipo_no == 'hub':
            bloco_hs = f"""
      <div style="margin: 6px 0; padding: 8px 10px; background: #fefce8;
                  border-left: 4px solid {cor_p}; font-size: 11px;
                  border-radius: 3px;">
        <b style="color: #a16207; font-size: 11.5px;">HUB · concentrador regional</b>
        <p style="margin: 4px 0 0 0; color: #4b5563; font-size: 11px;">
          Concentra <b>{n_filhos}</b> comunidade(s) vizinha(s) e conecta-se à
          malha PAIS por <b>{_esc(parent)}</b>, seguindo o leito do rio
          ({dist_con:.0f} km).{filhos_txt}
        </p>
      </div>"""
        elif tipo_no == 'direto':
            bloco_hs = f"""
      <div style="margin: 6px 0; padding: 8px 10px; background: #f0fdf4;
                  border-left: 4px solid #22c55e; font-size: 11px;
                  border-radius: 3px;">
        <b style="color: #15803d; font-size: 11.5px;">ISOLADA · liga-se sozinha à malha</b>
        <p style="margin: 4px 0 0 0; color: #4b5563; font-size: 11px;">
          Sem nenhum hub dentro do alcance, conecta-se diretamente à malha
          PAIS por <b>{_esc(parent)}</b>, pelo leito do rio ({dist_con:.0f} km).
        </p>
      </div>"""
        elif tipo_no == 'terminal':
            bloco_hs = f"""
      <div style="margin: 6px 0; padding: 8px 10px; background: #fff7ed;
                  border-left: 4px solid {cor_p}; font-size: 11px;
                  border-radius: 3px;">
        <b style="color: {cor_p}; font-size: 11.5px;">SPOKE · ligada a um hub</b>
        <table style="width:100%; font-size: 11px; margin-top: 4px;">
          <tr>
            <td style="color: #6b7280;">Liga-se ao hub:</td>
            <td style="text-align:right;"><b>{_esc(parent)}</b></td></tr>
          <tr>
            <td style="color: #6b7280;">Distância da ligação:</td>
            <td style="text-align:right;"><b>{dist_con:.1f} km</b></td></tr>
          <tr>
            <td style="color: #6b7280;">Atração gravitacional:</td>
            <td style="text-align:right;"><b>{gravidade:,.0f}</b></td></tr>
        </table>
        <p style="margin: 4px 0 0 0; color: #6b7280; font-size: 10.5px; font-style: italic;">
          Ligada ao hub de maior atração dentro do alcance.
        </p>
      </div>"""

    aviso = ''
    if infovia == 'PAN_AMAZONIA':
        aviso = (
            '<div style="margin: 6px 0; padding: 6px 8px; background: #fef3c7; '
            'border: 1px dashed #f59e0b; font-size: 11px; color: #78350f;">'
            '<b>⏳ Trabalho futuro:</b> conexão internacional, fora do escopo atual do TCC.'
            '</div>'
        )

    return f"""
    <div style="font-family: 'Segoe UI', Arial; min-width: 340px; color: #1f2937;">
      <div style="background: {cor_via}; color: #1f2937; padding: 10px 14px;
                  margin: -10px -10px 10px -10px; border-radius: 4px 4px 0 0;">
        <div style="font-size: 10.5px; font-weight: bold; opacity: 0.85;">
          EXPANSÃO · {_esc(infovia)}
        </div>
        <h3 style="margin: 4px 0 0 0; font-size: 14.5px;">
          {origem} → {nome_c}
        </h3>
        <p style="margin: 2px 0 0 0; font-size: 10.5px; opacity: 0.85;">
          {uf} · {pais}
        </p>
      </div>

      {aviso}

      <div style="margin: 6px 0; padding: 6px 10px; background: {cor_viab}22;
                  border-left: 4px solid {cor_viab}; font-size: 11.5px;">
        <b style="color: {cor_viab};">VIABILIDADE · {viab}</b><br>
        <span style="color: #4b5563; font-size: 10.5px;">{VIABILIDADE_DESC.get(viab, '')}</span>
      </div>

      {bloco_ia}

      {bloco_hs}

      <table style="font-size: 11.5px; width: 100%;">
        <tr><td style="color: #6b7280;">Distância ao rio:</td>
            <td><b style="color: {cor_viab};">{snap_km:.1f} km</b></td></tr>
        <tr><td style="color: #6b7280;">População:</td>
            <td><b>{pop_str}</b></td></tr>
        <tr><td style="color: #6b7280;">Cidade PAIS de origem:</td>
            <td><b>{origem}</b></td></tr>
        <tr><td style="color: #6b7280;">Distância fluvial total:</td>
            <td>{dist_fluv:.0f} km</td></tr>
        <tr><td style="color: #6b7280;">Sobreposição com PAIS:</td>
            <td>{overlap_pct:.1f}%</td></tr>
        <tr><td style="color: #6b7280;">Fonte:</td>
            <td>{fonte}</td></tr>
      </table>
    </div>
    """


# ---------------------------------------------------------------------------
# UI colapsável: HTML + CSS + JS (sem deps externas)
# ---------------------------------------------------------------------------

def _ler_metricas_ia() -> dict | None:
    """Lê métricas da IA do JSON gerado pelo main.py (Sprint 6)."""
    metricas_path = OUTPUTS / "pais_modelo_ia_metricas.json"
    if not metricas_path.exists():
        return None
    import json
    try:
        with open(metricas_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def _ler_hub_spoke_stats() -> dict | None:
    """Lê estatísticas do hub-and-spoke do metadata da pipeline (Sprint 7)."""
    meta_path = OUTPUTS / "pais_pipeline_metadata.json"
    if not meta_path.exists():
        return None
    import json
    try:
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta = json.load(f)
        return meta.get('hub_spoke')
    except Exception:
        return None


def _ler_objetivos() -> dict | None:
    """Lê os objetivos da rede (PAIS e PAIS+expansão) do metadata da pipeline."""
    meta_path = OUTPUTS / "pais_pipeline_metadata.json"
    if not meta_path.exists():
        return None
    import json
    try:
        with open(meta_path, 'r', encoding='utf-8') as f:
            meta = json.load(f)
        exp = meta.get('objetivos_pais_expansao')
        if not exp:
            return None
        return {'exp': exp, 'pais': meta.get('objetivos_pais', {})}
    except Exception:
        return None


def _num_br(x: float, dec: int = 0) -> str:
    """Formata número no padrão pt-BR (. milhar, , decimal)."""
    s = f"{x:,.{dec}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def gerar_ui_colapsavel() -> str:
    """Retorna o HTML/CSS/JS para a UI flutuante e colapsável."""
    metricas = _ler_metricas_ia()
    if metricas:
        bloco_ia = f"""
  <div class="sep"></div>
  <h4 style="margin-top: 4px;">CLASSIFICADOR IA · RANDOM FOREST</h4>
  <p style="margin: 4px 0; font-size: 11px; line-height: 1.45; color: #d1d5db;">
    O modelo prevê o <b>tier de prioridade</b> de cada candidata
    (TOP / ALTO / MEDIO / BAIXO = quartil do Score de Expansão)
    a partir de 8 variáveis: população, distância ao rio, distância fluvial,
    sobreposição com cabo PAIS, e características da cidade PAIS de origem.
  </p>
  <table style="font-size: 11px; width: 100%; margin-top: 6px;">
    <tr><td style="color: #9ca3af;">Amostras de treino:</td>
        <td><b>{metricas['n_amostras']}</b></td></tr>
    <tr><td style="color: #9ca3af;">Accuracy (CV 5-fold):</td>
        <td><b style="color: #22c55e;">{metricas['accuracy_cv_mean']:.0%} ± {metricas['accuracy_cv_std']:.0%}</b></td></tr>
    <tr><td style="color: #9ca3af;">F1 macro (CV 5-fold):</td>
        <td><b style="color: #22c55e;">{metricas['f1_macro_cv_mean']:.0%} ± {metricas['f1_macro_cv_std']:.0%}</b></td></tr>
    <tr><td style="color: #9ca3af;">Variável mais decisiva:</td>
        <td><b>distância ao rio ({max(metricas['feature_importances'].values()):.0%})</b></td></tr>
  </table>
  <p style="margin: 6px 0 0 0; font-size: 10.5px; color: #9ca3af; font-style: italic;">
    Clique numa proposta no mapa para ver a predição da IA naquela rota.
  </p>
"""
    else:
        bloco_ia = ''

    # bloco da topologia hub-and-spoke no painel "Sobre"
    hs = _ler_hub_spoke_stats()
    if hs:
        n_malha = hs['n_hubs'] + hs['n_diretos']
        bloco_hs = f"""
  <div class="sep"></div>
  <h4 style="margin-top: 4px;">TOPOLOGIA HUB-AND-SPOKE (gravitacional)</h4>
  <p style="margin: 4px 0; font-size: 11px; line-height: 1.45; color: #d1d5db;">
    <b>Todas as {hs['n_candidatas']} comunidades ficam conectadas à malha
    PAIS</b>. Cada comunidade liga-se ao <b>hub de maior atração
    gravitacional</b> (população × população / distância²) dentro do
    alcance; os hubs, e as isoladas sem hub por perto, conectam-se à rede
    existente pela cidade PAIS mais próxima, seguindo o leito do rio.
  </p>
  <table style="font-size: 11px; width: 100%; margin-top: 6px;">
    <tr><td style="color: #9ca3af;">Conectadas:</td>
        <td><b style="color: #22c55e;">{hs['n_candidatas']} (100%)</b></td></tr>
    <tr><td style="color: #9ca3af;">Hubs (concentram vizinhas):</td>
        <td><b style="color: #fbbf24;">{hs['n_hubs']}</b></td></tr>
    <tr><td style="color: #9ca3af;">Spokes (ligados a um hub):</td>
        <td><b style="color: #f97316;">{hs['n_terminais']}</b></td></tr>
    <tr><td style="color: #9ca3af;">Isoladas (só à malha):</td>
        <td><b>{hs['n_diretos']}</b></td></tr>
    <tr><td style="color: #9ca3af;">Acessos à malha PAIS:</td>
        <td><b style="color: #6bb6d6;">{n_malha}</b></td></tr>
    <tr><td style="color: #9ca3af;">Cabo spoke→hub:</td>
        <td><b>{hs['km_links_terrestres']:.0f} km</b></td></tr>
    <tr><td style="color: #9ca3af;">Cabo hub→PAIS (rio):</td>
        <td><b>{hs['km_acessos_rio']:.0f} km</b></td></tr>
  </table>
  <p style="margin: 6px 0 0 0; font-size: 10.5px; color: #9ca3af; font-style: italic;">
    Ative a camada <b>"Hub-and-Spoke"</b> no controle de camadas
    (canto sup. direito) para ver as ligações no mapa.
  </p>
"""
    else:
        bloco_hs = ''

    # card de destaque com os 4 objetivos da rede (sempre visível)
    obj = _ler_objetivos()
    if obj:
        e = obj['exp']
        p = obj['pais'] or {}
        custo_bi = _num_br(e['custo'] / 1e9, 2)
        imp_km   = _num_br(e['impacto_ambiental'], 0)
        rob      = _num_br(e['robustez'], 4)
        pop_mi   = _num_br(e['populacao_atendida'] / 1e6, 1)
        sub_custo = (f"PAIS: R$ {_num_br(p['custo'] / 1e9, 2)} bi"
                     if p.get('custo') else "&nbsp;")
        sub_rob = (f"PAIS: {_num_br(p['robustez'], 4)}"
                   if p.get('robustez') else "&nbsp;")
        sub_pop = (f"+{_num_br((e['populacao_atendida'] - p['populacao_atendida']) / 1e6, 1)} mi vs PAIS"
                   if p.get('populacao_atendida') else "&nbsp;")
        bloco_card = f"""
<div id="card-objetivos">
  <div class="obj-title">OBJETIVOS DA REDE · PAIS + EXPANSÃO</div>
  <div class="obj-row">
    <div class="obj"><span class="obj-lab">Custo</span>
        <span class="obj-val" style="color:#f59e0b;">R$ {custo_bi} bi</span>
        <span class="obj-sub">{sub_custo}</span></div>
    <div class="obj"><span class="obj-lab">Impacto amb.</span>
        <span class="obj-val" style="color:#f59e0b;">{imp_km} km</span>
        <span class="obj-sub">cabo novo</span></div>
    <div class="obj"><span class="obj-lab">Robustez λ₂ norm.</span>
        <span class="obj-val" style="color:#22c55e;">{rob}</span>
        <span class="obj-sub">{sub_rob}</span></div>
    <div class="obj"><span class="obj-lab">População</span>
        <span class="obj-val" style="color:#22c55e;">{pop_mi} mi</span>
        <span class="obj-sub">{sub_pop}</span></div>
  </div>
</div>
"""
    else:
        bloco_card = ''

    template = r"""
<style>
  /* Botão flutuante de legenda */
  .ui-btn {
    position: fixed; z-index: 1000;
    background: #1f2937; color: #f9fafb;
    border: 1px solid #4b5563;
    padding: 8px 12px; border-radius: 6px;
    font-family: 'Segoe UI', Arial; font-size: 13px;
    cursor: pointer; box-shadow: 0 2px 8px rgba(0,0,0,0.4);
    transition: all .15s ease;
  }
  .ui-btn:hover { background: #374151; border-color: #6b7280; }
  .ui-btn.active { background: #b45309; border-color: #f59e0b; color: #fff; }

  #btn-legenda { bottom: 18px; left: 18px; }
  #btn-info    { bottom: 18px; left: 145px; }

  /* Painéis */
  .ui-panel {
    position: fixed; z-index: 999; display: none;
    background: #111827; color: #f9fafb;
    border: 1px solid #374151; border-radius: 8px;
    padding: 14px 16px;
    font-family: 'Segoe UI', Arial; font-size: 12px;
    box-shadow: 0 4px 16px rgba(0,0,0,0.5);
    max-width: 320px;
  }
  #panel-legenda { bottom: 70px; left: 18px; }
  #panel-info    { bottom: 70px; left: 18px; }

  .ui-panel h4 {
    margin: 0 0 8px 0; color: #fbbf24;
    font-size: 13px; font-weight: 700;
    border-bottom: 1px solid #374151; padding-bottom: 6px;
  }
  .ui-panel .row {
    display: flex; align-items: center; margin: 4px 0;
    font-size: 11.5px;
  }
  .ui-panel .chip {
    display: inline-block; width: 16px; height: 4px;
    margin-right: 8px; flex-shrink: 0;
  }
  .ui-panel .dot {
    display: inline-block; width: 10px; height: 10px;
    border-radius: 50%; margin-right: 8px; flex-shrink: 0;
  }
  .ui-panel .sep {
    border-top: 1px dashed #374151; margin: 8px 0;
  }
  .ui-panel .muted {
    color: #9ca3af; font-size: 10.5px; font-style: italic;
  }

  /* Folium LayerControl ajustado para o tema dark */
  .leaflet-control-layers {
    background: #111827 !important;
    color: #f9fafb !important;
    border: 1px solid #374151 !important;
    box-shadow: 0 4px 16px rgba(0,0,0,0.5) !important;
  }
  .leaflet-control-layers-expanded { padding: 10px !important; }
  .leaflet-control-layers label { color: #f9fafb !important; }
  .leaflet-control-layers-separator { border-color: #374151 !important; }

  /* Card de objetivos — sempre visível, topo-centro */
  #card-objetivos {
    position: fixed; z-index: 1000; top: 12px; left: 50%;
    transform: translateX(-50%);
    background: #111827; color: #f9fafb;
    border: 1px solid #374151; border-radius: 10px;
    padding: 8px 16px 10px;
    font-family: 'Segoe UI', Arial;
    box-shadow: 0 4px 16px rgba(0,0,0,0.5);
    max-width: 94vw;
  }
  #card-objetivos .obj-title {
    font-size: 10.5px; font-weight: 700; color: #fbbf24;
    letter-spacing: .05em; margin-bottom: 6px; text-align: center;
  }
  #card-objetivos .obj-row {
    display: flex; gap: 20px; flex-wrap: wrap; justify-content: center;
  }
  #card-objetivos .obj { text-align: center; min-width: 92px; }
  #card-objetivos .obj-lab {
    display: block; font-size: 9.5px; color: #9ca3af;
    text-transform: uppercase; letter-spacing: .03em;
  }
  #card-objetivos .obj-val {
    display: block; font-size: 16px; font-weight: 700; margin-top: 1px;
  }
  #card-objetivos .obj-sub {
    display: block; font-size: 9px; color: #6b7280; margin-top: 1px;
  }
</style>

<!-- OBJ_CARD -->

<button id="btn-legenda" class="ui-btn" onclick="togglePanel('legenda', this)">
  ⛕  Legenda
</button>
<button id="btn-info" class="ui-btn" onclick="togglePanel('info', this)">
  ℹ  Sobre
</button>

<div id="panel-legenda" class="ui-panel">
  <h4>REDE PAIS ATUAL</h4>
  <div class="row"><span class="chip" style="background:#e5e7eb;"></span> Operacional (sólido)</div>
  <div class="row"><span class="chip" style="background:#9ca3af;"></span> Implementação (tracejado)</div>
  <div class="row"><span class="chip" style="background:#4b5563;"></span> Planejamento (pontilhado)</div>

  <div class="sep"></div>

  <h4 style="margin-top: 4px;">EXPANSÃO · POR INFOVIA</h4>
  <div class="row"><span class="chip" style="background:#fbbf24;"></span> INF 00 (Macapá–Alenquer)</div>
  <div class="row"><span class="chip" style="background:#f472b6;"></span> INF 01 (Santarém–Manaus)</div>
  <div class="row"><span class="chip" style="background:#ef4444;"></span> INF 02 (Tefé–Tabatinga)</div>
  <div class="row"><span class="chip" style="background:#fb923c;"></span> INF 03 (Macapá–Belém)</div>
  <div class="row"><span class="chip" style="background:#fda4af;"></span> INF 04 (Boa Vista)</div>
  <div class="row"><span class="chip" style="background:#22d3ee;"></span> PAC 01 (Manaus–Tefé)</div>
  <div class="row"><span class="chip" style="background:#c084fc;"></span> PAC 02/07 (Rio Negro)</div>
  <div class="row"><span class="chip" style="background:#a3e635;"></span> INF 05 (Porto Velho)</div>
  <div class="row"><span class="chip" style="background:#60a5fa;"></span> INF 06 (Rio Branco/AC)</div>
  <div class="row"><span class="chip" style="background:#818cf8;"></span> INF 08 (Cruzeiro do Sul)</div>
  <div class="row"><span class="chip" style="background:#f59e0b;"></span> Pan-Amazônia (futuro)</div>

  <div class="sep"></div>

  <h4 style="margin-top: 4px;">VIABILIDADE · DISTÂNCIA AO RIO</h4>
  <div class="row"><span class="dot" style="background:#22c55e;"></span> VIÁVEL — &lt; 5 km</div>
  <div class="row"><span class="dot" style="background:#eab308;"></span> INTERMEDIÁRIO — 5–30 km</div>
  <div class="row"><span class="dot" style="background:#f97316;"></span> DIFÍCIL — 30–80 km</div>
  <div class="row"><span class="dot" style="background:#ef4444;"></span> INVIÁVEL — &gt; 80 km</div>

  <div class="sep"></div>

  <h4 style="margin-top: 4px;">TOPOLOGIA HUB-AND-SPOKE</h4>
  <div class="row"><span class="chip" style="background:#f97316;"></span> Ligação spoke → hub</div>
  <div class="row"><span class="chip" style="background:#6bb6d6;"></span> Acesso do hub à malha PAIS (tracejada)</div>
  <div class="row" style="margin-top: 4px;">
    <span style="display:inline-block; width:14px; height:14px; border-radius:50%;
                  border:2px solid #fbbf24; margin-right:8px; flex-shrink:0;"></span>
    Hub (anel dourado — concentra as vizinhas)
  </div>
  <div class="row">
    <span style="display:inline-block; width:10px; height:10px; border-radius:50%;
                  background:#9ca3af; margin-right:8px; margin-left:2px; flex-shrink:0;"></span>
    Spokes e isoladas — sem anel (papel no popup)
  </div>

  <div class="sep"></div>
  <div class="muted">
    Cor da linha = infovia atendente. Cor do marcador = viabilidade.
    Tamanho do marcador ∝ log(população).
  </div>
</div>

<div id="panel-info" class="ui-panel">
  <h4>TCC · MODELO PAIS</h4>
  <p style="margin: 4px 0; font-size: 12px; line-height: 1.5;">
    Visualizador interativo do Programa Amazônia Integrada e Sustentável (PAIS) e
    das oportunidades de expansão da rede de fibra óptica subfluvial.
  </p>
  <p style="margin: 8px 0 4px 0; font-size: 11px; color: #9ca3af;">
    <b>Camadas começam desligadas.</b> Use o controle no canto superior direito
    para ativar o que deseja ver.
  </p>
  <div class="sep"></div>
  <p style="margin: 4px 0; font-size: 11px;">
    <b>Autor:</b> Luiz Filipe Albuquerque Gomes<br>
    <b>Orientador:</b> Prof. Dr. Danilo R. B. de Araújo · UFRPE<br>
    <b>Modelo:</b> classificador Random Forest + topologia hub-and-spoke gravitacional
  </p>
  <p style="margin: 8px 0 4px 0; font-size: 10.5px; color: #9ca3af; font-style: italic;">
    Dados: PAIS (MCom), Natural Earth, GeoNames, IBGE.
  </p>
  <!-- IA_BLOCK -->
</div>

<script>
  function togglePanel(which, btn) {
    var painel = document.getElementById('panel-' + which);
    var aberto = painel.style.display === 'block';

    // fecha todos os painéis e desativa todos os botões
    document.querySelectorAll('.ui-panel').forEach(function(p) { p.style.display = 'none'; });
    document.querySelectorAll('.ui-btn').forEach(function(b) { b.classList.remove('active'); });

    // se o painel não estava aberto, abre
    if (!aberto) {
      painel.style.display = 'block';
      btn.classList.add('active');
    }
  }
</script>
"""
    return (template
            .replace('<!-- IA_BLOCK -->', bloco_ia + bloco_hs)
            .replace('<!-- OBJ_CARD -->', bloco_card))


# ---------------------------------------------------------------------------
# Build
# ---------------------------------------------------------------------------

def build_dashboard():
    print("=" * 60)
    print(" Dashboard interativo (Sprint 7 — DARK THEME + HUB-AND-SPOKE)")
    print("=" * 60)

    # mapa base: basemaps sem chave de API (o CARTO passou a exigir chave)
    m = folium.Map(
        location=[-4.5, -60.0],
        zoom_start=5,
        tiles=None,
        prefer_canvas=True,
    )
    folium.TileLayer(
        tiles='https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/'
              'World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}',
        attr='Tiles &copy; Esri, DeLorme, NAVTEQ', name='Mapa escuro (Esri)',
        max_zoom=16,
    ).add_to(m)
    folium.TileLayer(
        tiles='https://server.arcgisonline.com/ArcGIS/rest/services/'
              'World_Imagery/MapServer/tile/{z}/{y}/{x}',
        attr='Tiles &copy; Esri, Maxar, Earthstar Geographics',
        name='Satélite (Esri)', show=False,
    ).add_to(m)
    folium.TileLayer('OpenStreetMap', name='OpenStreetMap', show=False).add_to(m)

    # ----- 1. Camadas de contexto (todas começam desligadas) -----
    if (SHAPES / "uf_2022.shp").exists():
        estados = gpd.read_file(SHAPES / "uf_2022.shp")
        folium.GeoJson(
            estados.to_json(),
            name='⌖ Estados (Amazônia Legal)',
            style_function=lambda x: {
                'color': '#6b7280', 'weight': 1.2,
                'fillOpacity': 0.0, 'opacity': 0.7,
            },
            show=False,
            interactive=False,
        ).add_to(m)
        print(f"  + camada de estados ({len(estados)} polígonos)")

    if (SHAPES / "hidrografia.shp").exists():
        hidro = gpd.read_file(SHAPES / "hidrografia.shp")
        folium.GeoJson(
            hidro.to_json(),
            name='≋ Rios principais',
            style_function=lambda x: {
                'color': '#3b82f6', 'weight': 1.4, 'opacity': 0.55,
            },
            show=False,
            interactive=False,
        ).add_to(m)
        print(f"  + camada de hidrografia ({len(hidro)} rios)")

    # ----- 2. Grafo de rios para traçar polylines -----
    print("  + construindo grafo de rios…")
    G_rivers, _ = build_river_graph(precision=3)
    pais_coords = {n: (d['lat'], d['lon']) for n, d in nos_pais.items()}
    snap_map = snap_pais_to_rivers(G_rivers, pais_coords, max_snap_km=300)

    # ----- 3. Rede atual por status (3 camadas) — DESLIGADAS -----
    layers_status = {
        'operacional':   folium.FeatureGroup(name='● Rede atual — Operacional',     show=True),
        'implementacao': folium.FeatureGroup(name='● Rede atual — Implementação',   show=True),
        'planejamento':  folium.FeatureGroup(name='● Rede atual — Planejamento',    show=True),
    }
    for u, v, attrs in arestas_pais:
        status = attrs['status']
        caminho = fluvial_path_pais_pair(G_rivers, snap_map, pais_coords, u, v)
        if caminho is None:
            la1, lo1 = pais_coords[u]
            la2, lo2 = pais_coords[v]
            caminho = [(lo1, la1), (lo2, la2)]
        coords_latlon = [(c[1], c[0]) for c in caminho]
        kwargs = dict(
            locations=coords_latlon,
            color=COR_STATUS_DARK[status],
            weight=WIDTH_STATUS[status],
            opacity=0.85,
            tooltip=f"{u} → {v} | {attrs['extensao_km']} km | {status}",
            popup=folium.Popup(popup_aresta(u, v, attrs), max_width=300),
        )
        if DASH_STATUS[status]:
            kwargs['dash_array'] = DASH_STATUS[status]
        folium.PolyLine(**kwargs).add_to(layers_status[status])
    for layer in layers_status.values():
        layer.add_to(m)

    # ----- 4. Localidades PAIS — DESLIGADAS -----
    layer_nos = folium.FeatureGroup(name='◉ Localidades PAIS (64)', show=True)
    for nome, d in nos_pais.items():
        is_hub = d['tipo'] == 'Hub_Regional'
        folium.CircleMarker(
            location=[d['lat'], d['lon']],
            radius=8 if is_hub else 4,
            color='#fbbf24' if is_hub else '#9ca3af',
            fillColor='#fbbf24' if is_hub else '#d1d5db',
            fillOpacity=0.85,
            weight=2 if is_hub else 1,
            tooltip=f"{nome} ({'Hub' if is_hub else 'PoP'})",
            popup=folium.Popup(popup_no(nome, d), max_width=360),
        ).add_to(layer_nos)
    layer_nos.add_to(m)
    print(f"  + {len(nos_pais)} localidades")

    # ----- 5. Expansão por infovia (Sprint 4) — DESLIGADAS -----
    csv = OUTPUTS / 'pais_propostas_expansao.csv'
    df_prop = None
    if not csv.exists():
        print(f"  ⚠ {csv} não encontrado — rode `python main.py` primeiro.")
    else:
        df_prop = pd.read_csv(csv)

        # pré-computa os spokes ligados a cada hub
        filhos_map = {}   # {nome_hub: [spoke1, spoke2, ...]}
        if 'Tipo_No' in df_prop.columns:
            for _, r in df_prop[df_prop['Tipo_No'] == 'terminal'].iterrows():
                filhos_map.setdefault(r['Parent'], []).append(
                    r['Cidade_Candidata'])

        ORDEM_INFOVIA = [
            'INF_00', 'INF_01', 'INF_02', 'INF_03', 'INF_04',
            'INF_PAC01', 'INF_PAC02_07', 'INF_05', 'INF_06', 'INF_08',
            'PAN_AMAZONIA',
        ]
        from data.rivers import snap_pais_to_rivers as _snap

        for infovia in ORDEM_INFOVIA:
            sub = df_prop[df_prop['Infovia_Atendente'] == infovia].copy()
            if len(sub) == 0:
                continue
            cor_via = COR_INFOVIA_DARK.get(infovia, '#9ca3af')
            n_viavel = (sub['Viabilidade'] == 'VIÁVEL').sum()

            titulo = (f"⏳ Pan-Amazônia (futuro · {len(sub)})"
                      if infovia == 'PAN_AMAZONIA'
                      else f"➤ Expansão · {infovia.replace('_', ' ')} "
                           f"({len(sub)}: {n_viavel}✓)")

            layer = folium.FeatureGroup(name=titulo, show=False)

            for _, row in sub.iterrows():
                nome_c = row['Cidade_Candidata']
                lat_c, lon_c = row['Lat'], row['Lon']
                origem = row['Cidade_PAIS_Origem']
                viab = row['Viabilidade']
                snap_km = row['Snap_Rio_km']
                pop = int(row['Populacao'])
                cor_viab = VIABILIDADE_COR[viab]

                # Sprint 7 rev.3: filhos diretos deste nó na árvore
                filhos_no = filhos_map.get(nome_c)

                # caminho fluvial real
                pais_coords_ext = dict(pais_coords)
                pais_coords_ext[nome_c] = (lat_c, lon_c)
                snap_map_ext = dict(snap_map)
                cand_snap = _snap(G_rivers, {nome_c: (lat_c, lon_c)},
                                  max_snap_km=300)
                snap_map_ext.update(cand_snap)
                caminho = fluvial_path_pais_pair(
                    G_rivers, snap_map_ext, pais_coords_ext, origem, nome_c,
                )
                if caminho is None:
                    caminho = [(pais_coords[origem][1], pais_coords[origem][0]),
                               (lon_c, lat_c)]
                coords_latlon = [(c[1], c[0]) for c in caminho]

                popup_html = popup_expansao(
                    row, infovia, cor_via, cor_viab,
                    filhos_diretos=filhos_no,
                )
                tooltip = f"{nome_c} ← {origem} | {viab} · snap {snap_km:.0f} km"

                # linha = cor da infovia
                folium.PolyLine(
                    locations=coords_latlon,
                    color=cor_via, weight=2.5,
                    opacity=(0.35 if viab in ('DIFÍCIL', 'INVIÁVEL') else 0.85),
                    dash_array='8, 4',
                    tooltip=tooltip,
                    popup=folium.Popup(popup_html, max_width=420),
                ).add_to(layer)

                # marcador = cor da viabilidade; halo dourado destaca os hubs
                radius = 4 + min(8, math.log10(max(pop, 100)) - 2) * 3
                tipo_no_row = row.get('Tipo_No')
                if tipo_no_row == 'hub':
                    folium.CircleMarker(
                        location=[lat_c, lon_c],
                        radius=radius + 3,
                        color='#fbbf24',
                        fill=False,
                        weight=2.5,
                        opacity=0.95,
                    ).add_to(layer)
                folium.CircleMarker(
                    location=[lat_c, lon_c],
                    radius=radius,
                    color=cor_viab,
                    fillColor=cor_viab,
                    fillOpacity=0.75,
                    weight=2,
                    tooltip=tooltip,
                    popup=folium.Popup(popup_html, max_width=420),
                ).add_to(layer)

            layer.add_to(m)
            print(f"  + {infovia}: {len(sub)} propostas ({n_viavel} viáveis)")

    # ----- 5.5. Camada Hub-and-Spoke gravitacional -----
    if df_prop is not None and 'Tipo_No' in df_prop.columns:
        coords_all = {row['Cidade_Candidata']: (float(row['Lat']),
                                                  float(row['Lon']))
                      for _, row in df_prop.iterrows()}
        n_hub_dash   = int((df_prop['Tipo_No'] == 'hub').sum())
        n_spoke_dash = int((df_prop['Tipo_No'] == 'terminal').sum())
        n_malha_dash = int(df_prop['Tipo_No'].isin(['hub', 'direto']).sum())

        titulo_hs = (f"◆ Hub-and-Spoke ({n_hub_dash} hubs · "
                     f"{n_spoke_dash} spokes · {n_malha_dash} na malha)")
        layer_hs = folium.FeatureGroup(name=titulo_hs, show=True)

        for _, no in df_prop.iterrows():
            tipo = no.get('Tipo_No')
            if not isinstance(tipo, str):
                continue
            pai = no['Parent']
            dist_con  = float(no.get('Dist_Conexao_km', 0) or 0)
            gravidade = float(no.get('Gravidade_Conexao', 0) or 0)
            no_lat, no_lon = float(no['Lat']), float(no['Lon'])

            if tipo == 'terminal':          # spoke -> hub (laranja)
                if pai not in coords_all:
                    continue
                pai_lat, pai_lon = coords_all[pai]
                cor, dash, rotulo = COR_PAPEL['terminal'], None, 'SPOKE → HUB'
                grav_row = (f"<tr><td style='color:#6b7280;'>Atração "
                            f"gravitacional:</td><td><b>{gravidade:,.0f}</b>"
                            f"</td></tr>")
            else:                            # hub/isolada -> cidade PAIS (azul)
                if pai not in pais_coords:
                    continue
                pai_lat, pai_lon = pais_coords[pai]
                cor, dash, rotulo = '#6bb6d6', '8, 5', 'ACESSO À MALHA PAIS'
                grav_row = ''

            tooltip_l = (f"{no['Cidade_Candidata']} → {pai} "
                         f"({dist_con:.0f} km)")
            popup_l = f"""
            <div style="font-family: 'Segoe UI', Arial; min-width: 240px; color: #1f2937;">
              <div style="background: {cor}; color: #1f2937; padding: 8px 12px;
                          margin: -10px -10px 8px -10px; border-radius: 4px 4px 0 0;">
                <b style="font-size: 12.5px;">{rotulo}</b>
              </div>
              <p style="margin: 4px 0; font-size: 11.5px;">
                De: <b>{_esc(no['Cidade_Candidata'])}</b> ({_esc(tipo)})<br>
                Para: <b>{_esc(pai)}</b>
              </p>
              <table style="width:100%; font-size: 11px;">
                <tr><td style="color:#6b7280;">Comprimento:</td>
                    <td><b>{dist_con:.1f} km</b></td></tr>
                {grav_row}
              </table>
            </div>
            """
            kwargs = dict(
                locations=[(no_lat, no_lon), (pai_lat, pai_lon)],
                color=cor, weight=3.0, opacity=0.85,
                tooltip=tooltip_l,
                popup=folium.Popup(popup_l, max_width=320),
            )
            if dash:
                kwargs['dash_array'] = dash
            folium.PolyLine(**kwargs).add_to(layer_hs)

        layer_hs.add_to(m)
        print(f"  + Hub-and-spoke: {n_spoke_dash} spokes→hub · "
              f"{n_malha_dash} acessos à malha PAIS")

    # ----- 6. LayerControl COLAPSADO -----
    folium.LayerControl(collapsed=True, position='topright').add_to(m)

    # ----- 7. UI colapsável (legenda + sobre) -----
    m.get_root().html.add_child(folium.Element(gerar_ui_colapsavel()))

    # ----- 8. Salvar -----
    DOCS.mkdir(parents=True, exist_ok=True)
    out_path = DOCS / "pais_dashboard.html"
    m.save(str(out_path))
    print()
    print(f"Dashboard salvo em: {out_path}")
    print(f"Tamanho: {out_path.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    build_dashboard()
