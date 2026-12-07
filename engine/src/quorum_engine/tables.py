"""Tables in a section, read from Pandoc's JSON tree, and how two versions of a table differ.

A table is matched across versions by its id (`: Caption {#tbl-plan}`), or by its place
among the section's tables that have no id. Rows are matched by their whole text: rows that
appear unchanged in both, in order, are kept; between them, a removed row and an added row
at the same place are one changed row, compared cell by cell.
"""

from dataclasses import dataclass, field

from quorum_engine.sequences import common_pairs


@dataclass(frozen=True)
class Table:
    id: str | None
    caption: str
    header: list[str]
    rows: list[list[str]]


@dataclass(frozen=True)
class CellChange:
    row: int  # 1-based in the newer table; 0 is the header row
    column: int  # 1-based
    before: str
    after: str


@dataclass(frozen=True)
class TableChange:
    id: str | None
    caption: str
    status: str  # added, removed, changed
    cells: list[CellChange] = field(default_factory=list)
    rows_added: list[list[str]] = field(default_factory=list)
    rows_removed: list[list[str]] = field(default_factory=list)


def tables_in(tree: dict) -> list[Table]:
    """Every table in a Pandoc JSON tree, in reading order, cells as plain text."""
    found: list[Table] = []
    _collect(tree.get("blocks", []), found)
    return found


def compare_tables(before: list[Table], after: list[Table]) -> list[TableChange]:
    """The tables that differ between two versions of a section."""
    changes = []
    for old, new in _pair(before, after):
        if old is None:
            changes.append(TableChange(new.id, new.caption, "added", rows_added=new.rows))
        elif new is None:
            changes.append(TableChange(old.id, old.caption, "removed", rows_removed=old.rows))
        elif old != new:
            changes.append(_changed(old, new))
    return changes


# --- reading the tree ---------------------------------------------------------------------


def _collect(node: object, found: list[Table]) -> None:
    if isinstance(node, list):
        for item in node:
            _collect(item, found)
    elif isinstance(node, dict):
        if node.get("t") == "Table":
            found.append(_table(node["c"]))
        else:
            _collect(node.get("c"), found)  # tables can sit inside a callout or a div


def _table(content: list) -> Table:
    attr, caption, _columns, head, bodies, _foot = content
    header_rows = [_row(row) for row in head[1]]
    rows = []
    for body in bodies:
        rows += [_row(row) for row in body[2] + body[3]]  # the body's own head rows, then rows
    return Table(
        id=attr[0] or None,
        caption=text_of(caption[1]),
        header=header_rows[0] if header_rows else [],
        rows=rows,
    )


def _row(row: list) -> list[str]:
    return [text_of(cell[4]) for cell in row[1]]


def text_of(node: object) -> str:
    """The plain text of any part of the tree."""
    parts: list[str] = []
    _text(node, parts)
    return "".join(parts).strip()


def _text(node: object, parts: list[str]) -> None:
    if isinstance(node, list):
        for item in node:
            _text(item, parts)
    elif isinstance(node, dict):
        kind = node.get("t")
        if kind == "Str":
            parts.append(node["c"])
        elif kind in ("Space", "SoftBreak", "LineBreak"):
            parts.append(" ")
        elif kind in ("Code", "Math"):
            parts.append(node["c"][1])
        elif kind in ("Para", "Plain"):
            if parts:
                parts.append(" ")  # between paragraphs in one cell
            _text(node.get("c"), parts)
        else:
            _text(node.get("c"), parts)


# --- comparing ----------------------------------------------------------------------------


def _pair(before: list[Table], after: list[Table]) -> list[tuple[Table | None, Table | None]]:
    """Tables with the same id; the rest by their place among tables without an id."""
    pairs: list[tuple[Table | None, Table | None]] = []
    old_by_id = {table.id: table for table in before if table.id}
    new_ids = {table.id for table in after if table.id}
    old_plain = [table for table in before if not table.id]
    new_plain = [table for table in after if not table.id]
    for table in after:
        if table.id:
            pairs.append((old_by_id.get(table.id), table))
    for table in before:
        if table.id and table.id not in new_ids:
            pairs.append((table, None))
    for index in range(max(len(old_plain), len(new_plain))):
        old = old_plain[index] if index < len(old_plain) else None
        new = new_plain[index] if index < len(new_plain) else None
        pairs.append((old, new))
    return pairs


def _changed(old: Table, new: Table) -> TableChange:
    cells = _cell_changes(0, old.header, new.header)
    rows_added: list[list[str]] = []
    rows_removed: list[list[str]] = []
    for old_rows, new_rows, new_start in _row_runs(old.rows, new.rows):
        paired = min(len(old_rows), len(new_rows))
        for offset in range(paired):
            cells += _cell_changes(new_start + offset + 1, old_rows[offset], new_rows[offset])
        rows_removed += old_rows[paired:]
        rows_added += new_rows[paired:]
    return TableChange(
        new.id,
        new.caption,
        "changed",
        cells=cells,
        rows_added=rows_added,
        rows_removed=rows_removed,
    )


def _cell_changes(row: int, old: list[str], new: list[str]) -> list[CellChange]:
    changes = []
    for column in range(max(len(old), len(new))):
        before = old[column] if column < len(old) else ""
        after = new[column] if column < len(new) else ""
        if before != after:
            changes.append(CellChange(row, column + 1, before, after))
    return changes


def _row_runs(
    old: list[list[str]], new: list[list[str]]
) -> list[tuple[list[list[str]], list[list[str]], int]]:
    """The runs of rows between rows that are unchanged in both tables, as
    (old rows, new rows, index of the first new row)."""
    kept = common_pairs(old, new)
    runs = []
    i = j = 0
    for old_index, new_index in kept + [(len(old), len(new))]:
        if old_index > i or new_index > j:
            runs.append((old[i:old_index], new[j:new_index], j))
        i, j = old_index + 1, new_index + 1
    return runs
