"""Turn the names the model writes into our IDs: products by name, branches by code or name.

Only the user's own store is searched. Branch access is checked here and again in each tool.
"""

import uuid
from dataclasses import dataclass

from rapidfuzz import fuzz, process, utils
from sqlalchemy import select
from sqlalchemy.orm import Session

from core.backend.access import AccessDenied, user_branch_ids
from core.backend.datahub.models import Product
from core.backend.models import Branch, User

ALL_BRANCHES = {"", "all", "all branches", "every branch", "store", "whole store", "none"}
SURE_SCORE = 90  # a fuzzy match at least this good, and clearly ahead of the next one, is taken
CLOSE_SCORE = 60  # matches at least this good are offered as choices
LEAD = 5


class ToolInputError(Exception):
    """The model sent a name we cannot use. The message goes back to the model."""


@dataclass(frozen=True)
class FoundBranch:
    id: uuid.UUID
    code: str
    name: str

    @property
    def label(self) -> str:
        return f"{self.name} ({self.code})"


@dataclass(frozen=True)
class FoundProduct:
    id: uuid.UUID
    name: str


def _as_uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(str(value))
    except ValueError:
        return None


def resolve_branch(db: Session, user: User, value: str | None) -> FoundBranch | None:
    """None = all the user's branches. Raises AccessDenied for a branch the user may not see."""
    text = (value or "").strip()
    if text.lower() in ALL_BRANCHES:
        return None
    branches = db.execute(
        select(Branch.id, Branch.code, Branch.name).where(Branch.store_id == user.store_id)
    ).all()
    wanted = _as_uuid(text)
    key = text.casefold()
    match = next(
        (
            b
            for b in branches
            if b.id == wanted or b.code.casefold() == key or b.name.casefold() == key
        ),
        None,
    )
    if match is None and branches:
        best = process.extractOne(
            text,
            {b.id: b.name for b in branches},
            scorer=fuzz.WRatio,
            processor=utils.default_process,
        )
        if best and best[1] >= SURE_SCORE:
            match = next(b for b in branches if b.id == best[2])
    allowed = user_branch_ids(db, user)
    if match is None:
        names = ", ".join(f"{b.code} {b.name}" for b in branches if b.id in allowed)
        raise ToolInputError(f"No branch '{text}'. Branches you can use: {names or 'none'}.")
    if match.id not in allowed:
        raise AccessDenied("You do not have access to this branch.")
    return FoundBranch(match.id, match.code, match.name)


def resolve_product(db: Session, user: User, value: str | None) -> FoundProduct:
    """One product of the user's store, by ID, SKU, exact name or a clear fuzzy match."""
    text = (value or "").strip()
    if not text:
        raise ToolInputError("Please give a product name.")
    rows = db.execute(
        select(Product.id, Product.name, Product.sku).where(
            Product.store_id == user.store_id, Product.merged_into_id.is_(None)
        )
    ).all()
    wanted = _as_uuid(text)
    key = text.casefold()
    for row in rows:
        if row.id == wanted or row.name.casefold() == key or (row.sku or "").casefold() == key:
            return FoundProduct(row.id, row.name)

    names = {row.id: row.name for row in rows}
    found = process.extract(
        text, names, scorer=fuzz.WRatio, processor=utils.default_process, limit=5
    )
    found = [f for f in found if f[1] >= CLOSE_SCORE]
    if not found:
        raise ToolInputError(f"No product like '{text}' in this store.")
    best = found[0]
    if best[1] >= SURE_SCORE and (len(found) == 1 or best[1] - found[1][1] >= LEAD):
        return FoundProduct(best[2], best[0])
    choices = "; ".join(f[0] for f in found)
    raise ToolInputError(
        f"More than one product matches '{text}': {choices}. "
        "Ask the user which one, or call the tool again with the full name."
    )
