"""Record redacted read-only API responses as test fixtures.

Reads only: login, system list, system state, parameter description, one
GetParameterValues call for the user-level bundle. Nothing is written to the
heating system.

Usage (in your own terminal, so the password never lands in a log):

    read -r WOLF_USERNAME && read -rs WOLF_PASSWORD && export WOLF_USERNAME WOLF_PASSWORD
    .venv/bin/python scripts/record_fixtures.py tests/fixtures/real

Without the environment variables the script prompts for both values.
Check the output with `git diff` before committing it.

Fault messages (owner's go 2026-11-21, backlog brief 08): login, system list,
then exactly one ReadFaultMessages call for the first system, sent without
SessionId like the portal. Writes only fault_messages.json; the other fixtures
stay untouched.

    .venv/bin/python scripts/record_fixtures.py --faults tests/fixtures/real

Time programs (read-only measurement): login, system list, description, then
GetParameterValues (bundle 1000, first=True) for the day values of every weekly
time program. Values can come back ReadPending (State 0, no value), so the mode
sends up to three identical reads, 60 s apart, in one login, and stops early once
every value has State 1. Prints shapes and counts only, never a switching time,
and writes no file.

    .venv/bin/python scripts/record_fixtures.py --time-programs
"""

import asyncio
from collections import Counter
from collections.abc import Awaitable, Callable, Iterator
from dataclasses import dataclass
import getpass
from itertools import pairwise
import json
import os
from pathlib import Path
import re
import sys
from typing import Any

import homeassistant  # noqa: F401  # aliases httpx to httpx2 on import; refuses if httpx is loaded
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from custom_components.wolf_smartset.api import ParameterReadError, Value, WolfClient
from custom_components.wolf_smartset.model import parse_description
from custom_components.wolf_smartset.redact import (
    redact_description,
    redact_faults,
    redact_ids,
    redact_values,
    secret_value_ids,
)


def credentials() -> tuple[str, str]:
    """Username and password from the environment, else prompted."""
    username = os.environ.get("WOLF_USERNAME") or input("Wolf SmartSet username: ")
    password = os.environ.get("WOLF_PASSWORD") or getpass.getpass("Password: ")
    return username, password


async def record_faults(target: Path) -> None:
    """One ReadFaultMessages call for the first system, without SessionId."""
    username, password = credentials()
    target.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=30) as http:
        client = WolfClient(http, username, password)
        try:
            systems = await client.get_systems()
            print(f"{len(systems)} system(s); reading fault messages of the first only")
            # _call, not _request: _request adds SessionId and retries; the owner
            # approved exactly one call with the portal's payload.
            raw = await client._call(
                "POST",
                "ReadFaultMessages",
                json={
                    "LastRead": None,
                    "GatewayId": systems[0].gateway_id,
                    "SystemId": systems[0].id,
                },
            )
            write(target / "fault_messages.json", redact_faults(raw))
        finally:
            await client.close()
    print(f"logins: {client.login_count}; wrote {target / 'fault_messages.json'}")


async def record(target: Path) -> None:
    """Fetch, redact and store the responses."""
    username, password = credentials()
    target.mkdir(parents=True, exist_ok=True)
    async with httpx.AsyncClient(timeout=30) as http:
        client = WolfClient(http, username, password)
        try:
            systems = await client.get_systems()
            print(f"{len(systems)} system(s)")
            raw_systems = await client._request("GET", "GetSystemList")
            write(target / "system_list.json", redact_ids(raw_systems))
            for index, system in enumerate(systems):
                entry: dict[str, Any] = {"SystemId": system.id, "GatewayId": system.gateway_id}
                if system.share_id is not None:
                    entry["SystemShareId"] = system.share_id
                state = await client._request(
                    "POST", "GetSystemStateList", json={"SystemList": [entry]}
                )
                write(target / f"system_state_{index}.json", redact_ids(state))
                description = await client.get_description(system)
                write(target / f"description_{index}.json", redact_description(description))
                model = parse_description(description)
                user_level = [
                    p for p in model.parameters.values() if p.kind and p.bundle_id == 1000
                ]
                raw_values = await client._request(
                    "POST",
                    "GetParameterValues",
                    json={
                        "BundleId": 1000,
                        "IsSubBundle": False,
                        "ValueIdList": [p.value_id for p in user_level],
                        "GatewayId": system.gateway_id,
                        "SystemId": system.id,
                        "LastAccess": None,
                        "GuiIdChanged": True,
                    },
                )
                write(
                    target / f"values_{index}.json",
                    redact_values(raw_values, secret_value_ids(description)),
                )
                print(
                    f"system {index}: {len(model.parameters)} parameters, "
                    f"{len(user_level)} user-level values requested, "
                    f"{len(raw_values.get('Values') or [])} returned"
                )
        finally:
            await client.close()
    print(f"logins: {client.login_count}; files in {target}")


SLOT = re.compile(r"\d\d:\d\d-\d\d:\d\d")  # fullmatch per slot
EMPTY_SLOT = "00:00-00:00"
DAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
READS = 3
READ_INTERVAL = 60  # seconds, MIN_SCAN_INTERVAL of the integration
STATE_OK = 1  # portal EnParamState; 0 is ReadPending


@dataclass(frozen=True)
class TimeProgram:
    circuit: str  # selector Group without the "073_" sort prefix, else the tab name
    bundle_id: int  # BundleId of the tab the selector is in
    selector_value_id: int
    active: str | None  # the selector's Value in the description when ValueState is 1
    days: tuple[tuple[int, ...], ...]  # per program in container order: seven day ValueIds, Mo..So


def _flatten(descriptors: list[dict[str, Any]]) -> Iterator[dict[str, Any]]:
    for descriptor in descriptors:
        yield descriptor
        yield from _flatten(descriptor.get("ChildParameterDescriptors") or [])


def _tabs(menu: dict[str, Any]) -> Iterator[dict[str, Any]]:
    yield from menu.get("TabViews") or []
    for sub in menu.get("SubMenuEntries") or []:
        yield from _tabs(sub)


def _all_descriptors(
    description: dict[str, Any],
) -> Iterator[tuple[dict[str, Any], dict[str, Any]]]:
    """(tab, descriptor) for every descriptor of the description."""
    for menu in description.get("MenuItems") or []:
        for tab in _tabs(menu):
            for descriptor in _flatten(tab.get("ParameterDescriptors") or []):
                yield tab, descriptor


def find_time_programs(description: dict[str, Any]) -> list[TimeProgram]:
    programs: list[TimeProgram] = []
    for tab, selector in _all_descriptors(description):
        if selector.get("ControlType") != 13:
            continue
        days = []
        for container in selector.get("ChildParameterDescriptors") or []:
            if container.get("ControlType") != 19:
                continue
            ids = tuple(
                c["ValueId"]
                for c in container.get("ChildParameterDescriptors") or []
                if c.get("ControlType") == 14
            )
            if len(ids) == 7:
                days.append(ids)
        group = selector.get("Group")
        head, sep, tail = (group or "").partition("_")
        circuit = (tail if sep and head.isdigit() else group) or tab.get("TabName") or "?"
        programs.append(
            TimeProgram(
                circuit,
                tab["BundleId"],
                selector["ValueId"],
                selector.get("Value") if selector.get("ValueState") == 1 else None,
                tuple(days),
            )
        )
    return programs


def day_descriptors(description: dict[str, Any]) -> dict[int, dict[str, Any]]:
    """ValueId -> ControlType 14 descriptor."""
    return {d["ValueId"]: d for _, d in _all_descriptors(description) if d.get("ControlType") == 14}


def shape(value: str | None) -> str:
    return "<none>" if value is None else re.sub(r"\d", "9", value)


def _window_stats(values: list[str]) -> list[str]:
    """Statistics over well-formed values; prints no digit pair except minutes."""
    counts: Counter[int] = Counter()
    minutes: set[str] = set()
    empty_forms: set[str] = set()
    other_zero = 0
    end_forms: set[str] = set()
    empties_at_end = ascending = True
    for value in values:
        slots = value.split(";")
        counts[len(slots)] += 1
        empties = [s.partition("-")[0] == s.partition("-")[2] for s in slots]
        empties_at_end &= empties == sorted(empties)
        windows = []
        for slot, empty in zip(slots, empties, strict=True):
            start, _, end = slot.partition("-")
            minutes |= {start[3:], end[3:]}
            if empty:
                if slot == EMPTY_SLOT:
                    empty_forms.add(slot)
                else:
                    other_zero += 1
            else:
                windows.append((start, end))
                if end in ("00:00", "23:59", "24:00"):
                    end_forms.add(end)
        windows.sort()
        ascending &= all(a[1] <= b[0] for a, b in pairwise(windows))
    return [
        f"slot counts: {dict(sorted(counts.items()))}",
        f"minute values: {sorted(minutes)}",
        f"empty slot forms: {sorted(empty_forms)}",
        f"other zero-length slots: {other_zero}",
        f"empty slots only at the end: {empties_at_end}",
        f"windows ascending: {ascending}",
        f"end-of-day forms: {sorted(end_forms)}",
    ]


def summarize(programs: list[TimeProgram], values: dict[int, Value]) -> list[str]:
    """Shapes and counts of the day values; never a switching time."""
    ids = [vid for p in programs for days in p.days for vid in days]
    got = [values[vid] for vid in ids if vid in values]
    states = Counter(v.state for v in got)
    well_formed = [
        v.value
        for v in got
        if v.value is not None and all(SLOT.fullmatch(s) for s in v.value.split(";"))
    ]
    lines = [
        f"{len(got)} of {len(ids)} returned",
        f"states: {dict(sorted(states.items(), key=lambda kv: (kv[0] is None, kv[0] or 0)))}",
        f"shapes: {dict(Counter(shape(v.value) for v in got).most_common())}",
        f"well-formed: {len(well_formed)} of {len(got)}",
        *_window_stats(well_formed),
    ]
    for program in programs:
        for number, days in enumerate(program.days, 1):
            states_text = " ".join(
                f"{day}={values[vid].state if vid in values else '-'}"
                for day, vid in zip(DAYS, days, strict=True)
            )
            lines.append(f"{program.circuit} program {number}: {states_text}")
    return lines


async def read_time_programs(
    client: WolfClient | None = None,
    *,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None:
    """Up to READS identical reads of the day values; prints shapes and counts only."""
    http: httpx.AsyncClient | None = None
    if client is None:
        username, password = credentials()
        http = httpx.AsyncClient(timeout=30)
        client = WolfClient(http, username, password)
    try:
        system = (await client.get_systems())[0]
        description = await client.get_description(system)
        programs = find_time_programs(description)
        for index, program in enumerate(programs):
            print(f"--circuit {index}: {program.circuit}, active program {program.active}")
        descriptors = day_descriptors(description)
        states = Counter(d.get("ValueState") for d in descriptors.values())
        carrying = sum(1 for d in descriptors.values() if d.get("Value") is not None)
        print(
            f"description: ValueState {dict(states)}, "
            f"{carrying} of {len(descriptors)} carry a Value"
        )
        by_bundle: dict[int, set[int]] = {}
        for program in programs:
            by_bundle.setdefault(program.bundle_id, set()).update(
                vid for days in program.days for vid in days
            )
        if set(by_bundle) != {1000}:
            print(f"expected day ValueIds in bundle 1000 only, found {sorted(by_bundle)}")
            return
        ids = sorted(by_bundle[1000])
        for n in range(1, READS + 1):
            if n > 1:
                await sleep(READ_INTERVAL)
            try:
                values = await client.get_values(system, 1000, ids, first=True)
            except ParameterReadError:
                print("bundle 1000 refused the day ValueIds")
                break
            by_id = {v.value_id: v for v in values}
            print("read 1:" if n == 1 else f"read {n} (after {(n - 1) * READ_INTERVAL} s):")
            print("\n".join(summarize(programs, by_id)))
            if all(vid in by_id and by_id[vid].state == STATE_OK for vid in ids):
                break
    finally:
        if http is not None:
            await client.close()
            await http.aclose()
    print(f"logins: {client.login_count}")


def write(path: Path, data: Any) -> None:
    """Pretty JSON, UTF-8."""
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--time-programs" in args:
        asyncio.run(read_time_programs())
        sys.exit()
    faults = "--faults" in args
    paths = [a for a in args if a != "--faults"]
    out = Path(paths[0] if paths else "tests/fixtures/real")
    asyncio.run(record_faults(out) if faults else record(out))
