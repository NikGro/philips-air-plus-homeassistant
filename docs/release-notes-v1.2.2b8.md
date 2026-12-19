# v1.2.2 beta 8: target humidity dropdown and mood light colours for AC3420 / AC3421, 900 Series AC0950/10

Pre-release for testing, follow-up to issue #24 and PR #38.

## Changed (AC3420 / AC3421, issue #24)

- **Target humidity is now a dropdown** with the four values the device accepts: 40, 50, 60 and 70 %. It replaces the number field from beta 7.
  After updating, the old entity "Target humidity setting" (number) shows as unavailable; remove it from the device page. Automations that set the number need to use `select.select_option` instead.

## Added (AC3420 / AC3421, issue #24)

- **Mood light colour** dropdown: warm, dawn (Morgenrot), cool, airy (Luftig). Selecting a colour switches the light to mood light and sets the colour in one write, exactly as the Philips app does (`D03135 = 2` with `D03137` = 1 to 4, taken from the beta 7 log). While the light is off or in air quality mode, the colour shows as unknown.

## Added (Philips 900 Series AC0950/10, PR #38 by @juanalcp)

- The AC0950/10 reports cloud type `Unicorn` and is now accepted by the Air+ cloud setup.
- Tested by the contributor on his own device: setup, connection and power on/off. Sensors and fan modes on this model are **not** verified yet.

## Not claimed

- The light hang from the beta 6 test did not occur in the beta 7 test, but in that log Home Assistant never wrote "air quality" while the brightness was "bright". It is not confirmed as fixed.
- Mood light colours are verified from the app log and screenshots of one AC3420, not yet from a write by Home Assistant.

## Thanks

@mitri111 for another detailed test with log and screenshots, which made the colour values clear, and @juanalcp for the AC0950/10 support tested on a real device.
