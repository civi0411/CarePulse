"""Lost-in-the-Middle context ordering for arbitrary top-K retrieval.

Mitigates the LLM "Lost in the Middle" attention degradation (Liu et al., 2023)
by placing the highest-relevance documents at the boundaries (start and end)
of the context window and the lowest-relevance documents in the center.

Supports arbitrary sequence lengths n >= 0 dynamically without hardcoded lookup tables.
"""
from __future__ import annotations

from typing import Sequence, TypeVar

T = TypeVar("T")


def lost_in_middle_order(n: int) -> list[int]:
    """Computes 0-based permutation indices for Lost-in-the-Middle reordering of length n.

    Algorithm:
        Alternates placing ranks from the two ends toward the center:
        - Rank 1 (index 0)   -> position 0 (start)
        - Rank 2 (index 1)   -> position n - 1 (end)
        - Rank 3 (index 2)   -> position 1
        - Rank 4 (index 3)   -> position n - 2
        - Rank 5 (index 4)   -> position 2
        ...
    Example for n=5 (ranks 1, 2, 3, 4, 5):
        -> indices [0, 2, 4, 3, 1] -> Ranks 1 -> 3 -> 5 -> 4 -> 2.
    """
    if n <= 0:
        return []
    reordered: list[int | None] = [None] * n
    left = 0
    right = n - 1
    for rank_idx in range(n):
        if rank_idx % 2 == 0:
            reordered[left] = rank_idx
            left += 1
        else:
            reordered[right] = rank_idx
            right -= 1
    return [idx for idx in reordered if idx is not None]


# Dynamically computed for backward compatibility with callers expecting TOP5_PERMUTATION
TOP5_PERMUTATION: tuple[int, ...] = tuple(lost_in_middle_order(5))


def reorder_lost_in_middle(items: Sequence[T]) -> list[T]:
    """Reorders an arbitrary sequence of items ranked descending by relevance.

    Works dynamically for any sequence length n >= 0 without hardcoded tables.
    """
    n = len(items)
    if n <= 2:
        return list(items)
    order = lost_in_middle_order(n)
    return [items[i] for i in order]
