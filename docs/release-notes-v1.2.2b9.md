# v1.2.2 beta 9: fan mode and fan speed dropdowns, one light mode list for AC3420 / AC3421

Pre-release for testing, follow-up to issue #24 (beta 8 test).

## Added (AC3420 / AC3421)

- **Fan mode** dropdown: Auto+, sleep, medium, turbo.
- **Fan speed** dropdown: 1 to 5 (manual mode).
  Both write the purifier mode (`D0310C`) through the same path as the fan entity's presets. Values from the beta 8 log: Auto+ `0`, sleep `17`, medium `19`, turbo `18`, speed 1 to 5 = `1` to `5`. At speed 5 the device reports fan level 18, the same level as turbo; the mode value stays `5`.
  While a fan mode is active, the speed dropdown shows unknown, and the other way round, like the app.

## Changed (AC3420 / AC3421)

- **Light mode is one dropdown**, like "Leuchtmodi" in the app: off, air quality, and mood light warm / dawn / cool / airy. Choosing a colour switches to mood light and sets the colour in one write.
  The separate "Mood light colour" dropdown from beta 8 is gone; after updating it shows as unavailable, please remove it on the device page.

## Verified in the beta 8 log

- Mood light colours 1 to 4 written by Home Assistant were confirmed by the device.
- Home Assistant switched to "air quality" while the brightness was "bright": no hang. The beta 6 hang did not come back in two test sessions.

## Not claimed

- The fan dropdowns are checked against app writes in the log and offline tests, not yet as writes from Home Assistant on a device.

## Thanks

@mitri111 for the third detailed test in a row, with a log and screenshots of every fan and light setting.
