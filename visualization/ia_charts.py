"""
Visualizações da IA — versão Sprint 6 com explicações DENTRO da figura.

Cada gráfico inclui:
  - Título descritivo
  - Texto explicativo sobre o que a métrica significa
  - Legendas com os nomes humanizados em português
  - Anotações sobre como interpretar os valores

Substituem as imagens obsoletas:
  - pais_features_heatmap.png    → pais_ia_feature_importance.png
  - pais_comparacao_matrizes.png → pais_ia_matriz_confusao.png
  - pais_curva_aprendizado.png   → pais_ia_validacao_cruzada.png
"""

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

# -------------------------------------------------------------------------
# Dicionário: nome técnico da feature → descrição humana em português
# Usado em todos os gráficos para o leitor entender o que cada feature mede
# -------------------------------------------------------------------------

NOMES_FEATURES = {
    'pop_log':            'População da candidata\n(log de habitantes)',
    'snap_rio_km':        'Distância ao rio\nmais próximo (km)',
    'dist_fluvial_km':    'Distância fluvial\nà cidade PAIS (km)',
    'sobreposicao_pct':   'Sobreposição da rota\ncom cabo PAIS (%)',
    'origem_pop_log':     'População da cidade\nPAIS de origem (log)',
    'origem_capacidade':  'Capacidade Gbps\nda cidade origem',
    'origem_eh_hub':      'Origem é hub regional?\n(0=não, 1=sim)',
    'origem_status':      'Status da infovia origem\n(0=plan, 1=impl, 2=oper)',
}

# nome técnico → rótulo curto para eixos
NOMES_CURTOS = {
    'pop_log':            'População (log)',
    'snap_rio_km':        'Dist. ao rio (km)',
    'dist_fluvial_km':    'Dist. fluvial (km)',
    'sobreposicao_pct':   'Sobrep. cabo PAIS (%)',
    'origem_pop_log':     'Pop. origem (log)',
    'origem_capacidade':  'Capacidade origem',
    'origem_eh_hub':      'Origem é hub?',
    'origem_status':      'Status origem',
}

# Descrição dos tiers (classes do modelo)
DESC_TIER = {
    'TOP':   'Q4 (25% melhores): pop. alta + perto do rio + curto fluvial',
    'ALTO':  'Q3 (25%–50% melhores)',
    'MEDIO': 'Q2 (25%–50% piores)',
    'BAIXO': 'Q1 (25% piores): pop. baixa OU longe do rio',
}


# =========================================================================
# 1. Feature importance
# =========================================================================

def plot_feature_importance(metricas: dict, output_path: str) -> None:
    """
    Barra horizontal das features mais importantes.

    Agora com:
      - Nomes humanizados (não 'snap_rio_km' cru)
      - Descrição de cada feature à direita da barra
      - Caixa explicativa sobre o que é "importância Gini"
      - Subtítulo dizendo o que o modelo faz
    """
    imps = metricas['feature_importances']
    items = sorted(imps.items(), key=lambda x: x[1])
    feats_tec = [k for k, _ in items]
    vals      = [v for _, v in items]
    feats_hum = [NOMES_FEATURES.get(k, k).split('\n')[0] for k in feats_tec]

    fig, ax = plt.subplots(figsize=(14, 7))
    fig.patch.set_facecolor('white')

    cores = plt.cm.Greens(np.linspace(0.4, 0.85, len(vals)))
    bars = ax.barh(feats_hum, vals, color=cores, edgecolor='#0d4a3a',
                   linewidth=0.7)

    # valores numéricos nas barras
    for bar, v in zip(bars, vals):
        ax.text(v + 0.005, bar.get_y() + bar.get_height() / 2,
                f'{v:.3f}', va='center', fontsize=11, color='#0d4a3a',
                fontweight='bold')

    ax.set_xlabel('Importância da variável  (0 a 1 · quanto maior, mais decisiva · soma = 1,0)',
                  fontsize=11, color='#1f2937')
    ax.set_title(
        'Importância das variáveis para classificar o tier de prioridade '
        'de expansão',
        fontsize=13, fontweight='bold', color='#0d4a3a', pad=18,
    )
    ax.set_xlim(0, max(vals) * 1.30)
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.grid(True, axis='x', alpha=0.25)
    ax.tick_params(labelsize=10)

    # ---- card-legenda: o que cada variável mede ----
    # descrição em linguagem comum (para banca leiga), uma linha por variável
    descricao_var = {
        'snap_rio_km':       'distância da comunidade a um rio (↓ = melhor)',
        'pop_log':           'habitantes da comunidade (↑ = mais demanda)',
        'dist_fluvial_km':   'km de rio até a cidade PAIS (↓ = menos cabo)',
        'sobreposicao_pct':  'quanto repete cabo PAIS (↓ = expansão nova)',
        'origem_capacidade': 'Gbps disponíveis na cidade PAIS de partida',
        'origem_pop_log':    'tamanho da cidade PAIS de partida',
        'origem_status':     'infovia origem: opera / em obras / planejada',
        'origem_eh_hub':     'cidade de partida é um hub (centro)?',
    }
    # ordena da mais para a menos importante (casa com as barras, topo→base)
    ordenadas = sorted(imps.items(), key=lambda x: -x[1])
    linhas = [
        "LEGENDA — o que cada variável mede",
        "(ordem: da mais decisiva para a menos)",
        "──────────────────────────────────────────────",
    ]
    for nome_tec, val in ordenadas:
        nome_curto = NOMES_CURTOS.get(nome_tec, nome_tec)
        desc = descricao_var.get(nome_tec, '')
        linhas.append(f"{val:>4.0%}  {nome_curto}")
        linhas.append(f"      {desc}")
    legenda = '\n'.join(linhas)
    ax.text(0.985, 0.03, legenda, transform=ax.transAxes, fontsize=8,
            va='bottom', ha='right', family='monospace', color='#1f2937',
            bbox=dict(boxstyle='round,pad=0.6', facecolor='#f0fdf4',
                      edgecolor='#16a34a', linewidth=1.2, alpha=0.96))

    # ---- subtítulo / contexto do modelo ----
    fig.text(0.5, 0.94,
        f"Modelo: Random Forest com 200 árvores · 75 amostras · validação cruzada 5-fold "
        f"· Accuracy {metricas['accuracy_cv_mean']:.0%}",
        ha='center', fontsize=10, style='italic', color='#6b7280',
    )

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Feature importance salva em '{output_path}'")


# =========================================================================
# 2. Matriz de confusão (4×4)
# =========================================================================

def plot_confusion_matrix(metricas: dict, output_path: str) -> None:
    """
    Matriz de confusão 4×4 do classificador, em duas versões lado a lado:
      - absoluta (contagem)
      - normalizada por linha (recall por classe)

    Agora com:
      - Descrição do que é a matriz
      - Explicação do que significa estar na diagonal
      - Anotação das classes (TOP/ALTO/MEDIO/BAIXO)
      - Caixa lateral mostrando F1 por classe
    """
    classes = metricas['classes']
    cm = np.array(metricas['confusion_matrix'])
    cm_norm = cm.astype(float) / cm.sum(axis=1, keepdims=True).clip(min=1)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(17, 7))
    fig.patch.set_facecolor('white')

    # --- absoluta ---
    im1 = ax1.imshow(cm, cmap='Greens', aspect='auto', vmin=0)
    ax1.set_xticks(range(len(classes)))
    ax1.set_xticklabels(classes, rotation=0, fontsize=10)
    ax1.set_yticks(range(len(classes)))
    ax1.set_yticklabels(classes, fontsize=10)
    ax1.set_xlabel('Classe predita pelo modelo', fontsize=11, fontweight='bold')
    ax1.set_ylabel('Classe real (quartil de Score)', fontsize=11, fontweight='bold')
    ax1.set_title('Matriz de confusão — contagem absoluta',
                  fontsize=12, fontweight='bold', color='#0d4a3a')
    for i in range(len(classes)):
        for j in range(len(classes)):
            v = cm[i, j]
            cor = 'white' if v > cm.max() * 0.5 else '#1f2937'
            extra = ' ✓' if i == j else ''
            ax1.text(j, i, f"{v}{extra}", ha='center', va='center',
                     color=cor, fontsize=14, fontweight='bold')
    plt.colorbar(im1, ax=ax1, fraction=0.046, pad=0.04,
                 label='nº de candidatas')

    # destaca a diagonal com retângulos
    for i in range(len(classes)):
        ax1.add_patch(plt.Rectangle((i - 0.5, i - 0.5), 1, 1,
                                    fill=False, edgecolor='#fbbf24',
                                    linewidth=2.5, zorder=10))

    # --- normalizada por linha ---
    im2 = ax2.imshow(cm_norm, cmap='Blues', aspect='auto', vmin=0, vmax=1)
    ax2.set_xticks(range(len(classes)))
    ax2.set_xticklabels(classes, rotation=0, fontsize=10)
    ax2.set_yticks(range(len(classes)))
    ax2.set_yticklabels(classes, fontsize=10)
    ax2.set_xlabel('Classe predita pelo modelo', fontsize=11, fontweight='bold')
    ax2.set_ylabel('Classe real (quartil de Score)', fontsize=11, fontweight='bold')
    ax2.set_title('Normalizada por linha — recall por classe',
                  fontsize=12, fontweight='bold', color='#1f7ba8')
    for i in range(len(classes)):
        for j in range(len(classes)):
            v = cm_norm[i, j]
            cor = 'white' if v > 0.5 else '#1f2937'
            ax2.text(j, i, f'{v:.0%}', ha='center', va='center',
                     color=cor, fontsize=13, fontweight='bold')
    plt.colorbar(im2, ax=ax2, fraction=0.046, pad=0.04,
                 label='% de acerto por classe')

    for i in range(len(classes)):
        ax2.add_patch(plt.Rectangle((i - 0.5, i - 0.5), 1, 1,
                                    fill=False, edgecolor='#fbbf24',
                                    linewidth=2.5, zorder=10))

    # subtítulo no topo (sem card de explicação sobre a matriz)
    suptitle = (f"Performance do classificador  ·  Accuracy {metricas['accuracy_cv_mean']:.3f}  "
                f"·  F1 macro {metricas['f1_macro_cv_mean']:.3f}  "
                f"(validação cruzada 5-fold em {metricas['n_amostras']} candidatas)")
    fig.suptitle(suptitle, fontsize=12, fontweight='bold', y=0.99,
                 color='#0d4a3a')

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"Matriz de confusão salva em '{output_path}'")


# =========================================================================
# 3. CV scores (accuracy e F1 com erro)
# =========================================================================

def plot_cv_scores(metricas: dict, output_path: str) -> None:
    """
    Barra com erro mostrando accuracy e F1 macro em CV 5-fold.

    Agora com:
      - Linha de referência do chute aleatório (0.25 para 4 classes)
      - Caixa explicando o que é cada métrica
      - Sub-título dizendo como foi calculado
      - Anotações textuais com valores ± std
    """
    fig, ax = plt.subplots(figsize=(12, 7))
    fig.patch.set_facecolor('white')

    labels = ['Accuracy\n(acerto global)', 'F1 macro\n(média entre classes)']
    means  = [metricas['accuracy_cv_mean'], metricas['f1_macro_cv_mean']]
    stds   = [metricas['accuracy_cv_std'],  metricas['f1_macro_cv_std']]

    bars = ax.bar(labels, means, yerr=stds, capsize=18,
                  color=['#1e7a5a', '#1f7ba8'],
                  edgecolor=['#0d4a3a', '#0c4a6e'], linewidth=1.5,
                  width=0.55,
                  error_kw=dict(ecolor='#1f2937', linewidth=2, capthick=2))

    for bar, m, s in zip(bars, means, stds):
        ax.text(bar.get_x() + bar.get_width() / 2, m + s + 0.025,
                f'{m:.3f}\n± {s:.3f}',
                ha='center', fontsize=12, fontweight='bold', color='#1f2937')

    # linha do chute aleatório
    ax.axhline(0.25, linestyle='--', color='#dc2626', linewidth=1.5, alpha=0.8)
    ax.text(1.42, 0.27, 'chute aleatório (4 classes = 25%)',
            fontsize=10, color='#dc2626', style='italic', fontweight='bold')

    # linha do "perfeito"
    ax.axhline(1.0, linestyle=':', color='#16a34a', linewidth=1.2, alpha=0.6)
    ax.text(1.42, 0.98, 'modelo perfeito (100%)',
            fontsize=9, color='#16a34a', style='italic')

    ax.set_ylim(0, 1.10)
    ax.set_ylabel('Score (0 = pior, 1 = perfeito)', fontsize=12)
    ax.set_title(
        'Performance da IA — validação cruzada 5-fold estratificada',
        fontsize=14, fontweight='bold', color='#0d4a3a', pad=18,
    )
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.grid(True, axis='y', alpha=0.25)
    ax.tick_params(labelsize=10)

    # ---- subtítulo ----
    fig.text(0.5, 0.94,
        f'Random Forest · 200 árvores · profundidade 8 · class_weight=balanced  '
        f'·  alvo = quartil do Score de Expansão',
        ha='center', fontsize=10, style='italic', color='#6b7280',
    )

    plt.tight_layout(rect=[0, 0, 1, 0.93])
    plt.savefig(output_path, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()
    print(f"CV scores salvos em '{output_path}'")
