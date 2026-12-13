# Dataset inventory and use

This is a metadata summary from the existing
[inventory report](../reports/data_inventory.json), manifests, and technical
report. Counts describe the recorded local source splits, not the smaller
training budgets used in every experiment. Raw images and annotations remain
local and are not included in Git.

| Dataset | Recorded source splits | Labels and role | Important limitations |
|---|---|---|---|
| DACL10K | Train 6,935; validation 975; test-dev 1,012 | 19 polygon-labeled infrastructure/damage classes; semantic segmentation | The local test-dev annotations are not available for a scored test result. Existing short pilot runs include zero mIoU; no generalization claim is justified. |
| Wall defects | Train 1,125; validation 141; test 150 | Five defect classes originally represented by YOLO boxes | The segmentation adapter converts boxes to rectangular pseudo-masks, not pixel-accurate ground truth. A separate YOLO11n run used 256 training images for four CPU epochs; test mAP50 was 0.001633, so it is not a useful validated detector. |
| Building facade | Train 2,035; validation 108; test 83 | COCO polygons across 11 scene/object classes | Several labels (for example street, vegetation, and vehicles) are context rather than damage. The test score measures this dataset's labels, not structural condition. |
| Corrosion condition state | Train 396; validation 44 | Three steel-corrosion condition classes with masks | The source `Test` portion is treated as validation in this project; there is no independent corrosion test result. The weighted five-epoch result only scores the Fair class on the recorded validation subset. |
| FloodNet | Train 1,445; validation 450; test 448 | Nine flood-scene classes with aligned grayscale masks | Only the aligned masks are used; non-aligned color masks are excluded. Results concern flood-scene segmentation, not building condition scoring. |
| RDD2022 | A local test-only copy was reported | Road-damage detection | No usable local train/validation protocol was established, so this repository claims no trained model result for it. |
| RescueNet | Not present in the local project | None | Excluded from experiments; no result is claimed. |

## Collaboration storage status

- The configured DVC remote is named `local` and resolves to
  `storage/dvc-remote` on this workstation. It is not a shared remote. Nine
  objects were found in its local cache, but that does not establish that the
  datasets or all pipeline artifacts are available to another collaborator.
  No shared remote is configured, and no dataset objects have been pushed to
  one.
- `.env.example` points MLflow to the local `file:./mlruns` store. The model
  registry is a local SQLite database at
  `artifacts/urban_skin_registry.db`; neither is a shared tracking service or
  artifact store. No private MLflow URL is configured.
- The project has no approved cloud provider, private hostname, or
  authentication service recorded. Do not substitute a guessed endpoint or
  commit credentials. After the organization approves a provider, use its
  private object-store URI for DVC (for example
  `s3://<approved-bucket>/urban-skin/dvc`) and a private HTTPS MLflow endpoint
  (for example `https://<approved-mlflow-host>`). Configure MLflow with a
  shared database backend and an artifact root such as
  `s3://<approved-bucket>/urban-skin/mlflow-artifacts`.
- Recommended authentication pattern, subject to that approval: grant each
  collaborator least-privilege access through the storage provider's SSO or
  short-lived identity; protect the MLflow endpoint with organization SSO over
  HTTPS; and grant the MLflow service its own workload identity for artifact
  writes. Keep credentials outside Git and local `.env` files.

## Reproducibility and licensing

- The source datasets are not committed. Obtain each dataset from its original
  publisher and follow the publisher's terms before downloading, using, or
  redistributing it.
- The repository inventory does not establish a complete, verified license
  citation for every original dataset. Confirm those terms against the
  publisher's documentation before academic submission or redistribution.
- DVC pointers and the local cache are not a substitute for documented public
  access. The configured `storage/dvc-remote` is a local path and is not
  available to a fresh clone or collaborators by default.
- Do not add raw datasets, private inspection photos, user media, or account
  databases to Git. Use a protected, authorized remote for any data sharing.
- See the [README model results](../README.md#model-results) and
  [technical report](rapport_technique.pdf) for the recorded evaluation
  protocols and caveats.
