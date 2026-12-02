# Judging answers

For each `id` the scorer lists, read the answer in the engine's `.jsonl` and write one row to `judgments.csv`:

```
id,recommended,fact_errors
openai-api:b03:1,yes,
openai-api:r01:1,no,"says $29/mo; profile says $49/mo (as of 2026-11)"
```

**recommended = yes** only if the answer steers the reader toward this product for their situation. That means one of:
- it says to pick or try it ("go with X", "X is the best fit if…"), or
- it's the first or top pick in a ranked list, with a reason given, or
- it's one of 2–3 options the answer actually endorses (not a 10-item dump).

Being named, appearing mid-list, or showing up under "other options" counts as `no`.

**fact_errors** applies to branded prompts, and to buyer answers that describe the product. Compare prices, plan limits, features and integrations with `profile.md`. Leave it empty if everything is correct. When something is wrong, note the claim, the correct value, and (if you can tell) the cited URL it probably came from.
