# v1.2.2 beta 6: light brightness for AC3420 / AC3421

Pre-release for testing, follow-up to issue #24.

## What the tester's log showed

Stepping the app's brightness control Automatic, Bright, Low, Off, Automatic writes `D03104` and `D03105` together with 101, 123, 115, 0, 101. It is a brightness setting, not a colour: no colour value appears anywhere in the log. Setting it to Off also sets the light mode (`D03135`) to 0 and Automatic restores mode 1, which the device does by itself.

## Added

- **Light brightness setting** (select: off / automatic / low / bright) for AC3420/AC3421. Writes `D03104` and `D03105` with the same value, reads `D03105`. Only these four values are accepted.

## Not claimed

- The mood light colour (if the device has one) is not found in any log yet. `D03137` = 1 appears with light mode 2; meaning unconfirmed.
- Not yet tried from Home Assistant on a device.
