import importlib.util
import json
from pathlib import Path

import pytest
from fastapi import HTTPException


APP_PATH = Path(__file__).parents[1] / "src" / "app.py"
SPEC = importlib.util.spec_from_file_location("activities_app", APP_PATH)
app_module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(app_module)


@pytest.fixture
def isolated_activities(tmp_path, monkeypatch):
    data_file = tmp_path / "activities.json"
    data_file.write_text(
        json.dumps({
            "Chess Club": {
                "description": "Learn chess",
                "schedule": "Friday",
                "max_participants": 2,
                "participants": ["one@example.com", "two@example.com"],
            }
        }),
        encoding="utf-8",
    )
    monkeypatch.setattr(app_module, "ACTIVITIES_FILE", data_file)
    app_module.activities = app_module.load_activities()
    return app_module


def test_signup_persists_participant(isolated_activities, tmp_path):
    app_module.activities["Chess Club"]["max_participants"] = 3

    result = isolated_activities.signup_for_activity(
        "Chess Club", "new@example.com"
    )

    assert result["message"] == "Signed up new@example.com for Chess Club"
    saved = json.loads(isolated_activities.ACTIVITIES_FILE.read_text(encoding="utf-8"))
    assert "new@example.com" in saved["Chess Club"]["participants"]


def test_signup_rejects_activity_at_capacity(isolated_activities):
    with pytest.raises(HTTPException) as error:
        isolated_activities.signup_for_activity(
            "Chess Club", "three@example.com"
        )

    assert error.value.status_code == 400
    assert error.value.detail == "Activity is full"
    assert "three@example.com" not in isolated_activities.activities["Chess Club"]["participants"]


def test_activities_reload_from_persistent_file(isolated_activities):
    isolated_activities.activities["Chess Club"]["max_participants"] = 4
    isolated_activities.save_activities()

    reloaded = isolated_activities.load_activities()

    assert reloaded["Chess Club"]["max_participants"] == 4
