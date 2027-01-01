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

## 2026-12-22 to 2027-01-01 – Duration of 1x Warmwasser (recorder, read-only)

Setup: CHA with BM-2 and MM1, poll interval 120 s, DHW program on standby. Duration is the time the switch (`one_time_dhw_charge`) was on, so it includes the start delay and up to one poll interval. Only charges that no automation ended are counted.

| Charges | Duration |
|---|---|
| 12 of 14 | 62 to 64 min |
| 1 (26.12.) | 49 min, cause unknown |
| 1 (25.12.) | 57 min, cause unknown |

In all six of these charges from 28.12. to 01.01., `dhw_status` showed "1x Warmwasser" for 60 minutes (at poll resolution).

The controller does not extend the hour when the setpoint has not been reached (48 °C in all four charges):

| Charge | Tank at start | Tank at end |
|---|---|---|
| 28.12. 15:19 | 23 °C | 44.7 °C |
| 30.12. 08:47 | 21 °C | 42.5 °C |
| 31.12. 16:28 | 30.5 °C | 47.9 °C (peak) |
| 01.01. 12:01 | 26.5 °C | 45.3 °C |

Result: a charge normally lasts one hour, as Wolf's parameter text says (discovery 14), and ends whether or not the setpoint has been reached. The 16 minutes of discovery 15 are a real single measurement, taken during a large draw-off, but not typical.

Consequences for automations:

- Compare the tank with the setpoint minus a tolerance. On 31.12. the tank peaked at 47.9 °C with a setpoint of 48 °C, so a comparison with the exact setpoint would never have been true.
- Do not use the diverter valve as the end signal. On 01.01. it switched to "Heizen" for about 8 minutes in the middle of a charge while the switch stayed on.

## 2027-01-01 – First real run of the charge-to-target automation (recorder, read-only)

Setup: the owner's automation, whose logic the blueprint `dhw_charge_to_target` follows ([ADR-Integration-022](adr/ADR-Integration-022-dhw-charge-to-target-as-blueprint.md)). Setpoint 55 °C, tolerance 0.5 K, poll interval 120 s. A manual charge, written at 16:17:41, was turned off at 16:48:57; then the toggle was turned on. Because of this start the run is not part of the duration statistic above.

| Time | Event |
|---|---|
| 16:49:17 | The automation writes `one_time_dhw_charge` = 1, tank 48.1 °C |
| 16:51:09 | Poll: `dhw_status` "Standby" |
| 16:53:09 | Poll: `dhw_status` "1x Warmwasser" again |
| 16:55:09 | Write confirmed. The tank dips to 47.5 °C (16:57) before it rises |
| 17:21:09 | One poll delivers 54.7 °C, `one_time_dhw_charge` = 0 and the valve on "Heizen". Result `reached`, notification sent, toggle off |
| 17:27:09 | Tank peaks at 55.3 °C |

Result: start, waiting, reaching the target, notification and toggle reset work on the real system. Not covered by this run: restarting after a charge that ended below the target, adopting a running charge, `switch.turn_off` by the automation, manual cancel, a fault, and resuming after a Home Assistant restart.

Observation, not proven: the controller ended the charge itself 32 minutes after the automation's write, but about 60 minutes after `dhw_status` first showed the manual charge (16:21). A quick off and on may therefore not restart the controller's hour. The setpoint was also nearly reached, so this single run does not settle it.

Consequence for automations: the end of a charge and the target temperature can arrive in the same poll. Check the target before starting another charge.

## Next measurements (HA test run)

- Logins per day: not logged; only the diagnostics (`login_count`, `last_login`) have them. Availability from the recorder is the proxy (section above).
- Throttling: backoff steps and repair issues over 24 h at the default 120 s interval.
- Expert values: measured, see the section above. `GuiIdChanged: true` on every poll keeps the bundle fresh (section 2026-11-04/05). Still open: whether a write to an expert parameter is confirmed.
- Parallel operation is not part of the test: core `wolflink` is disabled before the first start (ADR-Integration-000).
