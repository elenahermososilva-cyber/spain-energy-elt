# 0003. Timestamps as exact instants, local day derived

Status: accepted (milestone M4)

## Context

REE publishes Europe/Madrid local time with its UTC offset, so two days a year have 23 and 25
hourly values (the repeated hour of October is `02:00+02:00` and `02:00+01:00`). Open-Meteo
returns UTC. The datasets must be joined by hour.

## Decision

- Staging stores every timestamp as `timestamptz`, an exact instant, parsed from the offset
  that came with the value.
- The local calendar day is a derived column (`local_date`), used for reporting only.
- Open-Meteo is always requested with `timezone=GMT`.
- A test checks that each day has the hours the calendar says it has.

## Alternatives considered

- **Local time without offset**: the repeated October hour would produce duplicate keys, and
  the missing March hour would go unnoticed.
- **Hour of the day as a join key**: it breaks on the same two days.

## Consequences

- Joins between sources are exact, also on DST days.
- Reports by local day need `at time zone 'Europe/Madrid'` (already in `local_date`).
- A "local hour" column is deliberately not provided: it is ambiguous in October.
