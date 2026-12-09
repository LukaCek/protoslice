# ProtoSlice legacy mass contract

This additive change does not switch either route to the v2 engine.

| API | Mass | Volume (unchanged) | Print time (unchanged) |
| --- | --- | --- | --- |
| `/v0.1.1/` | `used_g` | `used_cm3` | `total_time` in minutes |
| `/v0.1.3/` | `metadata.used_g` | `metadata.used_cm3` | `metadata.total_time` in minutes |

`used_g` is a positive number in grams from OrcaSlicer's output. An explicit
total is preferred. If Orca omits that line, a single filament mass is accepted.
The field is omitted if neither provides a valid positive scalar; lists of
per-filament masses are not summed. Existing fields remain valid.

For price calculation, treat a missing/nonpositive `used_g` as an unavailable
quote, not 0 g. Do not copy `used_cm3` into a grams field. Invalidate old quote
results before adopting the new value and include material and quality in the
cache key whenever they change the slice. ProtoSlice does not calculate prices.

The legacy contract test uses local sample 3MF metadata and Flask's test client;
it does not run OrcaSlicer or issue production requests.

A separate Docker CI job uses the tested, pinned v2 profiles to produce a real
OrcaSlicer 3MF, then checks the two legacy parsers against that result. This
uses no live services or customer data and does not deploy the code.
