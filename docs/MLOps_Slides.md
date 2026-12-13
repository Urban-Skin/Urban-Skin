---
title: Urban Skin
subtitle: Cycle MLOps d’un modèle de segmentation visuelle
lang: fr-FR
---

## 1. Du terrain à l’inspection

- Photo → FastAPI → modèle selon le type d’inspection → masque
- React présente les résultats, l’historique et le rapport
- Cas démontré : corrosion visible sur l’acier

## 2. Architecture MLOps

- Git : code, configuration et pointeurs de données
- DVC : préparation → entraînement → évaluation
- MLflow : runs, métriques, artefacts et versions
- Prefect : exécutions, reprises, programmation et déclencheurs
- Docker : staging et production locale. Prometheus et Grafana : suivi.

## 3. Comparaison des modèles

- Tiny U-Net : modèle compact pour les contraintes d’inférence CPU
- Residual U-Net : comparateur avec blocs résiduels
- Champion corrosion : mIoU 0,368003 et Dice 0,538015 sur 44 images de validation
- Benchmark du champion : 7,30 ms avec ONNX et 12,55 ms avec PyTorch
- Présenter le tableau complet dans le workspace développeur

## 4. MLflow en direct

- Experiments → corrosion → comparer paramètres, métriques et artefacts
- Models → urban-skin-corrosion → version, SHA et run de validation
- Le champion est l’export choisi pour la démo
- Un candidat est évalué avant le passage en staging

## 5. Prefect en direct

- Runs → cycle de vie de la corrosion → tâches et logs
- Vérifier données ou dérive, entraîner, évaluer et enregistrer
- Reprises sur récupération des données et enregistrement
- Planification horaire et seuil de dérive avec délai de refroidissement

## 6. CI, livraison et vérification

- GitHub Actions : lint, tests, résultats, Vite et Docker
- GHCR : images identifiées par SHA de commit
- Staging : vérification des métadonnées et d’une prédiction
- Production : promotion des images vérifiées, rollback possible

## 7. Prédire, observer et maintenir

- Importer une photo acier et visualiser le masque
- Afficher les ressources, la latence et les erreurs dans Grafana
- Montrer les alertes Prometheus et la fenêtre de dérive
- Les métriques de qualité sont calculées sur des images annotées
