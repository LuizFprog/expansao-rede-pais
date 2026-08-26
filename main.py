"""
Pipeline principal do modelo de expansão da rede backhaul subfluvial (PAIS).

Executa, em sequência: carregamento dos dados PAIS, construção do grafo da
hidrografia e cálculo das distâncias fluviais, análise descritiva das
sub-regiões (Louvain), identificação e priorização das comunidades candidatas
à expansão (classificador Random Forest) e organização das candidatas em uma
topologia hub-and-spoke definida por um modelo gravitacional.

Todas as saídas (mapas, tabelas, modelo treinado e metadados) são gravadas
em outputs/.
"""

import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings('ignore')
np.random.seed(42)

import config
from data.nodes import nos_pais
from data.edges import arestas_pais
from data.rivers import (
    build_river_graph, snap_pais_to_rivers, fluvial_path_pais_pair,
)
from graph.builder import build_graph
from analysis.communities import detect_communities
from analysis.expansion import analyze_expansion
from analysis.ai_classifier import (
    train_viability_classifier, save_classifier, print_classifier_report,
)
from analysis.hub_spoke import (
    cluster_hub_spoke, hub_spoke_stats, print_hub_spoke_report,
)
from analysis import objectives
from visualization import maps
from visualization.ia_charts import (
    plot_feature_importance, plot_confusion_matrix, plot_cv_scores,
)


def main():
    print("=" * 72)
    print(" PIPELINE PAIS — expansão da rede backhaul subfluvial")
    print("=" * 72)

    # ------------------------------------------------------------------
    # 1. Dados PAIS
    # ------------------------------------------------------------------
    print(f"\nLocalidades carregadas: {len(nos_pais)}")
    print(f"Trechos carregados:     {len(arestas_pais)}\n")

    G, node_list, index_to_node = build_graph(nos_pais, arestas_pais)
    pais_coords = {n: (d['lat'], d['lon']) for n, d in G.nodes(data=True)}

    # ------------------------------------------------------------------
    # 2. Grafo de rios + snap das cidades PAIS
    # ------------------------------------------------------------------
    print("\n" + "=" * 72)
    print(" GRAFO DA REDE HIDROGRÁFICA")
    print("=" * 72)
    G_rivers, _ = build_river_graph(precision=3)
    snap_map = snap_pais_to_rivers(G_rivers, pais_coords,
                                    max_snap_km=config.RIVER_SNAP_KM)

    # função auxiliar de caminho fluvial para visualizações
    def river_path_fn(u, v):
        return fluvial_path_pais_pair(G_rivers, snap_map, pais_coords, u, v)

    # ------------------------------------------------------------------
    # 3. Análise descritiva — Louvain (sub-regiões do grafo PAIS)
    # ------------------------------------------------------------------
    print("\n" + "=" * 72)
    print(" ANÁLISE DESCRITIVA — COMUNIDADES LOUVAIN")
    print("=" * 72)
    partition, pontes = detect_communities(G, seed=config.SEED)
    maps.plot_communities(
        G, partition, pontes,
        config.output('pais_louvain.png'),
        river_path_fn=river_path_fn,
    )

    # ------------------------------------------------------------------
    # 4. Análise geográfica de expansão: núcleo do trabalho
    # ------------------------------------------------------------------
    print("\n" + "=" * 72)
    print(" ANÁLISE GEOGRÁFICA DE EXPANSÃO")
    print("=" * 72)
    df_propostas = analyze_expansion(
        G_rivers=G_rivers,
        pais_snap_map=snap_map,
        pais_coords=pais_coords,
        cfg=config,
    )
    if len(df_propostas) == 0:
        print("⚠ Sem propostas viáveis. Verifique config.")
        return

    out_csv = config.output('pais_propostas_expansao.csv')
    df_propostas.to_csv(out_csv, index=False)
    print(f"\nPropostas salvas em '{out_csv}'  ({len(df_propostas)} candidatas)")

    # ------------------------------------------------------------------
    # 5. Classificador de prioridade de expansão
    # ------------------------------------------------------------------
    print("\n" + "=" * 72)
    print(" TREINAMENTO DO MODELO DE IA")
    print(" (Random Forest · 5-fold CV estratificada · alvo = quartil de Score)")
    print("=" * 72)
    clf, le, metricas, df_propostas_pred = train_viability_classifier(df_propostas)
    print_classifier_report(metricas)

    # salva modelo + métricas
    outputs_dir = Path(config.OUTPUT_DIR)
    model_path, metrics_path = save_classifier(clf, le, metricas, outputs_dir)
    print(f"\nModelo IA salvo em '{model_path}'")
    print(f"Métricas salvas em '{metrics_path}'")

    # CSV ampliado com predições
    df_propostas_pred.to_csv(out_csv, index=False)
    print(f"CSV de propostas atualizado com colunas Tier_Prioridade, "
          f"Tier_Predito, Acertou")

    # gráficos da IA
    plot_feature_importance(metricas,
                            config.output('pais_ia_feature_importance.png'))
    plot_confusion_matrix(metricas,
                          config.output('pais_ia_matriz_confusao.png'))
    plot_cv_scores(metricas,
                   config.output('pais_ia_validacao_cruzada.png'))

    # ------------------------------------------------------------------
    # 6. Pós-processamento hub-and-spoke: topologia gravitacional
    # ------------------------------------------------------------------
    print("\n" + "=" * 72)
    print(" HUB-AND-SPOKE — topologia definida pelo modelo gravitacional")
    print(" (cada comunidade liga-se ao hub de maior atração; só os hubs")
    print("  se ligam ao rio · 100% conectadas)")
    print("=" * 72)
    df_propostas_hs = cluster_hub_spoke(df_propostas_pred,
                                        alcance_km=config.ALCANCE_HUB_KM)
    hs_stats = hub_spoke_stats(df_propostas_hs)
    print_hub_spoke_report(df_propostas_hs, hs_stats)

    # CSV ampliado com colunas da árvore
    df_propostas_hs.to_csv(out_csv, index=False)
    print(f"\nCSV atualizado com colunas Parent, Tipo_No, Dist_Conexao_km, "
          f"Gravidade_Conexao, N_Filhos, Profundidade")

    # ------------------------------------------------------------------
    # 6b. Objetivos da rede (custo, impacto, robustez, população)
    # ------------------------------------------------------------------
    print("\n" + "=" * 72)
    print(" OBJETIVOS DA REDE (caracterização multiobjetivo)")
    print("=" * 72)
    rede_base = objectives.rede_avaliavel(G, None)             # PAIS atual
    rede_exp  = objectives.rede_avaliavel(G, df_propostas_hs)  # PAIS + expansão
    obj_pais  = objectives.caracterizar(rede_base)
    obj_exp   = objectives.caracterizar(rede_exp)
    objectives.print_objetivos_report(obj_pais, obj_exp)

    # ------------------------------------------------------------------
    # 7. Visualizações geográficas
    # ------------------------------------------------------------------
    print("\n" + "=" * 72)
    print(" VISUALIZAÇÕES GEOGRÁFICAS")
    print("=" * 72)

    # mapa atual — cabos seguindo thalweg real
    maps.plot_infovias(
        G, config.output('pais_mapa_infovias.png'),
        river_path_fn=river_path_fn,
    )

    # painel duplo: atual (esq) vs. atual + propostas (dir)
    maps.plot_propostas_expansao(
        G, df_propostas_hs,
        config.output('pais_atual_vs_propostas.png'),
        river_path_fn=river_path_fn,
        pais_coords=pais_coords,
        snap_pais_fn=snap_map,
        G_rivers=G_rivers,
        top_per_infovia=5,
    )

    # mapa de comunidades NÃO cobertas (substitui pontes críticas)
    maps.plot_comunidades_descobertas(
        G, df_propostas_hs,
        config.output('pais_comunidades_nao_cobertas.png'),
        river_path_fn=river_path_fn,
    )

    # mapa hub-and-spoke: cada hub liga-se à malha PAIS pelo rio
    cand_coords = {r['Cidade_Candidata']: (float(r['Lat']), float(r['Lon']))
                   for _, r in df_propostas_hs.iterrows()}
    cand_snap = snap_pais_to_rivers(G_rivers, cand_coords,
                                    max_snap_km=config.RIVER_SNAP_KM)
    maps.plot_hub_spoke(
        G, df_propostas_hs,
        config.output('pais_hub_and_spoke.png'),
        river_path_fn=river_path_fn,
        G_rivers=G_rivers,
        cand_snap=cand_snap,
        pais_snap=snap_map,
        pais_coords=pais_coords,
    )

    # ------------------------------------------------------------------
    # 8. Metadata da execução
    # ------------------------------------------------------------------
    meta = {
        'executado_em': datetime.now().isoformat(timespec='seconds'),
        'pipeline': 'classificador de prioridade + árvore hub-and-spoke gravitacional',
        'localidades_pais': len(nos_pais),
        'trechos_pais': len(arestas_pais),
        'comunidades_louvain': len(set(partition.values())),
        'rio_graph_nos': G_rivers.number_of_nodes(),
        'rio_graph_arestas': G_rivers.number_of_edges(),
        'propostas_total': len(df_propostas),
        'propostas_por_viabilidade': df_propostas['Viabilidade']
                                     .value_counts().to_dict(),
        'modelo_ia_acuracia_cv': metricas['accuracy_cv_mean'],
        'modelo_ia_f1_macro_cv': metricas['f1_macro_cv_mean'],
        'modelo_ia_n_amostras': metricas['n_amostras'],
        'modelo_ia_classes': metricas['classes'],
        'hub_spoke': hs_stats,
        'objetivos_pais': obj_pais,
        'objetivos_pais_expansao': obj_exp,
    }
    meta_path = config.output('pais_pipeline_metadata.json')
    with open(meta_path, 'w', encoding='utf-8') as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    print(f"\nMetadata salva em '{meta_path}'")

    # ------------------------------------------------------------------
    # 9. Relatório final
    # ------------------------------------------------------------------
    pop_total = sum(d['populacao_atendida'] for _, d in G.nodes(data=True))
    km_total = sum(d.get('extensao_km', 0) for _, _, d in G.edges(data=True))

    print("\n" + "=" * 72)
    print(" RELATÓRIO FINAL")
    print("=" * 72)
    print(f"""
INFRAESTRUTURA PAIS MODELADA
  Localidades:    {G.number_of_nodes()}
  Trechos:        {G.number_of_edges()}
  Corredor:       {km_total:,} km
  População PAIS: {pop_total:,} mil hab.
  Comunidades:    {len(set(partition.values()))} (Louvain)

MODELO DE PRIORIZAÇÃO
  Tipo:                 Random Forest classificador (200 árvores, depth 8)
  Alvo:                 Tier de prioridade (TOP / ALTO / MEDIO / BAIXO)
  Amostras de treino:   {metricas['n_amostras']}
  Validação:            5-fold estratificada
  Accuracy (CV):        {metricas['accuracy_cv_mean']:.3f} ± {metricas['accuracy_cv_std']:.3f}
  F1 macro (CV):        {metricas['f1_macro_cv_mean']:.3f} ± {metricas['f1_macro_cv_std']:.3f}

TOPOLOGIA HUB-AND-SPOKE (modelo gravitacional)
  Comunidades conectadas:          {hs_stats['n_candidatas']} (100%)
  Hubs (concentram vizinhas):      {hs_stats['n_hubs']}
  Spokes (ligados a um hub):       {hs_stats['n_terminais']}
  Isoladas (sem hub no alcance):   {hs_stats['n_diretos']}
  Ligadas à malha PAIS (rio):      {hs_stats['n_hubs'] + hs_stats['n_diretos']}
  Km de cabo spoke→hub:            {hs_stats['km_links_terrestres']}
  Km de cabo hub→PAIS (fluvial):   {hs_stats['km_acessos_rio']}

ANÁLISE DE EXPANSÃO
  Candidatas avaliadas: {len(df_propostas)}
""")
    # contagem por viabilidade
    for v in ['VIÁVEL', 'INTERMEDIÁRIO', 'DIFÍCIL', 'INVIÁVEL']:
        n = (df_propostas['Viabilidade'] == v).sum()
        if n > 0:
            pop_v = df_propostas.loc[df_propostas['Viabilidade'] == v,
                                      'Populacao'].sum()
            print(f"    {v:<14}: {n:>3} candidatas · "
                  f"pop. {pop_v / 1_000_000:.2f} M hab.")

    print("\nARQUIVOS GERADOS:")
    for f in sorted(outputs_dir.glob('pais_*')):
        size_kb = f.stat().st_size / 1024
        print(f"  ✓ {f.name:<42}  {size_kb:>7,.0f} KB")
    print()
    print(f"  Dashboard:  docs/pais_dashboard.html")
    print(f"  (regenerar com: python scripts/build_dashboard.py)")
    print("=" * 72)


if __name__ == '__main__':
    main()
