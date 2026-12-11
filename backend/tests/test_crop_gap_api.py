import importlib
import io
import json
from tempfile import SpooledTemporaryFile
from pathlib import Path
from types import ModuleType
import sys

import numpy as np
import pandas as pd
import pytest
from PIL import Image
from fastapi import UploadFile, HTTPException
from backend.app.services import history_store, field_store, auth_store, chat_report_store


@pytest.fixture
def api(tmp_path, monkeypatch):
    for name, module in [("history", history_store), ("fields", field_store), ("auth", auth_store), ("chat", chat_report_store)]:
        monkeypatch.setattr(module, "DB_PATH", tmp_path / (name + ".sqlite3"))
    history_store.initialize_history_db()
    field_store.initialize_field_db()
    main = importlib.import_module("backend.app.main")
    assert main.PROJECT_ROOT == Path(__file__).resolve().parents[2]
    assert main.MODEL_PATH.is_file()
    for attr, name in [("UPLOAD_DIR", "uploads"), ("OUTPUT_DIR", "results")]:
        folder = tmp_path / name
        folder.mkdir()
        monkeypatch.setattr(main, attr, folder)
    detector = ModuleType("ai.crop_gap.inference.detect")
    def detect(path, **kwargs):
        return {"image": Image.open(path).convert("RGB"), "width": 64, "height": 64,
                "boxes": np.empty((0, 4)), "scores": np.array([]), "centers": np.empty((0, 2))}
    detector.detect_plants = detect
    monkeypatch.setitem(sys.modules, "ai.crop_gap.inference.detect", detector)
    yield main


def finish(coroutine):
    # In-memory UploadFile operations complete without an event-loop yield.
    try:
        coroutine.send(None)
    except StopIteration as done:
        return done.value
    raise AssertionError("Unexpected asynchronous IO")


def test_upload_history_zip_and_field_link(api):
    main = api
    from backend.app.routes.field_routes import create_field_record, field_crop_gap_runs, FieldRecordRequest
    farmer = {"id": 1}
    image = SpooledTemporaryFile(max_size=1024 * 1024)
    Image.new("RGB", (64, 64), "green").save(image, format="PNG")
    image.seek(0)
    result = finish(main.analyze_crop_gap(UploadFile(filename="test.png", file=image), farmer))
    assert result["analysis_metadata"]["validation_status"] == "preliminary"
    job = result["job_id"]
    assert main.api_history_detail(job, farmer) == result
    assert field_crop_gap_runs(farmer=farmer)["items"][0]["job_id"] == job
    saved = create_field_record(FieldRecordRequest(field_name="Test maize", crop_gap_job_id=job), farmer)
    assert saved["crop_gap_summary"]["analysis_metadata"] == result["analysis_metadata"]
    assert main.download_analysis_report(job, farmer).media_type == "application/zip"
    assert json.loads((main.OUTPUT_DIR / job / "report.json").read_text()) == result
    for name in ["plants.csv", "rows.csv", "candidate_gaps.csv"]:
        assert pd.read_csv(main.OUTPUT_DIR / job / name).empty
    for action in [lambda: main.api_history_detail(job, {"id": 2}),
                   lambda: main.download_analysis_report(job, {"id": 2}),
                   lambda: create_field_record(FieldRecordRequest(field_name="Other", crop_gap_job_id=job), {"id": 2})]:
        with pytest.raises(HTTPException) as error:
            action()
        assert error.value.status_code == 404


def test_invalid_image_not_saved(api):
    with pytest.raises(HTTPException) as error:
        finish(api.analyze_crop_gap(UploadFile(filename="bad.png", file=invalid_upload()), {"id": 1}))
    assert error.value.status_code == 400
    assert history_store.count_analyses(1) == 0


def invalid_upload():
    file = SpooledTemporaryFile(max_size=1024)
    file.write(b"invalid")
    file.seek(0)
    return file
