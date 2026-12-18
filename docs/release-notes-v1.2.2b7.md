# v1.2.2 beta 7: target humidity range for AC3420 / AC3421, first support for the Series 5000 humidifier (HU5710/00)

Pre-release for testing, follow-up to issues #24 and #36.

## Fixed (AC3420 / AC3421, issue #24)

- **Target humidity is limited to 40, 50, 60 and 70 %.** The beta 6 tester found that 30 and 80 are not accepted by the device: the value stays at 40 and the purifier runs on full power. 40 to 70 work in the app and in Home Assistant. Other values are rejected before they reach the device.

## Added (Philips Series 5000 humidifier HU5710/00, cloud type Stargazer, issue #36)

Based on the reporter's own device logs (normal, tank empty, tank removed, every mode, light and timer steps).

- **Model is recognised** when the Air+ cloud reports type `Stargazer` together with a `HU5710/` model. No other device is affected.
- **Fan modes:** Auto, Sleep, Medium and High (`65`). High is accepted for this model only. Low (`18`) is not offered because it has not been seen in a log yet.
- **Sensors:** humidity, temperature, fan level, target humidity, filter hours and percentages.
- **Water tank state** (ok / tank removed / empty) from `D03240`. On this model empty is `0xC100` (-16128) and removed is `0xC400` (-15360); the AC3420 uses `0x8000` for removed, so each model has its own table. Any other value shows as "other" with the raw value as attribute.

## Not claimed

- The Stargazer entry is only checked against the reporter's logs and offline tests, not on a device with this release.
- No controls beyond power and mode yet. The logs show target humidity (`D03128`, 50/60/70), light mode and mood colour (`D03135`, `D03137` 1 to 4), brightness (`D03104`/`D03105`), beep (`D03130` 1/0, different from the AC3420) and timer (`D03110`/`D03211`), but a write from Home Assistant has not been tried.
- The AC3420 light problem from the beta 6 test (air quality mode while brightness is "bright" hangs Home Assistant and the app) is **not fixed**. The cause is still open; the debug log of the hang is needed.

## Thanks

@mitri111 for the thorough beta 6 test, and @droebbel for the detailed logs and the first code proposal for the Series 5000 humidifier.
