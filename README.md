# Urban Skin

Urban Skin helps homeowners, business owners, and engineers document visible
surface damage. Upload photos from one area, compare the highlighted regions,
and review the suggested order of attention. Projects, inspection history,
images, and reports stay on the local machine.

## Verified features

- A public gallery pairs three licensed corrosion photos with model-generated overlays.
- Accounts have private projects, batch photo uploads, inspection history, condition trends, a previous-inspection comparison, and printable reports.
- The public **Inspection demo** supports one-click sample inference, camera capture, overlays, timing, and JSON export.
- The developer area shows recorded model comparisons and per-class results.
- FastAPI serves local PyTorch checkpoints and the verified corrosion ONNX export. Browser and Compose rehearsals used real photos with existing checkpoints.

[Shareable project summary · French PDF](docs/Resume_Urban_Skin.pdf) · [MLOps defense · 10 minutes](docs/DEFENSE_MLOPS.md) · [MLOps slides](docs/MLOps_Slides.pptx) · [Deep Learning defense · 15–20 minutes](docs/DEFENSE_DEEP_LEARNING.md) · [Academic compliance](docs/ACADEMIC_COMPLIANCE.md) · [Dataset inventory](docs/DATASETS.md) · [Model card](docs/MODEL_CARD.md) · [Monitoring report](docs/MONITORING.md) · [Technical report PDF](docs/rapport_technique.pdf)

## Run the project and prepare both defenses

The [French MLOps handoff PDF](docs/MLOps_Handover.pdf) maps the course requirements to the local and hosted verification results and explains how to present the model registry.

Start in PowerShell at the repository root. A fresh machine needs Python,
Node.js, Docker Desktop for Compose, and the matching local data/model artifacts.
Use the [setup instructions](#requirements) below for native development.

### 1. Start the application

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
$env:VITE_DEV_MODE = 'true'
$env:URBAN_SKIN_WEB_PORT = '5180'
$env:URBAN_SKIN_API_PORT = '8180'
$env:CORROSION_MODEL_PATH = 'models/corrosion_tiny_unet_weighted.onnx'
docker compose -f docker-compose.yml -f docker-compose.monitoring.yml up --build
```

Open **Inspection demo** from the customer header to run inference on a sample photo. In a customer project choose **Steel and rust**, then upload `frontend/public/samples/steel-1-original.jpg`. Use local developer mode on loopback. Use the native launch instructions below if Docker Desktop is unavailable. [Customer app](http://127.0.0.1:5180) · [Inspection demo](http://127.0.0.1:5180/demo) · [Swagger](http://127.0.0.1:8180/docs)

### 2. Open MLflow and check the evidence

```powershell
./.venv/Scripts/python.exe -m mlflow ui --backend-store-uri ./mlruns --registry-store-uri sqlite:///./artifacts/urban_skin_registry.db --port 5000
```

At [MLflow](http://127.0.0.1:5000), open **Experiments**, select the corrosion experiments, compare the runs and inspect **Parameters**, **Metrics** and **Artifacts**. Open **Models → urban-skin-corrosion** and check the `champion` alias and version tags. The original serving training and evaluation runs are `bf94ae0702a34345b5869988fcfd4fa8` and `c1191a32906146e294fc802a8731af5d`. The [generated evidence](#evidence) links later runs to each comparison row.

Run `python -m scripts.check_registry` from the repository root to verify the registered ONNX file hashes, the local validation runs, and the corrosion champion against the serving file.

If the Models page returns HTTP 500 with MLflow 2.22.5, check that its environment uses the project's SQLAlchemy 2.0 constraint. The handoff guide includes an isolated environment and the two-store startup command.

### 3. Check DVC, Prefect and continuous training

```powershell
$env:PATH = (Resolve-Path .venv/Scripts).Path + ';' + $env:PATH
python -m dvc remote list
python -m dvc dag evaluate
python -m dvc status
python -m dvc repro evaluate
```

`evaluate` reproduces the corrosion comparison end to end using [params.yaml](params.yaml). The DVC stage outputs go to `artifacts/pipeline/dvc`. The configured remote is the local `storage/dvc-remote`; for a second machine, share the objects through an authorized remote and override its URL with `dvc remote modify --local local url <path>`. Record new labeled data with `dvc add` on the source directory before rerunning the lifecycle. Keep raw datasets, weights, secrets and inspection media out of Git.

Install Prefect into a separate environment, so its web dependencies can evolve independently of FastAPI and MLflow:

```powershell
py -3.11 -m venv artifacts/prefect-env
./artifacts/prefect-env/Scripts/python.exe -m pip install 'prefect>=3,<4'
$env:PREFECT_HOME = Join-Path (Get-Location) 'artifacts/prefect-state'
./artifacts/prefect-env/Scripts/prefect.exe server start --host 127.0.0.1
```

In a different terminal:

```powershell
$env:PREFECT_API_URL = 'http://127.0.0.1:4200/api'
$env:URBAN_SKIN_PYTHON = (Resolve-Path .venv/Scripts/python.exe).Path
./artifacts/prefect-env/Scripts/python.exe -m scripts.orchestrate --force --metrics-url http://127.0.0.1:8180/metrics
```

Open [Prefect](http://127.0.0.1:4200) → **Runs** → **Urban Skin corrosion lifecycle**. Inspect the tasks and logs. For the hourly schedule, substitute `--serve` for `--force` and leave that terminal running. DVC dependency changes or measured prediction drift above 0.25 can trigger training. A successful run evaluates and registers a candidate. Candidate promotion is a separate decision.

### 4. Check CI, delivery and monitoring

```powershell
./.venv/Scripts/python.exe -m ruff check backend src tests scripts
./.venv/Scripts/python.exe -m pytest -q
./.venv/Scripts/python.exe -m scripts.render_results --check
docker compose -f docker-compose.yml -f docker-compose.monitoring.yml config --quiet
```

[CI](.github/workflows/ci-tests.yml) checks lint, Python, Vite and container builds. [Release](.github/workflows/release.yml) runs on pushes to `main` and supports manual dispatch. After CI passes on `main`, it publishes commit-tagged images to GHCR. To enable delivery, an authorized maintainer configures the Windows runner with label `urban-skin`, GHCR pull access, staging and production environments, and repository variables `URBAN_SKIN_DEPLOY_ENABLED=true` and `URBAN_SKIN_RELEASE_ROOT` pointing to the local checkout with the ONNX model and manifests. The staged prediction must pass before the same image tag goes to production. The [release script](scripts/release.ps1) supports `-Environment prod -Rollback` after a previous release has been recorded.

At [Grafana](http://127.0.0.1:3000), open **Urban Skin | Inference and drift**. At [Prometheus](http://127.0.0.1:9090/alerts), check the alert rules. Generate predictions to populate the dashboard. Run `python -m scripts.monitor_smoke` for the controlled drift check against the real ONNX model. The [monitoring report](docs/MONITORING.md) explains metrics, reference data and alert thresholds.

### 5. Reproduce or present the model comparison

```powershell
./.venv/Scripts/python.exe -m scripts.model_pipeline all --publish reports/model_comparison_matched.json
./.venv/Scripts/python.exe -m scripts.cross_validate
./.venv/Scripts/python.exe -m scripts.register_comparison
./.venv/Scripts/python.exe -m scripts.render_results
```

The matched protocol trains Tiny U-Net and Residual U-Net from scratch for five epochs on the same seeded subset of up to 256 images per dataset at 128 × 128. It evaluates both on the same validation records, then measures the validation-selected checkpoint on available labeled tests. Corrosion's 44 images are validation only. DACL10K test-dev has no local labels. Wall U-Net masks are box-derived and original-image groups are separated before splitting. Open [the EDA notebook](notebooks/data_inventory.ipynb) for the split and label inventory.

To reproduce wall box detection, install the detection extra and run its separate experiment. The scratch baseline starts from the YOLO11n architecture YAML. The transfer experiment takes the [official YOLO11n weights](https://docs.ultralytics.com/models/yolo11/) as its starting point and uses the same splits and budget.

```powershell
./.venv/Scripts/python.exe -m pip install -e '.[detection]'
./.venv/Scripts/python.exe -m scripts.model_pipeline prepare --dataset walls
./.venv/Scripts/python.exe -m scripts.train_wall_detector
./.venv/Scripts/python.exe -m scripts.train_wall_detector --weights yolo11n.pt --run-name transfer --report reports/walls_detection_transfer.json
```

Follow the [MLOps walkthrough](docs/DEFENSE_MLOPS.md) with the slides for Sonia Gharsalli. Follow the [Deep Learning walkthrough](docs/DEFENSE_DEEP_LEARNING.md) for Haythem Ghazouani without slides.

## Architecture

```mermaid
flowchart LR
    Browser[React customer app and developer console] -->|HTTP and multipart uploads| API[FastAPI]
    API --> DB[SQLite and local inspection media]
    API --> Infer[CPU PyTorch or ONNX Runtime]
    Infer --> Masks[Segmentation, overlays and condition rules]
    Data[Local datasets and label manifests] --> Model[Tiny U-Net and Residual U-Net]
    Model --> Infer
    Model --> MLflow[MLflow runs and local registry]
    MLflow --> Reports[Verified result summaries]
    Reports --> API
    Data --> DVC[DVC prepare, train and evaluate]
    Prefect[Prefect schedule and retries] --> DVC
    DVC --> MLflow
    API --> Prometheus[Prometheus metrics and alerts]
    Prometheus --> Grafana[Grafana dashboard]
```

The implementation uses dataset-specific semantic segmentation. The original
proposal's RDD2022 detector, held-out-country study, and infrastructure
dependency graph remain incomplete. Local RDD2022 is an audit-only test copy.

## Requirements

- Python 3.10 or newer. The Windows setup below uses Python 3.13, and CI uses
  Python 3.11 with CPU PyTorch.
- Node.js 22 and npm for the React/Vite interface.
- Git and matching local checkpoints and class manifests. A fresh Git clone
  contains code, result summaries and pointers. Restore the relevant local assets
  before running inference.
- Docker Desktop with Compose V2 for the container demo. The Python/Vite path
  works without Docker. There are no paid service dependencies.

## Run on Windows

Run these commands in PowerShell from the repository root. Reuse an existing
working `.venv` and local model files.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.4,<3" "torchvision>=0.19,<1"
.\.venv\Scripts\python.exe -m pip install -e ".[dev,ml]"
Push-Location frontend
npm.cmd ci
Pop-Location
```

Create the local configuration once. This command preserves any existing `.env`
and writes a generated signing key directly into a new file.

```powershell
if (-not (Test-Path -LiteralPath .env)) {
    $urbanSkinKey = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
    (Get-Content -LiteralPath .env.example) -replace '^JWT_SECRET=$', "JWT_SECRET=$urbanSkinKey" |
        Set-Content -LiteralPath .env -Encoding ascii
    Remove-Variable urbanSkinKey
}
```

For a developer account, set `ADMIN_EMAIL` in `.env` **before** registering that
address. Restart the API after changing settings. Existing accounts keep the
role stored at registration.

On a trusted local machine, setting `VITE_DEV_MODE=true` in `.env` explicitly
enables developer access without that account. Restart the API and Vite or
rebuild the Docker frontend after changing it.

### Data preparation and local cache

Keep each raw dataset in its own folder. Existing checked-in DVC pointers
identify selected source datasets, and the local cache may only have a subset
of their objects. Restore other required assets from their authorized local
copies. Generate missing manifests from the repository root.

```powershell
.\.venv\Scripts\python.exe -m urban_skin.data.prepare --data-dir data/dacl10k --output data/processed/dacl10k_manifest.json
.\.venv\Scripts\python.exe -m urban_skin.data.prepare_datasets walls
.\.venv\Scripts\python.exe -m urban_skin.data.prepare_datasets facade
.\.venv\Scripts\python.exe -m urban_skin.data.prepare_datasets corrosion
.\.venv\Scripts\python.exe -m urban_skin.data.prepare_datasets floodnet
```

| Dataset | Local splits | Method |
| --- | --- | --- |
| DACL10K | 6,935 train, 975 validation, 1,012 testdev | Nineteen polygon classes |
| Wall defects | 1,125 train, 141 validation, 150 test | YOLO boxes converted to coarse rectangular masks |
| Building facade | 2,035 train, 108 validation, 83 test | Eleven scene and surface classes, using normalized COCO polygons |
| Corrosion condition | 396 train, 44 validation | Three corrosion classes with bitmap masks |
| FloodNet | 1,445 train, 450 validation, 448 test | Nine foreground classes with aligned grayscale masks |
| RDD2022 | Local test copy | Audited only |

Use the original aligned FloodNet masks. The separate `ColorMasks` collection
has different dimensions. The local RDD2022 copy lacks a usable labeled
training split. The wall detector uses the original boxes and reports detection
metrics separately from the U-Net mask comparison.

### Smoke run and optional experiments

The smoke check evaluates the existing corrosion checkpoint on its 44
validation images. It leaves the checkpoints and tracking store untouched.

```powershell
.\.venv\Scripts\python.exe -m urban_skin.models.evaluate_universal `
  --manifest data/processed/corrosion_manifest.json `
  --checkpoint models/corrosion_tiny_unet_weighted.pt --max-samples 44
```

The following optional commands are a full-split training template. Run them
only when starting an authorized experiment. They place new weights under
`models/experiments/` and record new runs in MLflow. The reported results below
come from existing checkpoints. These template runs have not been performed.

```powershell
$urbanSkinPython = ".\.venv\Scripts\python.exe"
& $urbanSkinPython -m urban_skin.models.train_universal `
  --manifest data/processed/corrosion_manifest.json --dataset corrosion `
  --architecture tiny_unet --output models/experiments/corrosion_tiny_unet_full.pt `
  --max-samples 396 --epochs 20 --image-size 128 --batch-size 4 --seed 42 --cpu --mlflow `
  --run-name corrosion-tiny-full-seed42

& $urbanSkinPython -m urban_skin.models.evaluate_universal `
  --manifest data/processed/corrosion_manifest.json `
  --checkpoint models/experiments/corrosion_tiny_unet_full.pt --max-samples 44 --mlflow
```

For a fair Tiny U-Net and Residual U-Net comparison, hold the manifest, training
and validation limits, image size, epochs, and seed constant. Use a separate
output path per run. Use `urban_skin.models.train` and
`urban_skin.models.evaluate` for DACL10K. Reserve any labeled test split until
after choosing the checkpoint on validation data.

### Start the API and frontend

Terminal 1 from the repository root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

Terminal 2:

```powershell
Set-Location frontend
npm.cmd run dev
```

Open [Urban Skin](http://localhost:5173) and register a local account. Create a
bridge project and start a **Steel and rust** inspection. Upload
`frontend/public/samples/steel-1-original.jpg` and `steel-3-original.jpg` from
the same directory. Review the condition summary, repair order, marked areas,
and saved history. **Print or save PDF** opens the browser print dialog.

Open **Inspection demo** from the customer header or project sidebar for the
sample analysis, camera capture, batch upload, overlays, response timing, and
JSON export used in the defense. Camera capture needs browser permission on
localhost or HTTPS. [API documentation](http://127.0.0.1:8000/docs)

Open `/developer` directly for experiment results with an admin account or
trusted local developer mode. Old `/developer/demo` bookmarks redirect to `/demo`.

### Project layout

| Path | Role |
| --- | --- |
| `frontend/src/` | Customer application, project workflow, and restricted technical views |
| `backend/app/` | FastAPI, authentication, project storage and inference |
| `src/urban_skin/` | Dataset adapters, model code, evaluation and decision rules |
| `storage/` | Local SQLite database and protected inspection media |
| `models/`, `mlruns/` | Local checkpoints and experiment tracking |
| `reports/` | Measured result summaries and developer snapshot |
| `tests/` | API, storage, evaluation and decision checks |

## Docker Compose

Start Docker Desktop, then run from the repository root:

```powershell
docker compose config --quiet
docker compose up --build
```

The default ports are [5173 for the app](http://127.0.0.1:5173) and
[8000 for Swagger](http://127.0.0.1:8000/docs). Compose serves the Vite build
through Nginx, mounts checkpoints and processed manifests read-only, and mounts
`storage/` so accounts and uploads persist. It reads the optional `.env` at
startup. The first build downloads base images and package dependencies.

The defense rehearsal used an alternate pair of loopback ports because the
default ports were busy:

```powershell
$env:URBAN_SKIN_WEB_PORT = '5180'
$env:URBAN_SKIN_API_PORT = '8180'
$env:VITE_DEV_MODE = 'true'
$env:CORROSION_MODEL_PATH = 'models/corrosion_tiny_unet_weighted.onnx'
docker compose -p urban-skin-defense-audit up --build --pull never
```

Open the customer app, **Inspection demo**, and Swagger. The dev flag grants
access to `/developer` on the trusted local machine. Set it to `false` and
rebuild the frontend for normal usage, then sign in as an admin for developer
access. [Customer app](http://127.0.0.1:5180) · [Inspection demo](http://127.0.0.1:5180/demo) · [Swagger](http://127.0.0.1:8180/docs) · [Runbook with cached-image and native fallbacks](docs/RUNBOOK.md)

## Model results

```powershell
.\.venv\Scripts\python.exe scripts/render_results.py
.\.venv\Scripts\python.exe scripts/render_results.py --check
```

The renderer reads explicit `reports/model_comparison_*.json` measurements and
checks matching local MLflow FileStore evaluations when available. It updates
the tables and `reports/model_results.json` from the same rows. The developer
page consumes that snapshot. All recorded model inputs are existing weights.
A dash denotes an unavailable measurement.

<!-- RESULTS -->

### Validation and held-out evaluation

- Validation pilots used the first labeled validation records up to the stated limit.
- The weighted corrosion serving run used 396 actual training images over five epochs with a cap of 512. Its budget differs from the 128-image pilots.
- IoU, Dice, precision and recall are macro averages over foreground classes present in the truth or prediction. Undefined class denominators count as zero for an active class. Classes absent from both sides have no score.
- Latency is a fixed-input CPU forward-pass median, without upload, preprocessing, overlay generation or browser time. It depends on the machine and run.
- Held-out results are shown only for labeled splits that were evaluated. For each dataset, the checkpoint was selected by validation IoU before measuring test results.

**Validation**

| Checkpoint | Train images / epochs | Labeled images | Mean IoU | Mean Dice | Precision | Recall | Parameters | Size KiB | CPU ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| DACL10K · Tiny U-Net · Tiny comparison | 128 / 2 | 128 | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 26,004 | 108.4 | 5.594 |
| DACL10K · Residual U-Net · Residual comparison | 128 / 2 | 128 | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 488,372 | 1937.4 | 28.115 |
| DACL10K · Tiny U-Net · Matched budget | 256 / 5 | 128 | 0.000000 | 0.000000 | 0.000000 | 0.000000 | 26,004 | 108.6 | 20.311 |
| DACL10K · Residual U-Net · Matched budget | 256 / 5 | 128 | 0.005214 | 0.009695 | 0.023143 | 0.008323 | 488,372 | 1938.0 | 31.883 |
| Wall defects · Tiny U-Net · Matched budget | 256 / 5 | 128 | 0.004892 | 0.009551 | 0.005185 | 0.060436 | 25,766 | 107.5 | 6.481 |
| Wall defects · Residual U-Net · Matched budget | 256 / 5 | 128 | 0.167579 | 0.272851 | 0.294709 | 0.355076 | 487,910 | 1935.8 | 28.104 |
| Building facade · Tiny U-Net · Corrected facade labels | 128 / 2 | 108 | 0.058027 | 0.073439 | 0.058027 | 0.100000 | 25,868 | 108.1 | 6.032 |
| Building facade · Residual U-Net · Corrected facade labels | 128 / 2 | 108 | 0.056700 | 0.073100 | 0.067865 | 0.086354 | 488,108 | 1936.6 | 25.939 |
| Building facade · Tiny U-Net · Matched budget | 256 / 5 | 108 | 0.058203 | 0.073580 | 0.060345 | 0.094251 | 25,868 | 108.0 | 8.240 |
| Building facade · Residual U-Net · Matched budget | 256 / 5 | 108 | 0.081347 | 0.117325 | 0.161074 | 0.168292 | 488,108 | 1936.8 | 45.134 |
| Corrosion · Tiny U-Net · Tiny comparison | 128 / 2 | 44 | 0.006317 | 0.012554 | 0.120688 | 0.006621 | 25,732 | 107.5 | 6.784 |
| Corrosion · Residual U-Net · Residual comparison | 128 / 2 | 44 | 0.350184 | 0.518721 | 0.385967 | 0.790672 | 487,844 | 1935.7 | 26.398 |
| Corrosion · Tiny U-Net · Matched budget | 256 / 5 | 44 | 0.328824 | 0.494910 | 0.357404 | 0.804383 | 25,732 | 107.4 | 36.373 |
| Corrosion · Tiny U-Net · Weighted serving checkpoint | 396 / 5 | 44 | 0.368003 | 0.538015 | 0.477030 | 0.616878 | 25,732 | 107.4 | 5.559 |
| Corrosion · Residual U-Net · Matched budget | 256 / 5 | 44 | 0.457534 | 0.627819 | 0.691449 | 0.574914 | 487,844 | 1936.0 | 71.690 |
| FloodNet · Tiny U-Net · Tiny comparison | 64 / 1 | 64 | 0.068282 | 0.088319 | 0.068282 | 0.125000 | 25,834 | 107.7 | 4.998 |
| FloodNet · Residual U-Net · Residual comparison | 64 / 1 | 64 | 0.069069 | 0.089783 | 0.090277 | 0.125637 | 488,042 | 1936.5 | 26.896 |
| FloodNet · Tiny U-Net · Matched budget | 256 / 5 | 128 | 0.080839 | 0.107254 | 0.145953 | 0.189366 | 25,834 | 107.8 | 14.814 |
| FloodNet · Residual U-Net · Matched budget | 256 / 5 | 128 | 0.351204 | 0.490573 | 0.497489 | 0.589712 | 488,042 | 1936.7 | 59.855 |

**Held-out test**

| Checkpoint | Train images / epochs | Labeled images | Mean IoU | Mean Dice | Precision | Recall | Parameters | Size KiB | CPU ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Wall defects · Residual U-Net · Matched budget | 256 / 5 | 150 | 0.096165 | 0.169842 | 0.251850 | 0.215035 | 487,910 | 1935.8 | — |
| Building facade · Tiny U-Net · Corrected facade labels | 128 / 2 | 83 | 0.054122 | 0.070233 | 0.054122 | 0.100000 | 25,868 | 108.1 | — |
| Building facade · Residual U-Net · Matched budget | 256 / 5 | 83 | 0.073262 | 0.105848 | 0.142762 | 0.148070 | 488,108 | 1936.8 | — |
| FloodNet · Residual U-Net · Residual comparison | 64 / 1 | 448 | 0.064729 | 0.085016 | 0.232917 | 0.113912 | 488,042 | 1936.5 | — |
| FloodNet · Residual U-Net · Matched budget | 256 / 5 | 448 | 0.318537 | 0.451978 | 0.460011 | 0.545719 | 488,042 | 1936.7 | — |

### Runtime parity and timing

Windows AMD64, 1 CPU thread per runtime. Seeded random input, batch size 1, forward pass only at 128 × 128. 5 warmups and 30 timed passes.

| PyTorch median ms | ONNX Runtime median ms | Pixel class agreement |
| ---: | ---: | ---: |
| 12.552 | 7.295 | 100.00% |

Agreement compares runtimes on the benchmark input. Performance depends on the machine and configuration.

### Internal three-fold corrosion validation

| Fold | Train images | Validation images | mIoU | Dice |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 85 | 43 | 0.168281 | 0.288083 |
| 2 | 85 | 43 | 0.152710 | 0.264959 |
| 3 | 86 | 42 | 0.174713 | 0.297456 |

Mean ± sample standard deviation is 0.165235 ± 0.011313 mIoU and 0.283499 ± 0.016726 Dice. These folds use only the source training set.

### Wall box detection

| Model | Test images | Precision | Recall | mAP@.50 | mAP@.50–.95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| YOLO11n from scratch | 150 | 0.001814 | 0.086420 | 0.001633 | 0.000770 |

Detection metrics assess bounding boxes. The segmentation table assesses pixels.

### Registered ONNX comparison versions

| Dataset | Architecture | Version | PyTorch CPU ms | ONNX CPU ms | Pixel agreement |
| --- | --- | ---: | ---: | ---: | ---: |
| DACL10K | Tiny U-Net | 1 | 19.3614 | 10.2996 | 100.00% |
| DACL10K | Residual U-Net | 2 | 104.1083 | 53.3599 | 100.00% |
| Wall defects | Tiny U-Net | 1 | 17.2290 | 9.5128 | 100.00% |
| Wall defects | Residual U-Net | 2 | 96.0972 | 56.4998 | 100.00% |
| Building facade | Tiny U-Net | 1 | 18.0228 | 9.0941 | 100.00% |
| Building facade | Residual U-Net | 2 | 86.4059 | 52.4123 | 100.00% |
| Corrosion | Tiny U-Net | 3 | 13.1664 | 7.8616 | 100.00% |
| Corrosion | Residual U-Net | 2 | 74.1348 | 47.3478 | 100.00% |
| FloodNet | Tiny U-Net | 1 | 13.9796 | 9.0406 | 100.00% |
| FloodNet | Residual U-Net | 2 | 62.7267 | 51.6457 | 100.00% |

Times are medians from the paired ONNX parity benchmarks.

### Per-class results

<details>
<summary>DACL10K · Tiny U-Net · Tiny comparison (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| ACrack | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Bearing | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Cavity | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Crack | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Drainage | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| EJoint | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Efflorescence | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| ExposedRebars | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Graffiti | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Hollowareas | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| JTape | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| PEquipment | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Restformwork | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Rockpocket | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Rust | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Spalling | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| WConccor | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Weathering | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Wetspot | 0.000000 | 0.000000 | 0.000000 | 0.000000 |

</details>

<details>
<summary>DACL10K · Residual U-Net · Residual comparison (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| ACrack | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Bearing | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Cavity | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Crack | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Drainage | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| EJoint | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Efflorescence | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| ExposedRebars | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Graffiti | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Hollowareas | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| JTape | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| PEquipment | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Restformwork | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Rockpocket | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Rust | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Spalling | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| WConccor | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Weathering | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Wetspot | 0.000000 | 0.000000 | 0.000000 | 0.000000 |

</details>

<details>
<summary>DACL10K · Tiny U-Net · Matched budget (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| ACrack | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Bearing | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Cavity | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Crack | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Drainage | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| EJoint | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Efflorescence | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| ExposedRebars | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Graffiti | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Hollowareas | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| JTape | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| PEquipment | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Restformwork | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Rockpocket | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Rust | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Spalling | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| WConccor | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Weathering | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Wetspot | 0.000000 | 0.000000 | 0.000000 | 0.000000 |

</details>

<details>
<summary>DACL10K · Residual U-Net · Matched budget (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| ACrack | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Bearing | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Cavity | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Crack | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Drainage | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| EJoint | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Efflorescence | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| ExposedRebars | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Graffiti | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Hollowareas | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| JTape | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| PEquipment | 0.013233 | 0.026120 | 0.265088 | 0.013737 |
| Restformwork | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Rockpocket | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Rust | 0.085825 | 0.158083 | 0.174636 | 0.144395 |
| Spalling | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| WConccor | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Weathering | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| Wetspot | 0.000000 | 0.000000 | 0.000000 | 0.000000 |

</details>

<details>
<summary>Wall defects · Tiny U-Net · Matched budget (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| crack | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| mold | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| peeling_paint | 0.024462 | 0.047755 | 0.025926 | 0.302181 |
| stairstep_crack | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| water_seepage | 0.000000 | 0.000000 | 0.000000 | 0.000000 |

</details>

<details>
<summary>Wall defects · Residual U-Net · Matched budget (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| crack | 0.289485 | 0.448993 | 0.519378 | 0.395408 |
| mold | 0.115859 | 0.207659 | 0.125228 | 0.607618 |
| peeling_paint | 0.257484 | 0.409523 | 0.333030 | 0.531631 |
| stairstep_crack | 0.174862 | 0.297673 | 0.390451 | 0.240521 |
| water_seepage | 0.000204 | 0.000407 | 0.105455 | 0.000204 |

</details>

<details>
<summary>Building facade · Tiny U-Net · Corrected facade labels (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| balcony-fence_1 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| car_2 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| facade_0 | — | — | — | — |
| facade_3 | 0.580270 | 0.734393 | 0.580270 | 1.000000 |
| fence_4 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| non-building-infrastructure_5 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| shop_6 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| street_7 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| traffic-infrastructure_8 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| vegetation_9 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| window_10 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |

</details>

<details>
<summary>Building facade · Residual U-Net · Corrected facade labels (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| balcony-fence_1 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| car_2 | 0.006264 | 0.012449 | 0.059823 | 0.006948 |
| facade_0 | — | — | — | — |
| facade_3 | 0.560736 | 0.718553 | 0.618828 | 0.856594 |
| fence_4 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| non-building-infrastructure_5 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| shop_6 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| street_7 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| traffic-infrastructure_8 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| vegetation_9 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| window_10 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |

</details>

<details>
<summary>Building facade · Tiny U-Net · Matched budget (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| balcony-fence_1 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| car_2 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| facade_0 | — | — | — | — |
| facade_3 | 0.582026 | 0.735798 | 0.603449 | 0.942510 |
| fence_4 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| non-building-infrastructure_5 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| shop_6 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| street_7 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| traffic-infrastructure_8 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| vegetation_9 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| window_10 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |

</details>

<details>
<summary>Building facade · Residual U-Net · Matched budget (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| balcony-fence_1 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| car_2 | 0.076930 | 0.142868 | 0.081864 | 0.560699 |
| facade_0 | — | — | — | — |
| facade_3 | 0.580562 | 0.734627 | 0.660560 | 0.827402 |
| fence_4 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| non-building-infrastructure_5 | 0.023411 | 0.045751 | 0.036384 | 0.061615 |
| shop_6 | 0.070545 | 0.131793 | 0.109940 | 0.164488 |
| street_7 | 0.006966 | 0.013836 | 0.382792 | 0.007045 |
| traffic-infrastructure_8 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| vegetation_9 | 0.055059 | 0.104372 | 0.339203 | 0.061674 |
| window_10 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |

</details>

<details>
<summary>Corrosion · Tiny U-Net · Tiny comparison (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| 2_Fair_Steel_Corrosion | 0.006317 | 0.012554 | 0.120688 | 0.006621 |
| 3_Poor_Steel_Corrosion | — | — | — | — |
| 4_Severe_Steel_Corrosion | — | — | — | — |

</details>

<details>
<summary>Corrosion · Residual U-Net · Residual comparison (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| 2_Fair_Steel_Corrosion | 0.350184 | 0.518721 | 0.385967 | 0.790672 |
| 3_Poor_Steel_Corrosion | — | — | — | — |
| 4_Severe_Steel_Corrosion | — | — | — | — |

</details>

<details>
<summary>Corrosion · Tiny U-Net · Matched budget (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| 2_Fair_Steel_Corrosion | 0.328824 | 0.494910 | 0.357404 | 0.804383 |
| 3_Poor_Steel_Corrosion | — | — | — | — |
| 4_Severe_Steel_Corrosion | — | — | — | — |

</details>

<details>
<summary>Corrosion · Tiny U-Net · Weighted serving checkpoint (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| 2_Fair_Steel_Corrosion | 0.368003 | 0.538015 | 0.477030 | 0.616878 |
| 3_Poor_Steel_Corrosion | — | — | — | — |
| 4_Severe_Steel_Corrosion | — | — | — | — |

</details>

<details>
<summary>Corrosion · Residual U-Net · Matched budget (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| 2_Fair_Steel_Corrosion | 0.457534 | 0.627819 | 0.691449 | 0.574914 |
| 3_Poor_Steel_Corrosion | — | — | — | — |
| 4_Severe_Steel_Corrosion | — | — | — | — |

</details>

<details>
<summary>FloodNet · Tiny U-Net · Tiny comparison (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| building-flooded | — | — | — | — |
| building-non-flooded | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| grass | 0.546255 | 0.706552 | 0.546256 | 0.999998 |
| pool | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| road-flooded | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| road-non-flooded | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| tree | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| vehicle | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| water | 0.000000 | 0.000000 | 0.000000 | 0.000000 |

</details>

<details>
<summary>FloodNet · Residual U-Net · Residual comparison (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| building-flooded | — | — | — | — |
| building-non-flooded | 0.005389 | 0.010720 | 0.156550 | 0.005550 |
| grass | 0.546966 | 0.707147 | 0.547164 | 0.999342 |
| pool | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| road-flooded | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| road-non-flooded | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| tree | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| vehicle | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| water | 0.000199 | 0.000398 | 0.018503 | 0.000201 |

</details>

<details>
<summary>FloodNet · Tiny U-Net · Matched budget (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| building-flooded | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| building-non-flooded | 0.081907 | 0.151412 | 0.134047 | 0.173947 |
| grass | 0.621915 | 0.766890 | 0.636512 | 0.964438 |
| pool | 0.012468 | 0.024629 | 0.012595 | 0.552828 |
| road-flooded | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| road-non-flooded | 0.000115 | 0.000229 | 0.454545 | 0.000115 |
| tree | 0.008668 | 0.017186 | 0.060724 | 0.010010 |
| vehicle | 0.002477 | 0.004941 | 0.015152 | 0.002952 |
| water | 0.000000 | 0.000000 | 0.000000 | 0.000000 |

</details>

<details>
<summary>FloodNet · Residual U-Net · Matched budget (validation)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| building-flooded | 0.242043 | 0.389750 | 0.255500 | 0.821294 |
| building-non-flooded | 0.359948 | 0.529355 | 0.623203 | 0.460073 |
| grass | 0.712380 | 0.832035 | 0.800287 | 0.866407 |
| pool | 0.269831 | 0.424987 | 0.343103 | 0.558205 |
| road-flooded | 0.106419 | 0.192367 | 0.269047 | 0.149701 |
| road-non-flooded | 0.517960 | 0.682442 | 0.750995 | 0.625358 |
| tree | 0.456591 | 0.626931 | 0.725444 | 0.551975 |
| vehicle | 0.082693 | 0.152754 | 0.085371 | 0.724969 |
| water | 0.412968 | 0.584540 | 0.624451 | 0.549424 |

</details>

<details>
<summary>Wall defects · Residual U-Net · Matched budget (test)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| crack | 0.181236 | 0.306859 | 0.372730 | 0.260774 |
| mold | 0.062970 | 0.118479 | 0.067750 | 0.471613 |
| peeling_paint | 0.089246 | 0.163867 | 0.188435 | 0.144967 |
| stairstep_crack | 0.140571 | 0.246492 | 0.347762 | 0.190901 |
| water_seepage | 0.006803 | 0.013514 | 0.282573 | 0.006923 |

</details>

<details>
<summary>Building facade · Tiny U-Net · Corrected facade labels (test)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| balcony-fence_1 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| car_2 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| facade_0 | — | — | — | — |
| facade_3 | 0.541221 | 0.702327 | 0.541221 | 1.000000 |
| fence_4 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| non-building-infrastructure_5 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| shop_6 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| street_7 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| traffic-infrastructure_8 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| vegetation_9 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| window_10 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |

</details>

<details>
<summary>Building facade · Residual U-Net · Matched budget (test)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| balcony-fence_1 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| car_2 | 0.054430 | 0.103240 | 0.058459 | 0.441239 |
| facade_0 | — | — | — | — |
| facade_3 | 0.549132 | 0.708955 | 0.621522 | 0.825013 |
| fence_4 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| non-building-infrastructure_5 | 0.019167 | 0.037612 | 0.028671 | 0.054659 |
| shop_6 | 0.043011 | 0.082474 | 0.083007 | 0.081949 |
| street_7 | 0.003565 | 0.007105 | 0.335240 | 0.003591 |
| traffic-infrastructure_8 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| vegetation_9 | 0.063318 | 0.119095 | 0.300722 | 0.074250 |
| window_10 | 0.000000 | 0.000000 | 0.000000 | 0.000000 |

</details>

<details>
<summary>FloodNet · Residual U-Net · Residual comparison (test)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| building-flooded | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| building-non-flooded | 0.024202 | 0.047261 | 0.441131 | 0.024968 |
| grass | 0.557258 | 0.715691 | 0.557526 | 0.999136 |
| pool | 0.000732 | 0.001463 | 1.000000 | 0.000732 |
| road-flooded | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| road-non-flooded | 0.000081 | 0.000163 | 0.059308 | 0.000081 |
| tree | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| vehicle | 0.000000 | 0.000000 | 0.000000 | 0.000000 |
| water | 0.000285 | 0.000570 | 0.038292 | 0.000287 |

</details>

<details>
<summary>FloodNet · Residual U-Net · Matched budget (test)</summary>

| Label | IoU | Dice | Precision | Recall |
| --- | ---: | ---: | ---: | ---: |
| building-flooded | 0.192346 | 0.322634 | 0.209871 | 0.697286 |
| building-non-flooded | 0.314443 | 0.478443 | 0.583032 | 0.405670 |
| grass | 0.693606 | 0.819088 | 0.789691 | 0.850758 |
| pool | 0.205601 | 0.341077 | 0.264403 | 0.480384 |
| road-flooded | 0.100761 | 0.183076 | 0.237020 | 0.149134 |
| road-non-flooded | 0.477790 | 0.646628 | 0.722730 | 0.585026 |
| tree | 0.426392 | 0.597861 | 0.694063 | 0.525081 |
| vehicle | 0.058104 | 0.109826 | 0.059906 | 0.658832 |
| water | 0.397787 | 0.569167 | 0.579383 | 0.559304 |

</details>

### Evidence

- DACL10K · Tiny U-Net · Tiny comparison (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `219391fdb2114eb78c98d55005f11349`. Evaluation run `b1bf4eeed8384e9fafa01238cc9d5521`.
- DACL10K · Residual U-Net · Residual comparison (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `51a348d8bdb0495e9ded626ede1a5cb9`. Evaluation run `659a43de775249e3a4e55baee8839c11`.
- DACL10K · Tiny U-Net · Matched budget (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `80b5eb2844fc4135bb27e22f622561a9`. Evaluation run `101f40c03357408fba025d43a7715a20`.
- DACL10K · Residual U-Net · Matched budget (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `9d8f890d5c934cc9bf31d03708b04dda`. Evaluation run `50d9c4c290ea4333a52ee0ee60e71aeb`.
- Wall defects · Tiny U-Net · Matched budget (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `8b0c4f8a390c4647ade140cd99807bd5`. Evaluation run `b3540dd14d1540ebb1765a7c641e7e19`.
- Wall defects · Residual U-Net · Matched budget (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `09e1354824ee4ae99fdb7f8daeffb8af`. Evaluation run `e40cb9e2d2ef404692dd78e76d498e1c`.
- Building facade · Tiny U-Net · Corrected facade labels (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `0f4f39e809ac4d61bb86793952d7078f`. Evaluation run `aa6798ea74074018ba96a951fdf27a7b`.
- Building facade · Residual U-Net · Corrected facade labels (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `abc7a4971b6f453f9a66be389a8e293f`. Evaluation run `f356cb7f496b4080b5395af64046f494`.
- Building facade · Tiny U-Net · Matched budget (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `9acb611e304f4de7960ade32a5541cc7`. Evaluation run `4b10d202c6604e97a4ad27129be3013a`.
- Building facade · Residual U-Net · Matched budget (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `0c014e2874a94587ab300b6f42644f70`. Evaluation run `a6eac2475d87487b823b5a92d9b05cad`.
- Corrosion · Tiny U-Net · Tiny comparison (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `938465ad81214c898acc89e4620f6f3a`. Evaluation run `445f9bab07bd4c14bcef7ce01f6cc5f5`.
- Corrosion · Residual U-Net · Residual comparison (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `75184eb51bce405c842ad1dfd1db045b`. Evaluation run `f602e0740f73445aaaf588d28d3c2dc2`.
- Corrosion · Tiny U-Net · Matched budget (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `0a986c8d0faa4d78b10de1693ef94d14`. Evaluation run `30acf8a761694f87ac50095533ac4f69`.
- Corrosion · Tiny U-Net · Weighted serving checkpoint (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `bf94ae0702a34345b5869988fcfd4fa8`. Evaluation run `c1191a32906146e294fc802a8731af5d`.
- Corrosion · Residual U-Net · Matched budget (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `eccda2bad5b34bb0be8b5f74787ae9d7`. Evaluation run `2a84d297a7fb4fe3ad40ee9be827a05f`.
- FloodNet · Tiny U-Net · Tiny comparison (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `d03c685aff7e4a7d8298eebff6f75e08`. Evaluation run `8f31ed99e4774587bd9ad4963ec34678`.
- FloodNet · Residual U-Net · Residual comparison (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `152647cbd08a47dcb22f0050612e41ed`. Evaluation run `5ae0a04ef2134b21828b09ca4e1d497e`.
- FloodNet · Tiny U-Net · Matched budget (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `2dafa7f9d8424300804365a3a893ba43`. Evaluation run `f6de024ac9824fe586dcc2c700f8c3bc`.
- FloodNet · Residual U-Net · Matched budget (validation). Read-only PyTorch evaluation of the existing checkpoint. Training run `b80522e537f244ef92986fb9ca22d99d`. Evaluation run `181ad38509874490bdf63236a0a5b44c`.
- Wall defects · Residual U-Net · Matched budget (test). Read-only PyTorch evaluation of the existing checkpoint. Training run `09e1354824ee4ae99fdb7f8daeffb8af`. Evaluation run `48eef8bce5b34b82a2c1eef44cca5eed`.
- Building facade · Tiny U-Net · Corrected facade labels (test). Read-only PyTorch evaluation of the existing checkpoint. Training run `0f4f39e809ac4d61bb86793952d7078f`.
- Building facade · Residual U-Net · Matched budget (test). Read-only PyTorch evaluation of the existing checkpoint. Training run `0c014e2874a94587ab300b6f42644f70`. Evaluation run `e41d0005f0fb40db972400f2ea84bb85`.
- FloodNet · Residual U-Net · Residual comparison (test). Read-only PyTorch evaluation of the existing checkpoint. Training run `152647cbd08a47dcb22f0050612e41ed`.
- FloodNet · Residual U-Net · Matched budget (test). Read-only PyTorch evaluation of the existing checkpoint. Training run `b80522e537f244ef92986fb9ca22d99d`. Evaluation run `78bdf5d0529f4c8aac0f9a1aed878be3`.

<!-- /RESULTS -->

Both DACL10K pilots found zero foreground overlap on their 128-image validation
subsets. The selected facade and FloodNet checkpoints reached test mean IoU
of 0.054122 on 83 images and 0.064729 on 448 images, respectively. These pilot
scores provide limited evidence of reliable segmentation. The weighted
corrosion checkpoint reached 0.368003 mean IoU and 0.538015 mean Dice on 44
validation images after training on 396 images over five epochs. Only Fair
Steel Corrosion had a scored foreground class in that evaluation. The separate
128-image corrosion pilot runs used a different training budget.

The following matrix is for the weighted corrosion serving checkpoint on
all 44 available validation images. Each row is normalized within the actual
class, with pixel counts printed under percentages. Blank-class rows indicate
that the validation subset contained no actual pixels for that class.

![Row-normalized corrosion pixel confusion matrix](docs/results/corrosion-confusion-matrix.png)

To recreate a read-only measurement, write a fresh report and figure path:

```powershell
.\.venv\Scripts\python.exe scripts/measure_results.py --dataset corrosion `
  --manifest data/processed/corrosion_manifest.json `
  --checkpoint models/corrosion_tiny_unet_weighted.pt --split validation `
  --max-samples 44 --latency-runs 25 --output artifacts/corrosion-recheck.json `
  --confusion-matrix artifacts/corrosion-recheck.png
```

For a labeled held-out measurement, use `--split test` with the matching
facade or FloodNet manifest and the checkpoint selected on validation. The
corrosion manifest uses the source folder named `Test` for validation and
contains no additional held-out split.

The home page pairs original sample photos with overlays produced by the
existing checkpoint. The overlays show predicted regions. [Sample manifest](frontend/public/samples/manifest.json) · [Virginia Tech dataset and license](https://doi.org/10.7294/16624663.v2)

| Example | Original | Predicted overlay |
| --- | --- | --- |
| Broad surface staining | [Photo](frontend/public/samples/steel-1-original.jpg) | [Overlay](frontend/public/samples/steel-1-overlay.jpg) |
| Uneven staining | [Photo](frontend/public/samples/steel-2-original.jpg) | [Overlay](frontend/public/samples/steel-2-overlay.jpg) |
| Small patch | [Photo](frontend/public/samples/steel-3-original.jpg) | [Overlay](frontend/public/samples/steel-3-overlay.jpg) |

Regenerate the sample pairs from the matching local assets with
`.\.venv\Scripts\python.exe -m scripts.make_demo_photos`.

## MLOps walkthrough

### Git

Keep source, tests, DVC pointers, and small result summaries in Git. Raw data,
weights, local experiments, uploads, credentials and dependency folders stay
outside source control.

```powershell
git status --short
git diff --check
git switch -c urban-skin/your-change
```

Review the files you intend to stage and run the checks below before publishing
a branch.

### DVC

```powershell
.\.venv\Scripts\python.exe -m dvc status
.\.venv\Scripts\python.exe -m dvc repro audit
.\.venv\Scripts\python.exe -m dvc checkout models/corrosion_tiny_unet_weighted.onnx.dvc
```

Inspect `data/*.dvc` for raw data versions and `dvc.lock` for the
DACL10K audit and corrosion preparation, training, and evaluation stages.
Use `dvc remote list` to see the local artifact remote. Another machine needs
access to the remote objects or to the matching local files.

### MLflow tracking and registry

```powershell
.\.venv\Scripts\python.exe -m mlflow ui --backend-store-uri .\mlruns --port 5000
```

Open [MLflow Tracking](http://127.0.0.1:5000). Compare runs for the same dataset
and matching budget. Review the training parameters, evaluation sample count,
and tracked checkpoint. The weighted corrosion training run ID is visible
in the generated evidence list. Keep the existing file store intact.

After exporting and verifying the ONNX file, register it in a separate local
SQLite registry and give the verified version the `champion` alias:

```powershell
.\.venv\Scripts\python.exe -m scripts.register_model `
  --model models/corrosion_tiny_unet_weighted.onnx --alias champion `
  --validation-run c1191a32906146e294fc802a8731af5d

.\.venv\Scripts\python.exe -m mlflow ui --backend-store-uri .\mlruns `
  --registry-store-uri sqlite:///./artifacts/urban_skin_registry.db --port 5000
```

Stop the earlier tracking-only UI before starting the registry view on the
same port. In **Models**, open `urban-skin-corrosion` version 1 to see the
`champion` alias and the validation run ID in the `local_validation_run` tag.
Set the serving checkpoint path explicitly when switching models.

### ONNX export and serving

Use an existing checkpoint. The output belongs under the ignored `models/`
directory. The export command verifies ONNX Runtime against PyTorch and can
record a CPU benchmark without changing training results.

```powershell
.\.venv\Scripts\python.exe -m urban_skin.models.export_onnx --dataset corrosion `
  --checkpoint models/corrosion_tiny_unet_weighted.pt `
  --output artifacts/corrosion_recheck.onnx --benchmark-report artifacts/corrosion_onnx_recheck.json

$env:CORROSION_MODEL_PATH = "models/corrosion_tiny_unet_weighted.onnx"
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app
```

Read `/model/metadata?dataset=corrosion`, then test the same image on
`/predict/visualize?dataset=corrosion`. Use a new PowerShell session to return
to the default configuration. ONNX latency depends on hardware and input
shape. A difference in runtime latency does not establish a change in
segmentation accuracy.

### Monitoring and API checks

Use `/health` for service status and CPU/GPU availability, and `/model/metadata?dataset=corrosion`
to check the selected runtime and class labels. Authorized developer sessions
also receive validation metrics for the matching weighted corrosion model.
Use `/predict` for a single photo and `/predict/visualize` for its overlay.
`/analyze` accepts a batch and reports individual file errors. The inspection
demo shows browser round-trip time and server inference time. Browser
timing includes request and response handling. The API timing also includes
prediction postprocessing such as class selection. The separate ONNX benchmark
times only forward passes. The optional monitoring stack collects API outcomes, latency,
process resources and corrosion drift. See [monitoring](docs/MONITORING.md).

### GitHub Actions, tests and lint

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check src backend tests scripts
Push-Location frontend
npm.cmd run build
Pop-Location
docker compose config --quiet
```

Open the **Actions** tab for a published branch. The current CI workflow runs
Ruff, pytest with CPU PyTorch and ONNX Runtime, the Vite build, and the two
Compose image builds. The latest hosted run for the published base commit
failed during pytest collection because that commit's workflow did not install
PyTorch; its frontend job passed. The current worktree workflow adds the CPU
PyTorch and ONNX installs, and local checks passed, but those unpushed changes
have no hosted result yet. Check the
[current repository's GitHub Actions](https://github.com/Urban-Skin/Urban-Skin/actions)
for the latest published run.

## Limits and responsible use

Urban Skin screens visible surface conditions. Coverage is the share of pixels
assigned to a class, confidence is uncalibrated, and condition and urgency are
heuristic. A high score is based on visible damage only and does not establish
structural safety. Keep images that reveal people, addresses, or sensitive
infrastructure details private. Follow each dataset's license and obtain
permission before sharing inspection media.

The project has no infrastructure dependency or geographical cascade model.
The prototype uses local SQLite and local file storage. The French academic report has a [LaTeX source](docs/rapport_technique.tex)
and a [compiled PDF](docs/rapport_technique.pdf). The PDF was rebuilt from the
corrected source with Tectonic 0.17.0 and includes the verified wall split
counts and the weak YOLO11n test result.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Model unavailable or HTTP 503 | Confirm the configured checkpoint file exists and its matching manifest is in `data/processed/`. |
| Upload partly succeeds | Read the per-file messages. The API accepts JPEG, PNG and WebP, up to 40 files per inspection, subject to the byte and pixel limits. |
| Sign-in lost after an API restart | Check that `JWT_SECRET` is configured in the local `.env` and has not changed. |
| An admin page is unavailable | Sign in with the registered admin account. Restart the API if you changed `ADMIN_EMAIL` before registration. |
| Camera unavailable | Grant browser camera permission and use `localhost` or HTTPS. |
| PowerShell blocks `npm.ps1` | Use `npm.cmd`, as shown in the commands. |
| Port 5173 or 8000 is busy | Use the tested `URBAN_SKIN_WEB_PORT=5180` and `URBAN_SKIN_API_PORT=8180` settings above. |
| ONNX file missing | Restore the cached DVC object if available, or use the existing PyTorch checkpoint by setting `CORROSION_MODEL_PATH=models/corrosion_tiny_unet_weighted.pt`. |
| MLflow opens but the registered model is missing | Start the UI with the SQLite `--registry-store-uri` in the command above. |
| Results script reports stale outputs | Use the same report and MLflow inputs, then run `scripts/render_results.py` with the local Python interpreter. |
