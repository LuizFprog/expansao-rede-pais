"""
Pós-processamento hub-and-spoke: conecta as comunidades candidatas com o
MENOR comprimento total de infraestrutura (árvore geradora mínima enraizada
no rio).

Regra de construção (algoritmo de Prim):
  - Cada comunidade liga-se ao ponto mais próximo já disponível: um vizinho
    já conectado ou o próprio acesso ao rio, o que exigir menos cabo. Se um
    vizinho está mais perto que o rio, a ligação é ao vizinho.
  - A cada passo entra a comunidade de menor custo de conexão. O resultado
    é o arranjo que liga todas com o menor comprimento total de cabo.
  - A atração gravitacional F = (pop_u × pop_v) / d² (Tinbergen, 1962) é
    registrada em cada ligação entre comunidades como métrica de coesão e
    para identificar os hubs (as comunidades que concentram vizinhas).

Todas as candidatas terminam conectadas. Os papéis emergem da árvore:
    - direto:   ligado ao rio, sem filhos (comunidade isolada).
    - gateway:  ligado ao rio, com filhos (porta de entrada de um grupo).
    - hub:      ligado a um vizinho, com filhos (concentra as vizinhas).
    - terminal: ligado a um vizinho, sem filhos (ponta do grupo).

API:
    df_hs = cluster_hub_spoke(df_propostas)
    stats = hub_spoke_stats(df_hs)
    print_hub_spoke_report(df_hs, stats)
"""

import pandas as pd

from data.rivers import haversine_km


def cluster_hub_spoke(
    df_propostas: pd.DataFrame,
    alcance_km: float = 150.0,
    verbose: bool = True,
) -> pd.DataFrame:
    """
    Organiza as comunidades candidatas numa topologia hub-and-spoke
    definida pelo modelo gravitacional e ancorada na rede PAIS existente.

    A GRAVIDADE vem primeiro: cada comunidade liga-se ao hub de MAIOR
    atração F = (pop_u × pop_h) / d² (Tinbergen, 1962), e não ao ponto
    simplesmente mais próximo. A DISTÂNCIA entra depois, apenas como
    alcance máximo de uma ligação (alcance_km): se nenhum hub existente
    está dentro do alcance, a comunidade vira ela mesma um hub.

    As comunidades são processadas da mais populosa para a menos populosa,
    de forma que as de maior massa se estabeleçam como hubs e as menores
    gravitem para elas (refletindo a importância regional). Cada hub (e cada
    comunidade isolada) conecta-se à MALHA PAIS pelo rio, ligando-se à sua
    cidade PAIS de origem pela distância fluvial real. Assim toda comunidade
    tem um caminho até a rede existente: spoke → hub → cidade PAIS.

    Returns:
      DataFrame com 6 colunas novas:
        Parent:             nome do hub (se spoke) ou da cidade PAIS de
                            origem (se hub/isolada) ao qual se conecta.
        Tipo_No:            'hub' | 'direto' | 'terminal'.
        Dist_Conexao_km:    comprimento da ligação (distância fluvial à
                            cidade PAIS se hub/isolada; distância ao hub se
                            spoke).
        Gravidade_Conexao:  atração F = (pop_spoke × pop_hub) / d² da
                            ligação spoke→hub (0 para hub/isolada).
        N_Filhos:           quantos spokes ligam a este hub.
        Profundidade:       1 = hub/isolada (na malha PAIS); 2 = spoke.
    """
    if df_propostas is None or len(df_propostas) == 0:
        return df_propostas

    df = df_propostas.copy()
    df['Parent']             = None
    df['Tipo_No']            = None
    df['Dist_Conexao_km']    = 0.0
    df['Gravidade_Conexao']  = 0.0
    df['N_Filhos']           = 0
    df['Profundidade']       = 0

    # índice auxiliar por nome
    nodes = {}
    for idx, row in df.iterrows():
        nodes[row['Cidade_Candidata']] = {
            'idx':          idx,
            'lat':          float(row['Lat']),
            'lon':          float(row['Lon']),
            'pop':          float(row['Populacao']),
            'origem':       row['Cidade_PAIS_Origem'],
            'dist_fluvial': float(row['Dist_Fluvial_km']),
        }
    nomes_cand = set(nodes.keys())

    # ---- Topologia gravitacional: gravidade primeiro, distância depois ----
    #   Processa da comunidade mais populosa para a menos populosa. Cada uma
    #   liga-se ao HUB já eleito de MAIOR atração F = (pop_u × pop_h) / d²,
    #   desde que dentro do alcance. Se nenhum hub está no alcance, ela mesma
    #   vira hub e conecta-se à malha PAIS pela sua cidade de origem (pelo
    #   rio). Assim as comunidades maiores concentram as vizinhas e todos os
    #   hubs ficam ancorados na rede existente.
    ordem = (df.sort_values('Populacao', ascending=False)
               ['Cidade_Candidata'].tolist())
    hubs = {}
    for nome_u in ordem:
        u = nodes[nome_u]
        melhor_h, melhor_d, melhor_f = None, None, -1.0
        for nome_h, h in hubs.items():
            d = haversine_km(u['lat'], u['lon'], h['lat'], h['lon'])
            if d > alcance_km:
                continue
            f = u['pop'] * h['pop'] / max(d, 0.1) ** 2   # atração gravitacional
            if f > melhor_f:
                melhor_f, melhor_d, melhor_h = f, d, nome_h

        if melhor_h is not None:   # spoke: liga-se ao hub de maior atração
            df.at[u['idx'], 'Parent']            = melhor_h
            df.at[u['idx'], 'Dist_Conexao_km']   = round(melhor_d, 2)
            df.at[u['idx'], 'Gravidade_Conexao'] = round(melhor_f, 1)
            df.at[u['idx'], 'Profundidade']      = 2
        else:                      # hub: conecta-se à malha PAIS pelo rio
            df.at[u['idx'], 'Parent']          = u['origem']
            df.at[u['idx'], 'Dist_Conexao_km'] = round(u['dist_fluvial'], 2)
            df.at[u['idx'], 'Profundidade']    = 1
            hubs[nome_u] = u

    # ---- Contagem de spokes e papéis ----
    #   Spoke = liga-se a outra candidata (um hub). Hub/isolada = liga-se a
    #   uma cidade PAIS (não está no conjunto de candidatas).
    filhos = (df[df['Parent'].isin(nomes_cand)]
                .groupby('Parent').size().to_dict())
    for nome, n in nodes.items():
        nf = int(filhos.get(nome, 0))
        df.at[n['idx'], 'N_Filhos'] = nf
        if df.at[n['idx'], 'Parent'] in nomes_cand:
            papel = 'terminal'                       # spoke
        else:
            papel = 'hub' if nf > 0 else 'direto'    # ligado à malha PAIS
        df.at[n['idx'], 'Tipo_No'] = papel

    if verbose:
        vc = df['Tipo_No'].value_counts()
        km_total = df['Dist_Conexao_km'].sum()
        print(f"  Hub-and-spoke gravitacional (alcance {alcance_km:.0f} km): "
              f"{vc.get('hub', 0)} hubs · "
              f"{vc.get('direto', 0)} isoladas · "
              f"{vc.get('terminal', 0)} spokes · "
              f"{km_total:.0f} km de cabo · 100% conectadas")

    return df


# ---------------------------------------------------------------------------
# Resumo numérico
# ---------------------------------------------------------------------------

def hub_spoke_stats(df: pd.DataFrame) -> dict:
    """Resumo numérico da topologia."""
    vc = df['Tipo_No'].value_counts()
    liga_malha = df['Tipo_No'].isin(['hub', 'direto'])
    spokes = df['Tipo_No'] == 'terminal'

    return {
        'algoritmo':              'hub_spoke_gravitacional',
        'n_candidatas':           int(len(df)),
        'pct_conectadas':         100.0,
        'n_diretos':              int(vc.get('direto', 0)),
        'n_gateways':             0,
        'n_hubs':                 int(vc.get('hub', 0)),
        'n_terminais':            int(vc.get('terminal', 0)),
        'n_arvores':              int(vc.get('hub', 0)),
        'profundidade_max':       int(df['Profundidade'].max()),
        'km_links_terrestres':    round(float(
            df.loc[spokes, 'Dist_Conexao_km'].sum()), 1),
        'km_acessos_rio':         round(float(
            df.loc[liga_malha, 'Dist_Conexao_km'].sum()), 1),
    }


def print_hub_spoke_report(df: pd.DataFrame, stats: dict) -> None:
    """Imprime relatório com as árvores formadas."""
    print("\n" + "=" * 72)
    print(" TOPOLOGIA HUB-AND-SPOKE (modelo gravitacional)")
    print("=" * 72)
    km_total = stats['km_links_terrestres'] + stats['km_acessos_rio']
    n_malha = stats['n_hubs'] + stats['n_diretos']
    print(f"  Comunidades conectadas:       {stats['n_candidatas']} (100%)")
    print(f"  Hubs (concentram vizinhas):   {stats['n_hubs']}")
    print(f"  Spokes (ligados a um hub):    {stats['n_terminais']}")
    print(f"  Isoladas (sem hub no alcance):{stats['n_diretos']:>4}")
    print(f"  Ligadas à malha PAIS (rio):   {n_malha}")
    print(f"  Cabo spoke→hub:               {stats['km_links_terrestres']} km")
    print(f"  Cabo hub→PAIS (fluvial):      {stats['km_acessos_rio']} km")
    print(f"  Cabo TOTAL:                   {km_total:.1f} km")

    hubs = df[df['Tipo_No'] == 'hub']
    if len(hubs) > 0:
        print()
        print("  Hubs e seus spokes:")
        hubs_ord = sorted(
            hubs['Cidade_Candidata'],
            key=lambda n: -int(df.loc[df['Cidade_Candidata'] == n,
                                      'N_Filhos'].iloc[0]))
        spokes = {}
        for _, r in df[df['Tipo_No'] == 'terminal'].iterrows():
            spokes.setdefault(r['Parent'], []).append(r)
        for hub in hubs_ord:
            nf = int(df.loc[df['Cidade_Candidata'] == hub, 'N_Filhos'].iloc[0])
            print(f"    {hub[:28]:<28} · {nf} spoke{'s' if nf > 1 else ''}")
            for r in spokes.get(hub, []):
                print(f"       → {r['Cidade_Candidata'][:26]:<26} "
                      f"{r['Dist_Conexao_km']:>6.1f} km")
