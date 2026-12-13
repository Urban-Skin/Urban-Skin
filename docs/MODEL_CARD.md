# Urban Skin model card

## Summary

Urban Skin is an educational/local prototype for pixel-level segmentation of
visible surface patterns in infrastructure photographs. It is not a single
universal model: each dataset has a separate class vocabulary and checkpoint.
The default Compose model is the DACL10K Tiny U-Net checkpoint; corrosion is a
separate dataset/model selection.

## Intended use and prohibited interpretation

- Intended for demonstrations, research evaluation, and prioritizing photos
  for human review.
- Not intended for structural diagnosis, safety certification, engineering
  decisions, emergency triage, or replacing an in-person inspection.
- Pixel coverage is not a calibrated probability that damage is present.
- A zero-damage prediction is not proof of health. If the result is uncertain,
  users should retake the image and seek qualified inspection.

## Model and evaluation evidence

| Item | Recorded evidence |
|---|---|
| Architecture | Lightweight Tiny U-Net semantic segmentation, with dataset-specific output labels |
| Input | Evaluation and ONNX benchmark use 128 x 128 images; production preprocessing is defined by the API |
| Weighted corrosion checkpoint | `corrosion_tiny_unet_weighted.pt`; 396 training images, five epochs, 44 validation images |
| Corrosion validation | mIoU 0.368003, Dice 0.538015, precision 0.477030, recall 0.616878 |
| Corrosion class coverage | Only `2_Fair_Steel_Corrosion` has a measured score in this validation report; Poor and Severe are null, not successful classes |
| Corrosion runtime measurement | 5.5585 ms median, four CPU threads, 25 measured forwards; forward pass only |
| ONNX parity | Fixed seeded random input, batch 1, 128 x 128, CPU, five warmups and 30 timings; pixel agreement was 100% in the saved report |
| DACL10K comparison pilot | A separate 128-sample Tiny U-Net pilot recorded mIoU 0.0; this is a serious limitation, not evidence of model quality |

The evidence files are [weighted corrosion results](../reports/model_comparison_corrosion_weighted.json),
[ONNX benchmark](../reports/onnx_corrosion.json), and the generated
[results snapshot](../reports/model_results.json). Timings are not end-to-end
web/API latency and do not establish GPU performance.

## Known limitations and risks

- Validation is small for the selected corrosion checkpoint, and its three
  classes are not all represented in the scored validation output.
- Other short dataset pilots include very low or zero overlap scores. Results
  should not be generalized to new buildings, cameras, geographies, lighting,
  surface materials, or defect distributions.
- Wall segmentation masks derived from boxes are approximate. Facade and
  FloodNet labels include non-damage scene classes.
- The separate wall YOLO11n experiment ran four CPU epochs on 256 training
  images; test mAP50 was 0.001633. This is a failed/weak experiment, not a
  useful validated detector.
- Confidence and condition/priority values are behavior indicators and
  deterministic decision rules; they are not calibrated uncertainty or
  structural-risk estimates.
- The served DACL10K checkpoint predicted only background on 128 labeled
  validation photos. If its output contains no supported visible damage, the
  app asks for review and withholds the condition score and priority. Project
  reports show the number of scored photos and provide an overall condition
  score only when every saved photo has a score.
- Whole-room photos can make wall defects too small to assess. For wall
  screening, frame the affected surface so the crack, peeling paint, mould, or
  seepage is visible up close.
- On the recorded real-image Docker smoke test, the response reported zero
  detected pixels but `severity=Uncertain`, `uncertain=true`, and
  `condition_score=null`. That response must not be presented as a healthy
  classification.
- Checkpoints, datasets, and MLflow artifacts are local. A fresh clone will
  need the correct model files and dataset-specific manifests.

## Serving and provenance

The API selects checkpoints by dataset configuration; `/health` and
`/model/metadata` report the active model. The local MLflow registry records
version hashes and `local_validation_run` tags. The corrosion `champion` alias
points to version 1 (the weighted Tiny U-Net ONNX export); the `candidate`
alias points to version 2 (a Residual U-Net ONNX export). Version 3 is also
registered for corrosion but has no alias. These aliases describe local
registry state, not a production promotion or a quality endorsement.

Registry artifact URIs are absolute Windows file paths. They resolve on the
audited machine but are not portable. Keep artifacts and registry metadata
together or migrate them deliberately before using the registry elsewhere.
See [MLOps and lineage](../README.md#mlops-walkthrough) and the
[technical report](rapport_technique.pdf).
