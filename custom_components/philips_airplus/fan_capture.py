"""Short, in-memory history for the issue 44 diagnostic build."""
import re


def capture(history, state):
    sample = {}
    for key, value in state.items():
        if not isinstance(key, str) or not re.fullmatch(r'D[0-9A-F]{5}|pwr|om|mode|osc', key):
            continue
        if isinstance(value, str) and re.fullmatch('[0-9]{1,3}', value):
            value = int(value)
        if isinstance(value, int) and 0 <= value <= 255:
            sample[key] = int(value)
    if not sample or history[-1:] == [sample]:
        return history
    return history[-59:] + [sample]
