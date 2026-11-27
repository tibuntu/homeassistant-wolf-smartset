# Time program editing from Home Assistant: design

Date: 2026-11-27. Input for the implementation plan. Background analysis: [`docs/time-programs.md`](../../time-programs.md).

## Intent

The owner wants to control every device in the house from Home Assistant and stop using vendor apps. The Wolf SmartSet app is still needed for one thing the integration cannot do: viewing and editing the weekly time programs of the heating circuit and of domestic hot water. This project closes that gap.

It reopens a settled decision. On 2026-10-27 the owner decided against editing time programs from Home Assistant (`docs/backlog/README.md`, rule 7). The owner reopened it on 2026-11-27. The other half of that decision stands: the controller executes its own weekly program, Home Assistant only edits it.

## Goals

- See each weekly program (all three per circuit) in Home Assistant.
- Edit the switching windows of any day of any program from the Home Assistant UI, without YAML.
- Apply one set of windows to several days at once (weekdays, weekend).
- Every write goes through the existing write pipeline: dry run, no-op suppression, rate limit, one write at a time, history, read-back confirmation.
- Works for every time program the description contains, found by structure, so circulation or ventilation programs on other systems are covered without code for them.

## Non-goals

- Party and holiday mode (`ControlType 24` with dates and times). Separate follow-up project; it needs a multi-value write.
- Syncing with Home Assistant `schedule` helpers.
- A custom dashboard card. The action below is the interface such a card would call.
- A per-call `dry_run` field on the action. The config entry option covers it.
- Writing several values in one `WriteParameterValues` request.
- Setting the controller clock ("Uhrzeit/Datum BM2").

## Anti-goals

The project has failed, even if it works, when any of these happen:

- Home Assistant does the switching itself, so heating depends on Home Assistant or the cloud being up.
- A malformed or partly written day string reaches the controller.
- A day the user did not change is written (every write lands in the EEPROM).
- Switching times leave the installation: in fixtures, diagnostics or log lines, which get committed or pasted into issues. They are presence patterns; `redact.py` already blanks `ControlType 14` values in recorded responses. State inside the owner's Home Assistant (sensor attributes, the write-result event, the recorder) is not a leak.
- A request goes to a bundle or endpoint the owner has not approved (`docs/backlog/README.md`, rule 3: an invalid BundleId has locked an account by IP).

## Constraints

- All eight rules in `docs/backlog/README.md` apply. Rule 7 is edited by this project (see Documentation).
- `api/` and `model.py` stay free of Home Assistant imports.
- Translation keys change only by addition (ADR-Model-016).
- Merge gate as today: ruff, mypy, bandit, pytest with 95 % branch coverage, hassfest, HACS. Tests run offline against fixtures.
- No new runtime dependencies.
- Conventional Commits; the user-visible change is a `feat:` so release-please cuts a minor release.

## What is known and what is not

Verified in `tests/fixtures/real/description_0.json` (CHA heat pump with BM-2):

- Two selectors (`ControlType 13`, `SubBundleId 400`), one in tab "Heizung" and one in tab "Warmwasser", both tabs with `BundleId 1000`, user level.
- Each selector has three child containers (`ControlType 19`, `ValueId 0`), each with seven children (`ControlType 14`, `Unit "Uhr"`, `IsReadOnly false`, names "Mo" to "So", own `ValueId` equal to `ParameterId`, `SubBundleId 0`). 42 day parameters in total.
- The day values are **not** in the fixture: the recorder blanks them, and `values_0.json` never requested them.

Reported only (community sources, `docs/discovery.md` section 4.3), never measured on this system:

- A day value is one string of five `HH:MM-HH:MM` slots joined by `;`, unused slots `00:00-00:00`.
- ioBroker users have written time programs since 2021.

Unknown: whether day values read through bundle 1000, the minute granularity, how "until midnight" is written, whether a write of one day leaves the others alone, how long the read-back takes.

## Phase 0: measurements (gate before any product code)

Nothing below this section is built until M1 and M3 are recorded in `docs/phase2-measurements.md`. Each real-cloud step is the owner's, run in the owner's terminal.

**M1, read-only.** `scripts/record_fixtures.py` gets a `--time-programs` mode in the style of `--faults`: login, system list, description, then one `GetParameterValues` call on bundle 1000 (`IsSubBundle: false`) with the 42 day ValueIds. Since 2026-11-27 it repeats that call up to three times, 60 s apart, in the same login while values are still pending: the first two runs returned 35 of 42 values with `State 0` (`ReadPending`). It writes no schedule to disk. It prints, per day value, only: `State`, slot count, whether every slot matches `HH:MM-HH:MM`, and the set of minute values used across all days. It also prints whether the live description carries day values (`ValueState`). The owner pastes that summary into the measurements file.

**M2, read-only, only if M1 returns no usable values and the owner approves it in chat.** The same read as the portal does it for the open dialog: `BundleId 400`, `IsSubBundle: true`, followed by `DeactivatePushBundle`. This is a new BundleId for the integration.

**M3, one real write, only with the owner's explicit go in chat.** A second script, `scripts/measure_time_program_write.py` (its own file, so `record_fixtures.py` stays read-only as its docstring promises), calls `WolfClient.write_value` directly (`WriteParameterValues`, one value, the request the integration already sends). No product code changes for it, so `WriteManager` is not involved; the two writes below are the whole EEPROM cost.

- The owner picks circuit, program and day on the command line; the script refuses the active program.
- It reads the program's seven days, shows the chosen day's current string in the terminal only, and asks for a typed confirmation before each write.
- It adds one window to that day in place of the first empty slot, reads all seven days back every 60 s (the integration's minimum poll interval) for up to 10 minutes, then writes the old string back and reads again. The old string is held in memory and shown in the terminal, so the owner can restore it by hand if the script dies.
- It prints no schedule to a file. It reports: whether only that day changed, whether the read-back is byte-identical to the string sent (and if not, how it differs in shape: padding, order, end-of-day value), and after how many seconds the read-back showed the change.
- It does not test a string with fewer slots than the controller returned. The codec always pads to the measured slot count, so that answer is not needed and a third write is not worth it.

What the outcomes change:

| Outcome | Effect on this design |
|---|---|
| M1 reads all days with `State` OK | Design as written. |
| Only M2 works | Day values are read on demand through the sub bundle (editor open, after a write, and at most once per description refresh for the sensors) instead of with every poll. New ADR for the sub-bundle read. |
| Neither read works, or M3 is not applied | Stop. Record the result, keep rule 7 as it was. |
| Format differs from the reported one | The codec follows the measured format; this document is corrected before the plan is written. |

Tests use invented day values in the measured format. They live in the test code or in a fixture outside `tests/fixtures/real/`; that directory, `redact.py` and `scripts/check-fixtures.sh` (which fails on any day string under `real/`) stay as they are.

## Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| **1. Editor in the integration's Configure dialog, on top of a `set_time_program` action** | Native form, no frontend code. Not on a dashboard; viewing through sensors. | **Chosen by the owner on 2026-11-27**, on the recommendation that it retires the app with the least code and leaves the action as the interface for a later card. |
| 2. Sync from Home Assistant `schedule` helpers | Native visual week editor. Six helpers the user creates and links by hand, two sources of truth (BM-2 or app edits against the helper), more than five blocks per day must be rejected. | Rejected. |
| 3. Custom dashboard card | Best editing experience. A separate JavaScript project with its own repository and releases. | Not now; possible later on the same action. |

Dropped earlier: 42 `text` entities (cryptic, a typo breaks a day), about 420 `time` entities, Home Assistant switching the heating itself.

## Design

### Model

`parse_description` keeps the tree it flattens today. `Description` gains `time_programs`: one entry per `ControlType 13` selector with its selector ParameterId, its circuit label (the selector's cleaned `Group`, for example "Mischerkreis 1", "Warmwasser"), and per selectable program the seven day ParameterIds in order Monday to Sunday.

- Programs map to the selector's list items by position: first container is the first list item.
- A container without exactly seven `ControlType 14` children is skipped with a warning; the rest of the description is unaffected.
- Day parameters stay without an entity of their own. They become writable only through the time-program path below, never through the generic entity path, and only when `IsReadOnly` is false on a user-level tab, as for every other parameter.
- A changed time-program structure reloads the config entry like any other description change.

### Slot codec

Pure functions without Home Assistant imports: parse a day string into a list of `(start, end)` windows, and format a list back into the controller's string.

- At most five windows. Each has start before end. Windows are sorted and do not overlap.
- Formatting pads to the measured slot count with the measured empty slot.
- Minute granularity and the end-of-day value are constants set from M1, named so they can be corrected later.
- A day string that does not parse is never rewritten from a partial reading: the sensor shows it as unknown and the editor refuses that day with an error that names it.
- Two day strings are equal when their parsed windows are equal. The no-op check and the read-back confirmation use that comparison for day parameters, so a controller that pads or reorders the string does not make a write look failed.

### Reading and viewing

One `sensor` per program, six on the owner's system, enabled by default, on the same device as the selector.

- State: today's windows as text, for example `05:00–07:00, 16:00–22:00`, or `off` for a day without windows. It follows Home Assistant's local date.
- Attributes: `monday` to `sunday`, each a list of `HH:MM-HH:MM` strings, and `active` (whether the selector currently points at this program).
- Names follow the selector: "Time program 1 heating" / "Zeitprogramm 1 (Heizung)". Unique IDs derive from the selector ParameterId and the program's list value.
- Enabled sensors add their seven day values to the normal poll of bundle 1000. That is more ValueIds in a request that is sent anyway, not more requests.
- Day values of a pending write are polled until the write is confirmed or corrected, whether or not a sensor is enabled. Without that the confirmation in `async_check_pending` never fires.

### Writing

A day is written as one value through `WriteManager`, so the order stays: writable check, validation, then under the lock no-op check, dry run, rate limit, API call, optimistic state, history, confirmation by read-back.

- Validation for a day value is the codec: the target must be exactly what the codec formats.
- Every edit starts with one fresh read of the program's seven day values: one extra `GetParameterValues` call on bundle 1000, outside the poll, whether or not a sensor is enabled. It updates the coordinator's data, so the no-op check and undo always have a current old value. If that read fails or a day comes back without a value, nothing is written. The editor does this read when it shows the week, the action when it is called.
- A request for several days is checked as a whole first: every day parses today, every target validates, and the remaining rate-limit budget covers the days that actually change. If not, nothing is written. Unchanged days are skipped and recorded as unchanged.
- Days are then written one after another. An API error stops the run; the error names the days already written and the days not written.
- The rate limit counts each written day. A full week of one program is seven writes against a default of 20 per hour.
- Undo keeps working per record, so it reverts one day at a time.
- History records keep old and new day strings (undo needs them). Diagnostics replace both with a placeholder for day parameters. Every log line in `write.py` that prints a value (dry run, write, not applied) names the day and program for day parameters, not the windows.
- The write-result event keeps `old` and `new` for day parameters like for every other write. It stays inside Home Assistant, as the sensor attributes do.

### Action

`wolf_smartset.set_time_program`, the integration's first action, registered in `async_setup`.

| Field | Meaning |
|---|---|
| `entity_id` | The time program `select` of the circuit. It identifies system and circuit without raw IDs. |
| `program` | A list value of that select ("1", "2", "3"). |
| `days` | One or more of `monday` … `sunday`. |
| `slots` | Zero to five objects with `start` and `end`. Zero means off all day. |

It returns a response with one entry per day and its result (`ok`, `unchanged`, `dry_run`). With the config entry's dry run on, nothing is sent and every changed day reports `dry_run`.

### Editor

The integration's Configure dialog opens with a menu: "Settings" (today's form, unchanged) and "Edit time program". Saving a time program must not change the options or reload the config entry.

1. **Choose.** System (only when the entry has several), circuit, program. The active program is preselected.
2. **Week.** The dialog reads the program's seven days fresh and shows them, then asks which days to edit.
   ```text
   Heating, program 1 (active)
   Mo  05:00–07:00, 16:00–22:00
   Di  05:00–07:00, 16:00–22:00
   …
   Sa  07:00–23:00
   So  07:00–23:00

   Days to edit  [☑Mo ☑Di ☑Mi ☑Do ☑Fr ☐Sa ☐So]
   ```
3. **Windows.** Five start/end pairs, prefilled from the first selected day; a pair can be left empty. This is also how a day is copied: select several days and submit the prefilled values. Validation errors appear on the form. With dry run on, the form says so before submitting.
   ```text
   Slot 1  [05:00] – [07:00]
   Slot 2  [16:00] – [22:00]
   Slot 3  [     ] – [     ]
   …
   ```
4. **Result.** What was written, unchanged or refused, then a menu: "Edit more days" (back to step 2) or "Finish".

The editor calls the same function as the action. English and German texts for every step, field and error.

### Documentation

- A new ADR (next free number, `ADR-Writes-021`) for time program editing: the reopened decision, the action, why days are written one value at a time. It replaces one sentence of ADR-Writes-013, "Services. None.": the integration now has exactly one action, for a change that is not a single entity, with an entity as its target and no raw IDs. The dry run stays an option for every write path, as in ADR-Writes-013. Existing ADRs are superseded, not edited.
- `docs/backlog/README.md` rule 7: drop "no editing of weekly time programs from Home Assistant", keep the rest.
- `docs/time-programs.md`: status and recommendation updated, open questions 1, 2 and 5 answered from Phase 0.
- `README.md`: the new sensors and the action in the entity and writing sections; the automation advice (controller program is the baseline) stays.
- `docs/phase2-measurements.md`: M1 to M3.

## Order of work

One pull request each, in this order: Phase 0 script mode and measurements; model and codec; sensors and polling; write path and action; editor; documentation that is not already part of an earlier step. The first real edit on the owner's system after the release is the owner's step.

## Calls made by the designer, not by the owner

The owner chose the approach. Everything below is a proposal the owner can overrule when reading this document.

1. Sensors are enabled by default, with today's windows as state and the week in attributes.
2. The action targets the time program `select` entity and has no per-call `dry_run`.
3. Days are written one value per request; a multi-day request is all-or-nothing on validation and rate-limit budget, not on API errors.
4. Diagnostics and log lines hide day strings; the local history, the write-result event and the sensor attributes keep them.
5. The editor lives behind a menu in the Configure dialog and copies days through prefill instead of a separate copy function.
6. Phase 0 is a hard gate, and a failed measurement ends the project instead of falling back to another approach.
7. The test write (M3) runs from a script that calls the client directly, outside the write pipeline: two EEPROM writes, each behind a typed confirmation.
8. Every edit costs one extra read request outside the poll, so the old value is never stale or missing.
9. The action reverses "Services. None." in ADR-Writes-013; the new ADR records that.

## Left to the builder

- How day parameters are marked writable for the time-program path (`WRITABLE_CONTROL_TYPES`, a flag, or a separate check).
- Where the codec lives (`model.py` or a new module) and the exact names.
- How enabled sensors and pending writes register their day values for polling.
- How an empty slot is entered in the form (cleared field or equal start and end), given what Home Assistant's time selector allows.
- How the Configure dialog avoids a reload on save with `OptionsFlowWithReload`.
- Test layout, within the 95 % branch coverage gate.
