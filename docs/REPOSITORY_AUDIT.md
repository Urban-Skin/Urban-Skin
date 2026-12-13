# Repository Audit

Audit started: 2026-12-13  
Branch: `chore/repository-consolidation`  
Repository: `Urban-Skin/Urban-Skin` (`origin`)

This is a non-destructive snapshot. No datasets, model artifacts, user media,
databases, MLflow files, Docker containers, images, networks, volumes, or Git
history were deleted or rewritten during this audit.

## Recovery and Git baseline

- The working tree was on `main`, at `8f84bdc` (`feat: complete visual
  inspection demo path`), with `origin/main` and `origin/develop` at the same
  commit.
- `origin` points to `https://github.com/Urban-Skin/Urban-Skin.git`.
- A fetch completed and `HEAD` had no commit divergence from `origin/main`
  (`0` ahead, `0` behind).
- Before this audit, the worktree already contained extensive modified,
  deleted, and untracked files. A local branch named
  `chore/repository-consolidation` was created at the existing `HEAD`; all
  pre-existing worktree changes remain uncommitted and present.
- No commit, push, reset, clean, history rewrite, or destructive cleanup was
  performed. The branch preserves the base commit, not a backup copy of
  uncommitted files. Before any future destructive action, create a separate
  backup of the specific affected files or data.

## Project inventory

The repository root is the current workspace directory. The working tree
contains Python source under `src/urban_skin`, a FastAPI application under
`backend/app`, a React/Vite frontend under `frontend`, tests under `tests`,
GitHub Actions under `.github/workflows`, DVC configuration and dataset pointer
files, training and result scripts, notebooks, Docker configuration, reports,
and defense/runbook documentation.

The Python implementation includes dataset audit and preparation adapters,
Tiny U-Net and Residual U-Net segmentation, YOLO training support, evaluation
and checkpoint/export helpers. The API has inference, authentication,
project/inspection, developer and monitoring modules. These are source-level
inventory findings; they do not by themselves prove that every feature or
model was successfully trained or deployed.

### Academic documents

Available locally:

- `docs/Guide_Projet_Deep_Learning_Avance.pdf` — 11 pages.
- `Cahier des Charges Projet MLOps.pdf` — 6 pages.
- `docs/Urban_Skin_Deliverable.pdf` — preserved project deliverable/report
  candidate; its role as the original proposal still needs confirmation from
  its contents.
- `docs/rapport_technique.tex` and `docs/rapport_technique.pdf`.

The tracked root copies of `Guide_Projet_Deep_Learning_Avance.pdf` and
`Urban_Skin_Deliverable.pdf` appear as deleted in Git status, while byte-for-byte
identical copies exist under `docs/` (their Git object hashes match). They have
not been restored or removed; the move should be represented cleanly in Git
when the user approves staging.

The Deep Learning guide requires, among other items, a chosen vision axis,
FastAPI/Pydantic endpoints (`/health`, `/model/metadata`, `/predict`,
`/predict/visualize`), React/Angular ingestion and visualization, DVC,
MLflow tracking/registry, ONNX inference optimization, Docker Compose, CI,
tests, a LaTeX report, and a live technical defense (guide pages 2, 6–11).
The MLOps cahier calls for DVC data/model versioning, a reproducible DVC
pipeline, MLflow and Registry, a containerized inference API, Prefect or
Airflow orchestration, CI/CD/CT, monitoring/drift detection, and documentation
(MLOps cahier pages 1–6). The page-cited requirement matrix is recorded in
[ACADEMIC_COMPLIANCE.md](ACADEMIC_COMPLIANCE.md).

## Files and data classification

| Classification | Observed examples | Handling |
| --- | --- | --- |
| Active source | `src/`, `backend/`, `frontend/`, `tests/`, `scripts/` | Preserve; verify references before changes |
| Configuration | `pyproject.toml`, `dvc.yaml`, `params.yaml`, Compose, workflows, `.env.example` | Preserve and audit behavior |
| Academic documentation | PDFs, LaTeX source, README, HANDOVER, defense docs | Preserve; reconcile facts, do not invent |
| Research artifacts | `reports/`, `docs/results/`, notebooks, model comparisons | Preserve; verify provenance |
| Persistent runtime data | `storage/urban_skin.db`, account/inspection media, `mlruns/`, `artifacts/` | Private/local; do not read user content or delete |
| Datasets | Local `data/` directories and tracked `.dvc` pointer files | Preserve; no recursive content inspection |
| Model artifacts | Local `.pt` checkpoints and ONNX model(s) under `models/` | Preserve; not in Git inventory |
| Reproducible outputs/caches | `.pytest_cache/`, `.ruff_cache/`, `__pycache__`, frontend build output | Ignored caches were cleaned; normal validation may regenerate them |
| Uncertain / review | Extra Compose override, release workflow, generated PDFs, slides, notebooks | Keep pending targeted review |

No datasets, model weights, database files, or uploaded media are Git-tracked
according to the tracked-file inventory. `.env.example` is tracked; `.env`,
database and credential filenames were not found in the Git index. A limited
pattern scan of tracked text found no credential-shaped values; this is not a
full historical secret scan and does not prove no secret was ever committed.

## Docker inventory

Docker reports an active `docker-hadoop` Compose project, which is unrelated
and was not modified. Four stopped Urban Skin containers were identified:

| Compose project | Services | State | Mounts observed | Decision |
| --- | --- | --- | --- | --- |
| `urban-skin-defense-audit` | API, frontend | Both stopped; API exited 137 | API bind-mounts local `models/`, `data/processed/`, and `storage/` | Preserve until the canonical stack is verified and the user approves removal |
| `projetdeeplearningmlops` | API, frontend | Both stopped; exited 255 | API bind-mounts local `models/` | Preserve until inspected/replaced and the user approves removal |

The newer stopped project has a Compose network but no named project volume was
listed. Its bind-mounted `storage/` contains the SQLite database and user media,
so it must remain untouched. No pre-existing Docker resources were removed. The
repository currently has a main Compose file and a monitoring override; whether
MLflow should be a default service or optional profile is still under review.

### Isolated Compose smoke test

- Built the current API and frontend images and launched a separate Compose
  project, `urban-skin-consolidation-check`, using loopback ports 8181 and 5181.
- Set `URBAN_SKIN_STORAGE` to the ignored, disposable
  `artifacts/consolidation-smoke-storage` directory and explicitly set the
  SQLite URL inside the container. Existing `storage/` and stopped Compose
  projects were not mounted or modified.
- Both containers report healthy. The frontend responds with HTTP 200 and its
  `/api/health` proxy returns HTTP 200. The API reports `status=ok` and loads
  the DACL10K weighted Tiny U-Net model.
- A real repository sample image completed `/predict` on the CPU in 12.033 ms.
  The response returned zero detected damage, `severity=Uncertain`,
  `uncertain=true`, and `condition_score=null`; this single response is not a
  validation metric or evidence that the image is structurally healthy.
- Container health reports `device=cpu` and `gpu_available=false`; this
  Docker smoke test does not use the host RTX 2050.
- At the time of the smoke test the separate containers reported healthy. On
  the later audit follow-up, the Docker Desktop engine pipe was unavailable and
  the demo endpoints no longer responded; current container state could not be
  queried. No stop, removal, or cleanup command was run. If the engine is
  restored and this project is running, stop only this test project with
  `docker compose -p urban-skin-consolidation-check down`; that preserves its
  images and disposable bind-mounted storage directory.

## DVC and MLflow

- DVC is installed. `dvc dag` reports `audit -> prepare -> train -> evaluate`.
- The configured DVC remote is named `local` and points to
  `storage/dvc-remote`; this is local-only and is not sufficient for a fresh
  GitHub clone on another machine.
- A follow-up filesystem check found the configured remote directory present
  with nine files under its `files/md5` object tree. This establishes that a
  cache exists, not that it contains every object needed for a fresh checkout.
- The last successful `dvc status` reported changed audit commands and
  untracked pipeline outputs, including generated audit/evaluation outputs and
  checkpoints. It was not reconciled or staged. During the latest follow-up,
  the configured Python 3.13 executable could not import its standard library,
  so DVC status could not be rerun. No `dvc repro`, `dvc gc`, remote upload, or
  cache cleanup was run.
- Local MLflow metadata contains 14 experiments and approximately 70 runs,
  including runs in `RUNNING` state at audit time. A local SQLite registry
  exists at `artifacts/urban_skin_registry.db`.
- Read-only registry inspection verified version source files, SHA-256 tags,
  and `local_validation_run` tags for corrosion, DACL10K, facade, and walls.
  Corrosion `champion` is version 1 (weighted Tiny U-Net ONNX); `candidate` is
  version 2 (Residual U-Net ONNX). Corrosion version 3 also exists, but has no
  alias. The DACL10K, facade, and walls `candidate` aliases each point to
  version 2. These are local aliases, not production approvals.
- Every registered model source URI observed is an absolute Windows file URI.
  The files resolve on this workstation, but this registry is not portable to
  another machine without a deliberate artifact migration.
- MLflow tracking/artifacts and registry data remain local; they were not
  uploaded or altered.
- The documented MLflow UI command was started and returned HTTP 200 during
  the previous validation pass. On this follow-up, port 5000 no longer
  responded. No training run or model alias change was made.

## Initial validation and risks

- Safe cleanup removed only ignored, reproducible directories:
  `.pytest_cache/`, `.ruff_cache/`, `frontend/dist/`, and the listed
  source-package/test/script `__pycache__/` directories. They can be regenerated
  by normal test/build commands. `frontend/node_modules/`, `.venv/`, all
  datasets, models, reports, MLflow artifacts and user storage were preserved.
- The two trailing spaces reported in changed `dvc.lock` command lines were
  removed. YAML parsing still returns the same train/evaluate commands.
- `docs/rapport_technique.tex` was corrected to use the recorded wall split
  counts and to report the four-epoch YOLO11n result (test mAP50 0.001633).
  No LaTeX compiler was available, so `docs/rapport_technique.pdf` was not
  rebuilt; README and compliance documentation flag the PDF as potentially
  stale.
- `scripts.render_results` regenerated its marked README results section and
  `reports/model_results.json` from existing local reports/MLflow metadata.
  At that earlier validation point, `scripts.render_results --check` verified
  19 rows. The current snapshot has 24 evaluation rows (19 validation and five
  held-out test); a read-only Node check matched all 24 README table rows to
  the JSON values exactly. The Python renderer could not be rerun in this
  follow-up because the installed Python base runtime is missing its standard
  library. No training or MLflow mutation was performed.
- The remote branch state was synchronized at the current base commit; the
  pre-existing worktree changes have not been compared or merged with later
  remote commits beyond `git fetch` and the divergence check.
- Trailing spaces in the two modified `dvc.lock` command lines were removed;
  `git diff --check` passes, with only a line-ending warning for
  `docs/RUNBOOK.md`.
- Fresh checks pass: all 32 Python tests (using a unique repository-local
  pytest temp directory because the default Windows temp path returned
  `WinError 5`), Ruff, the frontend production build, the previous
  generated-results check, and base-plus-monitoring Compose configuration.
  Follow-up link and rendered metric consistency checks passed.
- GitHub Actions run 15 for published base commit `8f84bdc` failed while
  collecting pytest tests because `torch` was missing; its frontend job passed.
  The current worktree CI workflow explicitly installs CPU PyTorch and ONNX
  dependencies, and the local suite passed, but these changes have no hosted
  Actions result because they have not been pushed.
- The API docs, OpenAPI schema, frontend, frontend `/api/health` proxy and
  MLflow UI all returned HTTP 200 during the previous validation pass. The
  isolated API and frontend containers reported healthy at that time. These
  endpoints were not reachable during the latest follow-up because Docker and
  MLflow were unavailable. A sample inference took 12.033 ms on CPU and
  returned an uncertain/no-damage result with no condition score; it is not
  model-quality evidence or a structural-health determination.
- Docker, DVC, MLflow, ONNX, ONNX Runtime, and PyTorch are installed or
  available in the active local environment. Ultralytics was not detected in
  the `.venv` at audit time.
- Existing user-authored `HANDOVER.md` describes broader local smoke-test
  results. Those claims are retained as prior handover evidence and must not be
  presented as freshly repeated by this audit.
- Fresh-clone reproducibility, original dataset license verification, full
  training-data provenance, endpoint authorization, hosted CI for this
  worktree, and release/deployment operation remain outstanding.

## Remaining work and safe next steps

1. Restore the local Python installation/virtual environment and Docker Desktop
   engine before attempting another local status check or demo launch. The
   repository data and model artifacts were not modified to address this
   host-runtime issue.
2. Re-run `dvc status` after Python is usable. Do not run `dvc repro`, `dvc gc`,
   or upload objects without separate review; those actions can train models
   or alter local artifacts.
3. Configure and verify shared DVC and MLflow artifact storage if another
   machine must reproduce the project.
4. Verify original dataset citations and licenses with their publishers.
5. Rebuild the technical-report PDF from `docs/rapport_technique.tex` with
   Tectonic or another supported LaTeX compiler after the host toolchain is
   restored.
6. Push only after review, then confirm the current CI workflow passes on
   GitHub. Hosted CI and release deployment have not validated this worktree.
7. Preserve existing stopped Urban Skin containers and customer storage. Ask
   before removing containers or changing persistent database/media data.
