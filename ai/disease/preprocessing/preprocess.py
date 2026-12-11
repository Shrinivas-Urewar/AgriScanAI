from __future__ import annotations
import argparse, random, shutil
from pathlib import Path
from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_RAW = PROJECT_ROOT / "ai" / "disease" / "dataset" / "raw" / "data"
DEFAULT_OUTPUT = PROJECT_ROOT / "ai" / "disease" / "dataset" / "processed"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

def is_valid_image(path: Path) -> bool:
    try:
        with Image.open(path) as image: image.verify()
        return True
    except Exception:
        return False

def split_counts(n: int, train_ratio: float, val_ratio: float):
    if n < 3: raise ValueError(f"Each class needs at least 3 readable images, found {n}.")
    n_train = max(1, int(n * train_ratio))
    n_val = max(1, int(n * val_ratio))
    n_test = n - n_train - n_val
    if n_test < 1:
        n_test = 1
        if n_train >= n_val: n_train -= 1
        else: n_val -= 1
    return n_train, n_val, n_test

def prepare(raw_dir: Path, output_dir: Path, seed=42, train_ratio=.70, val_ratio=.15, overwrite=False):
    if not raw_dir.is_dir():
        raise FileNotFoundError(f"Class folders not found in {raw_dir}. Expected folders like Blight, Common_Rust, Gray_Leaf_Spot, Healthy.")
    if train_ratio <= 0 or val_ratio <= 0 or train_ratio + val_ratio >= 1:
        raise ValueError("train_ratio and val_ratio must be > 0 and sum to less than 1.")
    classes = sorted(d for d in raw_dir.iterdir() if d.is_dir() and any(p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS for p in d.rglob('*')))
    if len(classes) < 2: raise ValueError(f"Expected >=2 class folders under {raw_dir}; found {[d.name for d in classes]}.")
    if output_dir.exists() and any(output_dir.iterdir()):
        if not overwrite: raise FileExistsError(f"{output_dir} is not empty. Use --overwrite to rebuild it.")
        shutil.rmtree(output_dir)
    rng = random.Random(seed)
    summary = {}
    for split in ('train', 'val', 'test'):
        for c in classes: (output_dir / split / c.name).mkdir(parents=True, exist_ok=True)
    for class_dir in classes:
        paths = sorted(p for p in class_dir.rglob('*') if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS)
        valid = [p for p in paths if is_valid_image(p)]
        skipped = len(paths) - len(valid)
        if len(valid) < 3: raise ValueError(f"Class {class_dir.name} has only {len(valid)} readable image(s).")
        rng.shuffle(valid)
        a, b, c = split_counts(len(valid), train_ratio, val_ratio)
        assigned = {'train': valid[:a], 'val': valid[a:a+b], 'test': valid[a+b:a+b+c]}
        for split, items in assigned.items():
            target = output_dir / split / class_dir.name
            for idx, source in enumerate(items):
                # Prefix ensures images with duplicate basenames from nested folders won't overwrite.
                name = f"{idx:05d}_{source.stem}{source.suffix.lower()}"
                shutil.copy2(source, target / name)
        summary[class_dir.name] = (len(assigned['train']), len(assigned['val']), len(assigned['test']), len(valid), skipped)
    print(f"{'CLASS':<22}{'TRAIN':>8}{'VAL':>8}{'TEST':>8}{'TOTAL':>9}{'SKIPPED':>10}")
    for name, values in summary.items(): print(f"{name:<22}{values[0]:>8}{values[1]:>8}{values[2]:>8}{values[3]:>9}{values[4]:>10}")
    totals = [sum(v[i] for v in summary.values()) for i in range(5)]
    print(f"{'TOTAL':<22}{totals[0]:>8}{totals[1]:>8}{totals[2]:>8}{totals[3]:>9}{totals[4]:>10}")
    print(f"Prepared dataset: {output_dir}")

def main():
    p = argparse.ArgumentParser(description='Stratified train/validation/test split for maize leaf disease classification.')
    p.add_argument('--raw', type=Path, default=DEFAULT_RAW)
    p.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    p.add_argument('--seed', type=int, default=42)
    p.add_argument('--train-ratio', type=float, default=.70)
    p.add_argument('--val-ratio', type=float, default=.15)
    p.add_argument('--overwrite', action='store_true')
    args = p.parse_args()
    prepare(args.raw, args.output, args.seed, args.train_ratio, args.val_ratio, args.overwrite)

if __name__ == '__main__': main()
