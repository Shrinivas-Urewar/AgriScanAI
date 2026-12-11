import numpy as np
import pytest
from ai.crop_gap.inference.gap_analysis import analyze_gaps
from backend.app.services import history_store, field_store


def test_rows_gap_and_unassigned():
    x = np.array([0, 10, 20, 30, 50, 60, 70, 80])
    centers = np.vstack([np.column_stack([x, 20 + x * .1]),
                         np.column_stack([x, 120 + x * .1]), [[40, 300]]])
    result = analyze_gaps({"centers": centers}, row_eps_px=2)
    assert [r["detected_plants"] for r in result["rows"]] == [8, 8]
    assert result["analysis_metadata"]["unassigned_plant_ids"] == [17]
    assert len(result["gaps"]) == 2
    assert all(g["validation_status"] == "preliminary" for g in result["gaps"])
    assert result["row_assignments"][-1] is None
    assert result == analyze_gaps({"centers": centers}, row_eps_px=2)


def test_empty_and_vertical_points():
    assert analyze_gaps({"centers": []})["analysis_metadata"]["unassigned_detection_count"] == 0
    result = analyze_gaps({"centers": [[1, i] for i in range(10)]})
    assert result["rows"] == []
    assert result["analysis_metadata"]["unassigned_detection_count"] == 10


def test_invalid_centers():
    with pytest.raises(ValueError):
        analyze_gaps({"centers": [[float("nan"), 0]]})


def test_history_and_field_records_preserved(tmp_path, monkeypatch):
    monkeypatch.setattr(history_store, "DB_PATH", tmp_path / "history.sqlite3")
    monkeypatch.setattr(field_store, "DB_PATH", tmp_path / "fields.sqlite3")
    history_store.initialize_history_db()
    field_store.initialize_field_db()
    old = history_store.save_analysis({"job_id": "old", "plant_summary": {"plant_count": 103}}, 1)
    record = field_store.save_field_record({"record_id": "field", "field_name": "Maize", "crop": "maize", "crop_gap_job_id": "old"})
    history_store.initialize_history_db()
    field_store.initialize_field_db()
    analysis = analyze_gaps({"centers": []})
    history_store.save_analysis({"job_id": "new", "analysis_metadata": analysis["analysis_metadata"]}, 1)
    assert history_store.get_analysis("old", 1) == old
    assert history_store.get_analysis("old", 2) is None
    assert history_store.count_analyses(1) == 2
    assert field_store.get_field_record("field") == record
    assert field_store.count_field_records() == 1
