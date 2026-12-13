# Urban Skin live defense

The [professor's guide](docs/Guide_Projet_Deep_Learning_Avance.pdf), page 11, calls for a technical demonstration without slides. Allow 5 minutes for the application, 5 minutes for MLOps, and 5–10 minutes for the code review. The [runbook](docs/RUNBOOK.md) has rehearsal and fallback details.

## Before presenting

- [ ] Start Docker Desktop. Keep the repository open in PowerShell and the IDE. Check the local files from the repository root.

  ```powershell
  Get-Item .\models\corrosion_tiny_unet_weighted.onnx, .\models\corrosion_tiny_unet_weighted.pt, .\data\processed\corrosion_manifest.json, .\artifacts\urban_skin_registry.db
  .\.venv\Scripts\python.exe -m scripts.render_results --check
  docker compose config --quiet
  ```

- [ ] Sign in to a local customer account at least once and choose the two originals in `frontend/public/samples/`: `steel-1-original.jpg` and `steel-3-original.jpg`. Never use private inspection photos in the presentation.
- [ ] Grant webcam permission in the browser used for the defense. The rehearsal captured a synthetic frame in the app and opened the physical webcam at 640 × 480 in a temporary profile. Keep the two JPEGs ready as a fallback.
- [ ] Open [GitHub Actions for Urban-Skin/Urban-Skin](https://github.com/Urban-Skin/Urban-Skin/actions), the [confusion matrix](docs/results/corrosion-confusion-matrix.png), and the [technical report PDF](docs/rapport_technique.pdf).

## 0–5 minutes · Application

1. [ ] Launch the rehearsed Compose project from the root. The ports below avoid the listeners present during rehearsal.

   ```powershell
   $env:URBAN_SKIN_WEB_PORT = '5180'
   $env:URBAN_SKIN_API_PORT = '8180'
   $env:VITE_DEV_MODE = 'true'
   $env:CORROSION_MODEL_PATH = 'models/corrosion_tiny_unet_weighted.onnx'
   docker compose -p urban-skin-defense-audit up --build --pull never
   ```

2. [ ] Open the [customer app](http://127.0.0.1:5180/). Show the sample gallery, sign in, create a bridge project, and start **Steel and rust**. Upload both JPEGs. Show **Overlay**, the repair order, inspection history, and **Print or save PDF**. Use a rehearsed project with two inspections if showing a trend and comparison.
3. [ ] Open **Inspection demo** from the customer navigation. Click **Analyze sample photo** and show the mask, browser round-trip, and per-photo server inference time. Use **Use camera** and **Capture photo** if permission works. [Inspection demo](http://127.0.0.1:5180/demo)
4. [ ] Open [Swagger](http://127.0.0.1:8180/docs). Show `GET /health`, `GET /model/metadata?dataset=corrosion`, and `POST /predict/visualize` with `dataset=corrosion` and one JPEG. Metadata should identify ONNX Runtime. Show `/analyze` for batch input if time permits.

## 5–10 minutes · MLOps evidence

1. [ ] Start the combined tracking and registry UI in a second PowerShell terminal from the root.

   ```powershell
   .\.venv\Scripts\python.exe -m mlflow ui --backend-store-uri .\mlruns --registry-store-uri sqlite:///./artifacts/urban_skin_registry.db --port 5000
   ```

2. [ ] In [MLflow](http://127.0.0.1:5000), show corrosion training run `bf94ae0702a34345b5869988fcfd4fa8`, validation run `c1191a32906146e294fc802a8731af5d`, and model `urban-skin-corrosion` version 1, alias `champion`. Training used 396 images over five epochs under a cap of 512. On 44 validation images the measured mean IoU was **0.368003** and Dice **0.538015**. Open `/developer` directly for per-class scores and the recorded CPU parity benchmark. [Developer results](http://127.0.0.1:5180/developer)
3. [ ] Show the DVC audit, corrosion pipeline, lock and derived model pointer. Explain that the configured local remote must be accessible from the machine reproducing the demo.

   ```powershell
   Get-Content -LiteralPath .\dvc.yaml, .\dvc.lock, .\models\corrosion_tiny_unet_weighted.onnx.dvc
   git status --short --branch
   ```

4. [ ] Show the [CI definition](.github/workflows/ci-tests.yml) and hosted reference run. The local worktree passed 32 tests, Ruff, frontend build and both container builds. Hosted CI has yet to verify these local changes.

## 10–20 minutes · Code and questions

- [ ] Trace a photo through [inference and overlays](backend/app/inference.py), [condition and priority rules](src/urban_skin/decision/health.py), [owner-scoped storage](backend/app/projects.py), and the [React inspection flow](frontend/src/Projects.jsx). Show an [API or parity test](tests/test_api.py).
- [ ] Explain the scope change from the [original proposal](docs/Urban_Skin_Deliverable.pdf) to dataset-specific segmentation. The matched comparison includes labeled tests for facade, walls, and FloodNet. DACL10K test-dev has no local labels, and corrosion has validation. No native RDD2022 detector, held-out-country result, or infrastructure dependency graph is available.
- [ ] Explain that the mask shows estimated visible coverage and the score is a review aid. A photo alone cannot establish structural safety.

After presenting, stop the foreground command with `Ctrl+C` and stop MLflow in its terminal. The cached launch and missing-model alternatives are in the [runbook](docs/RUNBOOK.md#fallbacks).
