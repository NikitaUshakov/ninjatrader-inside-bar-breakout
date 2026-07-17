import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "validate"))

from pattern_logic import Bar, BreakoutSignalEngine, Event, Side, detect_setup


def test_short_setup_detected():
    bar1 = Bar(open=100, high=105, low=99, close=104)  # green bar
    bar2 = Bar(open=104, high=107, low=101, close=103)  # breaks high, closes back inside
    setup = detect_setup(bar1, bar2)
    assert setup is not None
    assert setup.side is Side.SHORT
    assert setup.trigger_price == bar2.low == 101
    assert setup.structural_target == bar1.low == 99
    assert setup.risk_stop == bar2.high == 107
    assert setup.risk_per_unit == bar2.high - bar2.low == 6
    assert setup.target_1r == 101 - 6
    assert setup.target_1_5r == 101 - 9


def test_long_setup_detected():
    bar1 = Bar(open=104, high=105, low=99, close=100)  # red bar
    bar2 = Bar(open=100, high=103, low=97, close=101)  # breaks low, closes back inside
    setup = detect_setup(bar1, bar2)
    assert setup is not None
    assert setup.side is Side.LONG
    assert setup.trigger_price == bar2.high == 103
    assert setup.structural_target == bar1.high == 105
    assert setup.risk_stop == bar2.low == 97
    assert setup.risk_per_unit == 6
    assert setup.target_1r == 103 + 6
    assert setup.target_1_5r == 103 + 9


def test_no_setup_when_bar1_wrong_color():
    # bar1 closes down, so the short pattern (which needs an up bar1) must not fire
    bar1 = Bar(open=104, high=105, low=99, close=100)
    bar2 = Bar(open=100, high=107, low=98, close=103)
    setup = detect_setup(bar1, bar2)
    assert setup is None or setup.side is Side.LONG


def test_no_setup_when_bar2_does_not_break_high():
    bar1 = Bar(open=100, high=105, low=99, close=104)
    bar2 = Bar(open=104, high=104.5, low=101, close=103)  # never exceeds bar1 high
    assert detect_setup(bar1, bar2) is None


def test_no_setup_when_bar2_closes_outside_bar1_range():
    # bar2 breaks the high AND closes above it too (clean breakout, not a failed one)
    bar1 = Bar(open=100, high=105, low=99, close=104)
    bar2 = Bar(open=104, high=108, low=103, close=106)
    assert detect_setup(bar1, bar2) is None


def test_no_setup_on_flat_close_bar1():
    # bar1 close == open, neither the up nor the down pattern condition is met
    bar1 = Bar(open=100, high=105, low=99, close=100)
    bar2 = Bar(open=100, high=107, low=97, close=102)
    assert detect_setup(bar1, bar2) is None


def test_engine_fires_entry_then_target_hit_for_short():
    engine = BreakoutSignalEngine()
    bar1 = Bar(open=100, high=105, low=99, close=104)
    bar2 = Bar(open=104, high=107, low=101, close=103)
    bar3_breaks_trigger = Bar(open=103, high=103, low=100, close=100.5)
    bar4_hits_target = Bar(open=100, high=100, low=98, close=99)

    assert engine.push_bar(bar1) == []
    events = engine.push_bar(bar2)
    assert [e for e, _ in events] == [Event.SETUP_STARTED]

    events = engine.push_bar(bar3_breaks_trigger)
    assert [e for e, _ in events] == [Event.ENTRY_TRIGGERED]

    events = engine.push_bar(bar4_hits_target)
    assert [e for e, _ in events] == [Event.TARGET_HIT]
    assert engine.active is None


def test_engine_cancels_prior_setup_when_new_one_starts():
    engine = BreakoutSignalEngine()
    bar1 = Bar(open=100, high=105, low=99, close=104)
    bar2 = Bar(open=104, high=107, low=101, close=103)  # starts a short setup, trigger=101
    # bar3 stays above the short trigger (101) so it does not fire the entry
    bar3 = Bar(open=103, high=104, low=102, close=101.5)  # red bar (closes down)
    # bar4 breaks bar3's low but also stays above 101, so it forms a fresh long
    # setup without ever touching the still-armed short trigger
    bar4 = Bar(open=101.5, high=103, low=101.5, close=102.5)

    engine.push_bar(bar1)
    started = engine.push_bar(bar2)
    assert started[0][0] is Event.SETUP_STARTED
    assert engine.active.side is Side.SHORT

    engine.push_bar(bar3)
    events = engine.push_bar(bar4)
    kinds = [e for e, _ in events]
    assert Event.SETUP_CANCELLED in kinds
    assert Event.ENTRY_TRIGGERED not in kinds  # short was cancelled, never triggered
    assert kinds[-1] is Event.SETUP_STARTED
    assert engine.active.side is Side.LONG


def test_engine_does_not_trigger_twice_for_same_setup():
    engine = BreakoutSignalEngine()
    bar1 = Bar(open=100, high=105, low=99, close=104)
    bar2 = Bar(open=104, high=107, low=101, close=103)
    trigger_bar = Bar(open=103, high=103, low=100, close=100.5)
    still_below_bar = Bar(open=100.5, high=101, low=99, close=99.5)

    engine.push_bar(bar1)
    engine.push_bar(bar2)
    first = engine.push_bar(trigger_bar)
    assert [e for e, _ in first] == [Event.ENTRY_TRIGGERED]

    second = engine.push_bar(still_below_bar)
    assert Event.ENTRY_TRIGGERED not in [e for e, _ in second]
