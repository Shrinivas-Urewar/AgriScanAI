from __future__ import annotations
import argparse
from pathlib import Path
from typing import Any
from ultralytics import YOLO
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODEL = PROJECT_ROOT / 'ai' / 'disease' / 'models' / 'best.pt'
def classify_leaf(image_path: str | Path, model_path: str | Path | None = None, top_k: int = 4) -> dict[str, Any]:
    image_path = Path(image_path)
    checkpoint = Path(model_path) if model_path else DEFAULT_MODEL
    if not image_path.is_file(): raise FileNotFoundError(f'Image not found: {image_path}')
    if not checkpoint.is_file(): raise FileNotFoundError(f'Disease model missing: {checkpoint}. Train in Colab and copy best.pt there.')
    if top_k < 1: raise ValueError('top_k must be at least 1.')
    model = YOLO(str(checkpoint))
    result = model.predict(source=str(image_path), imgsz=224, verbose=False)[0]
    if result.probs is None: raise RuntimeError('Checkpoint did not return classification probabilities; expected a YOLO classification model.')
    probs = result.probs
    ids = probs.top5[:min(top_k, len(result.names))]
    confs = probs.top5conf[:len(ids)]
    predictions = [{'class_id': int(i), 'label': str(result.names[int(i)]), 'confidence': float(c)} for i, c in zip(ids, confs)]
    return {'predicted_class': predictions[0]['label'], 'confidence': predictions[0]['confidence'], 'top_predictions': predictions,
            'model': str(checkpoint), 'note': 'Classifier is trained on leaf photographs. It is not yet validated on UAV aerial imagery; confirm high-impact decisions with an agronomist.'}
def main():
    p = argparse.ArgumentParser(description='Classify a maize leaf photograph.')
    p.add_argument('image', type=Path)
    p.add_argument('--model', type=Path, default=DEFAULT_MODEL)
    p.add_argument('--top-k', type=int, default=4)
    a = p.parse_args()
    r = classify_leaf(a.image, a.model, a.top_k)
    print(f"Prediction: {r['predicted_class']} ({r['confidence']:.2%})")
    for x in r['top_predictions']: print(f"  {x['label']}: {x['confidence']:.2%}")
    print('NOTE:', r['note'])
if __name__ == '__main__': main()
