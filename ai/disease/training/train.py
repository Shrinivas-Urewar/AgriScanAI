from __future__ import annotations
import argparse
from pathlib import Path
import torch
from ultralytics import YOLO
PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATA = PROJECT_ROOT / 'ai' / 'disease' / 'dataset' / 'processed'
DEFAULT_PROJECT = PROJECT_ROOT / 'runs' / 'disease'
def main():
    p = argparse.ArgumentParser(description='Train YOLO11n-cls for maize leaf disease classification.')
    p.add_argument('--data', type=Path, default=DEFAULT_DATA)
    p.add_argument('--model', default='yolo11n-cls.pt')
    p.add_argument('--epochs', type=int, default=30)
    p.add_argument('--imgsz', type=int, default=224)
    p.add_argument('--batch', type=int, default=32)
    p.add_argument('--workers', type=int, default=2)
    p.add_argument('--device', default=None, help='0 for GPU, cpu for CPU, default auto')
    p.add_argument('--project', type=Path, default=DEFAULT_PROJECT)
    p.add_argument('--name', default='maize_leaf_v1')
    args = p.parse_args()
    if not args.data.is_dir(): raise FileNotFoundError(f'Dataset not found: {args.data}')
    for split in ('train', 'val', 'test'):
        folder = args.data / split
        if not folder.is_dir(): raise FileNotFoundError(f'Missing split: {folder}')
        if not any(d.is_dir() for d in folder.iterdir()): raise ValueError(f'No class subfolders inside {folder}')
    device = args.device if args.device is not None else (0 if torch.cuda.is_available() else 'cpu')
    print('Data:', args.data, '| CUDA:', torch.cuda.is_available(), '| device:', device)
    model = YOLO(args.model)
    model.train(data=str(args.data), epochs=args.epochs, imgsz=args.imgsz, batch=args.batch,
                workers=args.workers, device=device, patience=8, project=str(args.project),
                name=args.name, seed=42, deterministic=True, plots=True)
    best = args.project / args.name / 'weights' / 'best.pt'
    print('Best checkpoint path:', best)
    if best.is_file(): print('Checkpoint bytes:', best.stat().st_size)
    else: print('WARNING: checkpoint not found at expected path; inspect training output.')
if __name__ == '__main__': main()
