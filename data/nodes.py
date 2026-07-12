# =============================================================================
# 64 LOCALIDADES — MAPA PERT + ANEXO A DA PAIS (MCom, ago/2020)
# Coordenadas: IBGE 2022 / OpenStreetMap
# Capacidade e população: estimativas baseadas em IBGE 2022 e literatura técnica
#
# STATUS DAS INFOVIAS (estado em mai/2024, conforme PERT e relatórios MCom/RNP):
#   'operacional'    → INF 00 (RNP, ago/2023), INF 01 (EAD, ago/2023)
#   'implementacao'  → INF 02, INF 03, INF 04
#   'planejamento'   → INF PAC01, INF PAC02/07, INF 05, INF 06, INF 08
#
# Atribuição infovia↔localidade segue o Anexo A do documento PAIS (rev. 2020).
# Localidades fora do Anexo A (Monte Alegre, Curralinho, Vila de Moura, Iranduba)
# são mantidas como pontos de passagem técnicos do traçado fluvial.
# =============================================================================

nos_pais = {

    # =========================================================================
    # INF 00 — Macapá → Santarém (OPERACIONAL | MCOM/RNP)
    # =========================================================================
    'Macapá':           {'lat': 0.034,  'lon': -51.066, 'infovia': 'INF_00', 'status_infovia': 'operacional',   'tipo': 'Hub_Regional',    'capacidade_gbps': 80,  'populacao_atendida': 530,  'redundancia': 2},
    'Almeirim':         {'lat': -1.519, 'lon': -52.579, 'infovia': 'INF_00', 'status_infovia': 'operacional',   'tipo': 'Ponto_Passagem',  'capacidade_gbps': 10,  'populacao_atendida': 35,   'redundancia': 1},
    'Monte Alegre':     {'lat': -2.009, 'lon': -54.071, 'infovia': 'INF_00', 'status_infovia': 'operacional',   'tipo': 'Ponto_Passagem',  'capacidade_gbps': 10,  'populacao_atendida': 55,   'redundancia': 1},
    'Santarém':         {'lat': -2.444, 'lon': -54.708, 'infovia': 'INF_00', 'status_infovia': 'operacional',   'tipo': 'Hub_Regional',    'capacidade_gbps': 60,  'populacao_atendida': 340,  'redundancia': 2},
    'Alenquer':         {'lat': -1.940, 'lon': -54.740, 'infovia': 'INF_00', 'status_infovia': 'operacional',   'tipo': 'Ponto_Passagem',  'capacidade_gbps': 15,  'populacao_atendida': 50,   'redundancia': 1},

    # =========================================================================
    # INF 01 — Santarém → Manaus (OPERACIONAL | EAD/Ozônio)
    # =========================================================================
    'Terra Santa':      {'lat': -2.091, 'lon': -56.489, 'infovia': 'INF_01', 'status_infovia': 'operacional',   'tipo': 'Ponto_Passagem',  'capacidade_gbps': 8,   'populacao_atendida': 25,   'redundancia': 1},
    'Óbidos':           {'lat': -1.917, 'lon': -55.519, 'infovia': 'INF_01', 'status_infovia': 'operacional',   'tipo': 'Ponto_Passagem',  'capacidade_gbps': 10,  'populacao_atendida': 55,   'redundancia': 1},
    'Oriximiná':        {'lat': -1.766, 'lon': -55.863, 'infovia': 'INF_01', 'status_infovia': 'operacional',   'tipo': 'Ponto_Passagem',  'capacidade_gbps': 10,  'populacao_atendida': 65,   'redundancia': 1},
    'Juruti':           {'lat': -2.149, 'lon': -56.088, 'infovia': 'INF_01', 'status_infovia': 'operacional',   'tipo': 'Ponto_Passagem',  'capacidade_gbps': 8,   'populacao_atendida': 48,   'redundancia': 0},
    'Parintins':        {'lat': -2.627, 'lon': -56.736, 'infovia': 'INF_01', 'status_infovia': 'operacional',   'tipo': 'Ponto_Passagem',  'capacidade_gbps': 25,  'populacao_atendida': 115,  'redundancia': 1},
    'Itacoatiara':      {'lat': -3.141, 'lon': -58.444, 'infovia': 'INF_01', 'status_infovia': 'operacional',   'tipo': 'Ponto_Passagem',  'capacidade_gbps': 25,  'populacao_atendida': 105,  'redundancia': 1},
    'Urucurituba':      {'lat': -3.126, 'lon': -57.752, 'infovia': 'INF_01', 'status_infovia': 'operacional',   'tipo': 'Ponto_Passagem',  'capacidade_gbps': 8,   'populacao_atendida': 22,   'redundancia': 0},
    'Manaus':           {'lat': -3.119, 'lon': -60.021, 'infovia': 'INF_01', 'status_infovia': 'operacional',   'tipo': 'Hub_Regional',    'capacidade_gbps': 200, 'populacao_atendida': 2200, 'redundancia': 2},

    # =========================================================================
    # INF 02 — Tefé → Atalaia do Norte (IMPLEMENTAÇÃO | EAF)
    # =========================================================================
    'Tefé':             {'lat': -3.364, 'lon': -64.710, 'infovia': 'INF_02', 'status_infovia': 'implementacao', 'tipo': 'Hub_Regional',    'capacidade_gbps': 20,  'populacao_atendida': 70,   'redundancia': 0},
    'Fonte Boa':        {'lat': -2.512, 'lon': -66.091, 'infovia': 'INF_02', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 8,   'populacao_atendida': 22,   'redundancia': 0},
    'Tonantins':        {'lat': -2.872, 'lon': -67.800, 'infovia': 'INF_02', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 18,   'redundancia': 0},
    'Santo Antônio do Içá': {'lat': -3.095, 'lon': -67.944, 'infovia': 'INF_02', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 5, 'populacao_atendida': 30, 'redundancia': 0},
    'Jutaí':            {'lat': -2.744, 'lon': -66.769, 'infovia': 'INF_02', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 12,   'redundancia': 0},
    'Juruá':            {'lat': -3.497, 'lon': -66.050, 'infovia': 'INF_02', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 18,   'redundancia': 0},
    'Amaturá':          {'lat': -3.361, 'lon': -68.225, 'infovia': 'INF_02', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 15,   'redundancia': 0},
    'São Paulo de Olivença': {'lat': -3.461, 'lon': -68.910, 'infovia': 'INF_02', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 8, 'populacao_atendida': 40, 'redundancia': 0},
    'Belém do Solimões': {'lat': -3.590, 'lon': -70.017, 'infovia': 'INF_02', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 5,  'populacao_atendida': 12,   'redundancia': 0},
    'Tabatinga':        {'lat': -4.253, 'lon': -69.938, 'infovia': 'INF_02', 'status_infovia': 'implementacao', 'tipo': 'Hub_Regional',    'capacidade_gbps': 40,  'populacao_atendida': 65,   'redundancia': 1},
    'Atalaia do Norte': {'lat': -4.374, 'lon': -70.192, 'infovia': 'INF_02', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 18,   'redundancia': 0},
    'Benjamin Constant':{'lat': -4.378, 'lon': -70.031, 'infovia': 'INF_02', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 40,   'redundancia': 0},

    # =========================================================================
    # INF 03 — Macapá → Belém (IMPLEMENTAÇÃO | EAF)
    # =========================================================================
    'Curuá':            {'lat': -1.834, 'lon': -50.451, 'infovia': 'INF_03', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 18,   'redundancia': 0},
    'Breves':           {'lat': -1.681, 'lon': -50.480, 'infovia': 'INF_03', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 8,   'populacao_atendida': 100,  'redundancia': 0},
    'Curralinho':       {'lat': -1.801, 'lon': -49.798, 'infovia': 'INF_03', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 35,   'redundancia': 0},
    'Belém':            {'lat': -1.455, 'lon': -48.502, 'infovia': 'INF_03', 'status_infovia': 'implementacao', 'tipo': 'Hub_Regional',    'capacidade_gbps': 100, 'populacao_atendida': 1500, 'redundancia': 2},

    # =========================================================================
    # INF 04 — Vila de Moura → Boa Vista (IMPLEMENTAÇÃO | EAF)
    # =========================================================================
    'Vila de Moura':    {'lat': -0.318, 'lon': -62.021, 'infovia': 'INF_04', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 8,   'populacao_atendida': 5,    'redundancia': 0},
    'Caracaraí':        {'lat': 1.827,  'lon': -61.128, 'infovia': 'INF_04', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 8,   'populacao_atendida': 22,   'redundancia': 0},
    'Boa Vista':        {'lat': 2.819,  'lon': -60.673, 'infovia': 'INF_04', 'status_infovia': 'implementacao', 'tipo': 'Hub_Regional',    'capacidade_gbps': 50,  'populacao_atendida': 420,  'redundancia': 1},

    # =========================================================================
    # INF PAC 01 — Manaus → Tefé (PLANEJAMENTO | EAD)
    # =========================================================================
    'Manacapuru':       {'lat': -3.299, 'lon': -60.619, 'infovia': 'INF_PAC01', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 15,  'populacao_atendida': 90,   'redundancia': 0},
    'Anori':            {'lat': -3.773, 'lon': -61.657, 'infovia': 'INF_PAC01', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 5,   'populacao_atendida': 18,   'redundancia': 0},
    'Codajás':          {'lat': -3.837, 'lon': -62.062, 'infovia': 'INF_PAC01', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 8,   'populacao_atendida': 25,   'redundancia': 0},
    'Coari':            {'lat': -4.085, 'lon': -63.140, 'infovia': 'INF_PAC01', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 20,  'populacao_atendida': 85,   'redundancia': 0},
    # Uarini e Alvarães: per Anexo A da PAIS, atendidas pela INFOVIA 02 (e não pela PAC_01).
    # Mantidas aqui por proximidade geográfica a Tefé; status alinhado à INF_02 (implementacao).
    'Uarini':           {'lat': -2.960, 'lon': -65.267, 'infovia': 'INF_02', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 5,   'populacao_atendida': 12,   'redundancia': 0},
    'Alvarães':         {'lat': -3.218, 'lon': -64.803, 'infovia': 'INF_02', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 5,   'populacao_atendida': 15,   'redundancia': 0},

    # =========================================================================
    # INF PAC 02 / INFOVIA 07 — Manaus → São Gabriel da Cachoeira
    # (PLANEJAMENTO | Exército Brasileiro)
    # =========================================================================
    'Novo Airão':       {'lat': -2.623, 'lon': -60.936, 'infovia': 'INF_PAC02_07', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 5,  'populacao_atendida': 18,   'redundancia': 0},
    # Moura e Santa Maria do Boiaçu: per Anexo A da PAIS, atendidas pela INFOVIA 04 (Boa Vista→Novo Airão).
    # Mantidas neste bloco por encadeamento físico do cabo PAC_02_07; status alinhado à INF_04 (implementacao).
    'Moura':            {'lat': -1.460, 'lon': -61.634, 'infovia': 'INF_04', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 5,  'populacao_atendida': 8,    'redundancia': 0},
    'Barcelos':         {'lat': -0.976, 'lon': -62.921, 'infovia': 'INF_PAC02_07', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 8,  'populacao_atendida': 18,   'redundancia': 0},
    'Santa Isabel do Rio Negro': {'lat': 0.414, 'lon': -65.016, 'infovia': 'INF_PAC02_07', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 5, 'populacao_atendida': 20, 'redundancia': 0},
    'Santa Maria do Boiaçu': {'lat': 0.472, 'lon': -61.776, 'infovia': 'INF_04', 'status_infovia': 'implementacao', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 5, 'populacao_atendida': 8, 'redundancia': 0},
    'São Gabriel da Cachoeira': {'lat': -0.130, 'lon': -67.087, 'infovia': 'INF_PAC02_07', 'status_infovia': 'planejamento', 'tipo': 'Hub_Regional', 'capacidade_gbps': 15, 'populacao_atendida': 45, 'redundancia': 0},

    # =========================================================================
    # INF 05 — Autazes → Porto Velho (PLANEJAMENTO | EAF)
    # =========================================================================
    'Autazes':          {'lat': -3.578, 'lon': -59.128, 'infovia': 'INF_05', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 8,   'populacao_atendida': 38,   'redundancia': 0},
    'Nova Olinda do Norte': {'lat': -3.897, 'lon': -59.094, 'infovia': 'INF_05', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem', 'capacidade_gbps': 5,  'populacao_atendida': 32,   'redundancia': 0},
    'Borba':            {'lat': -4.388, 'lon': -59.595, 'infovia': 'INF_05', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 38,   'redundancia': 0},
    'Novo Aripuanã':    {'lat': -5.121, 'lon': -60.378, 'infovia': 'INF_05', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 30,   'redundancia': 0},
    'Apuí':             {'lat': -7.195, 'lon': -59.887, 'infovia': 'INF_05', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 22,   'redundancia': 0},
    'Manicoré':         {'lat': -5.811, 'lon': -61.302, 'infovia': 'INF_05', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 8,   'populacao_atendida': 55,   'redundancia': 0},
    'Humaitá':          {'lat': -7.507, 'lon': -63.018, 'infovia': 'INF_05', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 15,  'populacao_atendida': 55,   'redundancia': 0},
    'Tapauá':           {'lat': -5.628, 'lon': -63.188, 'infovia': 'INF_05', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 20,   'redundancia': 0},
    'Porto Velho':      {'lat': -8.761, 'lon': -63.901, 'infovia': 'INF_05', 'status_infovia': 'planejamento', 'tipo': 'Hub_Regional',    'capacidade_gbps': 80,  'populacao_atendida': 550,  'redundancia': 2},

    # =========================================================================
    # INF 06 — Manacapuru → Rio Branco (PLANEJAMENTO | EAF)
    # =========================================================================
    'Iranduba':         {'lat': -3.289, 'lon': -60.185, 'infovia': 'INF_06', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 8,   'populacao_atendida': 45,   'redundancia': 0},
    'Beruri':           {'lat': -3.904, 'lon': -61.358, 'infovia': 'INF_06', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 18,   'redundancia': 0},
    'Carauari':         {'lat': -4.880, 'lon': -66.897, 'infovia': 'INF_06', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 8,   'populacao_atendida': 28,   'redundancia': 0},
    'Eirunepé':         {'lat': -6.660, 'lon': -69.868, 'infovia': 'INF_06', 'status_infovia': 'planejamento', 'tipo': 'Hub_Regional',    'capacidade_gbps': 15,  'populacao_atendida': 35,   'redundancia': 0},
    'Ipixuna':          {'lat': -7.045, 'lon': -71.698, 'infovia': 'INF_06', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 20,   'redundancia': 0},
    'Guajará':          {'lat': -7.314, 'lon': -72.624, 'infovia': 'INF_06', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 12,   'redundancia': 0},
    'Pauiní':           {'lat': -7.716, 'lon': -66.978, 'infovia': 'INF_06', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 5,   'populacao_atendida': 22,   'redundancia': 0},
    'Lábrea':           {'lat': -7.258, 'lon': -64.800, 'infovia': 'INF_06', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 8,   'populacao_atendida': 40,   'redundancia': 0},
    'Boca do Acre':     {'lat': -8.755, 'lon': -67.388, 'infovia': 'INF_06', 'status_infovia': 'planejamento', 'tipo': 'Ponto_Passagem',  'capacidade_gbps': 8,   'populacao_atendida': 32,   'redundancia': 0},
    'Rio Branco':       {'lat': -9.975, 'lon': -67.810, 'infovia': 'INF_06', 'status_infovia': 'planejamento', 'tipo': 'Hub_Regional',    'capacidade_gbps': 60,  'populacao_atendida': 420,  'redundancia': 2},

    # =========================================================================
    # INF 08 — Fonte Boa → Cruzeiro do Sul (PLANEJAMENTO | EAF)
    # =========================================================================
    'Cruzeiro do Sul':  {'lat': -7.629, 'lon': -72.676, 'infovia': 'INF_08', 'status_infovia': 'planejamento', 'tipo': 'Hub_Regional',    'capacidade_gbps': 20,  'populacao_atendida': 90,   'redundancia': 0},
}
