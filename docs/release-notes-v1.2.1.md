# v1.2.1: PureProtect Water (experimental), temperature and humidity

## Added

- **PureProtect Water AC3420/10 and AC3421/13 are accepted** (issue #24). The Air+ account of the reporter
  returns `AC3420/10 (type Unicorn)`, so these models use the 3200i register mapping. The v1.2.1 beta 1
  was confirmed by @mitri111: both white AC3420/10 devices are offered in the setup. This is still
  **experimental**: entities that do not match your device may show as unavailable, and the black AC3421/13
  has not been tested at all. The water-specific values (tank level and similar) are not mapped yet.
- **Temperature and humidity sensors for Unicorn models** (PR #28 by @PawelKozarzewski). Verified on a real
  AC3210/12 against the Air+ app (`D03125` humidity in %, `D03224` temperature in 0.1 \u00b0C). On the other
  Unicorn models, including AC3420/AC3421, they are not verified and may stay unavailable.
- Entity names for both sensors in English, German and French, and a test for the temperature scaling.

## Still open

- Diagnostics of an AC3420/10 and AC3421/13 are wanted (Settings \u2192 Devices & services \u2192 Philips Air+ \u2192
  device \u2192 Download diagnostics, see issue #24). They show which registers the Water models report beyond
  the 3200i mapping.

## Thanks

- **@PawelKozarzewski**: temperature and humidity sensors (PR #28), tested on a real device.
- **@mitri111**: the PureProtect Water report, the debug-mode output that identified the type and model, and
  the test of the beta.
