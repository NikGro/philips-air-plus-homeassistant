# v1.2.2 beta 2: water tank state for AC3420 / AC3421

Pre-release for testing, follow-up to issue #24.

## What the data shows

@mitri111 sent diagnostics of two AC3420/10 through controlled states (one unit: running with water, tray
removed, empty tray inserted, refilled; the other: off, then on). The raw files confirm that only `D03240`
changes with the tank, and it behaves like a 16-bit signed bitmask:

| `D03240` | Unsigned | Observed state |
| --- | --- | --- |
| 0 | 0x0000 | tank in place, water available |
| -32768 | 0x8000 | tank removed |
| -16128 | 0xC100 | tank inserted but empty (the app shows the refill message) |

The empty value was seen on two different units. `D0310A` is 2 only while the tank is empty, so it adds nothing
and is no longer shown.

## Changed

- The two raw diagnostic sensors of beta 1 are replaced by one sensor **Water tank** (AC3420/AC3421 only) with the
  states `ok`, `tank_removed`, `empty` and `other` (any other bit pattern). The raw number is kept as the attribute
  `raw_value`, so unknown patterns are visible.
- en/de/fr translations and tests with the observed values.

## Not claimed

- No percentage level exists: the register only distinguishes these states.
- `tank_removed` comes from one unit. The AC3421/13 was not tested.
- The register comparison table in the issue was written by an AI assistant; this release uses only the values
  verified against the raw diagnostics files.

## What we need from testers

Install the pre-release (HACS: Redownload, Show beta versions) and report in issue #24 whether the sensor follows
the app: tank removed, empty, refilled. If it does, the stable release follows.

## Thanks

- **@mitri111** for the two diagnostics series, the screenshots and the register comparison.
