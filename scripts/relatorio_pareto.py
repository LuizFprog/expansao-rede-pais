"""
Relatório comparativo do protocolo experimental: boxplots de HV e IGD+ por
algoritmo (um painel por instância), tabelas de medianas e IQR com marcação dos
pares significativos, matrizes de coverage, curva de custo-benefício do front
final e um resumo em Markdown. Lê o que existir em outputs/pareto/ (estágios
principal, instancias e dtlz) e escreve em outputs/pareto/relatorio/.

Uso: python scripts/relatorio_pareto.py [--front outputs/pareto/front_principal_150km.npz]
"""

import argparse
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config
from analysis.evolutionary.problem import montar_problema
from analysis.evolutionary.seeds import genes_da_topologia
from pareto_fase1 import custo_beneficio
from visualization.pareto_charts import plot_boxplots

NOMES = {'nsga2': 'NSGA-II', 'nsga3': 'NSGA-III', 'moead': 'MOEA/D'}
INDICADORES = ['hv', 'igd_plus', 'spacing', 'max_spread']


def md(df, index=True):
    """Tabela Markdown simples, sem depender do pacote tabulate."""
    d = df.reset_index() if index else df
    cols = [str(c) for c in d.columns]

    def cel(v):
        if isinstance(v, (float, np.floating)):
            return f'{v:.4g}' if abs(v) < 1e4 else f'{v:,.0f}'
        return str(v)
    linhas = ['| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)]
    linhas += ['| ' + ' | '.join(cel(v) for v in row) + ' |' for row in d.itertuples(index=False)]
    return chr(10).join(linhas)


def carregar_estagios(out_dir):
    """Indicadores por execução dos estágios de comparação, com a instância."""
    partes = []
    for f in sorted(glob.glob(os.path.join(out_dir, '*_alcance*_indicadores.csv'))):
        nome = os.path.basename(f)
        estagio, alcance = nome.split('_alcance')[0], int(nome.split('_alcance')[1].split('_')[0])
        if estagio == 'triagem':
            continue
        t = pd.read_csv(f)
        t['instancia'] = f'{alcance} km'
        t['estagio'] = estagio
        partes.append(t)
    return pd.concat(partes, ignore_index=True) if partes else None


def tabela_resumo(tab):
    """Mediana e IQR de cada indicador por instância e algoritmo."""
    g = tab.groupby(['instancia', 'algoritmo'])
    med = g[INDICADORES + ['n_solucoes']].median()
    iqr = g[INDICADORES].quantile(.75) - g[INDICADORES].quantile(.25)
    out = med.copy()
    for m in INDICADORES:
        out[m] = [f'{a:.4f} ({b:.4f})' for a, b in zip(med[m], iqr[m])]
    out['n_solucoes'] = med['n_solucoes'].round(0).astype(int)
    out.index = out.index.set_levels(out.index.levels[1].map(lambda a: NOMES.get(a, a)), level=1)
    return out


def tabela_testes(out_dir):
    """Pares significativos por instância e indicador (Wilcoxon pareado + Holm)."""
    linhas = []
    for f in sorted(glob.glob(os.path.join(out_dir, '*_alcance*_testes.csv'))):
        nome = os.path.basename(f)
        if nome.startswith('triagem'):
            continue
        alcance = int(nome.split('_alcance')[1].split('_')[0])
        t = pd.read_csv(f)
        for r in t.itertuples():
            linhas.append(dict(instancia=f'{alcance} km', indicador=r.metrica,
                               A=NOMES.get(r.A, r.A), B=NOMES.get(r.B, r.B),
                               p_holm=r.p_holm, A12_A_melhor=r.A12_A_melhor,
                               significativo=r.significativo))
    return pd.DataFrame(linhas)


def curva_custo_beneficio(front_path, alcance, rel_dir):
    """Curva de custo-benefício do front final (fração do ganho de população do
    TCC vs. custo) e figura com o front, os pontos da curva e as referências."""
    d = np.load(front_path)
    prob, df, _ = montar_problema(float(alcance))
    F = prob.originais(d['F_total'] if 'F_total' in d.files else d['F'])
    front = pd.DataFrame(F, columns=prob.NOMES_OBJ)
    X = d['X_total'] if 'X_total' in d.files else d['X']
    front['km_novo'] = X.astype(float) @ prob._km
    front['comunidades_servidas'] = 0
    refs = {}
    for nome, x in [('pais', np.zeros(prob.n_var, dtype=bool)),
                    ('tcc', genes_da_topologia(prob.E_cand, df))]:
        refs[nome] = dict(zip(prob.NOMES_OBJ, prob.originais(prob.objetivos_brutos(x))[0]))
    curva = pd.DataFrame(custo_beneficio(front, refs['pais'], refs['tcc']))
    curva = curva.drop(columns=['comunidades_servidas'])
    curva.to_csv(os.path.join(rel_dir, 'curva_custo_beneficio.csv'), index=False)

    fig, ax = plt.subplots(figsize=(8, 5.5), constrained_layout=True)
    ax.scatter(front['custo'] / 1e9, front['populacao_atendida'] / 1e6, s=10, c='#9ca3af',
               alpha=0.5, label=f'front final ({len(front)} topologias)')
    ax.scatter(curva['custo'] / 1e9, curva['populacao_atendida'] / 1e6, s=90, c='#0f6b5c',
               edgecolors='black', zorder=5, label='mais barata para cada fração do ganho')
    for r in curva.itertuples():
        ax.annotate(f'{r.fracao_ganho_pop:.0%}  ({r.custo_extra_pct_do_tcc:.0f}% do custo extra)',
                    (r.custo / 1e9, r.populacao_atendida / 1e6), xytext=(10, -4),
                    textcoords='offset points', fontsize=9)
    for nome, m, c in [('pais', 's', '#f59e0b'), ('tcc', '*', '#ef4444')]:
        ax.scatter(refs[nome]['custo'] / 1e9, refs[nome]['populacao_atendida'] / 1e6, marker=m,
                   s=200, c=c, edgecolors='black', zorder=6,
                   label='PAIS sem expansão' if nome == 'pais' else 'heurística do TCC')
    ax.set_xlabel('Custo total (R$ bilhões)')
    ax.set_ylabel('População atendida (milhões de hab.)')
    ax.set_title('Custo-benefício da expansão no front final', fontweight='bold')
    ax.grid(alpha=0.3)
    ax.legend(fontsize=9, loc='lower right')
    fig.savefig(os.path.join(rel_dir, 'curva_custo_beneficio.png'), dpi=150)
    plt.close(fig)
    return curva, refs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--front', default=config.output(os.path.join('pareto', 'front_principal_150km.npz')))
    ap.add_argument('--alcance', type=int, default=150)
    args = ap.parse_args()
    out_dir = config.output('pareto')
    rel_dir = os.path.join(out_dir, 'relatorio')
    os.makedirs(rel_dir, exist_ok=True)
    linhas_md = ['# Protocolo experimental: resumo dos resultados', '']

    tab = carregar_estagios(out_dir)
    if tab is not None:
        tab['algoritmo'] = tab['algoritmo'].map(lambda a: NOMES.get(a, a))
        for m in ('hv', 'igd_plus'):
            plot_boxplots(tab, m, 'algoritmo', 'instancia', os.path.join(rel_dir, f'boxplot_{m}.png'),
                          f'PAIS: {m} por algoritmo ({tab["semente"].nunique()} sementes)')
        resumo = tabela_resumo(tab.assign(algoritmo=tab['algoritmo'].map(
            {v: k for k, v in NOMES.items()}).fillna(tab['algoritmo'])))
        resumo.to_csv(os.path.join(rel_dir, 'tabela_indicadores.csv'))
        linhas_md += ['## Problema real (mediana e, entre parênteses, IQR)', '', md(resumo), '']
        testes = tabela_testes(out_dir)
        if len(testes):
            testes.to_csv(os.path.join(rel_dir, 'tabela_testes.csv'), index=False)
            sig = testes[testes['significativo']]
            linhas_md += ['## Pares significativos (Wilcoxon pareado por semente, Holm, α = 0,05)', '',
                   md(sig, index=False), '']
        for f in sorted(glob.glob(os.path.join(out_dir, '*_alcance*_coverage.csv'))):
            alc = os.path.basename(f).split('_alcance')[1].split('_')[0]
            cov = pd.read_csv(f, index_col=0).rename(index=NOMES, columns=NOMES)
            linhas_md += [f'## Coverage C(linha, coluna), {alc} km', '', md(cov.round(3)), '']

    dtlz = os.path.join(out_dir, 'dtlz', 'dtlz_indicadores.csv')
    if os.path.exists(dtlz):
        t = pd.read_csv(dtlz)
        t['algoritmo'] = t['algoritmo'].map(lambda a: NOMES.get(a, a))
        res = t.groupby(['caso', 'algoritmo'])[['hv', 'igd_plus', 'n_solucoes']].median().round(4)
        linhas_md += ['## Validação em DTLZ (medianas, 30 sementes)', '', md(res), '']

    if os.path.exists(args.front):
        curva, refs = curva_custo_beneficio(args.front, args.alcance, rel_dir)
        linhas_md += ['## Curva de custo-benefício do front final', '',
               'Fração do ganho de população do TCC alcançada pela topologia mais barata do front; '
               f'custo extra em % do custo extra do TCC (R$ {(refs["tcc"]["custo"] - refs["pais"]["custo"]) / 1e6:,.0f} mi).',
               '', md(curva, index=False), '']

    with open(os.path.join(rel_dir, 'relatorio.md'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(linhas_md))
    print('\n'.join(linhas_md))
    print(f'\nRelatório e figuras em {os.path.relpath(rel_dir, ROOT)}')


if __name__ == '__main__':
    main()
