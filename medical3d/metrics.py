from __future__ import annotations

from typing import Any, Dict

import numpy as np


def _as_binary(array: np.ndarray) -> np.ndarray:
    return np.asarray(array).astype(bool, copy=False)


def compute_binary_metrics(
    prediction: np.ndarray,
    ground_truth: np.ndarray,
) -> Dict[str, Any]:
    prediction_binary = _as_binary(prediction)
    ground_truth_binary = _as_binary(ground_truth)
    if prediction_binary.shape != ground_truth_binary.shape:
        raise ValueError(
            "Prediction shape "
            f"{prediction_binary.shape} does not match ground truth "
            f"{ground_truth_binary.shape}"
        )

    true_positive = int(np.count_nonzero(prediction_binary & ground_truth_binary))
    false_positive = int(np.count_nonzero(prediction_binary & ~ground_truth_binary))
    false_negative = int(np.count_nonzero(~prediction_binary & ground_truth_binary))
    true_negative = int(np.count_nonzero(~prediction_binary & ~ground_truth_binary))
    prediction_voxels = true_positive + false_positive
    ground_truth_voxels = true_positive + false_negative
    dice_denominator = prediction_voxels + ground_truth_voxels
    union = true_positive + false_positive + false_negative

    dice = 1.0 if dice_denominator == 0 else 2.0 * true_positive / dice_denominator
    iou = 1.0 if union == 0 else true_positive / union

    return {
        "dice": float(dice),
        "iou": float(iou),
        "true_positive": true_positive,
        "false_positive": false_positive,
        "false_negative": false_negative,
        "true_negative": true_negative,
        "prediction_voxels": prediction_voxels,
        "ground_truth_voxels": ground_truth_voxels,
    }

def evaluate_volume(
    prediction: np.ndarray,
    ground_truth: np.ndarray,
) -> Dict[str, Any]:
    prediction_binary = _as_binary(prediction)
    ground_truth_binary = _as_binary(ground_truth)
    if prediction_binary.ndim != 3:
        raise ValueError(f"Expected a 3D prediction volume, got {prediction_binary.shape}")
    if prediction_binary.shape != ground_truth_binary.shape:
        raise ValueError(
            f"Prediction shape {prediction_binary.shape} does not match ground truth "
            f"{ground_truth_binary.shape}"
        )

    per_slice = []
    for frame_index in range(prediction_binary.shape[0]):
        metrics = compute_binary_metrics(
            prediction_binary[frame_index],
            ground_truth_binary[frame_index],
        )
        per_slice.append({"frame_index": frame_index, **metrics})

    dice_values = np.asarray([item["dice"] for item in per_slice], dtype=float)
    iou_values = np.asarray([item["iou"] for item in per_slice], dtype=float)
    non_empty = sum(
        item["prediction_voxels"] > 0 or item["ground_truth_voxels"] > 0
        for item in per_slice
    )
    return {
        "status": "evaluated",
        "global": compute_binary_metrics(prediction_binary, ground_truth_binary),
        "summary": {
            "slice_count": len(per_slice),
            "non_empty_slice_count": int(non_empty),
            "dice_mean": float(dice_values.mean()),
            "dice_std": float(dice_values.std()),
            "dice_min": float(dice_values.min()),
            "dice_max": float(dice_values.max()),
            "iou_mean": float(iou_values.mean()),
            "iou_std": float(iou_values.std()),
            "iou_min": float(iou_values.min()),
            "iou_max": float(iou_values.max()),
        },
        "per_slice": per_slice,
    }
