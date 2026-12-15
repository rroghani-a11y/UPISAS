# Baseline: never changes anything.
from UPISAS.strategy import Strategy


class NoAdaptation(Strategy):

    def analyze(self):
        return False

    def plan(self):
        return False
