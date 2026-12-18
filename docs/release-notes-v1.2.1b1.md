# v1.2.1 beta 1: experimental PureProtect Water (AC3420, AC3421)

Pre-release for testing, follow-up to issue #24.

## Added

- **AC3420/ and AC3421/ are accepted** for the cloud type `Unicorn`, which is what the Air+ account of the
  reporter returns (`AC3420/10 (type Unicorn)`). The device name is "Philips PureProtect Water (model)".
- This is **experimental**: the register layout of the 3200i is assumed. Entities that do not match your
  device will stay unavailable. Water specific functions (tank, humidification) are not mapped yet.

## What we need from testers

1. Install this pre-release, add the integration with **Air+ cloud: email + verification code**.
2. Open the device, **Download diagnostics**, and attach the file here (account data, IDs and tokens are redacted).
3. Tell us which entities work, which are unavailable and which values in the Air+ app have no entity.

## Tests

- 107 HA tests pass, including the new model prefixes and a check that other cloud types still reject them.

## Thanks

- **@mitri111** for reporting the models (#24) and testing the debug mode.
