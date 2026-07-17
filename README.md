# NinjaTrader Inside-Bar Breakout Signal

C# NinjaScript indicator for a 2-bar failed-breakout reversal pattern, built for
a Freelancer.com project spec ("Custom Signal NinjaTrader Indicator", #40587299).

## The pattern

**Short setup**
1. Bar 1 closes up (green).
2. Bar 2 breaks bar 1's high.
3. Bar 2 closes back inside bar 1's range (a failed breakout).
4. Red trigger line drawn at bar 2's low.
5. Price breaking below that line fires a short entry alert.
6. Yellow structural target line drawn at bar 1's low.
7. A 1R/1.5R target is also drawn, with R = bar 2's high minus its low.

**Long setup** is the mirror image (bar 1 closes down, bar 2 breaks bar 1's low
and closes back inside it, trigger = bar 2's high, target = bar 1's high).

A fresh setup cancels whatever trigger/target lines were still armed from a
previous one, and a line stops being relevant once its target is touched.

## Files

- `NinjaScript/InsideBarBreakoutSignal.cs` — the indicator to import into
  NinjaTrader 8.
- `validate/pattern_logic.py` — the same detection and lifecycle rules in
  plain Python, used only to pin the logic down and test it without the
  NinjaTrader runtime.
- `tests/test_pattern_logic.py` — pytest suite (9 cases: short/long detection,
  each rejection condition, entry-then-target lifecycle, setup cancellation,
  no double-trigger).

Run the tests with:

```bash
pip install pytest
pytest tests/ -v
```

## Installing the indicator in NinjaTrader 8

1. Open NinjaTrader 8 → **Tools → Edit NinjaScript → Indicator... → New**, or
   copy `InsideBarBreakoutSignal.cs` directly into
   `Documents\NinjaTrader 8\bin\Custom\Indicators\`.
2. Press **F5** (Compile) in the NinjaScript Editor.
3. On a chart: right-click → **Indicators... → InsideBarBreakoutSignal → Add**.
4. Set colors, line width and the alert sound file in the parameters panel.
5. Load historical data and step through bars to confirm the trigger/target
   lines line up with the reference screenshots before going live.

## Why the Python layer exists

NinjaScript only runs inside the NinjaTrader 8 desktop application, so the
indicator's pattern-matching and line/alert lifecycle were first written and
unit-tested as plain Python (`validate/pattern_logic.py`), then ported into
`InsideBarBreakoutSignal.cs` bar-for-bar. That keeps the entry/target/R math
verifiable independently of the trading platform, and the same fixtures in
`tests/test_pattern_logic.py` double as a written spec of the exact rules
(including the two points the client asked about: overlapping-setup handling
and how 1R is computed).
