"""A narration always uses the original clone prompt for every paragraph."""

import math
import re
from bisect import bisect_right

# A soft editing target, not a model limit. Never cut a word or a decimal.
TARGET = 165
BOUNDARY = re.compile(r"""(?:[。！？!?]+|[.](?=\s|$))[。！？!?…”’」』"')）]*""")
CLAUSE = re.compile(r"[，；、,;](?!\d)")


def paragraphs(text):
    pieces = []
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        start = 0
        # Index candidate pauses once, even for a pasted chapter.
        cuts = [
            [m.end() for m in pattern.finditer(line) if m.end() < len(line)]
            for pattern in (BOUNDARY, CLAUSE)
        ]
        while len(line) - start > TARGET:
            remaining = len(line) - start
            goal = start + remaining / math.ceil(remaining / TARGET)
            choices = []
            for ends in cuts:
                index = bisect_right(ends, goal)
                choices = [
                    end for end in ends[max(0, index - 1) : index + 1] if end > start
                ]
                if choices:
                    break
            if not choices:
                break
            split = min(choices, key=lambda end: abs(end - goal))
            pieces.append(line[start:split].strip())
            start = split
        pieces.append(line[start:].strip())
    return pieces


def pause_samples(index, total, rate):
    """Keep the reviewed pauses, with a longer breath before the final idea."""
    return round(rate * (0.51 if index == total - 1 else 0.34)) if index else 0
