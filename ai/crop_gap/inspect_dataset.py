
from pathlib import Path
from collections import Counter
from PIL import Image
import zipfile

ROOT = Path("ai/crop_gap/dataset/raw/UAVmulticrop")

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"}

for folder in sorted(ROOT.iterdir()):
    if not folder.is_dir():
        continue

    print(f"\n{'=' * 55}")
    print(f"FOLDER: {folder.name}")
    print("=" * 55)

    files = [p for p in folder.rglob("*") if p.is_file()]
    extensions = Counter(p.suffix.lower() or "<no extension>" for p in files)

    print(f"Total files: {len(files)}")
    print("Extensions:", dict(extensions))

    for path in files[:15]:
        print(f"  {path.relative_to(ROOT)} ({path.stat().st_size / 1024:.1f} KB)")

    images = [p for p in files if p.suffix.lower() in IMAGE_EXTENSIONS]
    print(f"Image files: {len(images)}")

    for path in images[:3]:
        try:
            with Image.open(path) as img:
                print(f"  IMAGE: {path.name}, size={img.size}, mode={img.mode}")
        except Exception as exc:
            print(f"  Could not read {path.name}: {exc}")

    for path in files:
        if path.suffix.lower() in {".xml", ".json", ".csv", ".txt"}:
            print(f"\nANNOTATION CANDIDATE: {path.relative_to(ROOT)}")
            try:
                print(path.read_text(encoding="utf-8-sig", errors="replace")[:1000])
            except Exception as exc:
                print(f"Could not read text: {exc}")

        elif path.suffix.lower() == ".zip":
            try:
                with zipfile.ZipFile(path) as archive:
                    print(f"\nNESTED ZIP: {path.relative_to(ROOT)}")
                    print("First entries:", archive.namelist()[:15])
            except Exception as exc:
                print(f"Could not inspect ZIP {path}: {exc}")
