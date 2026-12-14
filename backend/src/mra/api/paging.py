"""Sorting and paging of a list that is already in memory."""

import math
from collections.abc import Callable, Sequence
from typing import Any

from mra.api.deps import PageParams
from mra.api.schemas import Pagination, SortOrder


def paginate[T](
    rows: Sequence[T], paging: PageParams, key: Callable[[T], Any]
) -> tuple[list[T], Pagination]:
    """The requested page of `rows` sorted by `key`; rows whose key is None come last."""
    present = [row for row in rows if key(row) is not None]
    missing = [row for row in rows if key(row) is None]
    ordered = sorted(present, key=key, reverse=paging.sort_order == SortOrder.DESC) + missing
    start = (paging.page - 1) * paging.page_size
    pagination = Pagination(
        page=paging.page,
        page_size=paging.page_size,
        total_items=len(ordered),
        total_pages=math.ceil(len(ordered) / paging.page_size),
    )
    return ordered[start : start + paging.page_size], pagination
