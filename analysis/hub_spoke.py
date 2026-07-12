"""
Pós-processamento hub-and-spoke (Sprint 7 — revisão 3: árvore de conexões).

Evolução do algoritmo:
  rev. 1: clusterizava todas as candidatas (inclusive as próximas do rio)
          — conceitualmente errado.
  rev. 2: próximas = conexão direta; distantes agrupavam em polos com teto
          de 50 km — mas o teto deixava 16 polos isolados, sem arranjo
          coletivo de conexão.
  rev. 3 (atual): TODAS as candidatas terminam conectadas, numa ÁRVORE
          enraizada no rio, construída pelo algoritmo de Prim (árvore
          geradora mínima):

  - PRÓXIMAS do rio (VIÁVEL < 5 km, INTERMEDIÁRIO 5–30 km): ligam-se
    diretamente ao rio (custo = snap próprio). Não encadeiam entre si.
  - DISTANTES (DIFÍCIL, INVIÁVEL): entram na árvore uma a uma, sempre pela
    ligação mais barata disponível — ou o nó mais próximo já conectado
    (próxima OU distante), ou o rio pelo próprio snap, o que for MENOR.
    Sem teto: a regra min(vizinho, rio) é autolimitada (nenhuma ligação
    sai mais cara que o snap do próprio nó).

  Papéis emergem da estrutura da árvore:
    - direto:   sem filhos, ligado ao rio (próxima OU distante cujo snap
                era mais curto que qualquer vizinho).
    - gateway:  próxima do rio COM filhos — porta de entrada no rio para
                uma cadeia de distantes.
    - hub:      distante COM filhos — concentra as vizinhas; pode haver
                mais de um hub por grupo (hubs intermediários na cadeia).
    - terminal: sem filhos, ligado a outro nó (ponta da cadeia).

A atração gravitacional F = (pop_filho × pop_pai) / d² (Tinbergen, 1962)
é registrada para cada ligação nó→nó como métrica de coesão.

API:
    df_hs = cluster_hub_spoke(df_propostas)
    stats = hub_spoke_stats(df_hs)
    print_hub_spoke_report(df_hs, stats)
"""

import pandas as pd

from data.rivers import haversine_km

VIABILIDADES_PROXIMAS = ('VIÁVEL', 'INTERMEDIÁRIO')


def cluster_hub_spoke(
    df_propostas: pd.DataFrame,
    verbose: bool = True,
) -> pd.DataFrame:
    """
    Constrói a árvore de conexões enraizada no rio, guiada por atração
    gravitacional (via conservadora: a distância decide rio vs terra; a
    gravidade decide a qual vizinho ligar, elegendo os concentradores).

    Returns:
      DataFrame com 6 colunas novas:
        Parent:             'RIO' ou nome do nó pai na árvore.
        Tipo_No:            'direto' | 'gateway' | 'hub' | 'terminal'.
        Dist_Conexao_km:    comprimento da ligação até o pai
                            (snap se pai = RIO; haversine se pai = nó).
        Gravidade_Conexao:  atração F = (pop_filho × pop_pai) / d² que
                            DEFINIU a ligação (0 se pai = RIO).
        N_Filhos:           quantos nós ligam diretamente a este.
        Profundidade:       nível na árvore (1 = ligado ao rio).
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
            'idx':     idx,
            'lat':     float(row['Lat']),
            'lon':     float(row['Lon']),
            'pop':     float(row['Populacao']),
            'snap':    float(row['Snap_Rio_km']),
            'proxima': row['Viabilidade'] in VIABILIDADES_PROXIMAS,
        }

    # ---- 1. Próximas do rio: já nascem na árvore, ligadas ao RIO ----
    in_tree = {}
    for nome, n in nodes.items():
        if n['proxima']:
            df.at[n['idx'], 'Parent']          = 'RIO'
            df.at[n['idx'], 'Dist_Conexao_km'] = round(n['snap'], 2)
            df.at[n['idx'], 'Profundidade']    = 1
            in_tree[nome] = n

    # ---- 2. Distantes: liga ao rio OU a um vizinho já conectado ----
    #   A DISTÂNCIA decide rio vs terra: um nó só liga a um vizinho se ele
    #     estiver mais perto que o próprio acesso ao rio (candidatos d < snap).
    #   A ATRAÇÃO GRAVITACIONAL decide A QUAL vizinho: entre os candidatos,
    #     escolhe o de maior F = (pop_u × pop_v) / d². Isso faz as comunidades
    #     maiores e mais centrais emergirem como concentradores (hubs).
    #   Processa em ordem decrescente de Score, para que as candidatas
    #   prioritárias se estabeleçam primeiro na árvore.
    ordem = (df[~df['Viabilidade'].isin(VIABILIDADES_PROXIMAS)]
                 .sort_values('Score_Expansao', ascending=False)
                 ['Cidade_Candidata'].tolist())
    for nome_u in ordem:
        u = nodes[nome_u]
        snap = u['snap']
        melhor_v, melhor_d, melhor_f = None, None, -1.0
        for nome_v, v in in_tree.items():
            d = haversine_km(u['lat'], u['lon'], v['lat'], v['lon'])
            if d >= snap:
                continue
            f = u['pop'] * v['pop'] / max(d, 0.1) ** 2   # atração gravitacional
            if f > melhor_f:
                melhor_f, melhor_d, melhor_v = f, d, nome_v

        if melhor_v is not None:
            parent, custo = melhor_v, melhor_d
            p = nodes[parent]
            df.at[u['idx'], 'Profundidade'] = int(df.at[p['idx'], 'Profundidade']) + 1
            df.at[u['idx'], 'Gravidade_Conexao'] = round(melhor_f, 1)
        else:
            parent, custo = 'RIO', snap
            df.at[u['idx'], 'Profundidade'] = 1
        df.at[u['idx'], 'Parent']          = parent
        df.at[u['idx'], 'Dist_Conexao_km'] = round(custo, 2)
        in_tree[nome_u] = u

    # ---- 3. Contagem de filhos e papéis ----
    filhos = df[df['Parent'] != 'RIO'].groupby('Parent').size().to_dict()
    for nome, n in nodes.items():
        nf = int(filhos.get(nome, 0))
        df.at[n['idx'], 'N_Filhos'] = nf
        if nf == 0:
            papel = 'direto' if df.at[n['idx'], 'Parent'] == 'RIO' else 'terminal'
        else:
            papel = 'gateway' if n['proxima'] else 'hub'
        df.at[n['idx'], 'Tipo_No'] = papel

    if verbose:
        vc = df['Tipo_No'].value_counts()
        print(f"  Árvore gravitacional (rev.4): "
              f"{vc.get('direto', 0)} diretos · "
              f"{vc.get('gateway', 0)} gateways · "
              f"{vc.get('hub', 0)} hubs · "
              f"{vc.get('terminal', 0)} terminais · "
              f"profundidade máx. {int(df['Profundidade'].max())} · "
              f"100% conectadas")

    return df


# ---------------------------------------------------------------------------
# Resumo numérico
# ---------------------------------------------------------------------------

def _descendentes(df: pd.DataFrame) -> dict:
    """Conta os descendentes totais (recursivo) de cada nó."""
    children = {}
    for _, row in df[df['Parent'] != 'RIO'].iterrows():
        children.setdefault(row['Parent'], []).append(row['Cidade_Candidata'])

    memo = {}

    def conta(nome):
        if nome in memo:
            return memo[nome]
        total = 0
        for c in children.get(nome, []):
            total += 1 + conta(c)
        memo[nome] = total
        return total

    return {nome: conta(nome) for nome in df['Cidade_Candidata']}


def hub_spoke_stats(df: pd.DataFrame) -> dict:
    """Resumo numérico da árvore (rev. 3)."""
    vc = df['Tipo_No'].value_counts()
    liga_rio = df['Parent'] == 'RIO'
    raizes_com_filhos = df[liga_rio & (df['N_Filhos'] > 0)]

    return {
        'algoritmo':              'arvore_gravitacional_rev4',
        'n_candidatas':           int(len(df)),
        'pct_conectadas':         100.0,
        'n_diretos':              int(vc.get('direto', 0)),
        'n_gateways':             int(vc.get('gateway', 0)),
        'n_hubs':                 int(vc.get('hub', 0)),
        'n_terminais':            int(vc.get('terminal', 0)),
        'n_arvores':              int(len(raizes_com_filhos)),
        'profundidade_max':       int(df['Profundidade'].max()),
        'km_links_terrestres':    round(float(
            df.loc[df['Parent'] != 'RIO', 'Dist_Conexao_km'].sum()), 1),
        'km_acessos_rio':         round(float(
            df.loc[liga_rio, 'Dist_Conexao_km'].sum()), 1),
    }


def print_hub_spoke_report(df: pd.DataFrame, stats: dict) -> None:
    """Imprime relatório com as árvores formadas."""
    print("\n" + "=" * 72)
    print(" PÓS-PROCESSAMENTO HUB-AND-SPOKE (rev. 3 — árvore de conexões)")
    print("=" * 72)
    print(f"  Candidatas conectadas:        {stats['n_candidatas']} (100%)")
    print(f"  Diretos (ligados ao rio):     {stats['n_diretos']}")
    print(f"  Gateways (próximas c/ cadeia):{stats['n_gateways']:>4}")
    print(f"  Hubs (distantes c/ filhos):   {stats['n_hubs']}")
    print(f"  Terminais (pontas de cadeia): {stats['n_terminais']}")
    print(f"  Grupos (árvores c/ ≥2 nós):   {stats['n_arvores']}")
    print(f"  Profundidade máxima:          {stats['profundidade_max']} níveis")
    print(f"  Km de ligações nó→nó:         {stats['km_links_terrestres']}")
    print(f"  Km de acessos diretos ao rio: {stats['km_acessos_rio']}")

    desc = _descendentes(df)
    raizes = df[(df['Parent'] == 'RIO') & (df['N_Filhos'] > 0)]
    if len(raizes) > 0:
        print()
        print("  Árvores formadas (raiz → nº de descendentes):")
        raizes_ord = sorted(raizes['Cidade_Candidata'],
                            key=lambda n: -desc.get(n, 0))
        for raiz in raizes_ord:
            papel = df.loc[df['Cidade_Candidata'] == raiz, 'Tipo_No'].iloc[0]
            print(f"    {raiz[:28]:<28} ({papel})  ·  "
                  f"{desc[raiz]} descendente{'s' if desc[raiz] > 1 else ''}")
            # cadeia: imprime filhos diretos e indiretos com indentação
            children = {}
            for _, r in df[df['Parent'] != 'RIO'].iterrows():
                children.setdefault(r['Parent'], []).append(r)

            def imprime(nome, nivel):
                for r in children.get(nome, []):
                    print(f"       {'  ' * nivel}→ "
                          f"{r['Cidade_Candidata'][:26]:<26} "
                          f"{r['Dist_Conexao_km']:>6.1f} km  "
                          f"({r['Tipo_No']})")
                    imprime(r['Cidade_Candidata'], nivel + 1)

            imprime(raiz, 0)
