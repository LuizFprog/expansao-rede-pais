"""
Classificador de viabilidade — IA central do TCC (Sprint 6).

Substitui o GAE topológico (que produzia atalhos no mesmo rio) por um modelo
real de classificação treinado nas 75 propostas de expansão geográfica.

PROBLEMA QUE A IA RESOLVE
-------------------------
Dadas as features de uma cidade/comunidade candidata (não-PAIS):
    - população
    - distância ao rio mais próximo
    - distância fluvial à cidade PAIS de origem
    - características da cidade PAIS de origem (hub? status? capacidade?)
    - sobreposição da rota proposta com leito PAIS existente
    - infovia atendente
PREVER seu tier de prioridade para expansão.

POR QUE NÃO É CIRCULAR
----------------------
A label "Viabilidade" é função apenas de snap_dist. Para evitar
trivialidade, a IA é treinada para prever o TIER de PRIORIDADE
(Score_Expansao quartilizado), que combina pop × proximidade × distância.
Snap_dist é uma das features, mas não determina o label sozinho.

MÉTRICAS REPORTADAS
-------------------
- Accuracy (acerto global)
- F1 macro (média ponderada entre classes)
- Matriz de confusão (4 classes × 4 classes)
- Feature importance (Random Forest dá nativamente)
- Validação cruzada 5-fold estratificada

USO
---
    from analysis.ai_classifier import train_viability_classifier, save_classifier

    clf, le, metricas = train_viability_classifier(df_propostas)
    save_classifier(clf, le, metricas, output_dir)
"""

from pathlib import Path
import json
import joblib

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import StratifiedKFold, cross_val_score, cross_val_predict
from sklearn.metrics import (
    classification_report, confusion_matrix,
    accuracy_score, f1_score,
)
from sklearn.preprocessing import LabelEncoder

from data.nodes import nos_pais


STATUS_SCORE = {'operacional': 2, 'implementacao': 1, 'planejamento': 0}


def _features_de_candidata(row) -> dict:
    """Extrai features numéricas de uma proposta de expansão."""
    origem = row['Cidade_PAIS_Origem']
    if origem in nos_pais:
        d_pais = nos_pais[origem]
        pais_pop  = d_pais.get('populacao_atendida', 0)
        pais_cap  = d_pais.get('capacidade_gbps', 0)
        pais_hub  = 1 if d_pais.get('tipo') == 'Hub_Regional' else 0
        pais_stat = STATUS_SCORE.get(d_pais.get('status_infovia'), 0)
    else:
        pais_pop = pais_cap = pais_hub = pais_stat = 0

    return {
        'pop_log':          float(np.log1p(row.get('Populacao', 0))),
        'snap_rio_km':      float(row.get('Snap_Rio_km', 0)),
        'dist_fluvial_km':  float(row.get('Dist_Fluvial_km', 0)),
        'sobreposicao_pct': float(row.get('Sobreposicao_pct', 0)),
        'origem_pop_log':   float(np.log1p(pais_pop)),
        'origem_capacidade':float(pais_cap),
        'origem_eh_hub':    pais_hub,
        'origem_status':    pais_stat,
    }


def _label_prioridade(df: pd.DataFrame) -> tuple:
    """
    Label = quartil do Score_Expansao.
    Quartis: TOP (1), ALTO (2), MEDIO (3), BAIXO (4).
    """
    score = df['Score_Expansao'].values
    quartis = np.quantile(score, [0.25, 0.50, 0.75])
    labels = []
    for s in score:
        if s >= quartis[2]:
            labels.append('TOP')
        elif s >= quartis[1]:
            labels.append('ALTO')
        elif s >= quartis[0]:
            labels.append('MEDIO')
        else:
            labels.append('BAIXO')
    return labels, quartis


def train_viability_classifier(df_propostas: pd.DataFrame) -> tuple:
    """
    Treina Random Forest para classificar tier de prioridade de candidatas.

    Returns:
        clf:       modelo treinado (sklearn RandomForestClassifier)
        le:        LabelEncoder para inverter labels
        metricas:  dict com accuracy, f1_macro, confusion_matrix,
                   feature_importances, cv_scores, classification_report
    """
    if len(df_propostas) < 10:
        raise ValueError(
            f"Apenas {len(df_propostas)} propostas — insuficiente para treino."
        )

    # 1. features
    X = pd.DataFrame([_features_de_candidata(r) for _, r in df_propostas.iterrows()])
    feature_names = list(X.columns)

    # 2. label = tier de prioridade (não circular)
    y, quartis = _label_prioridade(df_propostas)
    y = np.array(y)
    le = LabelEncoder()
    y_enc = le.fit_transform(y)
    classes_originais = le.classes_.tolist()  # ['ALTO', 'BAIXO', 'MEDIO', 'TOP'] etc.

    # 3. modelo
    clf = RandomForestClassifier(
        n_estimators=200,
        max_depth=8,
        min_samples_leaf=2,
        random_state=42,
        n_jobs=-1,
        class_weight='balanced',
    )

    # 4. validação cruzada estratificada 5-fold
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_acc  = cross_val_score(clf, X, y_enc, cv=cv, scoring='accuracy')
    cv_f1   = cross_val_score(clf, X, y_enc, cv=cv, scoring='f1_macro')
    y_pred  = cross_val_predict(clf, X, y_enc, cv=cv, n_jobs=-1)

    # 5. matriz de confusão (rótulos em ordem alfabética do LabelEncoder)
    cm = confusion_matrix(y_enc, y_pred)
    report = classification_report(
        y_enc, y_pred, target_names=classes_originais, output_dict=True,
        zero_division=0,
    )

    # 6. treina no dataset completo (para uso final / predição de novas candidatas)
    clf.fit(X, y_enc)

    importances = dict(zip(feature_names, clf.feature_importances_))

    metricas = {
        'accuracy_cv_mean':      float(cv_acc.mean()),
        'accuracy_cv_std':       float(cv_acc.std()),
        'f1_macro_cv_mean':      float(cv_f1.mean()),
        'f1_macro_cv_std':       float(cv_f1.std()),
        'accuracy_holdout':      float(accuracy_score(y_enc, y_pred)),
        'f1_macro_holdout':      float(f1_score(y_enc, y_pred, average='macro')),
        'classes':               classes_originais,
        'confusion_matrix':      cm.tolist(),
        'feature_importances':   importances,
        'feature_names':         feature_names,
        'classification_report': report,
        'quartis_score':         quartis.tolist(),
        'n_amostras':            len(df_propostas),
    }

    # adiciona predição ao dataframe original
    df_propostas = df_propostas.copy()
    df_propostas['Tier_Prioridade'] = y
    df_propostas['Tier_Predito']    = le.inverse_transform(y_pred)
    df_propostas['Acertou'] = df_propostas['Tier_Prioridade'] == df_propostas['Tier_Predito']

    return clf, le, metricas, df_propostas


def save_classifier(clf, le, metricas: dict, output_dir: Path) -> None:
    """Salva modelo, label encoder e métricas em disco."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # modelo
    model_path = output_dir / "pais_modelo_ia.pkl"
    joblib.dump({'classifier': clf, 'label_encoder': le}, model_path)

    # métricas
    metrics_path = output_dir / "pais_modelo_ia_metricas.json"
    with open(metrics_path, 'w', encoding='utf-8') as f:
        json.dump(metricas, f, indent=2, ensure_ascii=False)

    return model_path, metrics_path


def print_classifier_report(metricas: dict) -> None:
    """Imprime resumo da performance do classificador."""
    print("\n" + "=" * 72)
    print(" IA — CLASSIFICADOR DE PRIORIDADE DE EXPANSÃO")
    print(" (Random Forest · 5-fold CV estratificada)")
    print("=" * 72)
    print(f"  N amostras:               {metricas['n_amostras']}")
    print(f"  Classes:                  {metricas['classes']}")
    print()
    print(f"  Accuracy (CV mean ± std): "
          f"{metricas['accuracy_cv_mean']:.3f} ± {metricas['accuracy_cv_std']:.3f}")
    print(f"  F1 macro (CV mean ± std): "
          f"{metricas['f1_macro_cv_mean']:.3f} ± {metricas['f1_macro_cv_std']:.3f}")
    print()
    print("  Feature importance:")
    for feat, imp in sorted(metricas['feature_importances'].items(),
                            key=lambda x: -x[1]):
        bar = '█' * int(imp * 40)
        print(f"    {feat:<20} {imp:.3f}  {bar}")
    print()
    print("  Matriz de confusão:")
    classes = metricas['classes']
    cm = metricas['confusion_matrix']
    header = '              ' + '  '.join(f'{c[:6]:>7}' for c in classes)
    print(f"  {header}")
    for i, c in enumerate(classes):
        row_str = '  '.join(f'{v:>7}' for v in cm[i])
        print(f"  {c[:10]:<12}  {row_str}")
