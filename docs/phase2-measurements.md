# Phase 2 – Measurements against the real installation (read-only)

Installation: Wolf CHA heat pump, Link home (firmware 4.40), owner account. Writes stay disabled.

## 2026-10-25 – Fixture recording (`scripts/record_fixtures.py`)

| Check | Result |
|---|---|
| Login flow (OIDC + PKCE via `/idsrv/connect/authorize`) | works, 1 login for the whole run |
| Systems on the account | 1, own system |
| `AccessLevel` | 4 ("Fachmann schreiben"), present in `GetSystemList` and `GetSystemStateList` next to `GatewayState` |
| Parameter description | 288 parameters; identical model (platform, writability, bundle, device, label) to the wolf-comm heat-pump example used as test fixture |
| Devices | Heizgerät, Bedienmodul BM-2 0, Mischermodul MM1, ISM (BM-2 and MM1 are installed) |
| User-level values (bundle 1000, `GuiIdChanged: true`) | 57 requested, 57 returned, all `State 1` |
| Value without `Value` field | "Raumtemperatur" (36000000001), presumably no room sensor connected; entity shows unknown |
| Values missing in the description but returned by the poll | 3 (mixer pump, mixer motor, compressor frequency) |

Redaction finding: `GetSystemList` returns `GatewayUsername`, which equals the Link home serial number on the device label. The recording script now redacts it. Other free-text fields contain only Wolf's standard texts.

## 2026-10-25 – Review of the running v0.1.0 (recorder, read-only)

| Check | Result |
|---|---|
| "Verdichterfrequenz", "MKP Mischerkreispumpe", "Mischermotor MM" | not permanently `unknown`: `unknown` at setup (no value in the description), first values at the first poll 2 min later (`0.0`, `1`, `0`). Fixed by a poll right after setup (ADR-Model-008) |
| "Raumtemperatur" | `unknown`, no value from the portal (no room sensor) |
| Verbrauch, JAZ, TAZ, MAZ | `0.0`; no S0 meter connected. No visibility condition in the description, WP110 shows 1000 regardless |
| ValueId prefix vs. device | unanimous for 4, 19, 22, 27, 36; no evidence for 35 (DHW). See ADR-Model-009 |

## 2026-10-26 – Availability before and after 0.2.1 (recorder, read-only)

Source: the recorder database of the owner's Home Assistant, transitions of `sensor.*_warmwassertemperatur` to and from `unavailable`, read with a read-only SQLite query. The integration does not log logins, so the outages are the measurable trace of a failed hourly token renewal. Times in CET.

| Up since | Down at | Up for | Note |
|---|---|---|---|
| 25.10. 19:04 | 19:31 | 27 min | discovery 16: "login page without form" |
| 25.10. 21:50 | 22:07 | 17 min | restarts and re-setups during the review remediation |
| 25.10. 22:12 | 22:38 | 26 min | |
| 25.10. 22:42 | 22:52 | 10 min | |
| 26.10. 08:52 | 10:32 | 100 min | hourly retry succeeded, discovery 16 |
| 26.10. 12:13 | none until 27.10. 11:12 | 23 h | `.storage/wolf_smartset.login_backoff` emptied at 12:13 by the successful login; the 0.3.0 and 0.4.0 updates and two entity-enable reloads (2 s each) left no gap |

Result: before 0.2.1 the integration lost the portal 17 to 100 minutes after each login; since 12:13 it survived 23 hourly token renewals. That matches the hypothesis of discovery 16 (a still valid IdentityServer session answers `/connect/authorize` with the code instead of the form). Closed 27.10.: a full day without an outage.

## 2026-10-27 – Expert-level values without an expert session (recorder, read-only)

Setup: Sparfaktor, Sockeltemperatur and Vorlauftemperatur Heizkurve (bundle 6300, Bedienmodul BM-2) were enabled on 26.10. 18:50 CET. They are settings and cannot show a freeze (unchanged and frozen look the same), so "Außentemperatur (Einstellungen und Anzeigen)" from the same bundle was enabled at 22:31 CET and compared with the user-level "Außentemperatur" of the Heizgerät (bundle 1000). Recorder rows per hour, times UTC.

| Hour (UTC) | User copy (bundle 1000): changes, last value | Expert copy (bundle 6300): changes, last value |
|---|---|---|
| 26.10. 21 | 7, 10.8 | 5, 10.3 (enabled 21:31) |
| 26.10. 22 | 1, 11.0 | 2, 10.5 (0.4.0 update, entry reload 21:41) |
| 26.10. 23 to 27.10. 02 | 2 to 8 per hour, 11.2 to 11.8 | 0 |
| 27.10. 03 | 5, 11.7 | 1, 11.4 |
| 27.10. 04 to 10 | 2 to 7 per hour, 11.5 to 13.8 | 0 |

Result: the expert bundle delivers fresh values when it is activated (`GuiIdChanged: true` on the first read after setup, reload or the daily description refresh) and then freezes; the single refresh at 03 UTC is unexplained. Bundle 1000 updates on every poll. The settings (Sparfaktor 0.5, Sockeltemperatur 29.0, Vorlauftemperatur Heizkurve 40.0) look the same either way. This confirms wolflink-write and ioBroker #242 (discovery 3.4). The two copies differ by about 0.5 K (BM-2 value versus Heizgerät value), which is not an integration issue.

Consequences: expert entities show a daily snapshot, documented in the README. An applied expert write read back through a frozen bundle would be reported as `confirmed: false` (README: expert writes unproven). Decided 2026-10-27: the snapshot semantics stay. Periodic re-activation (`GuiIdChanged: true` on every expert poll) or `IsSubBundle: true` gets a one-day test only if expert writes are ever wanted.

## 2026-11-04/05 – User-level values frozen after restarts (recorder, read-only)

Symptom: Warmwassertemperatur "dropped" from 58.2 to 25.5 °C. HA had restarted at 15:49; every Wolf entity kept the values of the activating read for 70 minutes while polls succeeded (`success: True`, debug log) and stayed available. Same 70-minute freeze after 9 restarts between 26.10. and 04.11., not after every restart.

Closing the portal session on HA stop (`CloseSystem`) did not help: the next restart froze again right after the second read. With `GuiIdChanged: true` on every read, the restarts at 04.11. 19:44 and 05.11. 06:19 updated every poll, no gap over 10 minutes and no throttling warning in 15 hours. The expert copy of Außentemperatur (bundle 6300) now updates as often as the user-level copy (94 vs. 93 changes), so the snapshot semantics of 27.10. no longer apply.

## 2026-11-20 – Electricity estimate and COP without an S0 meter (recorder, read-only)

Without an S0 electricity meter the portal reports Verbrauch, JAZ, TAZ and MAZ as 0 (issue #23). The live power sensor carries real values. Window 2026-11-06 to 2026-11-20, 335 hourly statistics rows, poll interval 120 s.

| Entity (translation key) | Observation |
|---|---|
| `power_consumption_wp_ehz` | 0.0 to 3.0 kW in 0.1 kW steps, mean 0.546 kW, about 183 kWh |
| `current_secondary_power` | -15.1 to 15.0 kW (negative during defrost), mean 3.44 kW, about 1153 kWh |
| `energy_amount_htg` | 29044 to 29898 kWh (+854) |
| `energy_amount_dhw` | 11380 to 11520 kWh (+140) |
| `heat_generated_current_year` | +995 kWh |

- **COP:** 994 kWh heat (Wolf's counters, HTG + DHW) / 183 kWh electricity (integrated `power_consumption_wp_ehz`) = about 5.4.
- **Accuracy:** integrating the thermal power the same way gives 1153 kWh against 994 kWh on Wolf's own counter, 16 % too high. An integrated power sensor is therefore an estimate of ±15 to 20 %.

## 2026-11-27 – Time program day values (read-only, `scripts/record_fixtures.py --time-programs`)

One login, system list, description, then one `GetParameterValues` call on bundle 1000 (`IsSubBundle: false`, `GuiIdChanged: true`) with the 42 day ValueIds (`ControlType 14`). Nothing written. The script prints states, counts and shapes (every digit replaced by `9`), never a switching time. Design: `docs/superpowers/specs/2026-11-27-time-program-editing-design.md`, measurement M1.

| Check | Result |
|---|---|
| Time programs in the description | 2: "Mischerkreis 1" (active program 1), "Warmwasser" (active program 2), three programs of seven days each |
| Day values embedded in the description | 7 of 42 carry a `Value` (`ValueState` 1: 7, 0: 35) |
| Day values returned by the read | 42 of 42 entries returned |
| `State` of the returned entries | 1: 7, 0: 35. In the portal's `EnParamState`, 0 is `ReadPending` (`docs/discovery.md`, section 4.2): the value has been requested from the gateway and has not arrived yet |
| Which days have `State 1` | all seven days of "Mischerkreis 1" program 1; every other program (heating 2 and 3, DHW 1 to 3) has `State 0` on all days |
| Shapes | `<none>`: 35, `99:99-99:99;99:99-99:99;99:99-99:99;99:99-99:99;99:99-99:99`: 7 |
| Well-formed values | 7 of 42 (all that carry a value) |
| Slot count | 5 on all 7 |
| Minute values | only `00` |
| Empty slot form | `00:00-00:00`, no other zero-length slots, empty slots only at the end |
| Windows ascending | yes |
| End-of-day forms (`00:00`, `23:59`, `24:00` as end of a window) | none in these seven days |
| Logins | 1 |

Result: the format is the reported one (five `HH:MM-HH:MM` slots joined by `;`, unused slots `00:00-00:00`). Bundle 1000 accepts the day ValueIds, but a single read returned a value for one program only. It is not the active program in general: the active DHW program came back with `State 0`. The description carries the same seven values, so the portal already had them before this read. Open: whether the other 35 values arrive on a later read of bundle 1000 (the portal fetches lazily after the first request) or only through the portal's dialog read (sub bundle 400, `IsSubBundle: true`).

Second run about ten minutes later (new login, same single read): identical in every line, 7 of 42 with `State 1`. Waiting between sessions does not resolve the pending values.

Third run, after the owner opened the time program dialog of "Warmwasser" program 2 in the Wolf app (viewed, nothing changed) and with the script repeating the read in one login (three identical reads, 60 s apart):

| Check | Result |
|---|---|
| Day values embedded in the description | 14 of 42 (`ValueState` 1: 14, 0: 28) |
| Read 1 | `State` 1: 14, 0: 28. New with `State 1`: all seven days of "Warmwasser" program 2; "Mischerkreis 1" program 1 as before |
| Read 2 (after 60 s) and read 3 (after 120 s) | identical to read 1; no pending value arrived |
| Programs of the same circuit that were not opened ("Warmwasser" 1 and 3) | still `State 0` |
| Format of the 14 values | five slots each, empty slot `00:00-00:00` only at the end, windows ascending |
| Minute values | `00`, `30`, `45`: the granularity is 15 minutes or finer |
| End-of-day forms | none in these 14 days |
| Logins | 1 |

Findings:

1. The portal delivers the day values of a program only after its dialog has been opened (the portal's sub bundle read, `SubBundleId 400`). After that they stay readable through bundle 1000, across sessions: "Mischerkreis 1" program 1 was readable in all three runs without being opened today.
2. The dialog read is per program: opening program 2 did not deliver programs 1 and 3 of the same circuit.
3. A read of bundle 1000 does not trigger the fetch, neither once nor repeated in the same session.
4. Open: whether a value that became readable this way follows later changes (a write, an edit on the BM-2) or stays a snapshot, as the expert bundle does (section 2026-10-27).

Outcome: not readable through bundle 1000 alone; readable through bundle 1000 only for programs whose dialog was opened before.

## Next measurements (HA test run)

- Logins per day: not logged; only the diagnostics (`login_count`, `last_login`) have them. Availability from the recorder is the proxy (section above).
- Throttling: backoff steps and repair issues over 24 h at the default 120 s interval.
- Expert values: measured, see the section above. `GuiIdChanged: true` on every poll keeps the bundle fresh (section 2026-11-04/05). Still open: whether a write to an expert parameter is confirmed.
- Parallel operation is not part of the test: core `wolflink` is disabled before the first start (ADR-Integration-000).
