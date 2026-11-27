"""Calibração do orçamento de avaliações: repete as execuções do estágio principal
(mesmas estratégias e sementes) com um orçamento maior e histórico por geração, para
localizar onde o hipervolume para de crescer. Saídas em outputs/pareto/orcamento/.

    python scripts/pareto_orcamento.py [--sementes 5] [--n-evals 300000] [--procs 8]
    python scripts/pareto_orcamento.py --consolidar        # só recalcula tabelas e figura
"""
import argparse
import glob
import json
import os
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import config  # noqa: E402
import pareto_evolucao as evo  # noqa: E402
import pareto_experimento as pex  # noqa: E402
from analysis.evolutionary import history as H  # noqa: E402
from analysis.evolutionary import indicators as ind  # noqa: E402
from analysis.evolutionary.seeds import genes_da_topologia  # noqa: E402

GEN_ATUAL = evo.N_EVALS // evo.POP      # 300 gerações = orçamento do protocolo
LIMIARES = (0.99, 0.995, 0.999)         # frações do HV final que definem o platô


def carregar(pasta_runs, sementes):
    """Execuções gravadas com histórico: algoritmo, semente, X final limpo, hist e tempo."""
    runs = []
    for f in sorted(glob.glob(os.path.join(pasta_runs, '*.npz'))):
        d = np.load(f)
        if int(d['semente']) not in sementes:
            continue
        runs.append(dict(algoritmo=str(d['algoritmo']), semente=int(d['semente']), X=d['X'],
                         hist=H.desempacotar(d), tempo=float(d['tempo']), n_evals=int(d['n_evals'])))
    return runs


def regua(prob, df, E, out_pareto, alcance):
    """Mesma régua do relatório: ideal e nadir do front do estágio principal + TCC + PAIS puro."""
    F_ref = [np.load(os.path.join(out_pareto, f'front_principal_{alcance}km.npz'))['F_total']]
    for x in (np.zeros(prob.n_var, dtype=bool), genes_da_topologia(E, df)):
        F_ref.append(prob.objetivos_brutos(x)[None, :])
    return ind.normalizador(ind.front_referencia(F_ref))


def hv_por_geracao(hist, normalizar, passo):
    """HV dos 4 objetivos e HV de custo x população por geração: todas até GEN_ATUAL,
    depois de `passo` em `passo`, e sempre a última."""
    gens = [int(g) for g in hist['gen']]
    linhas = []
    for k, (g, F) in enumerate(zip(gens, hist['F'])):
        if g > GEN_ATUAL and g % passo and k != len(gens) - 1:
            continue
        Fn = normalizar(F)
        linhas.append(dict(gen=g, hv=ind.hipervolume(Fn), hv2=ind.hipervolume(Fn[:, [0, 2]])))
    return pd.DataFrame(linhas)


def geracao_limiar(curva, frac):
    """Primeira geração em que o HV atinge a fração dada do HV final da execução."""
    ok = curva.index[curva['hv'] >= frac * curva['hv'].iloc[-1]]
    return int(curva.loc[ok[0], 'gen']) if len(ok) else np.nan


def hv_limpo(prob, normalizar, X):
    """HV do front final limpo (X) na régua comum."""
    return ind.hipervolume(normalizar(prob.avaliar_bruto(np.atleast_2d(X))))


def resumir(runs, prob, normalizar, out_pareto, alcance, passo, runs_30k):
    """Curvas por execução e uma linha-resumo por execução: HV na geração 300 vs final,
    geração do platô, HV limpo (30 mil vs orçamento maior) e se o prefixo é o mesmo."""
    est = evo.estrategias(out_pareto)
    curvas, resumo = [], []
    for r in runs:
        c = hv_por_geracao(r['hist'], normalizar, passo)
        em = c[c['gen'] == GEN_ATUAL]
        hv300 = float(em['hv'].iloc[0]) if len(em) else np.nan
        hv2_300 = float(em['hv2'].iloc[0]) if len(em) else np.nan
        fim, ini = float(c['hv'].iloc[-1]), float(c['hv'].iloc[0])
        linha = dict(algoritmo=r['algoritmo'], semente=r['semente'], n_gen=int(c['gen'].iloc[-1]),
                     tempo_min=r['tempo'] / 60, hv_300=hv300, hv_final=fim,
                     hv2_300=hv2_300, hv2_final=float(c['hv2'].iloc[-1]),
                     fracao_300=hv300 / fim, ganho_apos_300_pct=100 * (fim - hv300) / (fim - ini))
        for frac in LIMIARES:
            linha[f'gen_{frac}'] = geracao_limiar(c, frac)
        linha['hv_limpo_final'] = hv_limpo(prob, normalizar, r['X'])
        cruz, init = est[r['algoritmo']]
        f30 = pex.caminho_run(out_pareto, alcance, pex.nome_config(r['algoritmo'], cruz, init), r['semente'])
        linha['hv_limpo_30k'] = hv_limpo(prob, normalizar, np.load(f30)['X']) if os.path.exists(f30) else np.nan
        h = runs_30k.get((r['algoritmo'], r['semente']))
        if h is not None:   # as primeiras 300 gerações devem ser as mesmas do estágio principal
            gens30 = [int(g) for g in h['gen']]
            if GEN_ATUAL in gens30:
                hv30 = ind.hipervolume(normalizar(h['F'][gens30.index(GEN_ATUAL)]))
                linha['prefixo_identico'] = bool(abs(hv30 - hv300) < 1e-9)
        c.insert(0, 'semente', r['semente'])
        c.insert(0, 'algoritmo', r['algoritmo'])
        curvas.append(c)
        resumo.append(linha)
    return pd.concat(curvas, ignore_index=True), pd.DataFrame(resumo)


def figura(curvas, resumo, out_dir):
    """Três painéis: HV, HV de custo x população e HV relativo ao final de cada execução,
    com a geração do orçamento atual marcada."""
    fig, axes = plt.subplots(1, 3, figsize=(17, 5))
    for ax, col, titulo in zip(axes[:2], ['hv', 'hv2'],
                               ['Hipervolume (4 objetivos)', 'Hipervolume de custo x população']):
        for alg, g in curvas.groupby('algoritmo'):
            q = g.groupby('gen')[col].quantile([0.25, 0.5, 0.75]).unstack()
            ax.plot(q.index, q[0.5], color=evo.CORES[alg], lw=1.6, label=evo.NOMES[alg])
            ax.fill_between(q.index, q[0.25], q[0.75], color=evo.CORES[alg], alpha=0.18, lw=0)
        ax.set_title(titulo)
    ax = axes[2]
    rel = curvas.merge(resumo[['algoritmo', 'semente', 'hv_final']], on=['algoritmo', 'semente'])
    rel['r'] = rel['hv'] / rel['hv_final']
    for alg, g in rel.groupby('algoritmo'):
        q = g.groupby('gen')['r'].median()
        ax.plot(q.index, q, color=evo.CORES[alg], lw=1.6, label=evo.NOMES[alg])
    for frac, ls in zip(LIMIARES, [':', '--', '-.']):
        ax.axhline(frac, color='grey', ls=ls, lw=0.9)
        ax.text(curvas['gen'].max(), frac, f' {100 * frac:g}%', va='center', fontsize=8, color='grey')
    ax.set_ylim(0.9, 1.005)
    ax.set_title('HV em relação ao HV final da própria execução (mediana)')
    for ax in axes:
        ax.axvline(GEN_ATUAL, color='k', ls='--', lw=1)
        ax.set_xlabel(f'Geração ({evo.POP} avaliações por geração)')
        ax.grid(alpha=0.3)
    axes[0].text(GEN_ATUAL, axes[0].get_ylim()[0], '  orçamento do protocolo\n  (30 mil avaliações)',
                 fontsize=8, va='bottom')
    axes[0].legend(loc='lower right')
    n_ev = int(curvas['gen'].max()) * evo.POP
    fig.suptitle(f'Calibração do orçamento: {resumo["semente"].nunique()} sementes por algoritmo, '
                 f'{n_ev:,} avaliações (mediana e IQR)'.replace(',', '.'))
    fig.tight_layout()
    fig.savefig(os.path.join(out_dir, 'orcamento_hv.png'), dpi=150)
    plt.close(fig)


def relatorio(resumo, out_dir):
    """Medianas por algoritmo em Markdown e JSON, com a sugestão de orçamento
    (menor múltiplo de 100 gerações que cobre a geração de 99,5% em todos)."""
    num = lambda v, d=3: ('{:.%df}' % d).format(v).replace('.', ',') if pd.notna(v) else 'n/d'
    mil = lambda n: f'{int(n):,}'.replace(',', '.')
    cols = ['hv_300', 'hv_final', 'fracao_300', 'ganho_apos_300_pct', 'hv_limpo_30k', 'hv_limpo_final',
            'tempo_min'] + [f'gen_{f}' for f in LIMIARES]
    med = resumo.groupby('algoritmo')[cols].median()
    gen_sug = int(np.ceil(np.nanmax(med['gen_0.995']) / 100) * 100)
    n_gen = int(resumo['n_gen'].max())
    pref = resumo['prefixo_identico'].sum() if 'prefixo_identico' in resumo else None
    linhas = ['# Calibração do orçamento de avaliações', '',
              f'- {resumo["semente"].nunique()} sementes por algoritmo (a partir de {evo.SEMENTE_INICIAL}), '
              f'{mil(n_gen * evo.POP)} avaliações ({n_gen} gerações), HV na régua do estágio principal.',
              f'- Orçamento do protocolo: {mil(evo.N_EVALS)} avaliações (geração {GEN_ATUAL}).']
    if pref is not None:
        linhas.append(f'- Prefixo idêntico ao estágio principal na geração {GEN_ATUAL}: '
                      f'{int(pref)}/{len(resumo)} execuções.')
    linhas += ['', '| Algoritmo | HV ger. 300 | HV final | HV(300)/HV(final) | ganho após 300 (% do total) '
               '| ger. 99% | ger. 99,5% | ger. 99,9% | HV limpo 30 mil | HV limpo final | min/execução |',
               '|---|---|---|---|---|---|---|---|---|---|---|']
    for alg, m in med.iterrows():
        linhas.append(f'| {evo.NOMES.get(alg, alg)} | {num(m["hv_300"])} | {num(m["hv_final"])} | '
                      f'{num(m["fracao_300"])} | {num(m["ganho_apos_300_pct"], 1)} | {num(m["gen_0.99"], 0)} | '
                      f'{num(m["gen_0.995"], 0)} | {num(m["gen_0.999"], 0)} | {num(m["hv_limpo_30k"])} | '
                      f'{num(m["hv_limpo_final"])} | {num(m["tempo_min"], 1)} |')
    linhas += ['', '- Sugestão de orçamento para cobrir 99,5% do HV final em todos os algoritmos (mediana): '
               f'{gen_sug} gerações = {mil(gen_sug * evo.POP)} avaliações.']
    with open(os.path.join(out_dir, 'orcamento_resumo.md'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(linhas) + '\n')
    with open(os.path.join(out_dir, 'orcamento_resumo.json'), 'w', encoding='utf-8') as fh:
        json.dump(dict(n_gen=n_gen, n_evals=n_gen * evo.POP, gen_atual=GEN_ATUAL,
                       sugestao_gen=gen_sug, sugestao_evals=gen_sug * evo.POP,
                       medianas=med.to_dict(orient='index')), fh, ensure_ascii=False, indent=1,
                  default=lambda v: None if pd.isna(v) else float(v))
    print('\n'.join(linhas))


def consolidar(out_dir, out_pareto, alcance, sementes, passo, pasta_runs=None, pasta_30k=None):
    """Lê as execuções, calcula HV por geração, grava CSVs, figura e resumo."""
    prob, df, E = evo.problema(alcance)
    normalizar = regua(prob, df, E, out_pareto, alcance)
    runs = carregar(pasta_runs or os.path.join(out_dir, 'runs'), sementes)
    if not runs:
        print('[orcamento] sem execuções gravadas')
        return
    pasta_30k = pasta_30k or config.output(os.path.join('pareto', 'evolucao', 'runs'))
    runs_30k = {(r['algoritmo'], r['semente']): r['hist'] for r in carregar(pasta_30k, sementes)} \
        if os.path.isdir(pasta_30k) else {}
    curvas, resumo = resumir(runs, prob, normalizar, out_pareto, alcance, passo, runs_30k)
    curvas.to_csv(os.path.join(out_dir, 'orcamento_curvas.csv'), index=False)
    resumo.to_csv(os.path.join(out_dir, 'orcamento_execucoes.csv'), index=False)
    figura(curvas, resumo, out_dir)
    relatorio(resumo, out_dir)
    print(f'[orcamento] {len(runs)} execuções; saídas em {os.path.relpath(out_dir, ROOT)}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sementes', type=int, default=5)
    ap.add_argument('--n-evals', type=int, default=10 * evo.N_EVALS)
    ap.add_argument('--procs', type=int, default=max(1, (os.cpu_count() or 2) - 4))
    ap.add_argument('--alcance', type=int, default=150)
    ap.add_argument('--passo', type=int, default=10,
                    help=f'espaçamento das gerações avaliadas depois da geração {GEN_ATUAL}')
    ap.add_argument('--consolidar', action='store_true', help='só consolida, sem rodar')
    ap.add_argument('--out', default=config.output(os.path.join('pareto', 'orcamento')))
    ap.add_argument('--pareto', default=config.output('pareto'),
                    help='pasta com triagem_melhores.json, o front e as execuções do estágio principal')
    ap.add_argument('--runs', default=None, help='pasta runs/ alternativa (testes)')
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    sementes = set(range(evo.SEMENTE_INICIAL, evo.SEMENTE_INICIAL + args.sementes))
    if not args.consolidar:
        for v in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
            os.environ[v] = '1'
        evo.rodar(args.out, args.pareto, args.procs, args.sementes, args.alcance, args.n_evals)
    consolidar(args.out, args.pareto, args.alcance, sementes, args.passo, args.runs)


if __name__ == '__main__':
    main()
