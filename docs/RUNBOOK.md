# Presentation runbook

Use two terminals in PowerShell. Start from the repository root with the
working `.venv`, local checkpoints, and prepared manifests. The [README](../README.md)
covers fresh setup and the local signing key. Use the [defense checklist](../DEFENSE_CHECKLIST.md)
for the professor's 5-minute application demo, 5-minute MLOps demo, and
5–10-minute code review. The presentation uses the running app and IDE.

## Before the defense

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check backend src tests scripts
.\.venv\Scripts\python.exe -m scripts.render_results --check
Push-Location frontend
npm.cmd run build
Pop-Location
docker compose config --quiet
```

For normal admin access, configure `ADMIN_EMAIL` before registering that
address. The defense command below uses the explicit local developer flag.
Prepare `steel-1-original.jpg` and `steel-3-original.jpg` in
`frontend/public/samples/`. Grant webcam permission in your presentation
browser. The rehearsal captured a synthetic frame in the app and opened
the physical camera at 640 × 480 in an isolated Edge profile.

## First five minutes

Start Docker Desktop and run from the repository root:

```powershell
$env:URBAN_SKIN_WEB_PORT = '5180'
$env:URBAN_SKIN_API_PORT = '8180'
$env:VITE_DEV_MODE = 'true'
$env:CORROSION_MODEL_PATH = 'models/corrosion_tiny_unet_weighted.onnx'
docker compose -p urban-skin-defense-audit up --build --pull never
```

Open [Urban Skin](http://127.0.0.1:5180) and [Swagger](http://127.0.0.1:8180/docs).
The frontend opens on the public customer home. Describe the original and
predicted-mask gallery, then sign in. Create a project, start a corrosion
inspection (**Steel and rust**) and upload the two prepared JPEGs. Show the saved
inspection, **Overlay** toggle, attention order, history and print
preview.

Open **Inspection demo** from the customer header or project sidebar. Click
**Analyze sample photo** to show one-click real inference. The
sequence dashboard supports inspection-type selection, drag and drop,
camera capture, overlay selection, per-photo ranking, and JSON export.
Browser round-trip timing includes transfer and response handling. The API
inference time includes prediction postprocessing. The recorded ONNX/PyTorch
benchmark times forward passes separately. [Inspection demo](http://127.0.0.1:5180/demo)

For the API portion, show `GET /health` and `/model/metadata?dataset=corrosion`.
Metadata should identify ONNX Runtime for this launch. Try
`POST /predict/visualize?dataset=corrosion` for a single photo,
or `POST /analyze` with `include_overlay=true` for a sequence. A malformed
file is reported individually if other files succeed. An entirely invalid
batch returns HTTP 400.

### Fallbacks

- If the exact defense images are already built with the dev flag enabled,
  keep the four environment variables above and use
  `docker compose -p urban-skin-defense-audit up --no-build --pull never`.
- If the ONNX artifact is unavailable but the existing PyTorch checkpoint and
  manifest are present, set `$env:CORROSION_MODEL_PATH = 'models/corrosion_tiny_unet_weighted.pt'`
  and relaunch. State which runtime the metadata shows.
- If camera capture fails, use the bundled JPEGs or **Analyze sample photo**.

For the native fallback, use ports 8000 and 5173 after confirming they are free.
In terminal 1, run:

```powershell
$env:VITE_DEV_MODE = 'true'
$env:CORROSION_MODEL_PATH = 'models/corrosion_tiny_unet_weighted.onnx'
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app
```

In terminal 2, run:

```powershell
$env:VITE_DEV_MODE = 'true'
Set-Location frontend
npm.cmd run dev
```

Open the [native frontend](http://127.0.0.1:5173) or [native Swagger](http://127.0.0.1:8000/docs). The local API uses the account
database and media under `storage/` with the key from `.env`.

## Next five minutes

Open `/developer` directly to show the comparison and per-class breakdown. For the
weighted corrosion checkpoint, the evaluation uses 44 validation images
and reports **0.368003 mean IoU** and **0.538015 mean Dice**. The training
run used 396 actual images across five epochs, with a configured cap of 512.
The separate 128-image corrosion runs used a different budget. The two
DACL10K pilots found zero overlap on their 128-image validation subsets.

Open the local tracking UI:

```powershell
.\.venv\Scripts\python.exe -m mlflow ui --backend-store-uri .\mlruns --registry-store-uri sqlite:///./artifacts/urban_skin_registry.db --port 5000
```

Visit [MLflow Tracking](http://127.0.0.1:5000). Open evaluation run
`c1191a32906146e294fc802a8731af5d` and training run
`bf94ae0702a34345b5869988fcfd4fa8`. Show the sample counts, metric names,
model artifact and separate run budgets. In **Models**, show `urban-skin-corrosion`
version 1 with alias `champion`. Compare the recorded CPU ONNX and PyTorch
benchmark in the [developer results](http://127.0.0.1:5180/developer).

Show `data/*.dvc` and `dvc.lock`. The pipeline includes the DACL10K audit
and corrosion preparation, training, and evaluation. Show the corrosion ONNX
pointer and the configured local remote. A fresh clone needs the raw data
and artifact objects. Open the
[current repository's GitHub Actions](https://github.com/Urban-Skin/Urban-Skin/actions)
and distinguish its runs from the current local checks. An older hosted run
belonged to the former repository and is not evidence for this repository. A
hosted run of the final worktree is pending.

## Code review

Follow a single photo through the manifest loader, segmentation architecture,
API inference, owner-scoped file storage, inspection conditions, and React
display. Stop at the split and test-label checks to explain why the new
held-out results cover facade, FloodNet, and walls. Review the [corrosion confusion
matrix](results/corrosion-confusion-matrix.png) and bring the [technical report PDF](rapport_technique.pdf)
for the academic write-up. To rebuild from the [LaTeX source](rapport_technique.tex)
with Tectonic available on `PATH`, run from the repository root:

```powershell
Push-Location docs
tectonic rapport_technique.tex
Pop-Location
```

Pixel coverage measures predicted regions. The condition score and urgency
are visible-image heuristics, and the system has no geographical or
dependency-graph model. The local RDD2022 copy was audited and provides no
labeled training split for the proposed detector. The wall YOLO results use
native bounding-box metrics in the [README](../README.md).
