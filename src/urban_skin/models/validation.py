"""Validation metrics for segmentation training."""

from __future__ import annotations

import torch
from torch import nn
from torch.utils.data import DataLoader


@torch.inference_mode()
def validate_model(
    model: nn.Module,
    loader: DataLoader,
    criterion: nn.Module,
    device: torch.device,
    number_of_classes: int,
) -> dict[str, float]:
    model.eval()

    confusion = torch.zeros(
        (number_of_classes, number_of_classes),
        dtype=torch.int64,
        device=device,
    )

    total_loss = 0.0
    total_samples = 0

    for images, masks in loader:
        images = images.to(device)
        masks = masks.to(device)

        logits = model(images)
        loss = criterion(logits, masks)
        predictions = logits.argmax(dim=1)

        total_loss += loss.item() * images.size(0)
        total_samples += images.size(0)

        indices = (
            masks.reshape(-1) * number_of_classes
            + predictions.reshape(-1)
        )

        confusion += torch.bincount(
            indices,
            minlength=number_of_classes ** 2,
        ).reshape(number_of_classes, number_of_classes)

    if total_samples == 0:
        raise ValueError("Validation dataset is empty.")

    confusion = confusion.double()

    tp = confusion.diag()[1:]
    actual = confusion.sum(dim=1)[1:]
    predicted = confusion.sum(dim=0)[1:]

    union = actual + predicted - tp
    denominator = actual + predicted

    valid = union > 0
    dice_valid = denominator > 0

    mean_iou = (
        (tp[valid] / union[valid]).mean().item()
        if valid.any()
        else 0.0
    )

    mean_dice = (
        (2 * tp[dice_valid] / denominator[dice_valid]).mean().item()
        if dice_valid.any()
        else 0.0
    )

    precision = (
        tp.sum().item() / predicted.sum().item()
        if predicted.sum().item() > 0
        else 0.0
    )

    recall = (
        tp.sum().item() / actual.sum().item()
        if actual.sum().item() > 0
        else 0.0
    )

    foreground_ratio = (
        predicted.sum().item() / confusion.sum().item()
    )

    return {
        "validation_loss": total_loss / total_samples,
        "validation_mean_iou": mean_iou,
        "validation_mean_dice": mean_dice,
        "validation_precision_micro": precision,
        "validation_recall_micro": recall,
        "predicted_foreground_ratio": foreground_ratio,
    }