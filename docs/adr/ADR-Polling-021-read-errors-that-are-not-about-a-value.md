# ADR-Polling-021: Read errors that are not about a value

## Status

Accepted. Amends the "Unreadable parameters" bullet of [ADR-Polling-003](ADR-Polling-003-polling-strategy.md).

## Date

2026-12-04

## Context

ADR-Polling-003 retries a bundle that fails with `internal msg: ReadParameterValues error` one value at a time, remembers the values that fail and skips them from then on. It treats every such error as the fault of single values. A project audit on 2026-12-04 reproduced against the test portal what happens when the error is about the gateway or the portal instead:

- One poll in which the whole bundle fails sent 48 requests (the bundle, then each of its 47 values) and marked all 47 values unreadable.
- Every later poll succeeded without requesting a value. The entities stayed available with the values of the last good poll, until the entry was reloaded or Home Assistant restarted.

The portal does send this error for whole bundles: Home Assistant issue #44453 reports it, with `ErrorCode 4`, after a nightly reconnect of the gateway (`docs/discovery-appendix-community.md`). Frozen values that look healthy are the failure this integration has had before (`docs/phase2-measurements.md`, 2026-11-04/05).

ADR-Polling-003 also says the description is reloaded "after a read error that hints at changed IDs" and that unreadable values are skipped "until the next description reload". Neither was built: the description is reloaded at setup and once per day, and the skipped values are kept until the entry is reloaded.

## Decision

1. A value that the last successful poll read is never remembered as unreadable. When it fails alone, the error is taken to be about the gateway or the portal, and the poll fails.
2. Values that fail alone are remembered only when the same poll received at least one value. A poll in which no request returns a value remembers nothing and backs off, as a poll with only empty answers already does.
3. When a bundle is retried value by value, the values the last successful poll read go first. During gateway or portal trouble the poll therefore ends after one extra request.
4. The daily description reload forgets which values were read. A value that really stopped being readable fails the polls until then, and is isolated and skipped by the first poll after it.

Unchanged from ADR-Polling-003: a value that has never been read and fails alone is remembered and skipped until the entry is reloaded, with one warning in the log. No description reload is triggered by a read error.

## Rationale

A value that was readable two minutes ago and now fails is far more likely to show trouble between portal and gateway than a change of that one value. Failing the poll makes the entities unavailable, which is visible and ends with the trouble. Skipping the value hides the trouble and does not end.

Point 2 covers the first poll after a start, when nothing has been read yet and point 1 cannot apply.

### Alternatives Considered

**Forget the unreadable values at the daily description reload**

- Pro: this is what ADR-Polling-003 says, and wrongly remembered values would recover within a day.
- Con: an installation with one value that is really unreadable would repeat the one-by-one retry of its bundle every day. Since point 1, a value is only remembered when it was never read, so little is left to recover.

**Bisect the bundle instead of reading value by value**

- Pro: about 12 requests instead of 48 to find one unreadable value among 47.
- Con: when every value fails, bisecting sends about twice as many requests. Points 1 and 3 already cut the common case to one extra request; the one-by-one retry is left for the first poll after a start.

## Consequences

- During gateway or portal trouble that shows as read errors, the entities are unavailable instead of frozen, and a poll sends two value requests per bundle instead of one per value.
- A value that stops being readable while Home Assistant runs makes every entity of the system unavailable for up to a day (until the daily description reload) or until the entry is reloaded. Before, that value was skipped at once.
- The first poll after a start still reads value by value when a bundle fails. If only some bundles fail in that poll, their values are remembered as before.

## Related Decisions

- [ADR-Polling-003: Polling strategy](ADR-Polling-003-polling-strategy.md) — amended
