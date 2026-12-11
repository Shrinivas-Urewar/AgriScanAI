
import json
import random
import shutil
from pathlib import Path

# Run from the AgriScanAI project root.
ROOT = Path("ai/crop_gap/dataset/raw/UAVmulticrop/maize")
OUT = Path("ai/crop_gap/dataset/processed")

random.seed(42)

for folder in ["images/train", "images/val", "images/test",
               "labels/train", "labels/val", "labels/test"]:
    (OUT / folder).mkdir(parents=True, exist_ok=True)

# Each JSON corresponds to a collection/plot group.
json_files = sorted(ROOT.glob("*.json"))
random.shuffle(json_files)

n = len(json_files)
n_train = max(1, round(n * 0.70))
n_val = max(1, round(n * 0.15))

split_groups = {
    "train": json_files[:n_train],
    "val": json_files[n_train:n_train + n_val],
    "test": json_files[n_train + n_val:],
}

# Index images by filename. Prefer the corresponding plot-group folder.
image_index = {}
for path in ROOT.rglob("*"):
    if path.is_file() and path.suffix.lower() in {
        ".png", ".jpg", ".jpeg", ".tif", ".tiff"
    }:
        image_index.setdefault(path.name, []).append(path)

counts = {"train": 0, "val": 0, "test": 0}
missing_images = []
total_boxes = 0

for split, groups in split_groups.items():
    for json_path in groups:
        data = json.loads(json_path.read_text(encoding="utf-8-sig"))

        # Annotation files contain image IDs and COCO-style bounding boxes.
        images_by_id = {img["id"]: img for img in data.get("images", [])}
        annotations_by_id = {}

        for ann in data.get("annotations", []):
            if ann.get("iscrowd", False):
                continue
            if not ann.get("bbox"):
                continue
            annotations_by_id.setdefault(ann["image_id"], []).append(ann)

        for image_id, img_info in images_by_id.items():
            filename = img_info.get("file_name", "")
            candidates = image_index.get(Path(filename).name, [])

            # Prefer the image inside the matching group folder.
            group_dir = ROOT / json_path.stem
            matching = [p for p in candidates if group_dir in p.parents]

            source = matching[0] if matching else (
                candidates[0] if candidates else None
            )

            if source is None:
                missing_images.append(f"{json_path.name}: {filename}")
                continue

            width = float(img_info["width"])
            height = float(img_info["height"])
            if width <= 0 or height <= 0:
                continue

            # Preserve group name to prevent filename collisions.
            output_name = f"{json_path.stem}__{source.stem}"
            destination_image = OUT / "images" / split / (
                output_name + source.suffix.lower()
            )
            destination_label = OUT / "labels" / split / (
                output_name + ".txt"
            )

            shutil.copy2(source, destination_image)

            lines = []
            for ann in annotations_by_id.get(image_id, []):
                x, y, w, h = map(float, ann["bbox"])

                # COCO bbox: x_min, y_min, width, height.
                # YOLO bbox: class, normalized center_x, center_y, width, height.
                if w <= 0 or h <= 0:
                    continue

                cx = max(0.0, min(1.0, (x + w / 2) / width))
                cy = max(0.0, min(1.0, (y + h / 2) / height))
                nw = max(0.0, min(1.0, w / width))
                nh = max(0.0, min(1.0, h / height))

                lines.append(
                    f"0 {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}"
                )

            destination_label.write_text(
                "\n".join(lines) + ("\n" if lines else ""),
                encoding="utf-8"
            )

            counts[split] += 1
            total_boxes += len(lines)

# Write YOLO dataset configuration.
yaml_text = (
    "path: " + OUT.resolve().as_posix() + "\n"
    "train: images/train\n"
    "val: images/val\n"
    "test: images/test\n\n"
    "names:\n"
    "  0: plant\n"
)
(OUT / "data.yaml").write_text(yaml_text, encoding="utf-8")

print("\n--- Conversion report ---")
print("Images by split:", counts)
print("Total plant boxes written:", total_boxes)
print("Missing images:", len(missing_images))

if missing_images:
    for item in missing_images[:20]:
        print("MISSING:", item)

print("YOLO dataset configuration:", OUT / "data.yaml")
