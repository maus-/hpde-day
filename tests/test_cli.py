import json
from datetime import date

import pytest
from bs4 import BeautifulSoup
from icalendar import Calendar

from ca_hpde_tracker.models import DrivingGroup, RulesReport, ScheduleSnapshot, SourceHealth


def test_cli_filtered_export_keeps_all_html_events(tmp_path, monkeypatch, event_factory):
    from ca_hpde_tracker import cli

    async def collect(*args, **kwargs):
        return ScheduleSnapshot(
            usable=True,
            events=[
                event_factory(
                    region="SoCal",
                    rules=RulesReport(
                        status="verified", groups=[DrivingGroup(name="Green", point_by="required")]
                    ),
                ),
                event_factory(),
            ],
        )

    monkeypatch.setattr(cli, "collect_schedule", collect)
    monkeypatch.setattr(cli, "california_today", lambda: date(2026, 10, 19))
    assert (
        cli.main(
            [
                "--region",
                "socal",
                "--point-by",
                "required",
                "--export-ics",
                "--output-dir",
                str(tmp_path),
                "--cache-dir",
                str(tmp_path / "cache"),
            ]
        )
        == 0
    )
    document = BeautifulSoup((tmp_path / "schedule.html").read_text(), "html.parser")
    payload = json.loads(document.select_one("#schedule-data").string)
    assert len(payload["events"]) == 2
    assert payload["initial"]["point_by"] == "required"
    assert (
        len(Calendar.from_ical((tmp_path / "hpde_california.ics").read_bytes()).walk("VEVENT")) == 1
    )


def test_failed_run_preserves_previous_files(tmp_path, monkeypatch):
    from ca_hpde_tracker import cli

    path = tmp_path / "schedule.html"
    path.write_text("previous")

    async def failed(*args, **kwargs):
        return ScheduleSnapshot(
            usable=False, health=[SourceHealth(source_id="broken", warnings=["timeout"])]
        )

    monkeypatch.setattr(cli, "collect_schedule", failed)
    assert cli.main(["--output-dir", str(tmp_path), "--cache-dir", str(tmp_path / "cache")]) == 1
    assert path.read_text() == "previous"


def test_render_failure_preserves_previous_files(tmp_path, monkeypatch, event_factory):
    from ca_hpde_tracker import cli

    path = tmp_path / "schedule.html"
    path.write_text("previous")

    async def collect(*args, **kwargs):
        return ScheduleSnapshot(usable=True, events=[event_factory()])

    def fail(*args, **kwargs):
        raise OSError("disk failure")

    monkeypatch.setattr(cli, "collect_schedule", collect)
    monkeypatch.setattr(cli, "write_calendar", fail)
    assert (
        cli.main(
            ["--export-ics", "--output-dir", str(tmp_path), "--cache-dir", str(tmp_path / "cache")]
        )
        == 1
    )
    assert path.read_text() == "previous"


def test_bad_arguments():
    from ca_hpde_tracker.cli import main

    with pytest.raises(SystemExit) as error:
        main(["--offline", "--refresh"])
    assert error.value.code == 2


def test_status_mode_is_readonly_and_does_not_create_output(tmp_path, monkeypatch):
    from ca_hpde_tracker.cli import main

    path = tmp_path / "cache"
    assert main(["--enrichment-status", "--cache-dir", str(path)]) == 0
    assert not path.exists()
    with pytest.raises(SystemExit) as error:
        main(["--enrichment-status", "--export-ics"])
    assert error.value.code == 2


def test_retry_offline_rejected():
    from ca_hpde_tracker.cli import main

    with pytest.raises(SystemExit) as error:
        main(["--retry-enrichment", "--offline"])
    assert error.value.code == 2
