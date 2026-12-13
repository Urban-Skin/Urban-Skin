# Monitoring et performance

| Signal | Source | Interprétation |
|---|---|---|
| Prédictions et erreurs par jeu | `urban_skin_predictions_total` | Nombre d’images traitées et statuts sans nom de fichier, photo ou identité. |
| Latence | `urban_skin_inference_seconds_bucket` | Histogramme de l’inférence et de la décision pixel. Le p95 de Grafana mesure les demandes observées. |
| Ressources de l’API | `urban_skin_memory_bytes`, `urban_skin_cpu_seconds_total` | RSS et temps CPU du processus. |
| Confiance du modèle | `urban_skin_prediction_confidence_bucket` | Indicateur de comportement. La qualité réelle nécessite des annotations. |
| Dérive d’entrée | `urban_skin_input_drift` | Distance de variation totale des quatre tranches de luminosité moyenne. |
| Dérive de prédictions | `urban_skin_prediction_drift` | Distance de variation totale entre les distributions de pixels prédits. |
| Qualité sur données annotées | Rapports d’évaluation et MLflow | mIoU, Dice, précision et rappel. Comparer par jeu, split et SHA du checkpoint. |

La référence est calculée sur les 44 images de validation du modèle de corrosion **weighted Tiny U-Net**. Elle est liée au SHA exact du checkpoint. Le compteur de dérive utilise les 200 dernières images compatibles dans le processus et attend 20 images avant le calcul. Un redémarrage repart avec une fenêtre vide. Les séries collectées par Prometheus persistent dans son volume.

Les [règles Prometheus](../configs/alerts.yml) couvrent la disponibilité, le p95 au-dessus de 250 ms et une dérive au-dessus de 0,25. L’interface **Alerts** affiche l’état des alertes. Les seuils sont des seuils de démonstration. Les signaux de luminosité et de couverture ne suffisent pas pour diagnostiquer une dérive de concept. Prefect déclenche une évaluation de candidats en cas de dérive et conserve la promotion comme étape distincte.

Le [contrôle instrumenté](../reports/monitoring_smoke.json) a envoyé 24 variantes volontairement assombries d’une image publique au modèle ONNX. Les 24 ont été traitées. Une image invalide a renvoyé HTTP 400. Sur ce scénario, la distance de luminosité était de 1,00 et celle des prédictions de 0,271. Il s’agit d’un test contrôlé réalisé dans le processus FastAPI.

### Contrôle en direct

1. Ouvrir [Prometheus](http://127.0.0.1:9090/targets), puis [Grafana](http://127.0.0.1:3000) et le tableau **Urban Skin | Inference and drift**.
2. Analyser quelques échantillons depuis l’interface client. Vérifier le compteur, la latence et les logs JSON avec `docker compose logs -f api`.
3. Pour la dérive, vérifier le compteur de 20 images. Un jeu de démonstration volontairement décalé illustre le mécanisme et doit être présenté comme tel.
4. En cas d’alerte, vérifier la qualité des images, la version servie et les erreurs. Réévaluer sur des masques récents, puis tester le candidat en staging. Conserver le précédent modèle pour un rollback.

Les métriques historiques de performance sont dans [le README](../README.md#measured-model-results) et le [rapport ONNX](../reports/onnx_corrosion.json).
