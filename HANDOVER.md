# Urban Skin - Agent Handover

Last updated: 2026-12-13

## 1. Mission and current status

Urban Skin is a local infrastructure-damage screening prototype. It combines
dataset-specific segmentation, FastAPI inference and storage, and a React/Vite
frontend. It is not a certified structural-inspection system.

**Phase 1 is complete for local use.** The customer app has account routes,
project and inspection pages, a public sample gallery, and **Inspection demo**
at `/demo`. Open `/developer` directly for model results with an admin account
or trusted local developer mode. Old `/developer/demo` links redirect to `/demo`.

## 2. Verified state

- The latest pytest run passed all 32 tests. Ruff and the Vite production
  build passed.
- A headless browser verified account protection, project creation and editing,
  search and deletion, two saved corrosion inspections, history and trend,
  previous-inspection comparison, marked-area images, PDF printing, and the
  375-pixel layout with both themes. It also loaded the restricted developer
  results, ran one-click sample inference, and captured a synthetic camera
  frame. A separate loopback check opened the physical webcam in a temporary
  Edge session at 640 × 480 and immediately stopped the camera. Permission
  was pre-granted in that profile. No photo or audio was saved.
- A separate API smoke verified the real ONNX model, authenticated corrosion
  metadata, owner-only media, and project file cleanup with disposable storage.
  Local MLflow served the original evaluation run and the `champion` alias.
- A local smoke test registered and signed in users, created and updated a
  project, analyzed real corrosion photos with an existing checkpoint, verified
  owner-only access to stored media and checked deletion of inspection files.
- The local `.env` signing key kept a JWT valid across two backend processes.
  The smoke test used disposable SQLite and media storage, and the existing
  local SQLite schema matched all four models.
- Both Compose images built. On ports 5180 and 8180 the stack served the app,
  sample gallery, Swagger, developer results, ONNX metadata and real inference.
  A mixed batch returned an overlay and a per-file error. Ports 5173 and 8000
  were occupied by existing processes during the rehearsal.
- Hosted CI still reflects the published commit before the local CPU PyTorch
  workflow fix.
- The implementation and final documentation edits are local and unstaged.

### Final documentation

- [README](README.md) covers Windows setup, architecture, usage, measured
  results, MLOps, monitoring, responsible use and troubleshooting.
- [Runbook](docs/RUNBOOK.md) gives the tested Compose launch, MLflow tracking
  and Registry launch, and the cached-image, PyTorch and native fallbacks.
- [Defense checklist](DEFENSE_CHECKLIST.md) follows page 11 of the professor's
  guide with the timed sequence, exact commands, sample files and run IDs.
- The updated French [technical report PDF](docs/rapport_technique.pdf) was
  compiled from [LaTeX](docs/rapport_technique.tex) with Tectonic 0.17.0. The
  five-page PDF was checked for recorded results and the embedded confusion
  matrix.
- `python -m scripts.render_results --check` verifies the 11 measured rows in
  the README and developer snapshot against the available evidence.

## 3. Product decisions

- Everything must run locally and for free.
- Customer project and inspection pages use plain findings. **Inspection demo**
  shows runtime and timing details for live inference. Recorded benchmark
  metrics such as IoU, Dice, and mIoU belong on the developer page.
- Customer-facing findings use plain labels such as:
  - "Broken or chipped concrete"
  - "Visible steel bars"
  - "White salt deposits"
  - "Rust stains"
  - "Damp area"
  - "Crack"
- Severity is described as Minor, Moderate, Serious or Uncertain.
- A no-damage result must not become a perfect 100/100. Healthy scores are
  capped at 97/100 and accompanied by the visible-damage-only limitation.
- Damage specks below 0.1% are ignored.
- Low-confidence predictions should ask for a clearer photo.
- Model/benchmark metrics belong on a restricted developer page.
- Percentages and scores must come from real model/decision logic, never
  hard-coded demo numbers.
- DACL10K, corrosion, facade, FloodNet and walls remain separate datasets and
  class vocabularies.
- RescueNet is excluded because of storage constraints.
- RDD2022 is audit-only until there is a labeled local train/validation split.
- Wall datasets use rectangular masks only as a compatibility experiment;
  native YOLO detection is more faithful.
- The current infrastructure graph/cascade feature is not implemented.

## 4. Architecture

```text
data/<dataset>/                 Local source datasets, excluded from Git
  |
  +-- source-specific adapters
          |
          +-- data/processed/*_manifest.json
                  |
                  +-- src/urban_skin/models/ training and evaluation
                          |
                          +-- models/*.pt checkpoints
                          +-- mlruns/ MLflow artifacts
                                  |
                                  +-- backend/app FastAPI API
                                          |
                                          +-- SQLite accounts/projects
                                          +-- storage/users/.../ photos
                                          +-- frontend/ React dashboard
```

### Python package

- `src/urban_skin/data/`: auditing, dataset adapters and manifest preparation.
- `src/urban_skin/models/`: Tiny U-Net, Residual U-Net, training and evaluation.
- `src/urban_skin/decision/`: condition score, priority and friendly labels.
- `backend/app/`: FastAPI application, authentication, inference and storage.
- `tests/`: API, accounts/projects, data preparation and decision tests.

### Frontend

- `frontend/`: React/Vite application.
- `frontend/src/main.jsx`: current application entry and dashboard UI.
- `frontend/src/style.css`: current visual styling.
- `frontend/public/`: static frontend assets.

### Runtime artifacts

- `data/`: datasets, largely ignored and DVC-managed.
- `data/processed/`: generated manifests.
- `models/`: local PyTorch checkpoints; ignored.
- `mlruns/`: local MLflow runs; ignored.
- `storage/`: SQLite database and uploaded project/inspection photos; ignored.
- `frontend/node_modules/`: ignored dependencies.
- `frontend/dist/`: ignored build output.

## 5. Existing feature inventory

### Dataset and training

- Independent DACL10K, wall, facade, corrosion and FloodNet adapters.
- Tiny U-Net and Residual U-Net implementations.
- Weighted cross entropy plus Dice-oriented evaluation.
- Dataset-separated MLflow experiment support.
- DVC pipeline and Docker configuration.
- Separate YOLO data/preparation support for walls and RDD2022. A four-epoch
  CPU wall YOLO11n run exists, but its test mAP50 is only 0.001633 and should
  not be represented as a successful detector.

### API

- `GET /health`
- `GET /model/metadata`
- `POST /predict`
- `POST /predict/visualize`
- `POST /analyze`
- `POST /predict/batch`
- Sequence analysis supports 1–40 photos and partial `errors`.
- The standalone visualize endpoint returns an overlay where supported.

### Frontend

- React/Vite dashboard exists.
- Dataset selection.
- Single and sequence photo upload.
- Browser camera capture.
- Overlay image review.
- Priority/class/damage summary.
- JSON export.
- Browser round-trip time and server inference timing are separate.

### Phase 1 backend accounts and storage

Implemented and verified locally:

- SQLAlchemy SQLite schema:
  - `users`
  - `projects`
  - `inspections`
  - `photos`
- `create_all` database initialization.
- Argon2 password hashing.
- Short-lived HS256 bearer JWT tokens.
- `/auth/register`
- `/auth/login`
- `/auth/me`
- In-memory login rate limit.
- Project CRUD under `/projects`.
- Inspection create/list/detail/delete.
- User-scoped project and inspection queries.
- Original image, generated thumbnail and overlay media routes.
- Storage under:
  `storage/users/<user-id>/<project-id>/<inspection-id>/`
- Upload byte size, pixel count, decoded format and content checks. Invalid
  photos are reported individually and the valid photos are saved.
- Sanitized filenames and storage-path traversal guards.
- Customer-safe findings and explanations, including separate guidance for
  uncertain photos and inspection types without damage scoring.
- Deterministic/no-perfect-score decision behavior.
- Customer-friendly class labels.

## 6. Important files

### Backend

- `backend/app/main.py`: FastAPI app, lifespan, CORS, existing and account routers.
- `backend/app/auth.py`: register, login and `/auth/me`.
- `backend/app/security.py`: password hashing and bearer JWT.
- `backend/app/settings.py`: `.env`, JWT, database, storage, CORS and upload settings.
- `backend/app/account_schemas.py`: auth/project/inspection contracts.
- `backend/app/db/base.py`: SQLAlchemy base.
- `backend/app/db/session.py`: engine, session and database initialization.
- `backend/app/db/models.py`: SQLAlchemy `User`, `Project`, `Inspection` and `Photo`.
- `backend/app/projects.py`: owner-scoped projects, inspection storage and media routes.
- `backend/app/inference.py`: `.pt` checkpoint loading and predictions.
- `backend/app/services.py`: shared inference service instance.
- `backend/app/schemas.py`: public inference response schemas.

### Decision and models

- `src/urban_skin/decision/health.py`: realistic condition and priority logic.
- `src/urban_skin/decision/labels.py`: customer-friendly damage labels.
- `src/urban_skin/models/segmentation.py`: segmentation model definitions.
- `src/urban_skin/models/train.py`: DACL10K training entry point.
- `src/urban_skin/models/train_universal.py`: universal dataset training.
- `src/urban_skin/models/evaluate_universal.py`: universal evaluation.

### Configuration and docs

- `pyproject.toml`: dependencies and pytest/Ruff configuration.
- `.env.example`: copy to `.env` and fill secrets/local paths.
- `.gitignore`: local data, artifacts, storage and frontend exclusions.
- `docker-compose.yml`: backend/frontend Compose setup.
- `Dockerfile` files: locate each service Dockerfile before changing it.
- `dvc.yaml`: pipeline stages.
- `docs/RUNBOOK.md`: presentation/demo commands.
- `docs/CHANGES.md`: patch integration record.
- `docs/rapport_technique.tex`: French report source.
- `README.md`: existing project overview and run commands.

## 7. Environment setup

Windows + VS Code:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev,ml]"
Set-Location frontend
npm install
Set-Location ..
```

On a machine without a local `.env`, start from the example:

```powershell
Copy-Item .env.example .env
```

Set at minimum:

```dotenv
JWT_SECRET=<generate a long random secret>
DATABASE_URL=sqlite:///./storage/urban_skin.db
STORAGE_ROOT=storage
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
JWT_ACCESS_TOKEN_MINUTES=30
ADMIN_EMAIL=<optional exact lowercase admin email>
```

Generate a secret with:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(48))"
```

The current workspace already has a generated local key. Git and the Docker
build context exclude `.env` and `storage/`. If `JWT_SECRET` is unset, the API
uses a process-random key and issues tokens that expire on restart.

## 8. Commands

### Required checks

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check src backend tests scripts
Set-Location frontend
npm.cmd run build
Set-Location ..
docker compose config --quiet
```

### Run API and frontend

Terminal 1:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload
```

Terminal 2:

```powershell
Set-Location frontend
npm run dev
```

Open `http://localhost:5173`, `http://127.0.0.1:8000/docs` and
`http://127.0.0.1:8000/health`.

### Local MLflow

Run the tracking and Registry UI from the repository root:

```powershell
.\.venv\Scripts\python.exe -m mlflow ui --backend-store-uri .\mlruns --registry-store-uri sqlite:///./artifacts/urban_skin_registry.db --port 5000
```

Open `http://127.0.0.1:5000`.

### Docker

Defense launch on the tested alternate loopback ports:

```powershell
$env:URBAN_SKIN_WEB_PORT = '5180'
$env:URBAN_SKIN_API_PORT = '8180'
$env:VITE_DEV_MODE = 'true'
$env:CORROSION_MODEL_PATH = 'models/corrosion_tiny_unet_weighted.onnx'
docker compose -p urban-skin-defense-audit up --build --pull never
```

Open `http://127.0.0.1:5180` and choose **Inspection demo** to open `/demo`.
Swagger is at `http://127.0.0.1:8180/docs`. For model results, open `/developer`
directly. Omit the dev flag for normal usage and sign in as an admin for
developer access. Compose mounts existing models and manifests read-only and
uses the local `.env` and storage volume.

## 9. Recent changes

The following work was added immediately before the handover:

- Added SQLAlchemy database modules and models.
- Added Argon2 password hashing and JWT bearer authentication.
- Added auth routes and login-rate limiting.
- Added project and inspection CRUD routes.
- Added local project/photo/thumbnail/overlay storage.
- Added ownership isolation across projects and inspection media.
- Added upload limits, MIME validation and filename sanitization.
- Added customer-safe findings, severity and explanation fields.
- Added `MIN_VISIBLE_DAMAGE_PERCENT` filtering and the 97-point healthy score
  cap.
- Added realistic and deterministic decision tests.
- Added register/login/ownership/inspection tests.
- Updated `.env.example`, `.gitignore` and `pyproject.toml`.

The DACL10K, facade, corrosion and FloodNet work from earlier conversations
remains in place. The facade bug, sequence analysis, camera capture, Docker
configuration and technical report source remain as previously integrated.

## 10. Known bugs and remaining work

### Backend

- No HTTP-only cookie auth is implemented; the Phase 1 implementation uses
  bearer tokens.
- Login rate limiting is process-local/in-memory and is reset on restart.
- SQLite is sufficient for local development, not multi-instance production.
- No email verification or password reset exists.
- `ADMIN_EMAIL` assigns admin role during registration; no later role-change
  endpoint exists.
- Media access requires bearer authentication and project ownership.
- SQLite initialization uses `create_all`. Schema changes on older databases
  require a migration strategy.
- Fixed a data-loss bug on project and inspection deletes. The old routes
  removed media before the SQLite commit. Both routes now stage the media in
  a sibling `.pending-delete-<id>` directory, restore it on commit failure,
  and purge it after success. Fault injection reproduced the old 404 on photo
  reads and now verifies that records, original bytes, and thumbnails survive.
  Four focused tests passed, including successful retry and ownership checks.
- Interruption during deletion or a filesystem cleanup error can still leave
  a staged directory for manual recovery. With the API stopped, back up the
  staged files and check the corresponding database record before restoring
  or removing them. Use a disposable project to demonstrate deletion.

### Inference

- PyTorch `.pt` checkpoints remain the default. The corrosion ONNX artifact
  can be selected through `CORROSION_MODEL_PATH`.
- Multiple dataset paths and metadata can reference missing checkpoints.
- The `model_loaded` property is DACL10K-specific.
- Confidence is not calibrated.
- Damage and priority outputs are heuristics, not structural guarantees.
- RDD2022 is not trained locally.
- Wall segmentation is a coarse bounding-box-mask experiment. The separate
  YOLO11n wall run is also weak (test mAP50 0.001633).
- Keep model and latency values out of saved customer inspection reports.

### Frontend phases

The customer shell, authentication, project CRUD and search, ordered uploads,
history, trends, prior-inspection comparison, repair recommendations and print
styles are implemented. Upload progress indicates a pending request.

The developer page loads 11 recorded evaluation rows from an authorized API.
The technical demo has one-click sample inference, webcam capture, mask
overlays, browser round-trip time and server inference latency.

### MLOps and delivery

- The documented evidence covers nine validation comparisons and two labeled
  held-out evaluations. Full-training comparisons and external validation
  remain incomplete.
- The corrosion export has recorded PyTorch/ONNX parity. DVC has a pointer and
  local cache entry for the derived ONNX model. The separate local MLflow
  Registry has `urban-skin-corrosion` version 1 with alias `champion`.
- Hosted GitHub Actions for the final changes remain pending. The published
  reference run predates the local CPU PyTorch fix, and publishing the
  current worktree requires approval. Show the recorded local checks and
  identify the historical CI result separately during the demo.
- The physical camera check used a temporary browser profile. Allow camera
  access in the presentation browser. If permission or capture fails, use
  **Analyze sample photo** or upload the bundled corrosion JPEGs. The ONNX
  and PyTorch corrosion checkpoints, class manifest, and example files were
  present in the workspace.
- Monitoring currently consists of health, metadata and per-request timings.
  Persistent telemetry and drift detection remain incomplete.

## 11. Priority continuation plan

Start the customer app at `/` and open **Inspection demo** at `/demo`. For model
results, open `/developer` directly with a registered admin account or the
local `VITE_DEV_MODE=true` setting in `.env`. Enable the setting before starting
both services, and rebuild the frontend image when using Compose.

## 12. Assumptions made by the previous agent

- "SQLite via SQLAlchemy (create_all is enough)" is the intended Phase 1
  persistence approach.
- "existing tiny ONNX test fixture" meant the current local `.pt` fixture;
  no confirmed ONNX fixture was found.
- `criticality` adjustment factors are local prototype assumptions:
  low `0.75`, normal `1.0`, high `1.5`.
- `ADMIN_EMAIL` is an exact-email local admin bootstrap mechanism.
- Bearer JWT is acceptable rather than HTTP-only cookies for this phase.
- 30-minute access tokens, 10 MB photo limit and 40-photo sequence limit are
  reasonable local defaults.
- CORS defaults cover localhost ports 5173 and 3000.
- Project/inspection deletion must remove only storage directories below the
  configured storage root.
- Data and model checkpoint paths remain independent of account storage.

## 13. Real measured result context

Existing README measurements are short-run local experiments and must not be
presented as final results. The README already reports weak and zero runs
honestly. Reuse or verify those values before citing them.

Do not invent:

- final mIoU/Dice values;
- per-class IoU;
- model speedups;
- Docker or CI success;
- ONNX support;
- full-training accuracy;
- production-ready structural claims.

## 14. Frontend visual refinement

- Public pages, the authenticated workspace and the developer console share
  purple, navy and neutral theme tokens, outline icons and compact controls.
  Monitor, planned and urgent priorities have distinct colors, icons and labels.
- The supplied concrete photograph illustrates the home page. The sample
  comparison still uses the existing photographs and generated overlays.
- Project detail follows the reference layout with a condition summary, the
  latest saved photo and findings, followed by the trend and inspection history.
  Printable reports put photo evidence before recommendations and comparisons.
- The final `npm.cmd run build` passed. Local Edge checks covered eight page
  layouts at 375, 768, 1024 and 1440 px in both themes with no horizontal
  overflow. Sample switching, route access, the saved photo and overlay switch,
  trend and history, keyboard account menu, delete confirmation and PDF printing
  passed. Sample assets were real and authenticated API responses came from a
  temporary browser test fixture. Live inference and physical webcam capture
  were outside this visual check.

## 15. Full-stack defense rehearsal

- The full Python suite passed 32 tests, including ONNX export parity. Ruff,
  the Vite production build, Compose validation and both Docker builds passed.
  Pytest needed normal Windows access to its temporary fixture directories.
- Edge used the rebuilt Docker app and disposable account storage to verify
  registration, login and logout, project creation/edit/search, ordered uploads,
  two saved corrosion inspections, original and overlay views, condition trend,
  comparison, PDF printing, owner-only media and deletion. Default mode
  enforced the developer role for both the page and the API.
- Swagger served the required endpoints. Real inference calls passed for
  DACL10K, corrosion, facade, FloodNet and walls. Corrosion used ONNX Runtime
  and returned a JPEG overlay. Both batch URLs passed, including a mixed batch
  with one invalid file. The technical console showed live latency and captured
  a synthetic webcam frame. A separate physical camera check opened a 640 × 480
  video stream and stopped it without recording.
- DVC reported the audit stage up to date. The tracked ONNX file and its local
  DVC cache entry matched. Local MLflow served the completed corrosion
  validation run and the `champion` alias for version 1. The results renderer
  verified 11 measured rows in the README and developer snapshot.
- The regular defense stack is running on ports 5180 (app) and 8180 (Swagger)
  with the existing persistent storage and the documented local developer
  flag. MLflow is running on port 5000. Hosted CI for the unpublished worktree
  and additional full-training or external validation remain pending.

## 16. Repository consolidation audit (2026-12-13)

- Work began from `8f84bdc` on `main`, with `origin/main` and `origin/develop`
  at the same commit. `origin` is `Urban-Skin/Urban-Skin`.
- A local `chore/repository-consolidation` branch now points to that same base
  commit. Pre-existing modified, deleted and untracked work remains present and
  uncommitted. No reset, clean, commit, push or history rewrite was performed.
- Both academic cahiers are available: the Deep Learning guide is under
  `docs/` (11 pages) and the MLOps cahier is at the repository root (6 pages).
  The root tracked copies of the Deep Learning guide and project deliverable
  are deleted in the worktree, but exact-byte copies exist under `docs/`.
- `storage/urban_skin.db` and user inspection media exist locally. Do not
  replace, inspect individual content, or remove this persistent data during
  consolidation without explicit approval and a recovery backup.
- Two stopped Urban Skin Compose generations remain in Docker:
  `urban-skin-defense-audit` and `projetdeeplearningmlops`. The former API has
  bind mounts for models, processed data and persistent storage. Neither
  project was removed. An unrelated `docker-hadoop` Compose project remains
  active and untouched.
- DVC has a local-only `storage/dvc-remote`. A follow-up filesystem check
  found nine cache objects there, but this does not prove that all required
  objects are cached. The last successful `dvc status` reported changed audit
  commands and untracked pipeline outputs. DVC status could not be rerun in
  the latest follow-up because the installed Python 3.13 base runtime lacks
  its standard library. No DVC reproduction, garbage collection, or upload was
  run.
- Local MLflow contains 14 experiments and approximately 70 runs, with
  registry metadata in `artifacts/urban_skin_registry.db`. Read-only
  inspection verified registered ONNX source files, SHA-256 tags, and
  validation-run tags. Corrosion `champion` is v1 (weighted Tiny U-Net);
  `candidate` is v2 (Residual U-Net); v3 is registered without an alias. The
  other three dataset candidate aliases point to v2. These are local registry
  pointers, not production approvals; their file URIs are absolute Windows
  paths. The MLflow UI returned HTTP 200 in the previous validation pass but
  no longer responds in the latest follow-up.
- `git diff --check` passes, with a line-ending warning for `docs/RUNBOOK.md`.
- Removed only ignored, reproducible `.pytest_cache/`, `.ruff_cache/`,
  `frontend/dist/`, and source/test/script `__pycache__/` directories.
  `frontend/node_modules/`, virtual environments, data, model weights, reports,
  MLflow state and persistent storage were preserved.
- `scripts.render_results` refreshed the README's marked results block and
  `reports/model_results.json` from existing evidence. The earlier renderer
  check verified 19 rows. The current snapshot contains 24 evaluation rows
  (19 validation and five held-out test); all README metric rows match the
  JSON exactly. No model was retrained and no MLflow run was created or
  modified.
- The [repository audit](docs/REPOSITORY_AUDIT.md) and
  [academic compliance matrix](docs/ACADEMIC_COMPLIANCE.md) record the
  non-destructive inventory and remaining deliverables. MLflow lineage,
  dataset inventory, and model limitations are documented in
  [DATASETS.md](docs/DATASETS.md) and [MODEL_CARD.md](docs/MODEL_CARD.md).
- A separate `urban-skin-consolidation-check` Compose stack was built and
  verified at `http://localhost:5181` (frontend) and `http://localhost:8181`
  (API/Swagger at `/docs`). Both containers reported healthy; the frontend and
  same-origin `/api/health` proxy returned HTTP 200. It used disposable
  storage at `artifacts/consolidation-smoke-storage`; existing stopped projects
  and persistent `storage/` were not touched. On the latest follow-up the
  Docker Desktop engine pipe was unavailable, so current container state and
  the endpoint responses could not be rechecked.
- A real sample-image inference returned in 12.033 ms on CPU. It reported no
  detected damage but marked the result `Uncertain`, with a null condition
  score and an explicit retake warning. Do not present it as a healthy
  classification. Docker reports no GPU available, so this stack does not use
  the host RTX 2050.
- Compose health checks and the frontend's healthy-API dependency are verified.
  The added `DATABASE_URL` and `STORAGE_ROOT` overrides keep smoke tests isolated.
- `docker compose -p urban-skin-consolidation-check down` stops and removes only
  the isolated test containers/network; it preserves built images and the
  disposable bind-mounted storage directory.
- Fresh checks in this consolidation pass: 32 Python tests passed (3 existing
  deprecation warnings), Ruff passed, `npm run build` passed, the results
  renderer previously verified its then-current result rows, and base plus
  monitoring Compose configuration parsed successfully. A follow-up Node
  comparison matched all 24 current README result rows to the JSON snapshot.
  Pytest needed `--basetemp` under the repository because Windows denied
  access to its default temp directory.
- The frontend page and `/api/health` proxy, API Swagger/OpenAPI, and MLflow UI
  all returned HTTP 200. MLflow and the isolated demo stack are currently
  not reachable in the latest follow-up: Docker Desktop's engine pipe is
  unavailable and port 5000 has no response. No cleanup or stop command was
  issued. When available, the MLflow registry remains a native host process,
  not part of Docker.
- The published base commit's latest hosted CI run failed in pytest collection
  because the workflow did not install `torch`; the frontend job passed. The
  current worktree CI YAML now explicitly installs CPU PyTorch and ONNX
  dependencies, and the local suite passed, but these unpublished changes have
  no hosted CI result yet.
- The remaining completion gates are external or environment-dependent:
  restore the host Python/Docker runtimes, re-run DVC status, verify dataset
  licenses with publishers, configure portable shared artifacts, and obtain a
  green hosted CI run after an approved push. No new training, upload, commit,
  or push is implied.
- Added [academic compliance](docs/ACADEMIC_COMPLIANCE.md),
  [dataset inventory](docs/DATASETS.md), and [model card](docs/MODEL_CARD.md)
  documents and linked them from the README. Dataset license verification,
  portable shared artifact storage, hosted CI, and release deployment remain
  open.
- Corrected the technical report's LaTeX source with the verified wall split
  counts and weak YOLO11n test result. No LaTeX compiler was available, so
  `docs/rapport_technique.pdf` is still older than its source; the README warns
  not to rely on that PDF until it is rebuilt.
