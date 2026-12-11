from __future__ import annotations
import argparse
from pathlib import Path
from ultralytics import YOLO
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA = PROJECT_ROOT / 'ai' / 'disease' / 'dataset' / 'processed'
DEFAULT_MODEL = PROJECT_ROOT / 'runs' / 'disease' / 'maize_leaf_v1' / 'weights' / 'best.pt'
def main():
    p = argparse.ArgumentParser(description='Evaluate classifier on the held-out TEST split.')
    p.add_argument('--data', type=Path, default=DEFAULT_DATA)
    p.add_argument('--model', type=Path, default=DEFAULT_MODEL)
    p.add_argument('--imgsz', type=int, default=224)
    p.add_argument('--device', default=None)
    args = p.parse_args()
    if not args.data.is_dir(): raise FileNotFoundError(f'Dataset not found: {args.data}')
    if not args.model.is_file(): raise FileNotFoundError(f'Model not found: {args.model}')
    model = YOLO(str(args.model))
    kwargs = {'data': str(args.data), 'split': 'test', 'imgsz': args.imgsz, 'plots': True}
    if args.device is not None: kwargs['device'] = args.device
    metrics = model.val(**kwargs)
    print('
Held-out test metrics:')
    for attr in ('top1', 'top5'):
        if hasattr(metrics, attr): print(f'{attr}: {float(getattr(metrics, attr)):.4f}')
    if hasattr(metrics, 'results_dict'): print(metrics.results_dict)
    print('Inspect the confusion matrix and plots saved by Ultralytics.')
if __name__ == '__main__': main()
