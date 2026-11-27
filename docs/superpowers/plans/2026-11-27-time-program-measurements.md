# Time Program Measurements (Phase 0) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers-extended-cc:subagent-driven-development (recommended) or superpowers-extended-cc:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Measure on the owner's real system whether the weekly time program day values can be read and written, and in which format, before any product code is planned.

**Architecture:** Two owner-run scripts on top of the existing `WolfClient`: a read-only `--time-programs` mode in `scripts/record_fixtures.py` (M1) and a separate, confirmation-guarded `scripts/measure_time_program_write.py` (M3). Both print shapes and counts, never switching times, to anything but the owner's terminal. No file under `custom_components/` changes.

**Tech Stack:** Python 3.14, `httpx`, the repository's `WolfClient` (`custom_components/wolf_smartset/api/__init__.py`), pytest.

**Spec:** [`docs/superpowers/specs/2026-11-27-time-program-editing-design.md`](../specs/2026-11-27-time-program-editing-design.md), section "Phase 0: measurements". This plan implements only that section. The product plan (model, codec, sensors, write path, action, editor) is written after Task 5, from the measured format.

## Global Constraints

- **No product code.** Nothing under `custom_components/` is edited. The spec's gate: nothing after Phase 0 is built until M1 and M3 are recorded.
- **Real cloud calls are the owner's.** Agents never run either script against the real portal, never ask for or handle credentials, and never trigger a write. Tests run offline with fakes.
- **Only approved requests.** Reads use `GetParameterValues` on `BundleId 1000` with `IsSubBundle: false` (via `WolfClient.get_values(..., first=True)`, as the integration's poll does). Writes use `WolfClient.write_value` (`WriteParameterValues`, one value). No sub bundle 400, no `DeactivatePushBundle`, no other endpoint (`docs/backlog/README.md`, rule 3).
- **Switching times never reach a file, a fixture, a log or a commit.** Scripts print shapes (every digit replaced by `9`) and counts. The write script shows the one chosen day's old and new string in the owner's terminal only. Test data uses invented windows, in test code only; `tests/fixtures/real/`, `redact.py` and `scripts/check-fixtures.sh` stay untouched.
- **Read cadence:** the write script polls at 60 s (`MIN_SCAN_INTERVAL`), for at most 10 minutes per phase.
- **Reported format, to be confirmed by M1:** five slots `HH:MM-HH:MM` joined by `;`, empty slot `00:00-00:00`. The write script refuses any day string that is not in this format.
- `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy custom_components/`, `uv run bandit -c pyproject.toml -r custom_components/`, `uv run pytest` and `scripts/check-fixtures.sh` stay green after every task.
- Branch `chore/time-program-measurements`, one pull request. Conventional Commits with types that cut no release (`chore`, `test`, `docs`). No `Co-Authored-By` trailer, no attribution line in the PR body (`CLAUDE.md`).
- Shell: no heredocs; prefix commands with `rtk` (owner's global instructions).

**User decisions (already made):**

- Owner reopened time program editing on 2026-11-27: "I just want to control all devices in my house via HA, not any vendor app."
- Owner chose approach 1 (editor in the Configure dialog on top of a `set_time_program` action): "I follow your recommendation."
- Owner approved the design document on 2026-11-27, including: Phase 0 is a hard gate and a failed measurement ends the project; the test write runs from a script outside the write pipeline, two EEPROM writes, each behind a typed confirmation.
- Standing rule: real writes need the owner's explicit go in chat (`docs/backlog/README.md`, rule 1).

## Review Focus

1. **A day string that is not in the reported format** (other separator, three slots, `None`): the read summary must still print its shape and state, and the write script must refuse before any write. Tests: Task 1 `test_summary_reports_unexpected_shapes`, Task 3 `test_plan_write_refuses`.
2. **The owner types anything other than `WRITE`** (Enter, `write`, `y`): nothing is sent. Test: Task 3 `test_no_write_without_confirmation`.
3. **The chosen program is the active one, or the account's access level is below 2, or the gateway is offline:** refused before the confirmation prompt. Test: Task 3 `test_refuses_before_any_write`.
4. **The script fails after the first write** (network error during read-back): the old string and the manual restore instruction are still printed. Test: Task 3 `test_old_value_printed_when_read_back_fails`.
5. **Bundle 1000 refuses the day ValueIds** (`ParameterReadError`) or returns fewer values than requested: reported as the M1 result, no retry with other bundles. Test: Task 1 `test_read_reports_refused_value_ids`.

---

### Task 1: Read-only `--time-programs` mode (M1 tooling)

**Goal:** `scripts/record_fixtures.py --time-programs` reads the day values of every time program once through bundle 1000 and prints a summary that contains no switching time.

**Files:**
- Modify: `scripts/record_fixtures.py`
- Test: `tests/test_record_fixtures.py`

**Acceptance Criteria:**
- [ ] `find_time_programs` returns, for `tests/fixtures/real/description_0.json`, two entries (bundle 1000 each) with three programs of seven day ValueIds each; program 1 of the first entry starts with `32006300001`.
- [ ] A program container without exactly seven `ControlType 14` children is left out of `days`; the other programs stay.
- [ ] No invented window from the test input appears in the summary lines.
- [ ] The mode writes no file. It sends one `get_values` call on bundle 1000 and repeats the identical call at most twice more, 60 s apart, only while a day value is not `State 1` (changed 2026-11-27 after the first two real runs returned 35 values as `ReadPending`).
- [ ] `ParameterReadError` is printed as a result line; the script exits without a second read.

**Verify:** `rtk uv run pytest tests/test_record_fixtures.py -q --no-cov` → all pass; `rtk uv run ruff check . && rtk uv run ruff format --check .` → clean

**Interfaces** (all in `scripts/record_fixtures.py`, used again by Task 3):

```python
SLOT = re.compile(r"\d\d:\d\d-\d\d:\d\d")  # fullmatch per slot
EMPTY_SLOT = "00:00-00:00"
DAYS = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")


@dataclass(frozen=True)
class TimeProgram:
    circuit: str  # selector Group without the "073_" sort prefix, else the tab name
    bundle_id: int  # BundleId of the tab the selector is in
    selector_value_id: int
    active: str | None  # the selector's Value in the description when ValueState is 1
    days: tuple[tuple[int, ...], ...]  # per program in container order: seven day ValueIds, Mo..So


def find_time_programs(description: dict[str, Any]) -> list[TimeProgram]: ...
def day_descriptors(
    description: dict[str, Any],
) -> dict[int, dict[str, Any]]: ...  # ValueId -> ControlType 14 descriptor
def shape(value: str | None) -> str: ...  # every digit -> "9"; None -> "<none>"
def summarize(programs: list[TimeProgram], values: dict[int, Value]) -> list[str]: ...
async def read_time_programs(client: WolfClient | None = None) -> None: ...
```

**Steps:**

- [ ] **Step 0: Branch and commit the design and this plan**

```bash
rtk git switch -c chore/time-program-measurements
rtk git add docs/superpowers/specs/2026-11-27-time-program-editing-design.md docs/superpowers/plans/2026-11-27-time-program-measurements.md docs/superpowers/plans/2026-11-27-time-program-measurements.md.tasks.json
rtk git commit -m "docs: design and measurement plan for time program editing"
```

- [ ] **Step 1: Write the failing tests** in `tests/test_record_fixtures.py` (async tests need no marker: `asyncio_mode = "auto"`)

```python
import json
from pathlib import Path

import pytest

from custom_components.wolf_smartset.api import ParameterReadError, System, Value
from scripts import record_fixtures as rf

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
    def __init__(self, description: dict, values: list[Value] | Exception) -> None:
        self.description, self.values = description, values
        self.reads: list[tuple[int, list[int]]] = []
        self.login_count = 1

    async def get_systems(self) -> list[System]:
        return [System(1, 2, "x")]

    async def get_description(self, system: System) -> dict:
        return self.description

    async def get_values(self, system, bundle_id, value_ids, *, first=False):
        self.reads.append((bundle_id, list(value_ids)))
        if isinstance(self.values, Exception):
            raise self.values
        return self.values

    async def close(self) -> None:
        pass


async def test_read_is_one_call_per_bundle(capsys: pytest.CaptureFixture[str]) -> None:
    client = _Client(json.loads(REAL.read_text(encoding="utf-8")), [])
    await rf.read_time_programs(client)
    assert len(client.reads) == 1
    bundle_id, value_ids = client.reads[0]
    assert bundle_id == 1000 and len(value_ids) == 42
    assert "0 of 42 returned" in capsys.readouterr().out


async def test_read_reports_refused_value_ids(capsys: pytest.CaptureFixture[str]) -> None:
    client = _Client(json.loads(REAL.read_text(encoding="utf-8")), ParameterReadError("x"))
    await rf.read_time_programs(client)
    assert len(client.reads) == 1
    assert "bundle 1000 refused the day ValueIds" in capsys.readouterr().out
```

`read_time_programs` therefore takes the client as an optional parameter: `async def read_time_programs(client: WolfClient | None = None) -> None`; with `None` it builds one from `credentials()` like `record_faults` does and closes it in `finally`.

- [ ] **Step 2: Run the tests, expect failure**

Run: `rtk uv run pytest tests/test_record_fixtures.py -q --no-cov`
Expected: FAIL, `module 'scripts.record_fixtures' has no attribute 'find_time_programs'`

- [ ] **Step 3: Implement the interfaces**

- `find_time_programs`: walk `MenuItems` → `TabViews` (and `SubMenuEntries` recursively, as `model.parse_description.walk` does); for every top-level or nested descriptor with `ControlType 13`, take its `ControlType 19` children in order; a child contributes its `ControlType 14` children's ValueIds only when there are exactly seven.
- `summarize` returns these lines, in this order, computed over all day ValueIds of all programs:
  1. `"{returned} of {requested} returned"`
  2. `"states: {dict(sorted Counter of Value.state)}"`
  3. `"shapes: {dict of shape -> count, most common first}"`
  4. `"well-formed: {n} of {returned}"` (a value is well-formed when every `;`-separated slot fullmatches `SLOT`)
  5. Over well-formed values only: `"slot counts: {...}"`, `"minute values: {sorted list of the MM parts}"`, `"empty slot forms: {['00:00-00:00'] when that slot occurs, else []}"`, `"other zero-length slots: {count of slots whose start equals end and that are not 00:00-00:00}"` (never the slot itself: it would print a switching time), `"empty slots only at the end: {bool}"`, `"windows ascending: {bool}"` (non-empty windows of a day sorted by start, each end ≤ next start), `"end-of-day forms: {sorted subset of ['00:00', '23:59', '24:00'] seen as end of a non-empty window}"`.
  6. One line per program: `"{circuit} program {n}: " + " ".join(f"{day}={state}")`, with `-` as state for a day that was not returned.
- `read_time_programs`: first system only; `get_description`; print one line per time program, `"--circuit {index}: {circuit}, active program {active}"` (the index is what Task 3's `--circuit` takes); print, from `day_descriptors`, `"description: ValueState {Counter}, {n} of {total} carry a Value"`; group day ValueIds by `bundle_id`; refuse with a printed line and return if any bundle id is not 1000; one `client.get_values(system, 1000, sorted(ids), first=True)`; print the `summarize` lines; on `ParameterReadError` print `"bundle 1000 refused the day ValueIds"`; finally print `"logins: {client.login_count}"`.
- `__main__`: `--time-programs` takes no path and runs `read_time_programs()`; the other two modes are unchanged.
- Extend the module docstring with the mode, its one read, and that it writes no file.

- [ ] **Step 4: Run the tests and linters**

Run: `rtk uv run pytest tests/test_record_fixtures.py -q --no-cov && rtk uv run ruff check . && rtk uv run ruff format --check .`
Expected: all pass, no findings

- [ ] **Step 5: Commit**

```bash
rtk git add scripts/record_fixtures.py tests/test_record_fixtures.py
rtk git commit -m "chore(scripts): add read-only time program measurement mode"
```

```json:metadata
{"files": ["scripts/record_fixtures.py", "tests/test_record_fixtures.py"], "verifyCommand": "rtk uv run pytest tests/test_record_fixtures.py -q --no-cov", "acceptanceCriteria": ["find_time_programs returns two entries with three programs of seven day ValueIds for description_0.json", "a container without exactly seven ControlType 14 children is left out", "no invented window appears in the summary lines", "exactly one get_values call per bundle and no file written", "ParameterReadError is printed as a result line without a second read"], "modelTier": "standard"}
```

---

### Task 2: Owner runs M1 and the result is recorded

**Goal:** The owner's output of `scripts/record_fixtures.py --time-programs` is recorded in `docs/phase2-measurements.md`, and it shows all day values returned with `State 1` in a well-formed format, before Task 3 starts.

> **USER-ORDERED GATE — NON-SKIPPABLE.** This task was requested by the user in the current conversation. It MUST NOT be closed by walking around it, by declaring it "verified inline", or by substituting a cheaper check. Close only after every item in `acceptanceCriteria` has been re-validated independently, with output captured.

**Files:**
- Modify: `docs/phase2-measurements.md`

**Acceptance Criteria:**
- [ ] The owner has pasted the script's summary lines into the chat (the agent has not run the script).
- [ ] `docs/phase2-measurements.md` has a section `## <date> – Time program day values (read-only, scripts/record_fixtures.py --time-programs)` with a Check/Result table holding every summary line.
- [ ] The section states one of three outcomes in its last line: `readable through bundle 1000`, `not readable through bundle 1000` or `format differs from the reported one`.

**Verify:** `rtk grep -n "Time program day values" docs/phase2-measurements.md` → one heading; `scripts/check-fixtures.sh` → passes

**Steps:**

- [ ] **Step 1: Ask the owner to run M1.** Give them exactly this, to run in their own terminal:

```bash
read -r WOLF_USERNAME && read -rs WOLF_PASSWORD && export WOLF_USERNAME WOLF_PASSWORD
.venv/bin/python scripts/record_fixtures.py --time-programs
```

Say what it does: one login, system list, description, one read of 42 values on bundle 1000, nothing written to the heating system or to disk, and that the output contains no switching times and can be pasted as is.

- [ ] **Step 2: Record the pasted lines** in a new section before `## Next measurements (HA test run)`, in the table style of the 2026-10-25 section.

- [ ] **Step 3: Decide the branch.**

| Outcome | Next |
|---|---|
| All returned, `State 1`, every value well-formed with five slots and empty slot `00:00-00:00` | Continue with Task 3. |
| Well-formed, but slot count, empty slot form or separator differ | Stop. Correct the spec's "reported" format and Task 3's refusal rule, then continue. |
| Nothing returned, states other than 1, or bundle 1000 refused | Stop. Ask the owner whether to approve M2 (sub bundle 400 with `IsSubBundle: true`, then `DeactivatePushBundle`). This question is open because only the measurement can answer it; the approved design names M2 as allowed only with the owner's approval in chat. Without approval the project ends and rule 7 stays as it is. |

- [ ] **Step 4: Commit**

```bash
rtk git add docs/phase2-measurements.md
rtk git commit -m "docs: record time program read measurement"
```

```json:metadata
{"files": ["docs/phase2-measurements.md"], "verifyCommand": ".venv/bin/python scripts/record_fixtures.py --time-programs (run by the owner in their own terminal; the summary lines are pasted into the chat)", "acceptanceCriteria": ["the owner pasted the summary lines of scripts/record_fixtures.py --time-programs into the chat", "docs/phase2-measurements.md has a 'Time program day values' section with every summary line", "the section's last line states readable through bundle 1000, not readable through bundle 1000, or format differs from the reported one"], "userGate": true, "tags": ["user-gate"], "modelTier": "standard"}
```

---

### Task 3: Guarded write measurement script (M3 tooling)

**Goal:** `scripts/measure_time_program_write.py` adds one window to one day of an inactive program, watches the read-back, and restores the old string, with a typed confirmation before each of its two writes.

**Files:**
- Create: `scripts/measure_time_program_write.py`
- Create: `tests/test_measure_time_program_write.py`

**Acceptance Criteria:**
- [ ] Nothing is written unless the owner types exactly `WRITE`; the restore is written only after exactly `RESTORE`.
- [ ] The script refuses, before any prompt, when the gateway is offline, the access level is below 2, the chosen program is the active one, or the day string is not five well-formed slots with an empty slot `00:00-00:00` left.
- [ ] The new string differs from the old one only in the first empty slot.
- [ ] The restore sends the exact old string.
- [ ] After the first write, any exception still prints the old string and the manual restore instruction.
- [ ] The report states: other six days unchanged or not, read-back identical to the sent string or its shape, seconds until the change was read.
- [ ] No file is written.

**Verify:** `rtk uv run pytest tests/test_measure_time_program_write.py -q --no-cov` → all pass; `rtk uv run ruff check . && rtk uv run ruff format --check .` → clean

**Interfaces** (`scripts/measure_time_program_write.py`; imports `DAYS`, `EMPTY_SLOT`, `SLOT`, `find_time_programs`, `day_descriptors`, `shape`, `credentials` from `scripts/record_fixtures.py`):

```python
POLL_SECONDS = 60  # MIN_SCAN_INTERVAL of the integration
MAX_POLLS = 10  # 10 minutes per phase
ACCESS_USER_WRITE = 2  # same threshold as write.py


def plan_write(old: str, window: str) -> str:
    """Old day string with `window` in place of the first empty slot; ValueError with the reason otherwise."""


async def measure(
    client: WolfClient,
    *,
    circuit: int,  # index into find_time_programs(), as listed by --time-programs
    program: int,  # 1-based
    day: str,  # one of DAYS
    window: str,  # "HH:MM-HH:MM"
    ask: Callable[[str], str] = input,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> None: ...
```

CLI: `.venv/bin/python scripts/measure_time_program_write.py --circuit 1 --program 3 --day Mo --window 12:00-12:10` (argparse, all four required).

**Steps:**

- [ ] **Step 1: Write the failing tests** in `tests/test_measure_time_program_write.py`

```python
import json
from pathlib import Path

import pytest

from custom_components.wolf_smartset.api import CannotConnect, System, SystemState, Value
from scripts import measure_time_program_write as m
from scripts import record_fixtures as rf

REAL = json.loads(
    (Path(__file__).parent / "fixtures" / "real" / "description_0.json").read_text("utf-8")
)
DHW = rf.find_time_programs(REAL)[1]
SELECTOR = DHW.selector_value_id
DAY_IDS = DHW.days[2]  # program 3
OLD = "05:10-07:20;00:00-00:00;00:00-00:00;00:00-00:00;00:00-00:00"
NEW = "05:10-07:20;12:00-12:10;00:00-00:00;00:00-00:00;00:00-00:00"


def test_plan_write() -> None:
    assert m.plan_write(OLD, "12:00-12:10") == NEW


@pytest.mark.parametrize(
    ("old", "window"),
    [
        (OLD, "12:10-12:00"),  # end before start
        (OLD, "07:00-08:00"),  # starts before the last window ends
        (OLD, "1200-1210"),  # not a slot
        ("05:10-07:20;08:00-09:00", "12:00-12:10"),  # not five slots
        (OLD.replace("00:00-00:00", "20:00-20:10"), "21:00-21:10"),  # no empty slot
        ("0510-0720;;;;", "12:00-12:10"),  # malformed day
    ],
)
def test_plan_write_refuses(old: str, window: str) -> None:
    with pytest.raises(ValueError):
        m.plan_write(old, window)


class _Client:
    """Day Mo of program 3 follows the last write after `delay` reads."""

    def __init__(self, *, active: str = "1", online: bool = True, level: int = 4, delay: int = 2):
        self.active, self.online, self.level, self.delay = active, online, level, delay
        self.day = OLD
        self.pending: tuple[int, str] | None = None
        self.writes: list[tuple[int, int, str]] = []
        self.fail_reads_after_write = False

    async def get_systems(self) -> list[System]:
        return [System(1, 2, "x")]

    async def get_system_state(self, system: System) -> SystemState:
        return SystemState(self.online, self.level)

    async def get_description(self, system: System) -> dict:
        return REAL

    async def get_values(self, system, bundle_id, value_ids, *, first=False):
        assert bundle_id == 1000
        if self.writes and self.fail_reads_after_write:
            raise CannotConnect("down")
        if self.pending:
            left, value = self.pending
            self.pending = (left - 1, value) if left > 1 else None
            if left <= 1:
                self.day = value
        known = {SELECTOR: self.active, DAY_IDS[0]: self.day}
        return [Value(v, known.get(v, OLD), 1) for v in value_ids]

    async def write_value(self, system, bundle_id, value_id, value, name):
        self.writes.append((bundle_id, value_id, value))
        self.pending = (self.delay, value)
        return {"Dummy": 0}


async def _no_sleep(_: float) -> None:
    return None


def _answers(*answers: str):
    remaining = list(answers)
    return lambda _prompt: remaining.pop(0)


ARGS = {"circuit": 1, "program": 3, "day": "Mo", "window": "12:00-12:10"}


async def test_write_and_restore(capsys: pytest.CaptureFixture[str]) -> None:
    client = _Client()
    await m.measure(client, **ARGS, ask=_answers("WRITE", "RESTORE"), sleep=_no_sleep)
    assert client.writes == [(1000, DAY_IDS[0], NEW), (1000, DAY_IDS[0], OLD)]
    out = capsys.readouterr().out
    assert "other six days unchanged: True" in out
    assert "read-back identical to the sent string: True" in out
    assert "change read after 120 s" in out
    assert "restore read after 120 s" in out


@pytest.mark.parametrize("answer", ["", "write", "y", "WRITE "])
async def test_no_write_without_confirmation(answer: str) -> None:
    client = _Client()
    await m.measure(client, **ARGS, ask=_answers(answer), sleep=_no_sleep)
    assert client.writes == []


@pytest.mark.parametrize(
    "client",
    [_Client(active="3"), _Client(online=False), _Client(level=1)],
    ids=["active program", "offline", "access level"],
)
async def test_refuses_before_any_write(client: _Client) -> None:
    def never(_prompt: str) -> str:
        raise AssertionError("prompted")

    with pytest.raises(SystemExit):
        await m.measure(client, **ARGS, ask=never, sleep=_no_sleep)
    assert client.writes == []


async def test_restore_skipped_keeps_old_value_on_screen(
    capsys: pytest.CaptureFixture[str],
) -> None:
    client = _Client()
    await m.measure(client, **ARGS, ask=_answers("WRITE", "no"), sleep=_no_sleep)
    assert client.writes == [(1000, DAY_IDS[0], NEW)]
    assert f"NOT RESTORED. Old value of Mo: {OLD}" in capsys.readouterr().out


async def test_old_value_printed_when_read_back_fails(capsys: pytest.CaptureFixture[str]) -> None:
    client = _Client()
    client.fail_reads_after_write = True
    with pytest.raises(CannotConnect):
        await m.measure(client, **ARGS, ask=_answers("WRITE"), sleep=_no_sleep)
    assert f"NOT RESTORED. Old value of Mo: {OLD}" in capsys.readouterr().out


async def test_read_back_that_differs_reports_its_shape(capsys: pytest.CaptureFixture[str]) -> None:
    client = _Client()

    async def normalising_write(system, bundle_id, value_id, value, name):
        client.writes.append((bundle_id, value_id, value))
        client.pending = (1, value.replace(";00:00-00:00", ""))
        return {"Dummy": 0}

    client.write_value = normalising_write  # type: ignore[method-assign]
    await m.measure(client, **ARGS, ask=_answers("WRITE", "RESTORE"), sleep=_no_sleep)
    out = capsys.readouterr().out
    assert "read-back identical to the sent string: False" in out
    assert "read-back shape: 99:99-99:99;99:99-99:99" in out
```

- [ ] **Step 2: Run the tests, expect failure**

Run: `rtk uv run pytest tests/test_measure_time_program_write.py -q --no-cov`
Expected: FAIL, `cannot import name 'measure_time_program_write' from 'scripts'`

- [ ] **Step 3: Implement `plan_write`**

Rules, each a `ValueError` with a plain reason: `window` fullmatches `SLOT` and start < end (string comparison works for zero-padded times); `old` splits into exactly five slots that all fullmatch `SLOT`; at least one slot equals `EMPTY_SLOT`; the window starts at or after the end of every non-empty slot. Result: `old` with the first `EMPTY_SLOT` replaced.

- [ ] **Step 4: Implement `measure`** in this order

1. First system; `get_system_state`: exit (`SystemExit` with a message) when offline or `access_level` is `None` or below `ACCESS_USER_WRITE`.
2. `get_description`, `find_time_programs`; pick `circuit`, `program`, the day ValueId; exit when the indexes are out of range or the program's `bundle_id` is not 1000. The write's `ParameterName` is the day descriptor's `Name` from `day_descriptors`.
3. One read of the selector plus the program's seven days (`get_values(system, 1000, ids, first=True)`). Exit when the selector's value equals `str(program)` (active program) or any of the eight values is missing or has a state other than 1.
4. `new = plan_write(old, window)`; a `ValueError` becomes `SystemExit`.
5. Print circuit, program, day, `old`, `new`, and that this is one EEPROM write. `ask("Type WRITE to send: ")` must return exactly `WRITE`; otherwise print `Nothing sent.` and return.
6. `write_value(system, 1000, day_value_id, new, name)`. From here on, everything runs in `try`/`except BaseException` that prints `NOT RESTORED. Old value of {day}: {old}` plus the script's own restore-by-hand hint and re-raises.
7. Up to `MAX_POLLS` times: `sleep(POLL_SECONDS)`, read the seven days, stop at the first read where the day's value differs from `old`. Print `change read after {polls * POLL_SECONDS} s` or `no change read within {MAX_POLLS * POLL_SECONDS} s`; `other six days unchanged: {bool}` (against the first read); `read-back identical to the sent string: {bool}`; when not identical, `read-back shape: {shape(value)}`.
8. `ask("Type RESTORE to write the old value back: ")`: on exactly `RESTORE`, `write_value(..., old, name)`, then poll the same way until the day reads `old` and print `restore read after {n} s` or `restore not read within {n} s`. On anything else print the `NOT RESTORED...` line and return.

`main()`: argparse, `credentials()`, `httpx.AsyncClient(timeout=30)`, `WolfClient`, `measure`, `client.close()` in `finally`. Module docstring: what it does, that it performs up to two writes to the heating system, the usage line, and that it is run only with the owner's go.

- [ ] **Step 5: Run the tests and linters**

Run: `rtk uv run pytest tests/test_measure_time_program_write.py tests/test_record_fixtures.py -q --no-cov && rtk uv run pytest -q && rtk uv run ruff check . && rtk uv run ruff format --check . && scripts/check-fixtures.sh`
Expected: all pass, no findings

- [ ] **Step 6: Commit**

```bash
rtk git add scripts/measure_time_program_write.py tests/test_measure_time_program_write.py
rtk git commit -m "chore(scripts): add guarded time program write measurement"
```

```json:metadata
{"files": ["scripts/measure_time_program_write.py", "tests/test_measure_time_program_write.py"], "verifyCommand": "rtk uv run pytest tests/test_measure_time_program_write.py -q --no-cov", "acceptanceCriteria": ["nothing is written unless the owner types exactly WRITE; the restore only after exactly RESTORE", "refuses before any prompt when offline, access level below 2, active program, or day string not five well-formed slots with an empty slot left", "the new string differs from the old one only in the first empty slot", "the restore sends the exact old string", "after the first write any exception still prints the old string and the restore instruction", "the report states other days unchanged, read-back identical or its shape, seconds until the change was read", "no file is written"], "modelTier": "standard"}
```

---

### Task 4: Owner runs M3 with an explicit go

**Goal:** With the owner's explicit go in chat, the owner runs `scripts/measure_time_program_write.py` once on an inactive program and pastes the report lines (not the old and new strings) before Task 5 starts.

> **USER-ORDERED GATE — NON-SKIPPABLE.** This task was requested by the user in the current conversation. It MUST NOT be closed by walking around it, by declaring it "verified inline", or by substituting a cheaper check. Close only after every item in `acceptanceCriteria` has been re-validated independently, with output captured.

**Files:** none

**Acceptance Criteria:**
- [ ] The owner wrote an explicit go for this one test write in the chat, after seeing which circuit, program, day and window will be used.
- [ ] The owner pasted the lines `change read after … s` (or `no change read within … s`), `other six days unchanged: …`, `read-back identical to the sent string: …`, and `restore read after … s` (or `NOT RESTORED…` handled by the owner).
- [ ] The owner confirmed that the day reads its old value again, in the terminal output or in the Wolf app.
- [ ] No agent ran the script and no credentials passed through the chat.

**Verify:** the pasted report lines in the chat contain `other six days unchanged:` and `read-back identical to the sent string:`

**Steps:**

- [ ] **Step 1: Propose the target and ask for the go.** The M1 output (Task 2) lists each circuit's `--circuit` index and active program. Propose: the DHW circuit, a program that is not active, `--day Mo`, `--window 12:00-12:10` or any ten-minute window after the day's last window. State the cost: two EEPROM writes, one login, up to 20 reads over 20 minutes, the heating follows the active program throughout. Wait for an explicit go; a general earlier approval does not count.

- [ ] **Step 2: The owner runs it** in their own terminal:

```bash
read -r WOLF_USERNAME && read -rs WOLF_PASSWORD && export WOLF_USERNAME WOLF_PASSWORD
.venv/bin/python scripts/measure_time_program_write.py --circuit 1 --program <inactive> --day Mo --window 12:00-12:10
```

Tell them the terminal shows the old and new day string and that only the report lines should be pasted back.

- [ ] **Step 3: If the script printed `NOT RESTORED`,** help the owner restore the day by running the script's hint or in the Wolf app, and confirm the old value reads back before closing the task.

```json:metadata
{"files": [], "verifyCommand": ".venv/bin/python scripts/measure_time_program_write.py --circuit 1 --program <inactive> --day Mo --window 12:00-12:10 (run by the owner after an explicit go; report lines pasted into the chat)", "acceptanceCriteria": ["the owner wrote an explicit go for this one test write after seeing circuit, program, day and window", "the owner pasted the report lines: change read after, other six days unchanged, read-back identical to the sent string, restore read after", "the owner confirmed the day reads its old value again", "no agent ran the script and no credentials passed through the chat"], "userGate": true, "tags": ["user-gate"], "modelTier": "standard"}
```

---

### Task 5: Record M3, close the open questions, decide go or stop

**Goal:** The measurement results are in the repository's documents, the spec's format assumptions match what was measured, and the project is explicitly continued or stopped.

**Files:**
- Modify: `docs/phase2-measurements.md`
- Modify: `docs/time-programs.md` (status line, section 6 "Open questions")
- Modify: `docs/superpowers/specs/2026-11-27-time-program-editing-design.md` (section "What is known and what is not", only where a measurement replaces "reported" or "unknown")

**Acceptance Criteria:**
- [ ] `docs/phase2-measurements.md` has a section `## <date> – Time program test write (scripts/measure_time_program_write.py)` with the four report lines and the two EEPROM writes named.
- [ ] `docs/time-programs.md` section 6: questions 1, 2 and 5 carry the measured answer with the date; question 2's "fewer than five slots" part is marked not tested, with the reason from the spec.
- [ ] The spec's "Reported only" and "Unknown" lists no longer contain anything that M1 or M3 answered; the measured slot count, empty slot form, minute values and end-of-day form are stated as measured.
- [ ] If the read-back was not identical to the sent string, the spec's codec section names the observed normalisation.
- [ ] The final message to the owner states one outcome: continue (write the product plan from the spec) or stop (rule 7 in `docs/backlog/README.md` stays, spec gets a status line "stopped after Phase 0" with the reason).

**Verify:** `rtk grep -n "Time program test write" docs/phase2-measurements.md` → one heading; `scripts/check-fixtures.sh` → passes

**Steps:**

- [ ] **Step 1: Record M3** in `docs/phase2-measurements.md`, after the M1 section, as a Check/Result table. No day string in the file.
- [ ] **Step 2: Update `docs/time-programs.md`**: status line names Phase 0 as measured; section 6 answers as in the acceptance criteria.
- [ ] **Step 3: Update the spec** as in the acceptance criteria. Do not change decisions; only replace assumptions with measurements.
- [ ] **Step 4: Decide.** Continue when M1 read all days and M3 changed only the chosen day and restored it. Otherwise stop as the spec's outcome table says.
- [ ] **Step 5: Commit and open the pull request**

```bash
rtk git add docs/phase2-measurements.md docs/time-programs.md docs/superpowers/specs/2026-11-27-time-program-editing-design.md
rtk git commit -m "docs: record time program write measurement and close open questions"
rtk git push -u origin chore/time-program-measurements
rtk gh pr create --title "chore: time program measurements (phase 0)" --body "Phase 0 of docs/superpowers/specs/2026-11-27-time-program-editing-design.md: two owner-run measurement scripts and their recorded results. No change under custom_components/."
```

- [ ] **Step 6: When the outcome is "continue",** the next step is a new plan for the product work, written with superpowers-extended-cc:writing-plans from the updated spec.

```json:metadata
{"files": ["docs/phase2-measurements.md", "docs/time-programs.md", "docs/superpowers/specs/2026-11-27-time-program-editing-design.md"], "verifyCommand": "rtk grep -n \"Time program test write\" docs/phase2-measurements.md && scripts/check-fixtures.sh", "acceptanceCriteria": ["docs/phase2-measurements.md has a 'Time program test write' section with the four report lines and the two EEPROM writes named", "docs/time-programs.md section 6 answers questions 1, 2 and 5 with the measured result and date", "the spec states slot count, empty slot form, minute values and end-of-day form as measured", "a non-identical read-back is named in the spec's codec section", "the final message states continue or stop"], "modelTier": "frontier"}
```
