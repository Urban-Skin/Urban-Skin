
"""Train and validate segmentation models on normalized dataset manifests."""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

import torch
from torch.utils.data import DataLoader

from urban_skin.data.universal_segmentation_dataset import (
    UniversalSegmentationDataset,
)
from urban_skin.models.losses import (
    CombinedSegmentationLoss,
    pixel_class_weights,
)
from urban_skin.models.segmentation import build_segmentation_model
from urban_skin.models.validation import validate_model


def main() -> None:
    parser = argparse.ArgumentParser()

    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--dataset", required=True)
    parser.add_argument(
        "--architecture",
        choices=("tiny_unet", "residual_unet"),
        default="tiny_unet",
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--max-samples", type=int, default=128)
    parser.add_argument("--image-size", type=int, default=128)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--learning-rate", type=float, default=0.001)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--mlflow", action="store_true")
    parser.add_argument("--tracking-uri", default="file:./mlruns")
    parser.add_argument("--experiment")
    parser.add_argument("--run-name")

    # Improved training configuration
    parser.add_argument("--patience", type=int, default=5)
    parser.add_argument("--dice-weight", type=float, default=0.5)
    parser.add_argument("--validation-samples", type=int, default=128)
    parser.add_argument("--min-delta", type=float, default=0.0001)
    parser.add_argument("--require-cuda", action="store_true")

    args = parser.parse_args()

    # Validate configuration
    if args.epochs < 1:
        parser.error("--epochs must be positive.")

    if args.batch_size < 1:
        parser.error("--batch-size must be positive.")

    if args.max_samples < 1 or args.validation_samples < 1:
        parser.error("Sample limits must be positive.")

    if args.patience < 1:
        parser.error("--patience must be positive.")

    if not 0.0 <= args.dice_weight <= 1.0:
        parser.error("--dice-weight must be between 0 and 1.")

    if args.min_delta < 0:
        parser.error("--min-delta must be non-negative.")

    if args.learning_rate <= 0:
        parser.error("--learning-rate must be positive.")

    if args.image_size < 4 or args.image_size % 4 != 0:
        parser.error("--image-size must be a positive multiple of 4.")

    if args.cpu and args.require_cuda:
        parser.error("--cpu and --require-cuda cannot be combined.")

    # Reproducibility
    random.seed(args.seed)
    torch.manual_seed(args.seed)

    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    # Dataset configuration
    manifest = json.loads(
        args.manifest.read_text(encoding="utf-8")
    )

    classes = manifest["classes"]
    number_of_classes = len(classes) + 1

    expected_mapping = {
        name: index
        for index, name in enumerate(classes, start=1)
    }

    if manifest["label_to_id"] != expected_mapping:
        raise ValueError(
            "Manifest class order does not match label_to_id."
        )

    train_data = UniversalSegmentationDataset(
        args.manifest,
        "train",
        args.image_size,
        args.max_samples,
    )

    validation_data = UniversalSegmentationDataset(
        args.manifest,
        "validation",
        args.image_size,
        args.validation_samples,
    )

    if not train_data:
        raise ValueError(
            f"No training records found in {args.manifest}"
        )

    if not validation_data:
        raise ValueError(
            f"No validation records found in {args.manifest}"
        )

    # Device selection
    device = torch.device(
        "cuda"
        if torch.cuda.is_available() and not args.cpu
        else "cpu"
    )

    if args.require_cuda and device.type != "cuda":
        raise RuntimeError(
            "CUDA was required but is not available."
        )

    use_cuda = device.type == "cuda"

    print(
        json.dumps(
            {
                "dataset": args.dataset,
                "architecture": args.architecture,
                "device": str(device),
                "gpu": (
                    torch.cuda.get_device_name(0)
                    if use_cuda
                    else None
                ),
                "train_samples": len(train_data),
                "validation_samples": len(validation_data),
                "image_size": args.image_size,
                "batch_size": args.batch_size,
                "max_epochs": args.epochs,
            },
            indent=2,
        ),
        flush=True,
    )

    # Data loaders
    train_loader = DataLoader(
        train_data,
        batch_size=args.batch_size,
        shuffle=True,
        num_workers=0,
        pin_memory=use_cuda,
    )

    validation_loader = DataLoader(
        validation_data,
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=0,
        pin_memory=use_cuda,
    )

    # Model and optimizer
    model = build_segmentation_model(
        args.architecture,
        number_of_classes,
    ).to(device)

    optimizer = torch.optim.Adam(
        model.parameters(),
        lr=args.learning_rate,
    )

    # Combined weighted cross-entropy and Dice loss
    print("Calculating pixel class weights...", flush=True)

    class_weights = pixel_class_weights(
        train_data,
        number_of_classes,
    )

    loss_function = CombinedSegmentationLoss(
        class_weights=class_weights,
        dice_weight=args.dice_weight,
    ).to(device)

    print(
        "Class weights:",
        class_weights.tolist(),
        flush=True,
    )

    # Training state
    history = []
    best_iou = -1.0
    patience_reference = -1.0
    best_epoch = 0
    best_metrics = {}
    epochs_without_improvement = 0
    stopped_early = False

    args.output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # MLflow experiment tracking
    mlflow_run = None

    try:
        if args.mlflow:
            import mlflow

            mlflow.set_tracking_uri(args.tracking_uri)

            experiment = (
                args.experiment
                or f"urban-skin/{args.dataset}/{args.architecture}"
            )

            mlflow.set_experiment(experiment)

            mlflow_run = mlflow.start_run(
                run_name=(
                    args.run_name
                    or f"{args.dataset}-{args.architecture}"
                )
            )

            mlflow.log_params(
                {
                    "architecture": args.architecture,
                    "dataset": args.dataset,
                    "manifest": str(args.manifest),
                    "samples": len(train_data),
                    "validation_samples": len(validation_data),
                    "epochs": args.epochs,
                    "image_size": args.image_size,
                    "batch_size": args.batch_size,
                    "learning_rate": args.learning_rate,
                    "optimizer": "Adam",
                    "loss": "weighted_cross_entropy_plus_dice",
                    "dice_weight": args.dice_weight,
                    "patience": args.patience,
                    "min_delta": args.min_delta,
                    "seed": args.seed,
                    "device": str(device),
                    "number_of_classes": number_of_classes,
                    "checkpoint_selection": "best_validation_miou",
                }
            )

            mlflow.log_dict(
                {
                    "classes": classes,
                    "label_to_id": manifest["label_to_id"],
                    "class_weights": class_weights.tolist(),
                },
                "training_configuration.json",
            )

        # Training loop
        for epoch in range(1, args.epochs + 1):
            model.train()
            total_loss = 0.0

            for images, masks in train_loader:
                images = images.to(
                    device,
                    non_blocking=use_cuda,
                )

                masks = masks.to(
                    device,
                    non_blocking=use_cuda,
                )

                optimizer.zero_grad(set_to_none=True)

                logits = model(images)
                loss = loss_function(logits, masks)

                if not torch.isfinite(loss):
                    raise RuntimeError(
                        f"Non-finite loss detected at epoch {epoch}."
                    )

                loss.backward()
                optimizer.step()

                total_loss += loss.item() * images.size(0)

            epoch_loss = total_loss / len(train_data)

            # Validate after every epoch
            validation_metrics = validate_model(
                model=model,
                loader=validation_loader,
                criterion=loss_function,
                device=device,
                number_of_classes=number_of_classes,
            )

            current_iou = validation_metrics[
                "validation_mean_iou"
            ]

            if not all(
                torch.isfinite(torch.tensor(value)).item()
                for value in validation_metrics.values()
            ):
                raise RuntimeError(
                    f"Non-finite validation metric at epoch {epoch}."
                )

            epoch_metrics = {
                "epoch": epoch,
                "train_loss": epoch_loss,
                **validation_metrics,
            }

            history.append(epoch_metrics)

            print(
                json.dumps(
                    {
                        key: (
                            round(value, 6)
                            if isinstance(value, float)
                            else value
                        )
                        for key, value in epoch_metrics.items()
                    }
                ),
                flush=True,
            )

            if mlflow_run is not None:
                mlflow.log_metrics(
                    {
                        "train_loss": epoch_loss,
                        **validation_metrics,
                    },
                    step=epoch,
                )

            # Detect background collapse
            if validation_metrics[
                "predicted_foreground_ratio"
            ] == 0.0:
                print(
                    "WARNING: Model predicts background only.",
                    flush=True,
                )

            # Save the highest validation mIoU checkpoint
            if current_iou > best_iou:
                best_iou = current_iou
                best_epoch = epoch
                best_metrics = dict(validation_metrics)

                checkpoint = {
                    "model_state": {
                        key: value.detach().cpu()
                        for key, value in model.state_dict().items()
                    },
                    "number_of_classes": number_of_classes,
                    "classes": classes,
                    "label_to_id": manifest["label_to_id"],
                    "architecture": args.architecture,
                    "image_size": args.image_size,
                    "dataset": args.dataset,
                    "history": list(history),
                    "best_epoch": best_epoch,
                    "best_validation_mean_iou": best_iou,
                    "validation_metrics": best_metrics,
                    "seed": args.seed,
                    "dice_weight": args.dice_weight,
                }

                temporary_path = args.output.with_suffix(
                    args.output.suffix + ".tmp"
                )

                torch.save(checkpoint, temporary_path)
                temporary_path.replace(args.output)

                print(
                    f"BEST CHECKPOINT SAVED: "
                    f"epoch={best_epoch}, "
                    f"mIoU={best_iou:.6f}",
                    flush=True,
                )

            # Early stopping uses meaningful improvement
            if current_iou > patience_reference + args.min_delta:
                patience_reference = current_iou
                epochs_without_improvement = 0
            else:
                epochs_without_improvement += 1

                print(
                    f"No significant improvement: "
                    f"{epochs_without_improvement}/{args.patience}",
                    flush=True,
                )

            if epochs_without_improvement >= args.patience:
                stopped_early = True

                print(
                    f"EARLY STOPPING at epoch {epoch}",
                    flush=True,
                )

                break

        # Save complete training history separately
        history_path = args.output.with_suffix(
            ".history.json"
        )

        history_path.write_text(
            json.dumps(history, indent=2),
            encoding="utf-8",
        )

        # Final training summary
        summary = {
            "dataset": args.dataset,
            "architecture": args.architecture,
            "device": str(device),
            "train_samples": len(train_data),
            "validation_samples": len(validation_data),
            "epochs_completed": len(history),
            "best_epoch": best_epoch,
            "best_validation_mean_iou": best_iou,
            "best_validation_metrics": best_metrics,
            "stopped_early": stopped_early,
            "output": str(args.output),
            "history_path": str(history_path),
        }

        summary_path = args.output.with_suffix(
            ".summary.json"
        )

        summary_path.write_text(
            json.dumps(summary, indent=2),
            encoding="utf-8",
        )

        if mlflow_run is not None:
            mlflow.log_metrics(
                {
                    "best_validation_mean_iou": best_iou,
                    "best_epoch": best_epoch,
                    "epochs_completed": len(history),
                    "stopped_early": int(stopped_early),
                }
            )

            mlflow.log_metrics(
                {
                    f"best_{key}": value
                    for key, value in best_metrics.items()
                }
            )

            mlflow.log_artifact(str(args.output))
            mlflow.log_artifact(str(history_path))
            mlflow.log_artifact(str(summary_path))

        print(
            json.dumps(summary, indent=2),
            flush=True,
        )

        if best_iou <= 0.0:
            print(
                "WARNING: No positive validation IoU achieved. "
                "Do not deploy this checkpoint.",
                flush=True,
            )

    except BaseException:
        if mlflow_run is not None:
            mlflow.end_run(status="FAILED")
            mlflow_run = None
        raise

    finally:
        if mlflow_run is not None:
            mlflow.end_run()


if __name__ == "__main__":
    main()
