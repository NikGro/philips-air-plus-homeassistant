# v1.2.2 beta 1: raw water registers for AC3420 / AC3421

Pre-release for testing, follow-up to issue #24.

## What the diagnostics showed

@mitri111 sent two diagnostics files of the same AC3420/10, one while the app showed the refill message and
one without it. Apart from normal noise (PM2.5, allergen index, 24.9 vs 25.0 \u00b0C) only two registers differ:

| Register | with refill message | without |
| --- | --- | --- |
| `D0310A` | 2 | 16 |
| `D03240` | -16128 (0xC100) | 0 |

Two snapshots cannot tell which register means "tank empty", so nothing is guessed.

## Added

- **Two diagnostic sensors on AC3420 and AC3421 only:** "Water status A (D0310A, unconfirmed)" and "Water status B
  (D03240, unconfirmed)". They show the raw numbers. Other models are not affected.
- Tests with both captures as fixtures; en/de/fr entity names.

## What we need from testers

1. Install this pre-release (HACS: Redownload, Show beta versions), restart Home Assistant.
2. Note the two sensors (device page, Diagnostic) while the tank has water, while the refill message is shown, and
   right after refilling. Post the three value pairs in issue #24.

With that, a proper "Refill water" binary sensor can follow. There is no percentage level: the app does not show one.

## Thanks

- **@mitri111** for the two diagnostics files, the screenshots and the app PDF.
