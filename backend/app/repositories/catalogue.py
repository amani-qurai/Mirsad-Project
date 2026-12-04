"""The product catalogue between uploads (D-018, D-026).

``app.domain.matching.Catalogue`` is pure and lives in memory while a file is read. It is
loaded from these tables before a file is read and written back after, inside the same
transaction, so a file either adds everything it learned or nothing.
"""

from __future__ import annotations

from collections import defaultdict

from sqlalchemy import Connection, delete, func, select, text
from sqlalchemy.dialects.postgresql import insert

from app.domain.matching import Catalogue
from app.domain.matching import Product as CatalogueProduct
from app.models import CodeOwner, PendingMatch, Product, ProductCode, ProductKey, ProductSpelling


class CatalogueGapError(RuntimeError):
    """Product ids are not 1…n. The catalogue numbers new products len + 1, so a gap would
    give a new product an id that already exists. Products are created only through the
    catalogue; a gap means something else wrote to the table."""


def load_catalogue(conn: Connection) -> Catalogue:
    catalogue = Catalogue()
    for product_id, name in conn.execute(select(Product.id, Product.name).order_by(Product.id)):
        catalogue.products[product_id] = CatalogueProduct(product_id, name, set())
    if list(catalogue.products) != list(range(1, len(catalogue.products) + 1)):
        raise CatalogueGapError(f"product ids are not 1..{len(catalogue.products)}")
    for product_id, code in conn.execute(select(ProductCode.product_id, ProductCode.code)):
        catalogue.products[product_id].codes.add(code)
    catalogue.spellings = dict(conn.execute(select(ProductSpelling.spelling, ProductSpelling.product_id)).all())
    catalogue.keys = dict(conn.execute(select(ProductKey.key, ProductKey.product_id)).all())
    catalogue.code_owner = dict(conn.execute(select(CodeOwner.code, CodeOwner.product_id)).all())
    pending: dict[str, set[int]] = defaultdict(set)
    for key, product_id in conn.execute(select(PendingMatch.key, PendingMatch.product_id)):
        pending[key].add(product_id)
    catalogue.pending = dict(pending)
    return catalogue


def save_catalogue(conn: Connection, catalogue: Catalogue) -> None:
    """Write back what the catalogue knows now. New products first: the rest point at them.

    Spellings, keys and a product's codes are written **as they are now**, not merged: a
    reversed answer removes its spelling from the catalogue, and the tables must forget it
    too, or the next upload matches by an answer nobody stands behind (M-014). The answer
    itself stays on record in ``resolutions``; these tables are state, not history."""
    if catalogue.products:
        conn.execute(
            insert(Product).on_conflict_do_nothing(index_elements=["id"]),
            [{"id": p.id, "name": p.name} for p in catalogue.products.values()],
        )
        # Ids were given by the catalogue; keep the sequence past them.
        conn.execute(text("SELECT setval(pg_get_serial_sequence('products', 'id'), :n)"),
                     {"n": max(catalogue.products)})
    conn.execute(delete(ProductCode))
    codes = [{"product_id": p.id, "code": c} for p in catalogue.products.values() for c in p.codes]
    if codes:
        conn.execute(insert(ProductCode), codes)
    conn.execute(delete(ProductSpelling))
    if catalogue.spellings:
        conn.execute(insert(ProductSpelling),
                     [{"spelling": s, "product_id": p} for s, p in catalogue.spellings.items()])
    conn.execute(delete(ProductKey))
    if catalogue.keys:
        conn.execute(insert(ProductKey), [{"key": k, "product_id": p} for k, p in catalogue.keys.items()])
    if catalogue.code_owner:
        conn.execute(
            insert(CodeOwner).on_conflict_do_nothing(),
            [{"code": c, "product_id": p} for c, p in catalogue.code_owner.items()],
        )
    # Pending questions are state, not history: a key leaves when a person answers it.
    conn.execute(delete(PendingMatch))
    rows = [{"key": k, "product_id": p} for k, ps in catalogue.pending.items() for p in ps]
    if rows:
        conn.execute(insert(PendingMatch), rows)


def product_count(conn: Connection) -> int:
    return conn.execute(select(func.count()).select_from(Product)).scalar_one()
