"""Reference implementation of the 2-bar failed-breakout pattern.

This mirrors the logic in NinjaScript/InsideBarBreakoutSignal.cs bar for bar.
NinjaTrader's own runtime can only be exercised inside the NinjaTrader 8
desktop app, so this module exists to pin down the exact rules in plain
Python and let them run under pytest without any trading platform installed.
"""

from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True)
class Bar:
    open: float
    high: float
    low: float
    close: float


class Side(Enum):
    SHORT = "short"
    LONG = "long"


@dataclass(frozen=True)
class Setup:
    side: Side
    bar1: Bar
    bar2: Bar
    trigger_price: float  # break of this price arms the entry
    structural_target: float  # rule 7: low/high of bar 1
    risk_stop: float  # opposite extreme of bar 2, used to size R
    risk_per_unit: float  # R
    target_1r: float
    target_1_5r: float


def detect_setup(bar1: Bar, bar2: Bar) -> Setup | None:
    """Check two consecutive closed bars for the short or long pattern.

    bar1 is the older bar, bar2 is the bar that just closed.
    """
    is_short = (
        bar1.close > bar1.open  # rule 1: bar 1 closes up (green)
        and bar2.high > bar1.high  # rule 2: bar 2 breaks the high of bar 1
        and bar1.low <= bar2.close <= bar1.high  # rule 3: bar 2 closes back inside bar 1
    )
    if is_short:
        r = bar2.high - bar2.low
        return Setup(
            side=Side.SHORT,
            bar1=bar1,
            bar2=bar2,
            trigger_price=bar2.low,
            structural_target=bar1.low,
            risk_stop=bar2.high,
            risk_per_unit=r,
            target_1r=bar2.low - r,
            target_1_5r=bar2.low - 1.5 * r,
        )

    is_long = (
        bar1.close < bar1.open  # rule 1 (mirrored): bar 1 closes down (red)
        and bar2.low < bar1.low  # rule 2: bar 2 breaks the low of bar 1
        and bar1.low <= bar2.close <= bar1.high  # rule 3: bar 2 closes back inside bar 1
    )
    if is_long:
        r = bar2.high - bar2.low
        return Setup(
            side=Side.LONG,
            bar1=bar1,
            bar2=bar2,
            trigger_price=bar2.high,
            structural_target=bar1.high,
            risk_stop=bar2.low,
            risk_per_unit=r,
            target_1r=bar2.high + r,
            target_1_5r=bar2.high + 1.5 * r,
        )

    return None


class Event(Enum):
    SETUP_STARTED = "setup_started"
    SETUP_CANCELLED = "setup_cancelled"
    ENTRY_TRIGGERED = "entry_triggered"
    TARGET_HIT = "target_hit"


class BreakoutSignalEngine:
    """Feeds bars in one at a time and reports the same lifecycle the
    NinjaScript indicator drives its drawing objects and alerts from
    (rules 4-9): a setup arms a trigger line, price breaking the trigger
    fires the entry alert, a later setup or a target touch clears it.
    """

    def __init__(self) -> None:
        self.history: list[Bar] = []
        self.active: Setup | None = None
        self.triggered: bool = False

    def push_bar(self, bar: Bar) -> list[tuple[Event, object]]:
        events: list[tuple[Event, object]] = []

        if self.active is not None:
            if not self.triggered:
                broke_trigger = (
                    (self.active.side is Side.SHORT and bar.low <= self.active.trigger_price)
                    or (self.active.side is Side.LONG and bar.high >= self.active.trigger_price)
                )
                if broke_trigger:
                    self.triggered = True
                    events.append((Event.ENTRY_TRIGGERED, self.active))
            else:
                hit_target = (
                    (self.active.side is Side.SHORT and bar.low <= self.active.structural_target)
                    or (self.active.side is Side.LONG and bar.high >= self.active.structural_target)
                )
                if hit_target:
                    events.append((Event.TARGET_HIT, self.active))
                    self.active = None
                    self.triggered = False

        if len(self.history) >= 1:
            new_setup = detect_setup(self.history[-1], bar)
            if new_setup is not None:
                if self.active is not None:
                    events.append((Event.SETUP_CANCELLED, self.active))
                self.active = new_setup
                self.triggered = False
                events.append((Event.SETUP_STARTED, new_setup))

        self.history.append(bar)
        return events
