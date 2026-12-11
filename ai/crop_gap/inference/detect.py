from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from ultralytics import YOLO


PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODEL_PATH = PROJECT_ROOT / "ai" / "crop_gap" / "models" / "best.pt"


def _starts(length: int, tile_size: int, stride: int) -> list[int]:
    """Generate tile starts while ensuring the final tile reaches the image edge."""
    if length <= tile_size:
        return [0]
    values = list(range(0, length - tile_size + 1, stride))
    values.append(length - tile_size)
    return sorted(set(values))


def _iou_one_to_many(box: np.ndarray, boxes: np.ndarray) -> np.ndarray:
    """Compute IoU between one xyxy box and an array of xyxy boxes."""
    x1 = np.maximum(box[0], boxes[:, 0])
    y1 = np.maximum(box[1], boxes[:, 1])
    x2 = np.minimum(box[2], boxes[:, 2])
    y2 = np.minimum(box[3], boxes[:, 3])
    intersection = np.maximum(0, x2 - x1) * np.maximum(0, y2 - y1)

    area_a = max(0.0, box[2] - box[0]) * max(0.0, box[3] - box[1])
    area_b = np.maximum(0, boxes[:, 2] - boxes[:, 0]) * np.maximum(
        0, boxes[:, 3] - boxes[:, 1]
    )
    union = area_a + area_b - intersection
    return np.divide(intersection, union, out=np.zeros_like(intersection), where=union > 0)


def _global_nms(
    boxes: np.ndarray,
    scores: np.ndarray,
    iou_threshold: float = 0.50,
) -> np.ndarray:
    """Dependency-light NMS to remove duplicates created by overlapping tiles."""
    if len(boxes) == 0:
        return np.empty((0,), dtype=int)

    order = np.argsort(scores)[::-1]
    kept: list[int] = []
    while order.size:
        current = int(order[0])
        kept.append(current)
        if order.size == 1:
            break
        rest = order[1:]
        overlaps = _iou_one_to_many(boxes[current], boxes[rest])
        order = rest[overlaps < iou_threshold]
    return np.asarray(kept, dtype=int)


def detect_plants(
    image_path: str | Path,
    model_path: str | Path | None = None,
    confidence: float = 0.40,
    tile_size: int = 640,
    overlap: float = 0.20,
    inference_size: int = 640,
    iou_threshold: float = 0.50,
) -> dict[str, Any]:
    """
    Detect plants on overlapping image tiles and merge detections in original
    image coordinates.

    Returns image dimensions, unique boxes (xyxy), confidence scores, centers,
    and a PIL RGB image. Pixel coordinates are not geographic coordinates.
    """
    image_path = Path(image_path)
    if not image_path.is_file():
        raise FileNotFoundError(f"Input image not found: {image_path}")
    if not 0.0 <= confidence <= 1.0:
        raise ValueError("confidence must be between 0 and 1")
    if tile_size <= 0 or not 0.0 <= overlap < 1.0:
        raise ValueError("tile_size must be positive and overlap in [0, 1)")

    selected_model = Path(model_path) if model_path else DEFAULT_MODEL_PATH
    if not selected_model.is_file():
        raise FileNotFoundError(
            f"YOLO checkpoint not found: {selected_model}. "
            "Expected ai/crop_gap/models/best.pt."
        )

    image = Image.open(image_path).convert("RGB")
    width, height = image.size
    stride = max(1, int(tile_size * (1.0 - overlap)))
    model = YOLO(str(selected_model))

    boxes_all: list[list[float]] = []
    scores_all: list[float] = []
    classes_all: list[int] = []

    for y0 in _starts(height, tile_size, stride):
        for x0 in _starts(width, tile_size, stride):
            x1, y1 = min(x0 + tile_size, width), min(y0 + tile_size, height)
            tile = image.crop((x0, y0, x1, y1))
            pred = model.predict(
                source=tile,
                imgsz=inference_size,
                conf=confidence,
                iou=iou_threshold,
                verbose=False,
            )[0]

            if pred.boxes is None or len(pred.boxes) == 0:
                continue

            local_boxes = pred.boxes.xyxy.cpu().numpy()
            local_scores = pred.boxes.conf.cpu().numpy()
            local_classes = pred.boxes.cls.cpu().numpy().astype(int)

            # The model receives a PIL crop with its actual dimensions; YOLO
            # returns coordinates relative to that crop.
            local_boxes[:, [0, 2]] += x0
            local_boxes[:, [1, 3]] += y0

            boxes_all.extend(local_boxes.tolist())
            scores_all.extend(local_scores.tolist())
            classes_all.extend(local_classes.tolist())

    if boxes_all:
        boxes = np.asarray(boxes_all, dtype=float)
        scores = np.asarray(scores_all, dtype=float)
        classes = np.asarray(classes_all, dtype=int)

        # Run NMS per class (this model currently has only the "plant" class).
        keep_parts = []
        for class_id in np.unique(classes):
            class_indices = np.where(classes == class_id)[0]
            local_keep = _global_nms(
                boxes[class_indices], scores[class_indices], iou_threshold
            )
            keep_parts.extend(class_indices[local_keep].tolist())

        keep = np.asarray(keep_parts, dtype=int)
        keep = keep[np.argsort(scores[keep])[::-1]]
        boxes, scores, classes = boxes[keep], scores[keep], classes[keep]
    else:
        boxes = np.empty((0, 4), dtype=float)
        scores = np.empty((0,), dtype=float)
        classes = np.empty((0,), dtype=int)

    centers = (
        np.column_stack(
            ((boxes[:, 0] + boxes[:, 2]) / 2, (boxes[:, 1] + boxes[:, 3]) / 2)
        )
        if len(boxes)
        else np.empty((0, 2), dtype=float)
    )

    return {
        "image_path": str(image_path),
        "model_path": str(selected_model),
        "width": width,
        "height": height,
        "boxes": boxes,
        "scores": scores,
        "classes": classes,
        "centers": centers,
        "image": image,
        "plant_count": int(len(boxes)),
        "confidence_threshold": float(confidence),
        "tile_size": int(tile_size),
        "overlap": float(overlap),
    }
