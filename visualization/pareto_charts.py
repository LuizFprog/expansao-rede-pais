"""
Gráficos do front de Pareto da expansão (matplotlib, fundo branco).
"""

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def plot_front_2d(df, marcadores, path, titulo='Front de Pareto da expansão'):
    """Duas projeções do front (custo x população; cabo novo x população), cor =
    robustez, tamanho = cabo novo. marcadores: lista de dicts com os 4 objetivos,
    'rotulo', 'marker' e 'color' (soluções de referência, ex. TCC e PAIS puro)."""
    fig, axes = plt.subplots(1, 2, figsize=(14, 6), constrained_layout=True)
    imp_max = max(float(df['impacto_ambiental'].max()), 1.0)
    tam = 20 + 180 * df['impacto_ambiental'] / imp_max
    eixos = [('custo', 1e9, 'Custo total (R$ bilhões)'),
             ('impacto_ambiental', 1e3, 'Cabo novo lançado (mil km)')]
    for ax, (col, esc, rotulo) in zip(axes, eixos):
        sc = ax.scatter(df[col] / esc, df['populacao_atendida'] / 1e6,
                        c=df['robustez'], s=tam, cmap='viridis', alpha=0.85,
                        edgecolors='white', linewidths=0.5)
        for m in marcadores:
            ax.scatter(m[col] / esc, m['populacao_atendida'] / 1e6,
                       marker=m['marker'], s=240, c=m['color'],
                       edgecolors='black', linewidths=1.2, zorder=5)
            ax.annotate(m['rotulo'], (m[col] / esc, m['populacao_atendida'] / 1e6),
                        xytext=(9, 9), textcoords='offset points',
                        fontsize=10, fontweight='bold')
        ax.set_xlabel(rotulo)
        ax.set_ylabel('População atendida (milhões de hab.)')
        ax.grid(alpha=0.3)
    cb = fig.colorbar(sc, ax=axes, shrink=0.9, pad=0.02)
    cb.set_label('Robustez (conectividade algébrica normalizada)')
    fig.suptitle(titulo, fontsize=14, fontweight='bold')
    axes[0].text(0.02, 0.98, 'Tamanho do ponto = cabo novo. Cada ponto é uma topologia.',
                 transform=axes[0].transAxes, fontsize=9, color='gray', va='top')
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_boxplots(df, metrica, grupo, faceta, path, titulo=None):
    """Boxplots de `metrica` por `grupo` (ex.: algoritmo), um painel por valor de
    `faceta` (ex.: caso de teste). Serve para DTLZ e para os estágios do PAIS."""
    facetas = sorted(df[faceta].unique())
    fig, axes = plt.subplots(1, len(facetas), figsize=(4.2 * len(facetas), 4.6),
                             squeeze=False, constrained_layout=True)
    for ax, f in zip(axes[0], facetas):
        sub = df[df[faceta] == f]
        grupos = sorted(sub[grupo].unique())
        ax.boxplot([sub[sub[grupo] == g][metrica].to_numpy() for g in grupos])
        ax.set_xticks(range(1, len(grupos) + 1), grupos)
        ax.set_title(str(f))
        ax.grid(alpha=0.3, axis='y')
    axes[0][0].set_ylabel(metrica)
    if titulo:
        fig.suptitle(titulo, fontweight='bold')
    fig.savefig(path, dpi=150)
    plt.close(fig)
