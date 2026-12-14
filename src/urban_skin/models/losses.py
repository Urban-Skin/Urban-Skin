"""Loss helpers for imbalanced segmentation datasets."""

from __future__ import annotations

import torch
from torch.utils.data import Dataset


def pixel_class_weights(
    dataset: Dataset[tuple[torch.Tensor, torch.Tensor]], number_of_classes: int
) -> torch.Tensor:
    """Return bounded inverse-frequency weights calculated from training masks."""
    counts = torch.zeros(number_of_classes, dtype=torch.float64)
    for _, mask in dataset:
        counts += torch.bincount(mask.reshape(-1), minlength=number_of_classes)
    present = counts > 0
    weights = torch.ones(number_of_classes, dtype=torch.float64)
    frequencies = counts[present] / counts[present].sum()
    weights[present] = frequencies.median() / frequencies
    weights.clamp_(min=0.25, max=8.0)
    weights[0] = min(float(weights[0]), 0.5)
    return weights.float()
class CombinedSegmentationLoss(torch.nn.Module):
    """Weighted cross-entropy and foreground soft Dice loss."""

    def __init__(
        self,
        class_weights: torch.Tensor,
        dice_weight: float = 0.5,
    ) -> None:
        super().__init__()
        self.cross_entropy = torch.nn.CrossEntropyLoss(
            weight=class_weights
        )
        self.dice_weight = dice_weight

    def forward(
        self,
        logits: torch.Tensor,
        targets: torch.Tensor,
    ) -> torch.Tensor:
        ce_loss = self.cross_entropy(logits, targets)

        probabilities = torch.softmax(logits.float(), dim=1)

        one_hot = torch.nn.functional.one_hot(
            targets.long(),
            num_classes=logits.shape[1],
        ).permute(0, 3, 1, 2).float()

        probabilities = probabilities[:, 1:]
        one_hot = one_hot[:, 1:]

        dimensions = (0, 2, 3)

        intersection = (probabilities * one_hot).sum(dimensions)
        predicted_area = probabilities.sum(dimensions)
        actual_area = one_hot.sum(dimensions)

        present = actual_area > 0

        if present.any():
            dice = (
                2.0 * intersection + 1e-6
            ) / (
                predicted_area + actual_area + 1e-6
            )
            dice_loss = 1.0 - dice[present].mean()
        else:
            return ce_loss

        return (
            (1.0 - self.dice_weight) * ce_loss
            + self.dice_weight * dice_loss
        )