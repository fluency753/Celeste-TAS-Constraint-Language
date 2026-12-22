"""4A development calibration. Observed support for one fixed continuation only."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Support:
    early_age: int = 19
    late_age: int = 21

    def __post_init__(self):
        if (type(self.early_age) is not int or type(self.late_age) is not int
                or not 0 <= self.early_age <= self.late_age):
            raise ValueError("invalid sampled ages")

    def triggers(self, departure):
        if type(departure) is not int:
            raise ValueError("use actual update numbers")
        return range(departure-self.late_age, departure-self.early_age+1)

    def inspect(self, departure, trigger):
        possible = self.triggers(departure)
        if trigger is None:
            return "unknown"
        if type(trigger) is not int or trigger > departure:
            raise ValueError("trigger must already have happened")
        if trigger < possible.start:
            return "ahead"
        if trigger >= possible.stop:
            return "behind"
        return "in_window"
