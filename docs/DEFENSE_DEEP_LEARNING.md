# Soutenance Deep Learning · Haythem Ghazouani

La page 11 du [guide Deep Learning](Guide_Projet_Deep_Learning_Avance.pdf) prévoit 15–20 minutes, avec application, revue MLOps et revue de code. La présentation se fait **sans diapositives**.

## 0–5 minutes · Démo navigateur

1. Démarrer Compose en mode démonstration et ouvrir le client. [Instructions de lancement](../README.md)
2. Dans un projet local, choisir **Steel and rust** et charger les deux images acier publiques. Montrer le masque, le résultat, l’historique et l’impression.
3. Ouvrir **Démo d’inspection** depuis la navigation du client. Faire une prédiction avec la webcam ou utiliser le même fichier en secours. Montrer la latence serveur et le temps navigateur. [Démo d’inspection](http://127.0.0.1:5180/demo)
4. Dans Swagger, ouvrir `/model/metadata?dataset=corrosion`. Vérifier le runtime et la version.

## 5–10 minutes · Preuves expérimentales

1. Ouvrir directement `/developer` pour afficher les résultats par jeu et par classe. Comparer Tiny U-Net et Residual U-Net à budget égal. Montrer la taille, les paramètres et la latence CPU. [Résultats développeur](http://127.0.0.1:5180/developer)
2. Donner la définition du mIoU puis expliquer les absences par classe. Pour corrosion, distinguer les 44 images de validation du test indépendant, et les essais à budget égal de l’ancien champion 396 images / 5 epochs.
3. Montrer le test des candidats sélectionnés pour façade, FloodNet et murs. Le jeu DACL10K test-dev est non annoté dans le corpus local. Les masques murs sont des rectangles dérivés des boîtes.
4. Ouvrir les deux runs de corrosion dans MLflow. Montrer le checkpoint, l’artefact ONNX, le run de validation et le benchmark de parité. Afficher aussi DVC et la CI, avec le statut observé.

## 10–20 minutes · Revue de code

1. [Prétraitement](../src/urban_skin/data/prepare_datasets.py) et [protocole des runs](../scripts/model_pipeline.py) · classes, partition des variantes d’image des murs, interpolation des images et des masques, seed et limites de taille d’échantillon.
2. [Architectures](../src/urban_skin/models/segmentation.py) et [pondération](../src/urban_skin/models/losses.py) · skip connections, blocs résiduels, mémoire, déséquilibre des pixels.
3. [Évaluation](../scripts/measure_results.py) · matrice de confusion, macro-moyennes sans le fond, tests séparés, chronométrage d’un forward CPU.
4. [Export](../src/urban_skin/models/export_onnx.py) → [inférence](../backend/app/inference.py) → [React](../frontend/src/Projects.jsx) · mêmes classes, contrôle des logits, overlay et affichage.
5. [Tests](../tests/test_api.py) · comparaison ONNX/PyTorch, validation des entrées et comportement des endpoints.

**Conclusion orale** · Le périmètre déployé sert de démonstrateur de segmentation. Les résultats restent propres à chaque jeu, split et checkpoint. Le choix du champion combine couverture expérimentale et coût CPU. Les vrais cas de sécurité nécessitent une inspection qualifiée.
