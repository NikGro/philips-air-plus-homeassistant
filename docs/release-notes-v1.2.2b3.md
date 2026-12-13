# v1.2.2 beta 3: confirmed entities for AC3420 / AC3421

Pre-release for testing, follow-up to issue #24. Replaces the alpha (v1.2.3-alpha.1) for normal use.

## What changed

Based on the diagnostics and activity logs @mitri111 recorded on two AC3420/10 while operating the Air+ app:

- **Target humidity** (`D03128`), **humidifier wick** lifetime, remaining hours and remaining % (`D05212`, `D05213`): confirmed.
- **Key beep** (`D03130`): on (100) / off (0). Earlier guessed as display brightness; the app change showed it is the beep setting.
- **Light mode** (`D03135`): off / air quality / mood light (0 / 1 / 2). Earlier guessed as child lock.
- **Humidifier activity (unconfirmed)** (`D0311F`): flips between 0 and 1 about every minute, also above the target humidity. Not a mode; the exact meaning is open.
- **Removed:** the ambient-temperature guess `D0313B` (always 20; the real temperature is the existing temperature sensor) and the two raw water-status sensors from beta 1 (replaced by the Water tank sensor). Entities left over from beta 1 show "unavailable" and can be deleted in Home Assistant.
- Tank state (beta 2) is unchanged and confirmed.

All new entities are read-only. Beep and light mode are shown as states for now.

## Still open (see issue #24)

- Controls (target humidity, beep, light mode) are not implemented: writing needs a verified command.
- Meaning of `D0311F`; AC3421/13 untested.
