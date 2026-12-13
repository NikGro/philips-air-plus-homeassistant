# v1.2.2 beta 5: controls confirmed on a device, target humidity in steps of 10

Pre-release for testing, follow-up to issue #24.

## What the tester's log confirmed (AC3420/10, beta 4)

All three controls worked from Home Assistant and the device reported the new value right away: target humidity (`D03128`), light mode (`D03135` 0/1/2) and key beep (`D03130` 0/100). No errors in the log. The app writes the same registers (target humidity 60 / 50, light mode, beep).

## Changed

- **Target humidity in steps of 10 (30 to 80 %)**, like the app. The device also accepted 35, 55 and 65, but the app only shows multiples of 10 and kept showing 50 after 35 was set. Other values are rejected.
- The controls are **enabled by default** now and no longer called experimental. Names: "... setting" (en), "(Einstellung)" (de), "(réglage)" (fr).

## Observed, not implemented

- Mood light colour: the app writes `D03104` and `D03105` together (101, 115, 123, 0) and `D03137` = 1 with light mode 2. Their meaning is unconfirmed.
- The humidifier activity register `D0311F` still flips about once a minute; meaning unconfirmed. Beep changes show up in the app after a delay; the device reports them immediately.
