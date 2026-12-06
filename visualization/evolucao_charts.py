"""
Gráficos da evolução da busca ao longo das gerações e da relação entre os
objetivos (matplotlib, fundo branco, para a dissertação).
"""

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from scipy.stats import spearmanr

CORES_ALG = {'NSGA-II': '#0f6b5c', 'MOEA/D': '#b86f14', 'NSGA-III': '#6d4fa3'}


def _banda(ax, g, med, q1, q3, cor, rotulo, estilo='-'):
    """Linha da mediana com a faixa interquartil sombreada."""
    ax.plot(g, med, estilo, color=cor, lw=1.8, label=rotulo)
    ax.fill_between(g, q1, q3, color=cor, alpha=0.18, lw=0)


def plot_evolucao_curvas(curvas, path, titulo=None):
    """Evolução ao longo das gerações (mediana e IQR entre sementes, uma cor por
    algoritmo): hipervolume dos 4 objetivos, hipervolume de custo x população,
    custo para 50% e 90% do ganho de população do TCC e nº de não dominadas.
    curvas: colunas algoritmo, gen e <metrica>_{med,q1,q3}."""
    fig, axes = plt.subplots(2, 2, figsize=(12.5, 8.4), constrained_layout=True)
    paineis = [('hv', 'Hipervolume (4 objetivos)'),
               ('hv2', 'Hipervolume de custo x população'),
               ('custo', 'Custo para atingir 50% (cheia) e 90% (tracejada)\n'
                         'do ganho de população do TCC (R$ bi)'),
               ('n_nd', 'Soluções não dominadas na população')]
    for ax, (m, rot) in zip(axes.ravel(), paineis):
        for alg, sub in curvas.groupby('algoritmo'):
            sub = sub.sort_values('gen')
            cor = CORES_ALG.get(alg)
            if m == 'custo':
                _banda(ax, sub['gen'], sub['custo_50_med'] / 1e9, sub['custo_50_q1'] / 1e9,
                       sub['custo_50_q3'] / 1e9, cor, f'{alg} 50%')
                _banda(ax, sub['gen'], sub['custo_90_med'] / 1e9, sub['custo_90_q1'] / 1e9,
                       sub['custo_90_q3'] / 1e9, cor, f'{alg} 90%', '--')
            else:
                _banda(ax, sub['gen'], sub[f'{m}_med'], sub[f'{m}_q1'], sub[f'{m}_q3'], cor, alg)
        ax.set_title(rot, fontsize=11)
        ax.set_xlabel('Geração')
        ax.grid(alpha=0.3)
    axes[0, 0].legend(fontsize=9)
    axes[1, 0].legend(fontsize=8, ncol=2)
    if titulo:
        fig.suptitle(titulo, fontweight='bold')
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_evolucao_3d(frames, path, titulo=None,
                     gens_destaque=(1, 2, 3, 5, 10, 20, 50, 100, 200, 300)):
    """Trilha da busca: custo x população x geração (z em log), um painel por
    algoritmo, cor = geração. frames: {alg: {'gens': [...], 'F': [arrays no
    sentido original]}} de uma execução representativa."""
    n = len(frames)
    fig = plt.figure(figsize=(6.2 * n, 5.8))
    for k, (alg, fr) in enumerate(frames.items(), 1):
        ax = fig.add_subplot(1, n, k, projection='3d')
        gens = np.asarray(fr['gens'])
        gmax = max(float(np.log10(gens.max())), 1e-9)
        for i, g in enumerate(gens):
            if g not in gens_destaque and i != len(gens) - 1:
                continue
            F = fr['F'][i]
            ax.scatter(F[:, 0] / 1e9, F[:, 2] / 1e6, np.full(len(F), np.log10(g)),
                       color=plt.cm.viridis(np.log10(g) / gmax), s=9, alpha=0.85,
                       depthshade=False)
        ax.set_xlabel('Custo (R$ bi)', labelpad=6)
        ax.set_ylabel('População (mi hab.)', labelpad=6)
        ax.set_zlabel('Geração', labelpad=6)
        zt = [1, 3, 10, 30, 100, 300]
        ax.set_zticks(np.log10(zt))
        ax.set_zticklabels(zt)
        ax.set_title(alg, fontweight='bold')
        ax.view_init(elev=22, azim=-58)
    if titulo:
        fig.suptitle(titulo, fontweight='bold')
    fig.savefig(path, dpi=150, bbox_inches='tight')
    plt.close(fig)


def plot_unificado_3d(fronts, path, titulo=None):
    """Os 4 objetivos num gráfico só: custo, população e conectividade espectral nos eixos e impacto
    novo na cor; um painel por algoritmo. fronts: {alg: array no sentido original}."""
    n = len(fronts)
    fig = plt.figure(figsize=(6.2 * n, 5.8))
    vmax = max(float(F[:, 1].max()) for F in fronts.values()) / 1e3 or 1.0
    sc = None
    for k, (alg, F) in enumerate(fronts.items(), 1):
        ax = fig.add_subplot(1, n, k, projection='3d')
        sc = ax.scatter(F[:, 0] / 1e9, F[:, 2] / 1e6, F[:, 3], c=F[:, 1] / 1e3, cmap='plasma',
                        vmin=0, vmax=vmax, s=16, alpha=0.9, depthshade=False)
        ax.set_xlabel('Custo (R$ bi)', labelpad=6)
        ax.set_ylabel('População (mi hab.)', labelpad=6)
        ax.set_zlabel('Conectividade espectral (lambda_2)', labelpad=6)
        ax.set_title(f'{alg} ({len(F)} soluções)', fontweight='bold')
        ax.view_init(elev=20, azim=-50)
    fig.colorbar(sc, ax=fig.axes, shrink=0.65, pad=0.03, label='Impacto ambiental (mil km ponderados)')
    if titulo:
        fig.suptitle(titulo, fontweight='bold')
    fig.savefig(path, dpi=150, bbox_inches='tight')
    plt.close(fig)


def plot_relacao_objetivos(F_orig, grupos, path, titulo=None):
    """Matriz de dispersão dos 4 objetivos no front final (sentido original):
    histogramas na diagonal, dispersões abaixo e Spearman acima; cor = grupo."""
    nomes = ['Custo (R$ bi)', 'Impacto (mil km pond.)', 'População (mi)', 'Conectividade lambda_2']
    V = np.asarray(F_orig, dtype=float) / np.array([1e9, 1e3, 1e6, 1.0])
    grupos = np.asarray(grupos)
    gs = list(dict.fromkeys(grupos))
    fig, axes = plt.subplots(4, 4, figsize=(11.5, 11.5), constrained_layout=True)
    for i in range(4):
        for j in range(4):
            ax = axes[i, j]
            if i == j:
                for g in gs:
                    ax.hist(V[grupos == g, i], bins=25, alpha=0.6, color=CORES_ALG.get(g), label=g)
            elif i > j:
                for g in gs:
                    ax.scatter(V[grupos == g, j], V[grupos == g, i], s=5, alpha=0.45,
                               color=CORES_ALG.get(g), linewidths=0)
            else:
                rho = spearmanr(V[:, j], V[:, i]).correlation
                ax.text(0.5, 0.5, f'rho = {rho:+.2f}', ha='center', va='center', fontsize=19,
                        fontweight='bold', color='#0f6b5c' if abs(rho) < 0.9 else '#a8412f')
                ax.set_axis_off()
            if i == 3 and j < 3:
                ax.set_xlabel(nomes[j])
            if j == 0:
                ax.set_ylabel(nomes[i])
            ax.grid(alpha=0.25)
    axes[0, 0].legend(fontsize=8)
    if titulo:
        fig.suptitle(titulo, fontweight='bold')
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_relacao_evolucao(curvas, pares, path, titulo=None):
    """Spearman de cada par de objetivos ao longo das gerações (mediana entre
    sementes), um painel por algoritmo. pares: lista de (coluna, rótulo)."""
    algs = list(dict.fromkeys(curvas['algoritmo']))
    fig, axes = plt.subplots(1, len(algs), figsize=(5.6 * len(algs), 4.8), sharey=True,
                             constrained_layout=True)
    axes = np.atleast_1d(axes)
    for ax, alg in zip(axes, algs):
        sub = curvas[curvas['algoritmo'] == alg].sort_values('gen')
        for col, rot in pares:
            ax.plot(sub['gen'], sub[col], lw=1.7, label=rot)
        ax.axhline(0, color='gray', lw=0.8)
        ax.set_ylim(-1.05, 1.05)
        ax.set_xlabel('Geração')
        ax.set_title(alg, fontweight='bold')
        ax.grid(alpha=0.3)
    axes[0].set_ylabel('Spearman entre os objetivos no front')
    axes[-1].legend(fontsize=8, loc='lower left')
    if titulo:
        fig.suptitle(titulo, fontweight='bold')
    fig.savefig(path, dpi=150)
    plt.close(fig)
