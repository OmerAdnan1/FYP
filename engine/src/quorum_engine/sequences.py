"""The longest common subsequence: what stayed in the same order in two lists."""

from collections.abc import Sequence


def common_pairs(first: Sequence, second: Sequence) -> list[tuple[int, int]]:
    """Index pairs (i, j) with first[i] == second[j], for the longest run of items that
    appear in the same order in both lists. Fine for short lists (sections, table rows)."""
    # lengths[i][j] = length of the longest common subsequence of first[i:] and second[j:]
    lengths = [[0] * (len(second) + 1) for _ in range(len(first) + 1)]
    for i in range(len(first) - 1, -1, -1):
        for j in range(len(second) - 1, -1, -1):
            if first[i] == second[j]:
                lengths[i][j] = lengths[i + 1][j + 1] + 1
            else:
                lengths[i][j] = max(lengths[i + 1][j], lengths[i][j + 1])
    pairs = []
    i = j = 0
    while i < len(first) and j < len(second):
        if first[i] == second[j]:
            pairs.append((i, j))
            i += 1
            j += 1
        elif lengths[i + 1][j] >= lengths[i][j + 1]:
            i += 1
        else:
            j += 1
    return pairs
