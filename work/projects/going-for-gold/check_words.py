#!/usr/bin/env python3
"""Compare transcribed words with the lyric sheet: check_words.py <lyrics.txt> <transcript.json>..."""
import json
import re
import sys


def words(text):
    """Lower-case word list, ignoring tags and punctuation."""
    return re.findall(r"[a-z]+", re.sub(r"\[.*?\]", " ", text).lower().replace("'", ""))


def compare(ref, hyp):
    """Return (errors, [(expected, heard), ...]) from a word-level edit alignment."""
    d = [[max(i, j) if 0 in (i, j) else 0 for j in range(len(hyp) + 1)] for i in range(len(ref) + 1)]
    for i in range(1, len(ref) + 1):
        for j in range(1, len(hyp) + 1):
            d[i][j] = min(d[i-1][j-1] + (ref[i-1] != hyp[j-1]), d[i-1][j] + 1, d[i][j-1] + 1)
    i, j, diff = len(ref), len(hyp), []
    while i or j:
        if i and j and d[i][j] == d[i-1][j-1] + (ref[i-1] != hyp[j-1]):
            if ref[i-1] != hyp[j-1]:
                diff.append((ref[i-1], hyp[j-1]))
            i, j = i - 1, j - 1
        elif i and d[i][j] == d[i-1][j] + 1:
            diff.append((ref[i-1], "-")); i -= 1
        else:
            diff.append(("-", hyp[j-1])); j -= 1
    return d[-1][-1], diff[::-1]


if __name__ == "__main__":
    ref = words(open(sys.argv[1]).read())
    for path in sys.argv[2:]:
        errors, diff = compare(ref, words(json.load(open(path)).get("text", "")))
        print(f"{path.split('/')[-1]}: {100 * (1 - errors / len(ref)):.0f}% of {len(ref)} words;",
              " ".join(f"{a}>{b}" for a, b in diff[:30]))
