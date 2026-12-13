# Academic requirements and evidence

This matrix compares the repository as inspected on 2026-12-13 with the
[Deep Learning project guide](Guide_Projet_Deep_Learning_Avance.pdf) and the
[MLOps cahier des charges](../Cahier%20des%20Charges%20Projet%20MLOps.pdf).
It records implementation evidence, not a claim of academic approval.

**Status:** Implemented means the feature exists and has local evidence;
Partial means an important reproducibility, quality, deployment, or coverage
condition remains; Not met means the stated deliverable is absent; Not verified
means it could not be confirmed in this audit.

| Requirement | Status | Repository evidence and remaining work |
|---|---|---|
| Select a computer-vision axis and build a vision model (guide pp. 2, 6-7) | Partial | The project implements dataset-specific semantic segmentation with Tiny U-Net and Residual U-Net. A four-epoch CPU YOLO11n wall run exists, but its test mAP50 is only 0.001633 and it is not a useful validated detector. The proposed country-held-out and infrastructure-dependency analyses are not implemented. |
| Prepare and describe datasets (guide pp. 6-7; MLOps cahier pp. 1-2) | Partial | Dataset adapters, manifests, an inventory report, and DVC pointers exist. Source datasets and labels are local; availability and license terms are not uniform. See [dataset inventory](DATASETS.md). |
| Train and evaluate models with defensible metrics (guide pp. 6-7, 10-11) | Partial | Saved reports include validation and some labeled test results. The weighted corrosion Tiny U-Net scored mIoU 0.368003 and Dice 0.538015 on 44 validation images after five epochs, but only the Fair class was measurable in that subset. Other pilot results include zero or low scores. These are experiments, not production-quality evidence. |
| Provide the required inference API (guide pp. 6-7) | Implemented | FastAPI exposes health, model metadata, single-image prediction/visualization, and batch analysis routes. The isolated API/frontend Compose smoke test passed, including a real sample inference. |
| Provide an interactive web application (guide pp. 6-7) | Implemented | The React/Vite application supports photo ingestion, overlays, projects, and inspection history. The production frontend build and same-origin API proxy passed local checks. |
| Track experiments and manage model versions (guide pp. 6-7; MLOps cahier pp. 2-3) | Partial | Local MLflow experiments and a SQLite registry exist. Version-to-validation-run tags were inspected, but artifact URIs are absolute Windows paths and the registry is not portable to a fresh clone. See [model card](MODEL_CARD.md) and [README MLOps walkthrough](../README.md#mlops-walkthrough). |
| Export and optimize inference with ONNX (guide pp. 6-7) | Partial | Existing parity reports show matching pixel classes for fixed seeded inputs. Timings are CPU forward-pass benchmarks, not end-to-end API latency or GPU benchmarks. |
| Reproduce data/model lifecycle with DVC (MLOps cahier pp. 1-3) | Partial | The DVC DAG defines audit, prepare, train, and evaluate stages. The configured local cache exists, but is machine-local and contains only a small number of objects. A fresh DVC status could not be rerun in this follow-up because the installed Python base runtime is missing its standard library. No training/reproduction or upload was run. |
| Orchestrate lifecycle and candidate evaluation (MLOps cahier pp. 2-4) | Partial | `scripts/orchestrate.py` defines a Prefect flow for data checks, DVC change/drift triggers, training, evaluation, and candidate registration. Prefect is an optional dependency and the scheduled flow was not run during this audit. Promotion remains a separate decision. |
| Monitor service and drift (MLOps cahier pp. 3-4) | Partial | Prometheus/Grafana configuration, API metrics, alert rules, and a controlled smoke report exist. The drift signals and thresholds are demonstration proxies, not verified concept-drift detection. The monitoring overlay was configuration-checked, not started in the latest smoke test. |
| Containerize and demonstrate the service (guide pp. 6-7; MLOps cahier pp. 2-4) | Implemented for the API and frontend | The isolated API/frontend Compose project built and passed health and HTTP checks. Existing customer data and old containers were preserved. Do not treat this as a fresh-clone deployment: local model files and datasets are mounted from the host. |
| Test and continuously integrate (guide pp. 6-7; MLOps cahier pp. 3-4) | Partial | The current local workflow installs CPU PyTorch and ONNX dependencies. Local evidence recorded in the handover is 32 passing Python tests, Ruff, frontend build, results check, and Compose config validation. The latest hosted run on the published base commit failed collection because `torch` was not installed; no hosted run has tested the unpublished workflow changes. |
| Automate release and continuous training (MLOps cahier pp. 3-4) | Partial | A manual release workflow and a guarded Prefect lifecycle are present. Release requires a configured self-hosted Windows runner, repository variables, credentials, and staging/production environments; no deployment was performed. |
| Produce a report and prepare a live defense (guide pp. 10-11; MLOps cahier pp. 5-6) | Partial | A technical report source, defense scripts/slides, runbook, and demo application exist. The LaTeX source was corrected for the wall split counts and weak YOLO result, but the compiled PDF has not been rebuilt. Before submission, confirm official dataset citations/licenses, explain weak pilot metrics, and distinguish implemented features from untested or unavailable infrastructure. |

## What remains before claiming full compliance

1. Restore all required source datasets and verify their license/citation terms
   for the actual files used.
2. Run DVC status in a working Python environment and configure a shared,
   access-controlled remote if cross-machine reproduction is required.
3. Execute a documented, approved training/evaluation pipeline and retain the
   exact split, checkpoint SHA, and MLflow run links. Do not use the test split
   for model selection.
4. Push these changes only after review, then require a green hosted CI run.
   The current local test result is not a substitute for that run.
5. Configure and test the optional monitoring and release infrastructure only
   on an approved disposable/staging target.

No retraining, dataset upload, registry mutation, container cleanup, commit, or
push was performed as part of this matrix.
