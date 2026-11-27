"""Redaction helpers and the read-only time program mode of the fixture recorder."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

from custom_components.wolf_smartset.api import ParameterReadError, System, Value
from custom_components.wolf_smartset.redact import (
    REDACTED,
    redact_faults,
    redact_ids,
    redact_values,
    secret_value_ids,
)
from scripts import record_fixtures as rf

DESCRIPTION = {
    "MenuItems": [
        {
            "TabViews": [
                {
                    "ParameterDescriptors": [
                        {"ValueId": 1, "ControlType": 21, "Name": "IP Adresse"},
                        {"ValueId": 2, "ControlType": 6, "Name": "ISM Seriennummer"},
                        {"ValueId": 3, "ControlType": 6, "Name": "Kesseltemperatur"},
                        {
                            "ValueId": 4,
                            "ControlType": 13,
                            "Name": "Zeitprogramm",
                            "ChildParameterDescriptors": [
                                {"ValueId": 5, "ControlType": 14, "Name": "Mo"}
                            ],
                        },
                    ]
                }
            ]
        }
    ]
}


def test_secret_value_ids() -> None:
    """Text, IP, date and time inputs plus identifying names, children included."""
    assert secret_value_ids(DESCRIPTION) == {1, 2, 5}


def test_redact_faults() -> None:
    """IDs replaced, device labels blanked, fault texts of message entries kept."""
    message = {
        "Id": 77,
        "ErrorCode": 93,
        "Description": "Störung Wärmepumpe",
        "Device": "HG1",
        "OccurTimeLocal": "2026-11-21T08:00:00",
    }
    raw = {
        "LastRead": "2026-11-21T08:01:00",
        "MessagesChanged": True,
        "SystemId": 7,
        "GatewayId": 8,
        "CurrentMessages": [message],
        "HistoryMessages": [],
        "GatewayEvents": [{"EventType": 3, "Payload": "x", "Description": "y"}],
        "CommitFaultMessageEntries": [{"DeviceShortName": "WP", "DeviceIndex": 1}],
        "DeviceFaultMessages": [{"DeviceIndex": 1, "HistoryMessages": [message]}],
    }
    kept = {**message, "Id": 1234, "Device": REDACTED}
    assert redact_faults(raw) == {
        "LastRead": "2026-11-21T08:01:00",
        "MessagesChanged": True,
        "SystemId": 1234,
        "GatewayId": 5678,
        "CurrentMessages": [kept],
        "HistoryMessages": [],
        "GatewayEvents": [{"EventType": 3, "Payload": REDACTED, "Description": REDACTED}],
        "CommitFaultMessageEntries": [{"DeviceShortName": REDACTED, "DeviceIndex": 1}],
        "DeviceFaultMessages": [{"DeviceIndex": 1, "HistoryMessages": [kept]}],
    }


def test_system_name_redacted_in_any_casing() -> None:
    """The ReadFaultMessages response carries the system name at the top level."""
    raw = {"SystemName": "Haus", "systemName": "Haus", "SYSTEMNAME": "Haus"}
    blanked = dict.fromkeys(raw, REDACTED)
    assert redact_faults(raw) == blanked
    assert redact_ids(raw) == blanked


def test_redact_values() -> None:
    """Secret values are blanked, others kept, identifiers replaced."""
    values = {
        "SystemId": 7,
        "Values": [
            {"ValueId": 1, "Value": "10.0.0.1", "State": 1},
            {"ValueId": 3, "Value": "40", "State": 1},
            {"ValueId": 5, "State": 0},
        ],
    }
    assert redact_values(values, {1, 5}) == {
        "SystemId": 1234,
        "Values": [
            {"ValueId": 1, "Value": REDACTED, "State": 1},
            {"ValueId": 3, "Value": "40", "State": 1},
            {"ValueId": 5, "State": 0},
        ],
    }


REAL = Path(__file__).parent / "fixtures" / "real" / "description_0.json"
# Invented windows; none of these strings may appear in any summary line.
DAY_A = "05:10-07:20;16:30-22:40;00:00-00:00;00:00-00:00;00:00-00:00"
DAY_B = "06:00-23:59;00:00-00:00;00:00-00:00;00:00-00:00;00:00-00:00"


def test_find_time_programs_in_real_description() -> None:
    programs = rf.find_time_programs(json.loads(REAL.read_text(encoding="utf-8")))
    assert [(p.circuit, p.bundle_id, len(p.days)) for p in programs] == [
        ("Mischerkreis 1", 1000, 3),
        ("Warmwasser", 1000, 3),
    ]
    assert all(len(days) == 7 for p in programs for days in p.days)
    assert programs[0].selector_value_id == 36001600001
    assert [p.active for p in programs] == ["1", "2"]
    assert programs[0].days[0][0] == 32006300001


def test_program_without_seven_days_is_left_out() -> None:
    def container(first: int, count: int) -> dict:
        return {
            "ValueId": 0,
            "ControlType": 19,
            "ChildParameterDescriptors": [
                {"ValueId": first + i, "ControlType": 14, "Name": "Mo"} for i in range(count)
            ],
        }

    description = {
        "MenuItems": [
            {
                "TabViews": [
                    {
                        "TabName": "Heizung",
                        "BundleId": 1000,
                        "ParameterDescriptors": [
                            {
                                "ValueId": 9,
                                "ControlType": 13,
                                "ChildParameterDescriptors": [container(10, 7), container(20, 6)],
                            }
                        ],
                    }
                ]
            }
        ]
    }
    (program,) = rf.find_time_programs(description)
    assert program.circuit == "Heizung"
    assert program.days == (tuple(range(10, 17)),)


def test_shape() -> None:
    assert rf.shape(DAY_A) == "99:99-99:99;99:99-99:99;99:99-99:99;99:99-99:99;99:99-99:99"
    assert rf.shape(None) == "<none>"


def _program() -> rf.TimeProgram:
    return rf.TimeProgram("Warmwasser", 1000, 1, "1", (tuple(range(10, 17)),))


def test_summary_never_prints_a_window() -> None:
    values = {vid: Value(vid, DAY_A if vid % 2 else DAY_B, 1) for vid in range(10, 17)}
    text = "\n".join(rf.summarize([_program()], values))
    for window in ("05:10", "07:20", "16:30", "22:40", "06:00"):
        assert window not in text
    assert "7 of 7 returned" in text
    assert "states: {1: 7}" in text
    assert "well-formed: 7 of 7" in text
    assert "minute values: ['00', '10', '20', '30', '40', '59']" in text
    assert "empty slots only at the end: True" in text
    assert "windows ascending: True" in text
    assert "end-of-day forms: ['23:59']" in text


def test_summary_reports_unexpected_shapes() -> None:
    values = {
        10: Value(10, "0500-0700", 1),
        11: Value(11, None, 4),
        12: Value(12, "05:00-07:00;16:00-22:00;00:00-00:00", 1),
    }
    text = "\n".join(rf.summarize([_program()], values))
    assert "3 of 7 returned" in text
    assert "well-formed: 1 of 3" in text
    assert "9999-9999" in text and "<none>" in text
    assert "states: {1: 2, 4: 1}" in text


class _Client:
    """`values`: one result per read (list of Value or Exception); the last repeats."""

    def __init__(self, description: dict, values: list[list[Value] | Exception]) -> None:
        self.description, self.values = description, values
        self.reads: list[tuple[int, list[int], bool]] = []
        self.login_count = 1

    async def get_systems(self) -> list[System]:
        return [System(1, 2, "x")]

    async def get_description(self, system: System) -> dict:
        return self.description

    async def get_values(self, system, bundle_id, value_ids, *, first=False):
        self.reads.append((bundle_id, list(value_ids), first))
        result = self.values[min(len(self.reads), len(self.values)) - 1]
        if isinstance(result, Exception):
            raise result
        return result

    async def close(self) -> None:
        pass


class _Sleep:
    def __init__(self) -> None:
        self.calls: list[float] = []

    async def __call__(self, seconds: float) -> None:
        self.calls.append(seconds)


def _real() -> dict:
    return json.loads(REAL.read_text(encoding="utf-8"))


def _real_ids() -> list[int]:
    return sorted(vid for p in rf.find_time_programs(_real()) for d in p.days for vid in d)


def _pending() -> list[Value]:
    return [Value(vid, None, 0) for vid in _real_ids()]


def _complete() -> list[Value]:
    return [Value(vid, DAY_A, 1) for vid in _real_ids()]


async def test_read_stops_when_all_values_arrive(capsys: pytest.CaptureFixture[str]) -> None:
    client, sleep = _Client(_real(), [_complete()]), _Sleep()
    await rf.read_time_programs(client, sleep=sleep)
    assert len(client.reads) == 1 and sleep.calls == []
    assert client.reads[0] == (1000, _real_ids(), True)
    out = capsys.readouterr().out
    assert "read 1:" in out and "read 2" not in out
    assert "05:10" not in out


async def test_read_repeats_while_values_are_pending(capsys: pytest.CaptureFixture[str]) -> None:
    client, sleep = _Client(_real(), [_pending()]), _Sleep()
    await rf.read_time_programs(client, sleep=sleep)
    assert len(client.reads) == 3 and sleep.calls == [60, 60]
    assert all(read == (1000, _real_ids(), True) for read in client.reads)
    out = capsys.readouterr().out
    assert "read 2 (after 60 s):" in out and "read 3 (after 120 s):" in out


async def test_read_stops_at_the_read_that_completes(capsys: pytest.CaptureFixture[str]) -> None:
    client, sleep = _Client(_real(), [_pending(), _complete()]), _Sleep()
    await rf.read_time_programs(client, sleep=sleep)
    assert len(client.reads) == 2 and sleep.calls == [60]
    assert "05:10" not in capsys.readouterr().out


def test_script_imports_outside_pytest() -> None:
    """pytest imports homeassistant first; a plain interpreter must work too."""
    result = subprocess.run(
        [sys.executable, "-c", "import scripts.record_fixtures"],
        cwd=Path(__file__).parents[1],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


def test_summary_hides_zero_length_windows() -> None:
    values = {10: Value(10, "06:30-06:30;00:00-00:00", 1)}
    text = "\n".join(rf.summarize([_program()], values))
    assert "06:30" not in text
    assert "other zero-length slots: 1" in text
    assert "empty slot forms: ['00:00-00:00']" in text


async def test_read_refuses_other_bundle(capsys: pytest.CaptureFixture[str]) -> None:
    description = json.loads(REAL.read_text(encoding="utf-8"))
    for menu in description["MenuItems"]:
        for tab in rf._tabs(menu):
            tab["BundleId"] = 2000
    client, sleep = _Client(description, [[]]), _Sleep()
    await rf.read_time_programs(client, sleep=sleep)
    assert client.reads == [] and sleep.calls == []
    assert "expected day ValueIds in bundle 1000 only" in capsys.readouterr().out


async def test_read_reports_refused_value_ids(capsys: pytest.CaptureFixture[str]) -> None:
    client, sleep = _Client(_real(), [ParameterReadError("x")]), _Sleep()
    await rf.read_time_programs(client, sleep=sleep)
    assert len(client.reads) == 1 and sleep.calls == []
    assert "bundle 1000 refused the day ValueIds" in capsys.readouterr().out
