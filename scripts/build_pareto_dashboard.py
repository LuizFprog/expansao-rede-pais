"""
Dashboard de Pareto: página estática (docs/pais_pareto.html) em que cada ponto
do front é uma topologia da expansão; clicar no ponto desenha no mapa os enlaces
daquela topologia, acende as comunidades atendidas e mostra os 4 objetivos.

Lê um front gravado pelo pipeline evolucionário (.npz com X e F já limpos) e
acrescenta três referências: PAIS sem expansão, heurística do TCC e árvore mínima.
Os dados calculados ficam em outputs/pareto/pareto_dashboard_dados.json;
--reusar-dados pula o cálculo (grafo de rios, traçados) e só renderiza o template.

Uso: python scripts/build_pareto_dashboard.py [--front outputs/pareto/front_fase1.npz]
         [--alcance 150] [--saida docs/pais_pareto.html] [--reusar-dados]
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

import config

TEMPLATE = os.path.join(ROOT, 'visualization', 'pareto_dashboard.html')
DADOS_JSON = config.output(os.path.join('pareto', 'pareto_dashboard_dados.json'))
MAX_PONTOS = 250   # vértices por polilinha (decimação para o HTML ficar leve)


def decimar(pts):
    """Reduz uma polilinha a no máximo MAX_PONTOS vértices, mantendo as pontas."""
    if len(pts) <= MAX_PONTOS:
        return pts
    passo = math.ceil(len(pts) / MAX_PONTOS)
    return pts[::passo] + [pts[-1]]


def tracados(df, E_cand):
    """Polilinhas [lat, lon] das arestas PAIS (pelo rio) e dos enlaces candidatos:
    comunidade→PAIS pelo rio, comunidade↔comunidade em linha reta."""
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
    enlaces = []
    for g, r in E_cand.iterrows():
        pts = (pelo_rio(r['u'], r['v']) if r['tipo'] == 'cand_pais'
               else [list(coords[r['u']]), list(coords[r['v']])])
        enlaces.append(dict(g=int(g), u=r['u'], v=r['v'], tipo=r['tipo'],
                            km=float(r['km']), pts=pts))
    return arestas, enlaces


def descrever(problem, x, f, rotulo, ref):
    """Uma topologia para o JSON: objetivos no sentido original, genes ativos e
    comunidades com caminho até o PAIS."""
    from analysis import objectives
    S = objectives.servida(problem.decode(x))
    fo = f * problem.SINAL
    return dict(rotulo=rotulo, ref=ref, genes=[int(g) for g in np.flatnonzero(x)],
                custo=float(fo[0]), impacto=float(fo[1]), pop=float(fo[2]),
                robustez=float(fo[3]), n_enlaces=int(x.sum()),
                servidas=sorted(n for n, d in S.nodes(data=True) if d.get('papel') == 'candidata'))


def solucoes(problem, df, X, F):
    """Front + referências (PAIS puro, TCC, MST), sem duplicatas, ordenado por custo."""
    from analysis.evolutionary.seeds import genes_da_topologia, genes_mst
    por_genes = {}
    for x, f in zip(X, F):
        por_genes[tuple(np.flatnonzero(x))] = descrever(problem, x, f, '', None)
    refs = [('PAIS sem expansão', 'pais', np.zeros(problem.n_var, dtype=bool)),
            ('Heurística do TCC (hub-and-spoke)', 'tcc', genes_da_topologia(problem.E_cand, df)),
            ('Árvore geradora mínima (MST)', 'mst', genes_mst(problem.E_cand))]
    for rotulo, ref, x in refs:
        f = problem.evaluate(x[None, :])[0]
        por_genes[tuple(np.flatnonzero(x))] = descrever(problem, x, f, rotulo, ref)
    linhas = sorted(por_genes.values(), key=lambda r: r['custo'])
    n = 0
    for i, r in enumerate(linhas):
        r['id'] = i
        if not r['rotulo']:
            n += 1
            r['rotulo'] = f'Topologia {n}'
    return linhas


def calcular_dados(front_path, alcance, titulo):
    """Monta o JSON completo do dashboard a partir de um front gravado."""
    from analysis.evolutionary.problem import montar_problema
    from data.nodes import nos_pais
    d = np.load(front_path)
    X, F = np.atleast_2d(d['X']).astype(bool), np.atleast_2d(d['F'])
    problem, df, E_cand = montar_problema(alcance)
    print(f'  + front: {len(X)} topologias de {os.path.relpath(front_path, ROOT)}')
    sols = solucoes(problem, df, X, F)
    arestas, enlaces = tracados(df, E_cand)
    return {
        'meta': {'titulo': titulo, 'fonte': os.path.relpath(front_path, ROOT),
                 'n_front': int(len(X)), 'alcance_km': alcance,
                 'gerado_em': datetime.datetime.now().strftime('%d/%m/%Y %H:%M'),
                 'n_candidatas': int(len(df))},
        'pais': {'nos': [dict(id=n, lat=a['lat'], lon=a['lon'],
                              hub=a.get('tipo') == 'Hub_Regional',
                              pop=float(a.get('populacao_atendida', 0)) * 1000)
                         for n, a in nos_pais.items()],
                 'arestas': arestas},
        'candidatas': [dict(id=r.Cidade_Candidata, lat=float(r.Lat), lon=float(r.Lon),
                            pop=float(r.Populacao), uf=str(r.UF), origem=r.Cidade_PAIS_Origem,
                            viab=str(r.Viabilidade)) for r in df.itertuples()],
        'enlaces': enlaces,
        'solucoes': sols,
    }


def renderizar(dados, saida):
    """Injeta o JSON no template e grava a página."""
    with open(TEMPLATE, encoding='utf-8') as fh:
        html = fh.read()
    js = json.dumps(dados, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    html = html.replace('/*__DADOS__*/', 'const DADOS = ' + js + ';')
    os.makedirs(os.path.dirname(saida), exist_ok=True)
    with open(saida, 'w', encoding='utf-8') as fh:
        fh.write(html)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--front', default=config.output(os.path.join('pareto', 'front_fase1.npz')))
    ap.add_argument('--alcance', type=float, default=150.0)
    ap.add_argument('--saida', default=os.path.join(ROOT, 'docs', 'pais_pareto.html'))
    ap.add_argument('--titulo', default='Front de Pareto da expansão do PAIS')
    ap.add_argument('--reusar-dados', action='store_true',
                    help='só renderiza o template com o JSON já calculado')
    args = ap.parse_args()

    print('=' * 60)
    print(' Dashboard de Pareto (um mapa por ponto do front)')
    print('=' * 60)
    if args.reusar_dados and os.path.exists(DADOS_JSON):
        with open(DADOS_JSON, encoding='utf-8') as fh:
            dados = json.load(fh)
        print(f'  + dados reaproveitados de {os.path.relpath(DADOS_JSON, ROOT)}')
    else:
        dados = calcular_dados(args.front, args.alcance, args.titulo)
        with open(DADOS_JSON, 'w', encoding='utf-8') as fh:
            json.dump(dados, fh, ensure_ascii=False)
    renderizar(dados, args.saida)
    n_pts = (sum(len(e['pts']) for e in dados['enlaces'])
             + sum(len(a['pts']) for a in dados['pais']['arestas']))
    print(f"  + {len(dados['solucoes'])} topologias (front + referências), "
          f"{len(dados['enlaces'])} enlaces candidatos, {len(dados['pais']['arestas'])} "
          f"arestas PAIS, {n_pts:,} vértices de traçado")
    print(f'\nDashboard salvo em: {args.saida}')
    print(f'Tamanho: {os.path.getsize(args.saida) / 1024:.0f} KB')


if __name__ == '__main__':
    main()
