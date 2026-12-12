# v1.2.3 alpha 1: unconfirmed water registers for AC3420 / AC3421

**Alpha for testers only.** It adds raw sensors for registers whose meaning is only a guess (an AI-assisted
comparison by a tester in issue #24). The tank state sensor from beta 2 is included. This build is not on `master`.

## Added (AC3420 / AC3421 only, diagnostic entities, raw numbers)

| Entity | Register | Guess | Values seen |
| --- | --- | --- | --- |
| Humidification mode (guess) | `D0311F` | 1 = purify + humidify, 0 = purify only | 0, 1 |
| Target humidity (guess) | `D03128` | target humidity in % | 50 |
| Display brightness (guess) | `D03130` | display brightness in % | 100 |
| Child lock or button sound (guess) | `D03135` | one of the two | 0, 1 |
| Ambient temperature register (guess) | `D0313B` | duplicate of the temperature | 20 |
| Humidifier wick total / remaining hours (guess) | `D05212`, `D05213` | wick lifetime | 2400 / 2306-2331 |

Nothing is written to the device; all are read-only numbers.

## How to test

Change one setting at a time in the Air+ app (humidification on/off, target humidity, display brightness, child
lock / button sound) and note which entity changes and to what. Post the results in issue #24. Entities that
never change or do not match the app will be removed; confirmed ones become proper entities.

## Not claimed

Every meaning in the table is unconfirmed.
