# =============================================================================
# 67 TRECHOS SUBFLUVIAIS — MAPA PERT / MINISTÉRIO DAS COMUNICAÇÕES (mai/2024)
# Cada aresta: (origem, destino, {infovia, status, extensao_km})
#
# extensao_km é a extensão FLUVIAL do cabo (seguindo o thalweg), não a distância
# haversine entre os nós — em alguns trechos a razão fluvial/reta passa de 2,5×.
# Os rótulos de infovia em cada edge representam a obra/cabo físico, que pode
# diferir da atribuição de serviço por localidade (Anexo A da PAIS).
# =============================================================================

arestas_pais = [

    # === INF 00 — Macapá → Alenquer (OPERACIONAL | RNP, inaugurada ago/2023) ===
    # Rota: Macapá → Almeirim → Monte Alegre → Santarém → Alenquer (Anexo A da PAIS)
    ('Macapá',       'Almeirim',      {'infovia': 'INF_00', 'status': 'operacional',   'extensao_km': 480}),
    ('Almeirim',     'Monte Alegre',  {'infovia': 'INF_00', 'status': 'operacional',   'extensao_km': 170}),
    ('Monte Alegre', 'Santarém',      {'infovia': 'INF_00', 'status': 'operacional',   'extensao_km': 135}),
    ('Santarém',     'Alenquer',      {'infovia': 'INF_00', 'status': 'operacional',   'extensao_km': 120}),

    # === INF 01 — Santarém → Manaus (OPERACIONAL) ===
    ('Santarém',     'Terra Santa',   {'infovia': 'INF_01', 'status': 'operacional',   'extensao_km': 195}),
    ('Santarém',     'Óbidos',        {'infovia': 'INF_01', 'status': 'operacional',   'extensao_km': 110}),
    ('Óbidos',       'Oriximiná',     {'infovia': 'INF_01', 'status': 'operacional',   'extensao_km': 40}),
    ('Óbidos',       'Juruti',        {'infovia': 'INF_01', 'status': 'operacional',   'extensao_km': 60}),
    ('Juruti',       'Parintins',     {'infovia': 'INF_01', 'status': 'operacional',   'extensao_km': 80}),
    ('Terra Santa',  'Parintins',     {'infovia': 'INF_01', 'status': 'operacional',   'extensao_km': 105}),
    ('Parintins',    'Urucurituba',   {'infovia': 'INF_01', 'status': 'operacional',   'extensao_km': 115}),
    ('Urucurituba',  'Itacoatiara',   {'infovia': 'INF_01', 'status': 'operacional',   'extensao_km': 95}),
    ('Itacoatiara',  'Manaus',        {'infovia': 'INF_01', 'status': 'operacional',   'extensao_km': 280}),

    # === INF 02 — Tefé → Atalaia do Norte (IMPLEMENTAÇÃO) ===
    ('Tefé',         'Juruá',         {'infovia': 'INF_02', 'status': 'implementacao', 'extensao_km': 240}),
    ('Juruá',        'Fonte Boa',     {'infovia': 'INF_02', 'status': 'implementacao', 'extensao_km': 80}),
    ('Fonte Boa',    'Jutaí',         {'infovia': 'INF_02', 'status': 'implementacao', 'extensao_km': 95}),
    ('Jutaí',        'Tonantins',     {'infovia': 'INF_02', 'status': 'implementacao', 'extensao_km': 155}),
    ('Tonantins',    'Santo Antônio do Içá', {'infovia': 'INF_02', 'status': 'implementacao', 'extensao_km': 20}),
    ('Santo Antônio do Içá', 'Amaturá', {'infovia': 'INF_02', 'status': 'implementacao', 'extensao_km': 90}),
    ('Amaturá',      'São Paulo de Olivença', {'infovia': 'INF_02', 'status': 'implementacao', 'extensao_km': 90}),
    ('São Paulo de Olivença', 'Belém do Solimões', {'infovia': 'INF_02', 'status': 'implementacao', 'extensao_km': 145}),
    ('Belém do Solimões', 'Tabatinga', {'infovia': 'INF_02', 'status': 'implementacao', 'extensao_km': 65}),
    ('Tabatinga',    'Atalaia do Norte', {'infovia': 'INF_02', 'status': 'implementacao', 'extensao_km': 15}),
    ('Tabatinga',    'Benjamin Constant', {'infovia': 'INF_02', 'status': 'implementacao', 'extensao_km': 12}),

    # === INF 03 — Macapá → Belém (IMPLEMENTAÇÃO) ===
    ('Macapá',       'Curuá',         {'infovia': 'INF_03', 'status': 'implementacao', 'extensao_km': 290}),
    ('Curuá',        'Breves',        {'infovia': 'INF_03', 'status': 'implementacao', 'extensao_km': 30}),
    ('Breves',       'Curralinho',    {'infovia': 'INF_03', 'status': 'implementacao', 'extensao_km': 80}),
    ('Curralinho',   'Belém',         {'infovia': 'INF_03', 'status': 'implementacao', 'extensao_km': 155}),

    # === INF 04 — Vila de Moura → Boa Vista (IMPLEMENTAÇÃO) ===
    ('Vila de Moura','Santa Maria do Boiaçu', {'infovia': 'INF_04', 'status': 'implementacao', 'extensao_km': 115}),
    ('Santa Maria do Boiaçu', 'Caracaraí', {'infovia': 'INF_04', 'status': 'implementacao', 'extensao_km': 200}),
    ('Caracaraí',    'Boa Vista',     {'infovia': 'INF_04', 'status': 'implementacao', 'extensao_km': 195}),

    # === INF PAC 01 — Manaus → Tefé (PLANEJAMENTO) ===
    ('Manaus',       'Manacapuru',    {'infovia': 'INF_PAC01', 'status': 'planejamento', 'extensao_km': 70}),
    ('Manacapuru',   'Anori',         {'infovia': 'INF_PAC01', 'status': 'planejamento', 'extensao_km': 120}),
    ('Anori',        'Codajás',       {'infovia': 'INF_PAC01', 'status': 'planejamento', 'extensao_km': 55}),
    ('Codajás',      'Coari',         {'infovia': 'INF_PAC01', 'status': 'planejamento', 'extensao_km': 145}),
    ('Coari',        'Alvarães',      {'infovia': 'INF_PAC01', 'status': 'planejamento', 'extensao_km': 220}),
    ('Alvarães',     'Uarini',        {'infovia': 'INF_PAC01', 'status': 'planejamento', 'extensao_km': 40}),
    ('Uarini',       'Tefé',          {'infovia': 'INF_PAC01', 'status': 'planejamento', 'extensao_km': 90}),

    # === INF PAC 02/07 — Manaus → São Gabriel da Cachoeira (PLANEJAMENTO | Exército) ===
    ('Manaus',       'Novo Airão',    {'infovia': 'INF_PAC02_07', 'status': 'planejamento', 'extensao_km': 115}),
    ('Novo Airão',   'Moura',         {'infovia': 'INF_PAC02_07', 'status': 'planejamento', 'extensao_km': 175}),
    ('Moura',        'Barcelos',      {'infovia': 'INF_PAC02_07', 'status': 'planejamento', 'extensao_km': 155}),
    ('Barcelos',     'Santa Isabel do Rio Negro', {'infovia': 'INF_PAC02_07', 'status': 'planejamento', 'extensao_km': 240}),
    ('Santa Isabel do Rio Negro', 'São Gabriel da Cachoeira', {'infovia': 'INF_PAC02_07', 'status': 'planejamento', 'extensao_km': 295}),
    # Ramal para Santa Maria do Boiaçu (conexão com INF 04)
    ('Barcelos',     'Santa Maria do Boiaçu', {'infovia': 'INF_PAC02_07', 'status': 'planejamento', 'extensao_km': 130}),
    # Ramal: Vila de Moura (ponto de entrada da INF 04)
    ('Novo Airão',   'Vila de Moura', {'infovia': 'INF_PAC02_07', 'status': 'planejamento', 'extensao_km': 135}),

    # === INF 05 — Autazes → Porto Velho (PLANEJAMENTO) ===
    ('Manaus',       'Autazes',       {'infovia': 'INF_05', 'status': 'planejamento', 'extensao_km': 110}),
    ('Autazes',      'Nova Olinda do Norte', {'infovia': 'INF_05', 'status': 'planejamento', 'extensao_km': 45}),
    ('Nova Olinda do Norte', 'Borba', {'infovia': 'INF_05', 'status': 'planejamento', 'extensao_km': 90}),
    ('Borba',        'Novo Aripuanã', {'infovia': 'INF_05', 'status': 'planejamento', 'extensao_km': 115}),
    ('Novo Aripuanã','Manicoré',      {'infovia': 'INF_05', 'status': 'planejamento', 'extensao_km': 110}),
    ('Manicoré',     'Tapauá',        {'infovia': 'INF_05', 'status': 'planejamento', 'extensao_km': 200}),
    ('Tapauá',       'Humaitá',       {'infovia': 'INF_05', 'status': 'planejamento', 'extensao_km': 280}),
    ('Manicoré',     'Apuí',          {'infovia': 'INF_05', 'status': 'planejamento', 'extensao_km': 225}),
    ('Apuí',         'Humaitá',       {'infovia': 'INF_05', 'status': 'planejamento', 'extensao_km': 340}),
    ('Humaitá',      'Porto Velho',   {'infovia': 'INF_05', 'status': 'planejamento', 'extensao_km': 200}),

    # === INF 06 — Manacapuru → Rio Branco (PLANEJAMENTO) ===
    ('Manacapuru',   'Iranduba',      {'infovia': 'INF_06', 'status': 'planejamento', 'extensao_km': 25}),
    ('Iranduba',     'Beruri',        {'infovia': 'INF_06', 'status': 'planejamento', 'extensao_km': 135}),
    ('Beruri',       'Carauari',      {'infovia': 'INF_06', 'status': 'planejamento', 'extensao_km': 520}),
    ('Carauari',     'Eirunepé',      {'infovia': 'INF_06', 'status': 'planejamento', 'extensao_km': 380}),
    ('Eirunepé',     'Ipixuna',       {'infovia': 'INF_06', 'status': 'planejamento', 'extensao_km': 210}),
    ('Ipixuna',      'Guajará',       {'infovia': 'INF_06', 'status': 'planejamento', 'extensao_km': 80}),
    ('Carauari',     'Pauiní',        {'infovia': 'INF_06', 'status': 'planejamento', 'extensao_km': 260}),
    ('Pauiní',       'Lábrea',        {'infovia': 'INF_06', 'status': 'planejamento', 'extensao_km': 250}),
    ('Lábrea',       'Boca do Acre',  {'infovia': 'INF_06', 'status': 'planejamento', 'extensao_km': 290}),
    ('Boca do Acre', 'Rio Branco',    {'infovia': 'INF_06', 'status': 'planejamento', 'extensao_km': 310}),

    # === INF 08 — Fonte Boa → Cruzeiro do Sul (PLANEJAMENTO) ===
    ('Fonte Boa',    'Cruzeiro do Sul', {'infovia': 'INF_08', 'status': 'planejamento', 'extensao_km': 630}),
    ('Guajará',      'Cruzeiro do Sul', {'infovia': 'INF_08', 'status': 'planejamento', 'extensao_km': 60}),
]
