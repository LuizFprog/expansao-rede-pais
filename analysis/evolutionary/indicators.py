"""
Indicadores de qualidade de fronts (hipervolume, IGD+, spacing, maximum spread,
coverage set) e testes estatísticos para comparar configurações.
"""

import numpy as np
import pandas as pd
from pymoo.indicators.hv import HV
from pymoo.indicators.igd_plus import IGDPlus
from pymoo.util.nds.non_dominated_sorting import NonDominatedSorting
from scipy import stats


def front_referencia(fronts):
    """União não dominada de vários fronts (minimização): o front de referência
    quando o verdadeiro é desconhecido."""
    F = np.vstack([np.atleast_2d(f) for f in fronts])
    return F[NonDominatedSorting().do(F, only_non_dominated_front=True)]


def normalizador(F_ref):
    """Ideal e nadir do front de referência; devolve a função que leva F a [0, 1]."""
    ideal, nadir = F_ref.min(0), F_ref.max(0)
    escala = np.where(nadir > ideal, nadir - ideal, 1.0)
    return lambda F: (np.atleast_2d(F) - ideal) / escala


def hipervolume(Fn, ref=1.1):
    """Hipervolume do front normalizado com ponto de referência (ref, ..., ref);
    pontos que não dominam a referência são ignorados. Maior é melhor."""
    Fn = np.atleast_2d(Fn)
    Fn = Fn[np.all(Fn < ref, axis=1)]
    if len(Fn) == 0:
        return 0.0
    return float(HV(ref_point=np.full(Fn.shape[1], ref))(Fn))


def igd_plus(Fn, Fref_n):
    """IGD+ em relação ao front de referência normalizado. Menor é melhor."""
    return float(IGDPlus(Fref_n)(np.atleast_2d(Fn)))


def spacing(Fn):
    """Spacing (Schott, 1995): desvio padrão da distância L1 de cada solução à
    vizinha mais próxima. Menor é mais uniforme."""
    Fn = np.atleast_2d(Fn)
    if len(Fn) < 2:
        return 0.0
    D = np.abs(Fn[:, None, :] - Fn[None, :, :]).sum(-1)
    np.fill_diagonal(D, np.inf)
    d = D.min(1)
    return float(np.sqrt(((d - d.mean()) ** 2).sum() / (len(d) - 1)))


def maximum_spread(Fn):
    """Maximum Spread (Zitzler, 1999): extensão do front, norma das amplitudes
    por objetivo. Maior é mais abrangente."""
    Fn = np.atleast_2d(Fn)
    return float(np.sqrt(((Fn.max(0) - Fn.min(0)) ** 2).sum()))


def coverage(A, B):
    """Coverage Set C(A, B) (Zitzler e Thiele, 1999): fração de B dominada ou
    igualada por alguma solução de A."""
    A, B = np.atleast_2d(A), np.atleast_2d(B)
    return float(np.all(A[:, None, :] <= B[None, :, :], axis=2).any(0).mean())


def indicadores(F, normalizar, Fref_n):
    """Os quatro indicadores de um front F (escala original) contra a referência."""
    Fn = normalizar(F)
    return {'hv': hipervolume(Fn), 'igd_plus': igd_plus(Fn, Fref_n),
            'spacing': spacing(Fn), 'max_spread': maximum_spread(Fn),
            'n_solucoes': int(len(Fn))}


def a12(x, y):
    """Tamanho de efeito A12 de Vargha e Delaney: P(x > y) + 0,5 P(x = y)."""
    x, y = np.asarray(x)[:, None], np.asarray(y)[None, :]
    return float((x > y).mean() + 0.5 * (x == y).mean())


def holm(pvals):
    """Correção de Holm para comparações múltiplas; devolve os p ajustados."""
    p = np.asarray(pvals, dtype=float)
    adj, atual = np.empty(len(p)), 0.0
    for k, i in enumerate(np.argsort(p)):
        atual = max(atual, (len(p) - k) * p[i])
        adj[i] = min(1.0, atual)
    return adj


def comparar_grupos(df, metrica, grupo, pareado_por=None, maior_melhor=True):
    """Kruskal-Wallis entre os grupos e, par a par, Wilcoxon pareado (mesmas
    sementes, via pareado_por) ou Mann-Whitney, com Holm e A12 (A melhor que B)."""
    grupos = {}
    for g, d in df.groupby(grupo):
        d = d.sort_values(pareado_por) if pareado_por else d
        grupos[g] = d[metrica].to_numpy(dtype=float)
    nomes = list(grupos)
    kw = stats.kruskal(*grupos.values()) if len(nomes) > 2 else None
    linhas = []
    for i in range(len(nomes)):
        for j in range(i + 1, len(nomes)):
            x, y = grupos[nomes[i]], grupos[nomes[j]]
            if pareado_por and len(x) == len(y):
                teste = 'wilcoxon_pareado'
                p = (stats.wilcoxon(x, y, zero_method='zsplit').pvalue
                     if np.any(x != y) else 1.0)
            else:
                teste = 'mann_whitney'
                p = stats.mannwhitneyu(x, y, alternative='two-sided').pvalue
            linhas.append({'A': nomes[i], 'B': nomes[j], 'teste': teste, 'p': float(p),
                           'A12_A_melhor': a12(x, y) if maior_melhor else a12(y, x),
                           'mediana_A': float(np.median(x)),
                           'mediana_B': float(np.median(y))})
    out = pd.DataFrame(linhas)
    if len(out):
        out['p_holm'] = holm(out['p'])
        out['significativo'] = out['p_holm'] < 0.05
    return kw, out
