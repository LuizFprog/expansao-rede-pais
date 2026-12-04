"""
Dashboard de Pareto (docs/pais_pareto.html): página estática com abas.

  Front de Pareto / Front em 3D    cada ponto do front é uma topologia da expansão;
                                   clicar no ponto desenha no mapa os enlaces daquela
                                   topologia, acende as comunidades atendidas e mostra
                                   os 4 objetivos (dois gráficos 2D ou um gráfico 3D).
  Front por geração / Trilha da busca / Curvas de convergência / Relação entre objetivos
                                   evolução da busca gerada por scripts/pareto_evolucao.py;
                                   as abas só aparecem se o JSON da evolução existir.

Lê um front gravado pelo pipeline evolucionário (.npz com X e F já limpos) e
acrescenta três referências: PAIS sem expansão, heurística do TCC e árvore mínima.
Os dados calculados ficam em outputs/pareto/pareto_dashboard_dados.json;
--reusar-dados pula o cálculo (grafo de rios, traçados) e só renderiza o template.

Uso: python scripts/build_pareto_dashboard.py [--front outputs/pareto/front_principal_150km.npz]
         [--alcance 150] [--saida docs/pais_pareto.html] [--reusar-dados]
         [--evolucao outputs/pareto/evolucao/evolucao_dados.json]
"""

import argparse
import datetime
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import numpy as np
import pandas as pd

import config

TEMPLATE = os.path.join(ROOT, 'visualization', 'pareto_dashboard.html')
SAIDA = os.path.join(ROOT, 'docs', 'pais_pareto.html')
TITULO = 'Front de Pareto da expansão do PAIS'
DADOS_JSON = config.output(os.path.join('pareto', 'pareto_dashboard_dados.json'))
EVOLUCAO_JSON = config.output(os.path.join('pareto', 'evolucao', 'evolucao_dados.json'))
MAX_PONTOS = 250   # vértices por polilinha (decimação para o HTML ficar leve)
NOMES_ALG = {'nsga2': 'NSGA-II', 'nsga3': 'NSGA-III', 'moead': 'MOEA/D'}


def front_padrao(alcance):
    """Front do estágio principal da instância, se já exportado; senão o da Fase 1."""
    p = config.output(os.path.join('pareto', f'front_principal_{alcance:g}km.npz'))
    return p if os.path.exists(p) else config.output(os.path.join('pareto', 'front_fase1.npz'))


def decimar(pts):
    """Reduz uma polilinha a no máximo MAX_PONTOS vértices, mantendo as pontas."""
    if len(pts) <= MAX_PONTOS:
        return pts
    passo = math.ceil(len(pts) / MAX_PONTOS)
    return pts[::passo] + [pts[-1]]


def tracados(df, E_cand):
    """Polilinhas [lat, lon] das arestas PAIS e dos enlaces candidatos, todas pelo
    leito do rio (enlaces: traçado guardado em rotas_candidatas.json)."""
    from analysis.evolutionary import rotas
    from data.edges import arestas_pais
    from data.nodes import nos_pais
    from data.rivers import build_river_graph, fluvial_path_pais_pair, snap_pais_to_rivers
    print('  + grafo de rios e traçados pelo leito...')
    G_rivers, _ = build_river_graph(precision=3)
    coords = {n: (d['lat'], d['lon']) for n, d in nos_pais.items()}
    snap = snap_pais_to_rivers(G_rivers, coords, max_snap_km=300)
    cand_coords = {r.Cidade_Candidata: (float(r.Lat), float(r.Lon)) for r in df.itertuples()}
    coords.update(cand_coords)
    snap.update(snap_pais_to_rivers(G_rivers, cand_coords, max_snap_km=300))

    def pelo_rio(a, b):
        c = fluvial_path_pais_pair(G_rivers, snap, coords, a, b)
        if c is None:
            return [list(coords[a]), list(coords[b])]
        return decimar([[round(lat, 4), round(lon, 4)] for lon, lat in c])

    arestas = [dict(u=u, v=v, km=float(a['extensao_km']), status=a['status'], pts=pelo_rio(u, v))
               for u, v, a in arestas_pais]
    guardadas = {frozenset((r['u'], r['v'])): r['pts'] for r in rotas.carregar(df) if r['pts']}
    enlaces = []
    for g, r in E_cand.iterrows():
        pts = guardadas.get(frozenset((r['u'], r['v']))) or pelo_rio(r['u'], r['v'])
        enlaces.append(dict(g=int(g), u=r['u'], v=r['v'], tipo=r['tipo'],
                            km=float(r['km']), pts=pts))
    return arestas, enlaces


def descrever(problem, x, rotulo, ref, origem=None):
    """Uma topologia para o JSON: objetivos na escala e sentido originais, genes
    ativos, comunidades com caminho até o PAIS e o algoritmo que a encontrou."""
    from analysis import objectives
    S = objectives.servida(problem.decode(x))
    fo = problem.originais(problem.objetivos_brutos(x))[0]
    return dict(rotulo=rotulo, ref=ref, origem=origem, genes=[int(g) for g in np.flatnonzero(x)],
                custo=float(fo[0]), impacto=float(fo[1]), pop=float(fo[2]),
                robustez=float(fo[3]), n_enlaces=int(x.sum()), km_novo=float(problem._km[x].sum()),
                servidas=sorted(n for n, d in S.nodes(data=True) if d.get('papel') == 'candidata'))


def problema_com_tcc(alcance):
    """Problema da instância com os enlaces do TCC que passam do alcance acrescentados
    no fim (genes que o front nunca ativa): o TCC original vira representável."""
    from analysis.evolutionary.candidates import build_candidate_edges
    from analysis.evolutionary.problem import PAISProblem, montar_problema
    from analysis.evolutionary.seeds import genes_da_topologia
    problem, df, E = montar_problema(alcance, normalizar=False)
    E_tudo = build_candidate_edges(df, 1e9)
    ja = {frozenset(p) for p in zip(E['u'], E['v'])}
    tcc = E_tudo[genes_da_topologia(E_tudo, df, adaptar=False)]
    extra = tcc[[frozenset(p) not in ja for p in zip(tcc['u'], tcc['v'])]]
    E_ext = pd.concat([E, extra], ignore_index=True)
    E_ext.index.name = 'gene'
    pop = dict(zip(df['Cidade_Candidata'], df['Populacao']))
    return PAISProblem(problem.G_pais, E_ext, pop), df, len(E)


def solucoes(problem, df, X, origem=None, n_busca=None):
    """Front + referências (PAIS puro, TCC original, MST da instância), sem duplicatas,
    ordenado por custo. n_busca = genes da instância (os demais são só do TCC)."""
    from analysis.evolutionary.seeds import genes_da_topologia, genes_mst
    n_busca = n_busca or problem.n_var
    X = np.hstack([X, np.zeros((len(X), problem.n_var - X.shape[1]), dtype=bool)])
    por_genes = {}
    for k, x in enumerate(X):
        por_genes[tuple(np.flatnonzero(x))] = descrever(
            problem, x, '', None, None if origem is None else str(origem[k]))
    mst = np.zeros(problem.n_var, dtype=bool)
    mst[:n_busca] = genes_mst(problem.E_cand.iloc[:n_busca])
    refs = [('PAIS sem expansão', 'pais', np.zeros(problem.n_var, dtype=bool)),
            ('Heurística do TCC (hub-and-spoke)', 'tcc',
             genes_da_topologia(problem.E_cand, df, adaptar=False)),
            ('Árvore geradora mínima (MST)', 'mst', mst)]
    for rotulo, ref, x in refs:
        por_genes[tuple(np.flatnonzero(x))] = descrever(problem, x, rotulo, ref)
    linhas = sorted(por_genes.values(), key=lambda r: r['custo'])
    n = 0
    for i, r in enumerate(linhas):
        r['id'] = i
        if not r['rotulo']:
            n += 1
            alg = NOMES_ALG.get(r.get('origem'), r.get('origem'))
            r['rotulo'] = f'Topologia {n}' + (f' · {alg}' if alg else '')
    return linhas


def carregar_json(path):
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def carregar_tracados_cache(alcance, n_enlaces):
    """pais, candidatas e enlaces do JSON anterior, se for do mesmo alcance
    (os traçados só dependem do alcance, não do front)."""
    if not os.path.exists(DADOS_JSON):
        return None
    d = carregar_json(DADOS_JSON)
    m = d.get('meta', {})
    if m.get('alcance_km') != alcance or m.get('n_enlaces') != n_enlaces or m.get('tracado') != 'rio':
        return None
    return d['pais'], d['candidatas'], d['enlaces']


def calcular_dados(front_path, alcance, titulo):
    """Monta o JSON do front (mapa, candidatas, enlaces, topologias) a partir de um .npz."""
    from data.nodes import nos_pais
    d = np.load(front_path)
    X = np.atleast_2d(d['X']).astype(bool)
    origem = d['origem'].astype(str) if 'origem' in d.files else None
    n_total = int(d['n_total']) if 'n_total' in d.files else int(len(X))
    problem, df, n_busca = problema_com_tcc(alcance)
    E_cand = problem.E_cand
    print(f'  + front: {len(X)} topologias (de {n_total} não dominadas) de '
          f'{os.path.relpath(front_path, ROOT)}')
    sols = solucoes(problem, df, X, origem, n_busca)
    cache = carregar_tracados_cache(alcance, len(E_cand))
    if cache:
        pais, candidatas, enlaces = cache
        print('  + traçados reaproveitados do JSON anterior (mesmo alcance)')
    else:
        arestas, enlaces = tracados(df, E_cand)
        pais = {'nos': [dict(id=n, lat=a['lat'], lon=a['lon'],
                             hub=a.get('tipo') == 'Hub_Regional',
                             pop=float(a.get('populacao_atendida', 0)) * 1000)
                        for n, a in nos_pais.items()],
                'arestas': arestas}
        candidatas = [dict(id=r.Cidade_Candidata, lat=float(r.Lat), lon=float(r.Lon),
                           pop=float(r.Populacao), uf=str(r.UF), origem=r.Cidade_PAIS_Origem,
                           viab=str(r.Viabilidade)) for r in df.itertuples()]
    return {
        'meta': {'titulo': titulo, 'fonte': os.path.relpath(front_path, ROOT),
                 'n_front': int(len(X)), 'n_total': n_total, 'alcance_km': alcance,
                 'gerado_em': datetime.datetime.now().strftime('%d/%m/%Y %H:%M'),
                 'n_candidatas': int(len(df)), 'n_enlaces': int(len(E_cand)), 'tracado': 'rio'},
        'pais': pais,
        'candidatas': candidatas,
        'enlaces': enlaces,
        'solucoes': sols,
    }


def renderizar(dados, saida, evolucao=None):
    """Injeta os JSONs no template (DADOS = front; EVOLUCAO = evolução ou null) e grava a página."""
    with open(TEMPLATE, encoding='utf-8') as fh:
        html = fh.read()
    js = lambda d: json.dumps(d, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    html = html.replace('/*__DADOS__*/', f'const DADOS = {js(dados)};\n'
                                         f'const EVOLUCAO = {js(evolucao) if evolucao else "null"};')
    os.makedirs(os.path.dirname(saida), exist_ok=True)
    with open(saida, 'w', encoding='utf-8') as fh:
        fh.write(html)


def construir(front=None, alcance=150.0, titulo=TITULO, saida=SAIDA, reusar_dados=False,
              evolucao=EVOLUCAO_JSON):
    """Calcula (ou reaproveita) os dados do front, anexa a evolução se existir e
    grava a página. Devolve o caminho gravado."""
    print('=' * 60)
    print(' Dashboard de Pareto (um mapa por ponto do front)')
    print('=' * 60)
    if reusar_dados and os.path.exists(DADOS_JSON):
        dados = carregar_json(DADOS_JSON)
        print(f'  + dados reaproveitados de {os.path.relpath(DADOS_JSON, ROOT)}')
    else:
        dados = calcular_dados(front or front_padrao(alcance), alcance, titulo)
        with open(DADOS_JSON, 'w', encoding='utf-8') as fh:
            json.dump(dados, fh, ensure_ascii=False)
    evo = carregar_json(evolucao) if evolucao and os.path.exists(evolucao) else None
    renderizar(dados, saida, evo)
    n_pts = (sum(len(e['pts']) for e in dados['enlaces'])
             + sum(len(a['pts']) for a in dados['pais']['arestas']))
    print(f"  + {len(dados['solucoes'])} topologias (front + referências), "
          f"{len(dados['enlaces'])} enlaces candidatos, {len(dados['pais']['arestas'])} "
          f"arestas PAIS, {n_pts:,} vértices de traçado")
    if evo:
        print(f"  + abas de evolução: {len(evo['algoritmos'])} algoritmos, "
              f"{evo['meta']['n_sementes']} sementes, {len(evo['final']['F'])} soluções no front de referência "
              f"({os.path.relpath(evolucao, ROOT)})")
    else:
        print('  + sem abas de evolução (gere o JSON com scripts/pareto_evolucao.py --consolidar)')
    print(f'\nDashboard salvo em: {saida}')
    print(f'Tamanho: {os.path.getsize(saida) / 1024:.0f} KB')
    return saida


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--front', default=None,
                    help='front .npz (padrão: front_principal_<alcance>km.npz, senão front_fase1.npz)')
    ap.add_argument('--alcance', type=float, default=150.0)
    ap.add_argument('--saida', default=SAIDA)
    ap.add_argument('--titulo', default=TITULO)
    ap.add_argument('--reusar-dados', action='store_true',
                    help='só renderiza o template com o JSON já calculado')
    ap.add_argument('--evolucao', default=EVOLUCAO_JSON,
                    help='JSON de scripts/pareto_evolucao.py para as abas de evolução ("" para omitir)')
    args = ap.parse_args()
    construir(args.front, args.alcance, args.titulo, args.saida, args.reusar_dados, args.evolucao)


if __name__ == '__main__':
    main()
