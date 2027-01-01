# ADR-Integration-022: Hot water charge to target temperature as a blueprint

## Status

Accepted

## Date

2027-01-01

## Context

"1x Warmwasser" (`22004200000`, the `one_time_dhw_charge` switch) heats the tank for about one hour. The controller then ends the charge, whether or not the setpoint has been reached: on the owner's system a tank at 21 °C was at 42.5 °C after the hour, with a setpoint of 48 °C. A cold tank therefore needs more than one charge.

The controller has no "charge until the target is reached" function. Getting there takes a loop outside the controller: start the charge, wait for its end, compare the tank with the setpoint, start again, and give up at some point. The question is where that loop lives.

## Decision

1. The loop is an automation blueprint, `blueprints/automation/wolf_smartset/dhw_charge_to_target.yaml`, with a German twin. The integration gets no entity, service or option for it.
2. The switch keeps mapping exactly one Wolf parameter: on writes 1, off writes 0, and its state is what the controller reports.
3. The user starts and stops a run with a toggle helper (`input_boolean`), whose state survives a Home Assistant restart.
4. The blueprint uses only the integration's public entities, so every write goes through the write pipeline ([ADR-Writes-013](ADR-Writes-013-write-pipeline-with-explicit-confirmation.md)).
5. The number of charges per run is limited (default 3, at most 5), because each start is a write to the controller's EEPROM.

## Rationale

The integration never writes on its own; writes come from the user, from automations and from the undo button. A loop inside the integration would break that rule and would need its own state, restart handling and settings. Home Assistant's automations already have all of this, with a trace for every run.

How often to retry, which tolerance to accept and whom to notify are household decisions. In a blueprint the user can change them, or take control of the automation, without a release of the integration.

### Alternatives Considered

**A second switch or a service "charge to target" in the integration**

- Pro: nothing to import, no helper to create.
- Con: an entity without a Wolf parameter behind it, and repeated writes that the user did not trigger one by one.

**Extend the "1x Warmwasser" switch so that it restarts the charge**

- Pro: no new entity.
- Con: the switch would no longer show what the controller does, and the plain one-hour charge would be gone.

**A `water_heater` entity with a target temperature**

- Con: parked for its own reasons ([backlog brief 14](../backlog/14-parked-water-heater-entity.md)), and it would need the same loop.

**Raise the setpoint or switch the DHW program instead**

- Con: changes the baseline that the controller's weekly program works with and has to be undone afterwards, also after a crash.

## Consequences

- The Marketplace and HACS install only the integration; users import the blueprint separately and do not get updates to it automatically.
- The run depends on Home Assistant. If it stops, the controller still ends the current charge after its hour; the run resumes at the next start and counts its charges from the beginning.
- Other automations that use the same switch or setpoint are not coordinated with the blueprint.

## Related Decisions

- [ADR-Model-011: Parameter model, entity mapping and naming (revision 3)](ADR-Model-011-parameter-model-entity-mapping-and-naming.md) — "1x Warmwasser" as a switch
- [ADR-Writes-013: Write pipeline with explicit confirmation](ADR-Writes-013-write-pipeline-with-explicit-confirmation.md) — dry run, rate limit
- [ADR-Polling-019: Periodic ReadFaultMessages read for fault entities](ADR-Polling-019-fault-messages-read.md) — the fault sensor and its 10-minute interval
