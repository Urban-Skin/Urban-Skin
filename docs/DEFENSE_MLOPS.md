# Soutenance MLOps · Sonia Gharsalli

Le cahier des charges demande une démonstration de dix minutes et des diapositives. Le [support de présentation](MLOps_Slides.pptx) accompagne la démonstration. Préparer les onglets avant le passage et garder le [README](../README.md) ouvert pour les commandes.

| Temps | Montrer | Expliquer |
|---|---|---|
| 0:00–1:00 | Schéma du README et page d’accueil Urban Skin | Il s’agit d’une aide au repérage visuel des dégâts. FastAPI sert des modèles par type d’inspection et React affiche les masques. |
| 1:00–2:00 | Git, `dvc dag evaluate`, `dvc status`, `dvc remote list`, notebook d’EDA | Git versionne le code et les pointeurs. DVC suit les données et les sorties. `params.yaml` fixe le protocole. Le remote local est propre à la machine, ou au dossier partagé configuré par l’équipe. |
| 2:00–3:30 | MLflow → Experiments → corrosion → deux architectures → Compare | Comparer seed, taille d’image, volume, epochs, perte et métriques. Ouvrir un artefact et montrer le SHA du checkpoint dans l’évaluation. |
| 3:30–4:30 | MLflow → Models → `urban-skin-corrosion` → Versions et Aliases | `champion` désigne l’ONNX servi pour la démo. `candidate` désigne un export évalué qui peut être testé en staging. Le passage en production reste distinct du réentraînement. |
| 4:30–6:00 | Prefect → Runs → ouvrir un run de cycle de vie et une tâche → Logs | Montrer ingestion, contrôle DVC/dérive, préparation, entraînement, validation et registre. Ouvrir `scripts/orchestrate.py` pour les retries, le seuil et la période de refroidissement. |
| 6:00–7:00 | GitHub Actions → CI et Release, puis `scripts/release.ps1` | Montrer lint, tests, Vite et Docker. La release publie des images par SHA, vérifie staging, puis promeut les mêmes images vers prod. Présenter l’état réellement visible dans Actions. |
| 7:00–8:30 | Client → Steel and rust → importer un échantillon, puis Swagger | Montrer le masque, la latence et l’identité du modèle. La vérification du déploiement inclut une vraie prédiction de l’échantillon. |
| 8:30–10:00 | Grafana → Urban Skin, puis Prometheus → Alerts | Montrer volume, erreurs, p95, CPU et mémoire. Expliquer le nombre minimum de 20 images et la différence entre dérive, confiance et qualité mesurée sur des masques annotés. |

## Préparation

1. Démarrer les services décrits dans le [README](../README.md) avec les artefacts locaux validés.
2. Faire tourner le flux Prefect avant la soutenance et garder son run ouvert. Pendant les dix minutes, le lancer une seconde fois si les données n’ont pas changé pour montrer la décision de réutiliser le résultat DVC.
3. Préparer un historique Grafana avec des prédictions réelles. Un lot répété d’images publiques peut être utilisé comme scénario contrôlé pour expliquer l’alerte, à identifier comme tel.
4. Ouvrir Swagger, les pages MLflow et Prefect, la confusion de corrosion, les deux échantillons acier et les diapositives. Avoir le [rapport de monitoring](MONITORING.md) à portée.

Le cahier des charges demande le CI/CD/CT. L’e-mail donne la liste des éléments à expliquer à l’oral. La publication GitHub et le passage staging → prod exigent un runner et des droits sur le registre de l’équipe. L’interface ne doit montrer une release réussie que si elle a réellement été exécutée.
