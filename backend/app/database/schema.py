"""
Alembic schema authority for ANVAYA NOVA.

Alembic is the single authoritative schema-versioning mechanism. The API process
never creates or alters tables: it only verifies that the connected database is
at the current Alembic head revision and then seeds idempotent reference data.

Schema creation and upgrades are explicit operations:

* fresh installs: ``python -m backend.scripts.manage_db bootstrap``
* existing installs: ``python -m backend.scripts.manage_db upgrade``
* adopting a pre-existing, complete schema: ``bootstrap --adopt-existing``

``stamp_head_after_verification`` exists for the recovery/adoption path only. It
refuses to stamp unless comprehensive schema verification *and* migration-aware
data validation succeed, so a database is never silently marked as up-to-date
when it is not. A known-but-behind revision is refused; use ``upgrade`` so the
pending migrations actually run.

Startup uses the same verification and fails closed: being at the Alembic head
revision is necessary but not sufficient. Missing indexes, columns, constraints
or invalid migration data prevent the API from starting.

Non-native ``Enum`` columns are stored as ``VARCHAR`` without database CHECK
constraints, so their value sets are an application-level contract. The schema
verifier compares the actual database contract (type and length); see the
round-2 report for this documented limitation.
"""
from __future__ import annotations

import ast
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Mapping

import sqlalchemy as sa
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.engine import Engine

import backend.app.database.domain  # noqa: F401  (registers every table on Base.metadata)
from backend.app.database.session import Base

logger = logging.getLogger("anvaya_nova_schema")

BACKEND_DIR = Path(__file__).resolve().parents[2]
ALEMBIC_INI = BACKEND_DIR / "alembic.ini"
ALEMBIC_DIR = BACKEND_DIR / "alembic"
ALEMBIC_VERSION_TABLE = "alembic_version"

# Comprehensive verification relies on SQLAlchemy's inspector. These dialects
# expose every category compared below (columns, indexes, unique constraints,
# foreign keys, CHECK constraints and server defaults). Any other dialect is
# refused rather than silently half-verified.
_SUPPORTED_VERIFICATION_DIALECTS = frozenset({"sqlite", "postgresql"})

# SQLite creates internal tables such as ``sqlite_sequence``. They are not part
# of the application schema and must not make a database look non-empty.
_SQLITE_INTERNAL_PREFIX = "sqlite_"


class SchemaManagementError(RuntimeError):
    """Base class for schema readiness and verification failures."""


class SchemaNotAtHeadError(SchemaManagementError):
    """The recorded Alembic revision does not match the code's head revision."""


class SchemaVerificationError(SchemaManagementError):
    """The live schema or its data does not satisfy the required definition."""


@dataclass(frozen=True)
class SchemaDrift:
    """Difference between the live database and the SQLAlchemy metadata.

    Missing tables, columns, indexes, constraints, or incorrect column
    definitions are fatal for verification because stamping such a database as
    current would hide real migration work. Extra objects are reported but
    tolerated: they may be owned by an extension or a later, unrelated feature
    and dropping them here would be destructive.
    """

    missing_tables: tuple[str, ...] = ()
    missing_columns: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    extra_tables: tuple[str, ...] = ()
    extra_columns: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    column_mismatches: tuple[str, ...] = ()
    missing_indexes: tuple[str, ...] = ()
    index_mismatches: tuple[str, ...] = ()
    missing_unique_constraints: tuple[str, ...] = ()
    missing_foreign_keys: tuple[str, ...] = ()
    missing_check_constraints: tuple[str, ...] = ()
    unsupported_checks: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    @property
    def is_complete(self) -> bool:
        return not (
            self.missing_tables
            or self.missing_columns
            or self.column_mismatches
            or self.missing_indexes
            or self.index_mismatches
            or self.missing_unique_constraints
            or self.missing_foreign_keys
            or self.missing_check_constraints
        )

    @property
    def is_verifiable(self) -> bool:
        """False when a required comparison category could not be inspected."""
        return not self.unsupported_checks

    def describe(self) -> str:
        parts: list[str] = []
        if self.missing_tables:
            parts.append("missing tables: " + ", ".join(self.missing_tables))
        if self.missing_columns:
            columns = "; ".join(
                f"{table}({', '.join(columns)})"
                for table, columns in sorted(self.missing_columns.items())
            )
            parts.append("missing columns: " + columns)
        if self.extra_tables:
            parts.append("extra tables: " + ", ".join(self.extra_tables))
        if self.extra_columns:
            columns = "; ".join(
                f"{table}({', '.join(columns)})"
                for table, columns in sorted(self.extra_columns.items())
            )
            parts.append("extra columns: " + columns)
        parts.extend(self.column_mismatches)
        parts.extend(self.missing_indexes)
        parts.extend(self.index_mismatches)
        parts.extend(self.missing_unique_constraints)
        parts.extend(self.missing_foreign_keys)
        parts.extend(self.missing_check_constraints)
        parts.extend(self.unsupported_checks)
        parts.extend(self.notes)
        return "; ".join(parts) if parts else "schema matches metadata"


@dataclass(frozen=True)
class MigrationDataViolation:
    """A migration-specific data invariant that is not satisfied."""

    revision: str
    description: str


@dataclass(frozen=True)
class PendingSchemaChanges:
    """Schema objects that pending migrations are expected to create or alter.

    A database legitimately stamped at a revision below head does not yet contain
    the objects introduced by the migrations after that revision. Comparing it
    directly against full head metadata therefore reports those objects as
    ``missing`` even though it is perfectly consistent. This record is derived
    from the pending migration scripts themselves (never from a hand-maintained
    list), so pre-upgrade verification can suppress exactly those objects while
    still rejecting every object that *should* already exist at the current
    revision.

    Only objects that pending migrations are proven to create or redefine are
    recorded. A migration operation that cannot be resolved statically is a hard
    error (see :func:`pending_schema_changes`), so an incomplete record can never
    silently widen what is accepted.
    """

    created_tables: frozenset[str] = frozenset()
    added_columns: Mapping[str, frozenset[str]] = field(default_factory=dict)
    created_indexes: Mapping[str, frozenset[str]] = field(default_factory=dict)
    altered_columns: Mapping[str, frozenset[str]] = field(default_factory=dict)
    created_foreign_keys: frozenset[str] = frozenset()
    created_check_constraints: Mapping[str, frozenset[str]] = field(
        default_factory=dict
    )


# ---------------------------------------------------------------------------
# Normalisation helpers
#
# SQLite and SQLAlchemy represent equivalent definitions differently. These
# helpers reduce both sides to a canonical form so equivalent types/defaults do
# not create false positives, while real differences remain visible.
# ---------------------------------------------------------------------------
def _type_signature(type_: sa.types.TypeEngine) -> tuple:
    """Return a dialect-neutral signature for a SQLAlchemy column type."""
    if isinstance(type_, sa.Enum):
        # native_enum=False stores a VARCHAR; native enums keep their name.
        if getattr(type_, "native_enum", False):
            return ("enum", getattr(type_, "name", None))
        return ("string", getattr(type_, "length", None))
    if isinstance(type_, sa.Text):
        return ("text", None)
    if isinstance(type_, sa.String):
        return ("string", getattr(type_, "length", None))
    if isinstance(type_, sa.Boolean):
        return ("boolean", None)
    if isinstance(type_, sa.DateTime):
        return ("datetime", None)
    if isinstance(type_, sa.Date):
        return ("date", None)
    if isinstance(type_, sa.Time):
        return ("time", None)
    if isinstance(type_, sa.Float):
        return ("float", None)
    if isinstance(type_, sa.Numeric):
        return ("numeric", getattr(type_, "precision", None), getattr(type_, "scale", None))
    if isinstance(type_, sa.Integer):
        return ("integer", None)
    if isinstance(type_, sa.LargeBinary):
        return ("binary", getattr(type_, "length", None))
    return (type(type_).__name__.lower(), getattr(type_, "length", None))


def _format_type_signature(signature: tuple) -> str:
    kind = signature[0]
    if kind == "string":
        return f"string({signature[1]})" if signature[1] is not None else "string"
    if kind == "numeric":
        return f"numeric({signature[1]},{signature[2]})"
    if kind == "binary":
        return f"binary({signature[1]})" if signature[1] is not None else "binary"
    if kind == "enum":
        return f"enum({signature[1]})"
    return str(kind)


def _normalize_sql_fragment(value: object) -> str:
    """Collapse whitespace, strip a trailing semicolon and redundant outer parens."""
    text = str(value).strip()
    if text.endswith(";"):
        text = text[:-1].strip()
    while len(text) >= 2 and text[0] == "(" and text[-1] == ")":
        inner = text[1:-1].strip()
        if not inner:
            break
        depth = 0
        balanced = True
        for char in inner:
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if depth < 0:
                    balanced = False
                    break
        if not balanced or depth != 0:
            break
        text = inner
    return " ".join(text.split())


def _strip_string_literal(text: str) -> str:
    if len(text) >= 2 and text[0] == text[-1] and text[0] in ("'", '"'):
        quote = text[0]
        return text[1:-1].replace(quote * 2, quote)
    return text


# PostgreSQL reports defaults with an explicit cast, e.g. ``'INR'::character
# varying`` or ``'1'::boolean``. The cast is dialect formatting, not part of the
# value, so it is removed before comparison.
_TYPE_CAST_RE = re.compile(
    r"::\s*[A-Za-z_][A-Za-z0-9_ ]*(?:\([0-9, ]+\))?(?:\[\])?\s*$"
)


def _strip_type_cast(text: str) -> str:
    return _TYPE_CAST_RE.sub("", text).strip()


def _server_default_signature(default: object) -> str | None:
    """Canonicalise a metadata ``DefaultClause`` or inspector default string."""
    if default is None:
        return None
    arg = getattr(default, "arg", default)
    if arg is None:
        return None
    if isinstance(arg, sa.sql.elements.TextClause):
        raw = arg.text
    else:
        raw = str(arg)
    raw = _normalize_sql_fragment(raw)
    raw = _strip_type_cast(raw)
    raw = _strip_string_literal(raw)
    raw = _normalize_sql_fragment(raw)
    if raw.upper() == "NULL":
        return None
    return raw


def _index_predicate(options: Mapping | None) -> str | None:
    if not options:
        return None
    for key in ("sqlite_where", "postgresql_where"):
        value = options.get(key)
        if value is not None:
            return _normalize_sql_fragment(value)
    return None


def _normalize_fk_action(value: object) -> str | None:
    if value is None:
        return None
    text = str(value).strip().upper()
    if not text or text == "NO ACTION":
        return None
    return text


def _fk_signature(
    local_columns: Iterable[str],
    referred_table: str | None,
    referred_columns: Iterable[str],
    ondelete: object,
    onupdate: object,
) -> tuple:
    return (
        tuple(local_columns),
        referred_table,
        tuple(referred_columns),
        _normalize_fk_action(ondelete),
        _normalize_fk_action(onupdate),
    )


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------
def _compare_columns(
    table: str,
    meta_table: sa.Table,
    inspector: sa.Inspector,
    dialect: str,
    missing_columns: dict[str, tuple[str, ...]],
    extra_columns: dict[str, tuple[str, ...]],
    column_mismatches: list[str],
    notes: list[str],
) -> None:
    db_columns = {column["name"]: column for column in inspector.get_columns(table)}
    meta_columns = {column.name: column for column in meta_table.columns}

    missing = tuple(sorted(set(meta_columns) - set(db_columns)))
    if missing:
        missing_columns[table] = missing
    extra = tuple(sorted(set(db_columns) - set(meta_columns)))
    if extra:
        extra_columns[table] = extra

    primary_key = inspector.get_pk_constraint(table) or {}
    primary_key_columns = set(primary_key.get("constrained_columns") or [])

    # Membership alone is not enough for a composite primary key: the same
    # columns in a different order form a different key, and a renamed key is a
    # real schema difference. Compare the ordered column list and, when the
    # metadata names the key, the name as well.
    meta_pk_columns = tuple(column.name for column in meta_table.primary_key.columns)
    db_pk_columns = tuple(primary_key.get("constrained_columns") or ())
    if meta_pk_columns != db_pk_columns:
        column_mismatches.append(
            f"primary-key mismatch: {table} "
            f"(metadata {meta_pk_columns}, database {db_pk_columns})"
        )
    meta_pk_name = meta_table.primary_key.name
    db_pk_name = primary_key.get("name")
    if meta_pk_name is not None and db_pk_name != meta_pk_name:
        column_mismatches.append(
            f"primary-key name mismatch: {table} "
            f"(metadata {meta_pk_name!r}, database {db_pk_name!r})"
        )

    for name in sorted(set(meta_columns) & set(db_columns)):
        meta_column = meta_columns[name]
        db_column = db_columns[name]

        meta_type = _type_signature(meta_column.type)
        db_type = _type_signature(db_column["type"])
        if meta_type != db_type:
            column_mismatches.append(
                f"incorrect column type: {table}.{name} "
                f"(metadata {_format_type_signature(meta_type)}, "
                f"database {_format_type_signature(db_type)})"
            )

        meta_nullable = bool(meta_column.nullable)
        db_nullable = bool(db_column.get("nullable", True))
        if meta_nullable != db_nullable:
            column_mismatches.append(
                f"incorrect nullability: {table}.{name} "
                f"(metadata {'NULL' if meta_nullable else 'NOT NULL'}, "
                f"database {'NULL' if db_nullable else 'NOT NULL'})"
            )

        meta_is_pk = bool(meta_column.primary_key)
        db_is_pk = name in primary_key_columns
        if meta_is_pk != db_is_pk:
            column_mismatches.append(
                f"primary-key membership mismatch: {table}.{name} "
                f"(metadata {meta_is_pk}, database {db_is_pk})"
            )

        meta_default = _server_default_signature(meta_column.server_default)
        db_default = _server_default_signature(db_column.get("default"))
        if meta_default is not None and db_default is None:
            column_mismatches.append(
                f"missing server default: {table}.{name} (metadata {meta_default!r})"
            )
        elif meta_default is not None and db_default is not None and meta_default != db_default:
            column_mismatches.append(
                f"incorrect server default: {table}.{name} "
                f"(metadata {meta_default!r}, database {db_default!r})"
            )
        elif meta_default is None and db_default is not None:
            notes.append(
                f"unexpected server default: {table}.{name} (database {db_default!r})"
            )

        # SQLite has no separate autoincrement flag for INTEGER PRIMARY KEY.
        if dialect != "sqlite" and getattr(meta_column, "autoincrement", "auto") is True:
            if not bool(db_column.get("autoincrement", False)):
                column_mismatches.append(f"missing autoincrement: {table}.{name}")


def _metadata_index_expressions(index: sa.Index) -> tuple[str, ...] | None:
    """Return expressions only for an expression index, else ``None``."""
    expressions: list[str] = []
    has_expression = False
    for expression in index.expressions:
        if isinstance(expression, sa.Column):
            expressions.append(expression.name)
        else:
            has_expression = True
            expressions.append(_normalize_sql_fragment(expression))
    return tuple(expressions) if has_expression else None


def _db_index_expressions(index: Mapping) -> tuple[str, ...] | None:
    """Return expressions only for an expression index, else ``None``."""
    column_names = tuple(index.get("column_names") or ())
    if not any(name is None for name in column_names):
        return None
    expressions = index.get("expressions")
    if expressions:
        return tuple(_normalize_sql_fragment(expression) for expression in expressions)
    return tuple("" if name is None else str(name) for name in column_names)


def _expression_index_tables(metadata: sa.MetaData) -> tuple[str, ...]:
    """Return tables whose metadata declares at least one expression index.

    Some dialects (notably SQLite's SQLAlchemy inspector) silently skip
    expression indexes, so they cannot be compared. Callers must treat these
    tables as unverifiable instead of assuming the index is absent.
    """
    return tuple(
        sorted(
            table.name
            for table in metadata.tables.values()
            if any(
                _metadata_index_expressions(index) is not None
                for index in table.indexes
            )
        )
    )


def _compare_indexes(
    table: str,
    meta_table: sa.Table,
    inspector: sa.Inspector,
    missing_indexes: list[str],
    index_mismatches: list[str],
    notes: list[str],
) -> None:
    db_indexes = {
        index["name"]: index
        for index in inspector.get_indexes(table)
        if index.get("name")
    }
    meta_indexes = {index.name: index for index in meta_table.indexes if index.name}

    for name in sorted(meta_indexes):
        meta_index = meta_indexes[name]
        meta_columns = tuple(column.name for column in meta_index.columns)
        meta_unique = bool(meta_index.unique)
        meta_predicate = _index_predicate(meta_index.dialect_kwargs)
        meta_expressions = _metadata_index_expressions(meta_index)
        if name not in db_indexes:
            missing_indexes.append(f"missing index: {table}.{name}")
            continue
        db_index = db_indexes[name]
        db_columns = tuple(db_index.get("column_names") or ())
        db_unique = bool(db_index.get("unique"))
        db_predicate = _index_predicate(db_index.get("dialect_options"))
        db_expressions = _db_index_expressions(db_index)
        if (meta_columns, meta_unique, meta_predicate, meta_expressions) != (
            db_columns,
            db_unique,
            db_predicate,
            db_expressions,
        ):
            index_mismatches.append(
                f"index definition mismatch: {table}.{name} "
                f"(metadata columns={meta_columns}, unique={meta_unique}, "
                f"predicate={meta_predicate!r}, expressions={meta_expressions!r}; "
                f"database columns={db_columns}, unique={db_unique}, "
                f"predicate={db_predicate!r}, expressions={db_expressions!r})"
            )

    for name in sorted(set(db_indexes) - set(meta_indexes)):
        notes.append(f"extra index: {table}.{name}")


def _compare_unique_constraints(
    table: str,
    meta_table: sa.Table,
    inspector: sa.Inspector,
    missing_unique_constraints: list[str],
    notes: list[str],
) -> None:
    meta_constraints: dict[tuple[str, ...], str | None] = {}
    for constraint in meta_table.constraints:
        if isinstance(constraint, sa.UniqueConstraint):
            columns = tuple(column.name for column in constraint.columns)
            meta_constraints[columns] = constraint.name

    db_constraints: dict[tuple[str, ...], str | None] = {}
    for constraint in inspector.get_unique_constraints(table):
        columns = tuple(constraint.get("column_names") or ())
        db_constraints[columns] = constraint.get("name")

    for columns, name in sorted(meta_constraints.items()):
        label = f"{table}({', '.join(columns)})"
        if name:
            label += f" [{name}]"
        if columns not in db_constraints:
            missing_unique_constraints.append(f"missing unique constraint: {label}")
        elif name and db_constraints[columns] and name != db_constraints[columns]:
            notes.append(
                f"unique constraint name differs: {table}({', '.join(columns)}) "
                f"(metadata {name!r}, database {db_constraints[columns]!r})"
            )


def _foreign_key_description(
    table: str,
    local_columns: Iterable[str],
    referred_table: str,
    referred_columns: Iterable[str],
    ondelete: str | None,
    onupdate: str | None,
) -> str:
    """Return the canonical description used for a missing foreign key."""
    ondelete = _normalize_fk_action(ondelete)
    onupdate = _normalize_fk_action(onupdate)
    description = (
        f"missing foreign key: {table}({', '.join(local_columns)}) -> "
        f"{referred_table}({', '.join(referred_columns)})"
    )
    if ondelete:
        description += f" ON DELETE {ondelete}"
    if onupdate:
        description += f" ON UPDATE {onupdate}"
    return description


def _compare_foreign_keys(
    table: str,
    meta_table: sa.Table,
    inspector: sa.Inspector,
    missing_foreign_keys: list[str],
    notes: list[str],
) -> None:
    meta_foreign_keys: set[tuple] = set()
    for constraint in meta_table.constraints:
        if not isinstance(constraint, sa.ForeignKeyConstraint):
            continue
        elements = list(constraint.elements)
        if not elements:
            continue
        meta_foreign_keys.add(
            _fk_signature(
                (element.parent.name for element in elements),
                elements[0].column.table.name,
                (element.column.name for element in elements),
                constraint.ondelete,
                constraint.onupdate,
            )
        )

    db_foreign_keys: set[tuple] = set()
    for foreign_key in inspector.get_foreign_keys(table):
        options = foreign_key.get("options") or {}
        db_foreign_keys.add(
            _fk_signature(
                foreign_key.get("constrained_columns") or (),
                foreign_key.get("referred_table"),
                foreign_key.get("referred_columns") or (),
                options.get("ondelete"),
                options.get("onupdate"),
            )
        )

    for local_columns, referred_table, referred_columns, ondelete, onupdate in sorted(
        meta_foreign_keys - db_foreign_keys,
        key=str,
    ):
        missing_foreign_keys.append(
            _foreign_key_description(
                table,
                local_columns,
                referred_table,
                referred_columns,
                ondelete,
                onupdate,
            )
        )

    for foreign_key in sorted(db_foreign_keys - meta_foreign_keys, key=str):
        notes.append(f"extra foreign key: {table}{foreign_key!r}")


def _compare_check_constraints(
    table: str,
    meta_table: sa.Table,
    inspector: sa.Inspector,
    missing_check_constraints: list[str],
    notes: list[str],
) -> None:
    meta_checks: dict[str, str] = {}
    for constraint in meta_table.constraints:
        if isinstance(constraint, sa.CheckConstraint):
            sql = _normalize_sql_fragment(constraint.sqltext)
            key = constraint.name or sql
            meta_checks[key] = sql

    db_checks: dict[str, str] = {}
    for constraint in inspector.get_check_constraints(table):
        sql = _normalize_sql_fragment(constraint.get("sqltext", ""))
        key = constraint.get("name") or sql
        db_checks[key] = sql

    for name, sql in sorted(meta_checks.items()):
        if name in db_checks:
            if db_checks[name].lower() != sql.lower():
                missing_check_constraints.append(
                    f"incorrect CHECK constraint: {table}.{name} "
                    f"(metadata {sql!r}, database {db_checks[name]!r})"
                )
        elif any(db_sql.lower() == sql.lower() for db_sql in db_checks.values()):
            notes.append(f"CHECK constraint name differs: {table}.{name}")
        else:
            missing_check_constraints.append(
                f"missing CHECK constraint: {table}.{name}"
            )

    for name, sql in sorted(db_checks.items()):
        if name not in meta_checks and not any(
            meta_sql.lower() == sql.lower() for meta_sql in meta_checks.values()
        ):
            notes.append(f"extra CHECK constraint: {table}.{name}")


def _pending_column_mismatch(message: str, pending: PendingSchemaChanges) -> bool:
    """True when a column mismatch is one a pending migration redefines."""
    for prefix in ("incorrect column type: ", "incorrect nullability: "):
        if message.startswith(prefix):
            label = message[len(prefix):].split(" (", 1)[0]
            table, _, column = label.partition(".")
            return column in pending.altered_columns.get(table, ())
    return False


def _pending_check_mismatch(message: str, pending: PendingSchemaChanges) -> bool:
    """True when a CHECK mismatch is one a pending migration (re)creates."""
    for prefix in (
        "missing CHECK constraint: ",
        "incorrect CHECK constraint: ",
    ):
        if message.startswith(prefix):
            label = message[len(prefix):].split(" (", 1)[0]
            table, _, name = label.partition(".")
            return name in pending.created_check_constraints.get(table, ())
    return False


def _suppress_pending_changes(
    drift: SchemaDrift,
    pending: PendingSchemaChanges,
) -> SchemaDrift:
    """Remove drift entries that pending migrations are responsible for.

    Everything not explicitly proven to be a pending object is preserved, so a
    genuine missing table, column, index, constraint or altered column is still
    reported and still refuses the upgrade.
    """
    missing_tables = tuple(
        table
        for table in drift.missing_tables
        if table not in pending.created_tables
    )

    missing_columns: dict[str, tuple[str, ...]] = {}
    for table, columns in drift.missing_columns.items():
        remaining = tuple(
            column
            for column in columns
            if column not in pending.added_columns.get(table, ())
        )
        if remaining:
            missing_columns[table] = remaining

    missing_indexes = tuple(
        entry
        for entry in drift.missing_indexes
        if entry
        not in {
            f"missing index: {table}.{name}"
            for table, names in pending.created_indexes.items()
            for name in names
        }
    )

    return SchemaDrift(
        missing_tables=missing_tables,
        missing_columns=missing_columns,
        extra_tables=drift.extra_tables,
        extra_columns=drift.extra_columns,
        column_mismatches=tuple(
            entry
            for entry in drift.column_mismatches
            if not _pending_column_mismatch(entry, pending)
        ),
        missing_indexes=missing_indexes,
        index_mismatches=drift.index_mismatches,
        missing_unique_constraints=drift.missing_unique_constraints,
        missing_foreign_keys=tuple(
            entry
            for entry in drift.missing_foreign_keys
            if entry not in pending.created_foreign_keys
        ),
        missing_check_constraints=tuple(
            entry
            for entry in drift.missing_check_constraints
            if not _pending_check_mismatch(entry, pending)
        ),
        unsupported_checks=drift.unsupported_checks,
        notes=drift.notes,
    )


def schema_drift(
    engine: Engine,
    *,
    pending: PendingSchemaChanges | None = None,
) -> SchemaDrift:
    """Compare the live database with the SQLAlchemy metadata comprehensively.

    When ``pending`` is supplied (pre-upgrade verification only), objects that
    the pending migrations are proven to create or redefine are removed from the
    result. Full verification after the upgrade and at startup must not pass
    ``pending``: it always compares against the complete head metadata.
    """
    inspector = sa.inspect(engine)
    dialect = engine.dialect.name

    unsupported_checks: list[str] = []
    if dialect not in _SUPPORTED_VERIFICATION_DIALECTS:
        unsupported_checks.append(
            f"dialect {dialect!r} cannot be comprehensively verified; "
            "refusing to treat it as safe to use"
        )
    if dialect == "sqlite":
        for table in _expression_index_tables(Base.metadata):
            unsupported_checks.append(
                "dialect 'sqlite' cannot expose expression indexes; "
                f"table {table!r} declares one and cannot be verified"
            )

    db_tables = {
        name
        for name in inspector.get_table_names()
        if not name.startswith(_SQLITE_INTERNAL_PREFIX)
    }
    db_tables.discard(ALEMBIC_VERSION_TABLE)
    metadata_tables = set(Base.metadata.tables)

    missing_tables = tuple(sorted(metadata_tables - db_tables))
    extra_tables = tuple(sorted(db_tables - metadata_tables))

    missing_columns: dict[str, tuple[str, ...]] = {}
    extra_columns: dict[str, tuple[str, ...]] = {}
    column_mismatches: list[str] = []
    missing_indexes: list[str] = []
    index_mismatches: list[str] = []
    missing_unique_constraints: list[str] = []
    missing_foreign_keys: list[str] = []
    missing_check_constraints: list[str] = []
    notes: list[str] = []

    for table in sorted(metadata_tables & db_tables):
        meta_table = Base.metadata.tables[table]
        try:
            _compare_columns(
                table,
                meta_table,
                inspector,
                dialect,
                missing_columns,
                extra_columns,
                column_mismatches,
                notes,
            )
            _compare_indexes(
                table,
                meta_table,
                inspector,
                missing_indexes,
                index_mismatches,
                notes,
            )
            _compare_unique_constraints(
                table,
                meta_table,
                inspector,
                missing_unique_constraints,
                notes,
            )
            _compare_foreign_keys(
                table,
                meta_table,
                inspector,
                missing_foreign_keys,
                notes,
            )
            _compare_check_constraints(
                table,
                meta_table,
                inspector,
                missing_check_constraints,
                notes,
            )
        except NotImplementedError as exc:
            unsupported_checks.append(
                f"table {table!r} could not be fully inspected: {exc}"
            )

    result = SchemaDrift(
        missing_tables=missing_tables,
        missing_columns=missing_columns,
        extra_tables=extra_tables,
        extra_columns=extra_columns,
        column_mismatches=tuple(column_mismatches),
        missing_indexes=tuple(missing_indexes),
        index_mismatches=tuple(index_mismatches),
        missing_unique_constraints=tuple(missing_unique_constraints),
        missing_foreign_keys=tuple(missing_foreign_keys),
        missing_check_constraints=tuple(missing_check_constraints),
        unsupported_checks=tuple(unsupported_checks),
        notes=tuple(notes),
    )
    if pending is not None:
        result = _suppress_pending_changes(result, pending)
    return result


def verify_schema_matches_metadata(engine: Engine) -> SchemaDrift:
    """Raise :class:`SchemaVerificationError` when metadata objects are absent.

    Verification is comprehensive: tables, columns, types, lengths, precision,
    scale, nullability, primary-key membership, server defaults, indexes
    (including uniqueness, column order, expressions and partial predicates),
    unique constraints, foreign keys (including ON DELETE / ON UPDATE) and
    CHECK constraints. If the dialect cannot expose one of these categories the
    database is treated as unverifiable and stamping is refused.
    """
    drift = schema_drift(engine)
    if not drift.is_verifiable:
        raise SchemaVerificationError(
            "Comprehensive schema verification is not supported for this database; "
            "refusing to treat it as safe to use. Repair the verifier or use a "
            f"supported dialect before starting or stamping. {drift.describe()}."
        )
    if not drift.is_complete:
        raise SchemaVerificationError(
            "Database schema does not match the SQLAlchemy metadata; refusing to "
            "treat it as current. Repair the missing or incorrect objects with an "
            "explicit reviewed migration (or restore from backup) before starting "
            f"the API or stamping. {drift.describe()}."
        )
    return drift


# ---------------------------------------------------------------------------
# Migration-specific data validation
#
# Metadata comparison cannot detect data backfills. Each historical data
# invariant is validated explicitly so stamping cannot conceal an unapplied
# data migration.
# ---------------------------------------------------------------------------
# The 0019 migration and the application produce exactly two family formats:
#
# * ``fam_`` + 32 lowercase hex characters (``new_refresh_family_id``), and
# * ``legacy-<user_id>-`` + 32 lowercase hex characters (the 0019 backfill),
#   where ``<user_id>`` must match the row's owner.
#
# ``family_id`` is ``VARCHAR(64) NOT NULL``. Null, empty, truncated, wrongly
# prefixed, non-hex and user-mismatched values are all invalid.
_FAMILY_NEW_RE = re.compile(r"fam_[0-9a-f]{32}")
_FAMILY_LEGACY_RE = re.compile(r"legacy-([0-9]+)-[0-9a-f]{32}")


def is_valid_family_id(family_id: object, user_id: object) -> bool:
    """Return True when a stored refresh-token family identifier is well formed.

    This is the reusable validator for the ``0019_refresh_token_family`` data
    invariant. It never repairs data; callers decide whether to reject or report.
    """
    if not isinstance(family_id, str) or not family_id:
        return False
    if _FAMILY_NEW_RE.fullmatch(family_id) is not None:
        return True
    legacy = _FAMILY_LEGACY_RE.fullmatch(family_id)
    if legacy is None:
        return False
    return str(user_id) == legacy.group(1)


def migration_data_violations(engine: Engine) -> tuple[MigrationDataViolation, ...]:
    """Return migration-specific data invariants that are not satisfied."""
    violations: list[MigrationDataViolation] = []
    inspector = sa.inspect(engine)

    # 0019_refresh_token_family backfills every legacy refresh-token row and then
    # enforces NOT NULL. An adopted, upgraded or started database must already
    # satisfy the full family format, not merely be non-null.
    if inspector.has_table("refresh_tokens"):
        columns = {column["name"] for column in inspector.get_columns("refresh_tokens")}
        # If the table is structurally incomplete, schema verification reports
        # the missing columns; data validation must not crash on them.
        if {"id", "user_id", "family_id"}.issubset(columns):
            invalid_count = 0
            examples: list[str] = []
            with engine.connect() as connection:
                rows = connection.execution_options(stream_results=True).execute(
                    sa.text(
                        "SELECT id, user_id, family_id FROM refresh_tokens"
                    )
                )
                for row in rows:
                    if not is_valid_family_id(row.family_id, row.user_id):
                        invalid_count += 1
                        if len(examples) < 3:
                            examples.append(str(row.id))
            if invalid_count:
                sample = (
                    f" (example ids: {', '.join(examples)})" if examples else ""
                )
                violations.append(
                    MigrationDataViolation(
                        revision="0019_refresh_token_family",
                        description=(
                            f"refresh_tokens.family_id has {invalid_count} row(s) "
                            "without a valid family identifier; the 0019 family "
                            f"invariant is not satisfied{sample}"
                        ),
                    )
                )

    return tuple(violations)


def assert_migration_data_invariants(engine: Engine) -> None:
    """Raise when a migration-specific data invariant is not satisfied."""
    violations = migration_data_violations(engine)
    if violations:
        details = "; ".join(
            f"{violation.revision}: {violation.description}"
            for violation in violations
        )
        raise SchemaVerificationError(
            "Migration-specific data validation failed; refusing to treat the "
            f"database as current. {details}."
        )


# ---------------------------------------------------------------------------
# Revision helpers and stamping
# ---------------------------------------------------------------------------
def alembic_config() -> Config:
    """Return an Alembic config pointed at this checkout's migration scripts."""
    config = Config(str(ALEMBIC_INI))
    config.set_main_option("script_location", str(ALEMBIC_DIR))
    return config


def script_directory() -> ScriptDirectory:
    return ScriptDirectory.from_config(alembic_config())


def head_revision() -> str:
    """Return the single Alembic head revision expected by this codebase."""
    head = script_directory().get_current_head()
    if head is None:
        raise SchemaManagementError(
            "Alembic has no head revision; the migration history is empty."
        )
    return head


def known_revisions() -> frozenset[str]:
    """Return every revision ID present in the migration scripts."""
    return frozenset(
        revision.revision for revision in script_directory().walk_revisions()
    )


# ---------------------------------------------------------------------------
# Pending migration inspection
#
# The historical chain cannot always be replayed from an empty database (the
# legacy ``0002`` revision raises a circular-dependency error on SQLite), so the
# objects a database is expected to gain are read directly from the pending
# migration scripts. Only the ``upgrade()`` bodies are inspected. Anything that
# cannot be resolved statically is a hard error: an incomplete record must never
# widen what pre-upgrade verification accepts.
# ---------------------------------------------------------------------------
_IGNORED_OP_CALLS = frozenset(
    {
        "batch_alter_table",
        "get_bind",
        "get_context",
        "inline_literal",
    }
)

# ``execute`` is deliberately *not* ignored: a dynamic statement can hide DDL.
# Only statements that are provably data-only (DML) are skipped; anything else
# fails closed because the parser cannot know which schema objects it touches.
_SQL_LEADING_KEYWORD_RE = re.compile(r"[A-Za-z]+")
_SAFE_DML_KEYWORDS = frozenset(
    {"SELECT", "INSERT", "UPDATE", "DELETE", "REPLACE", "WITH"}
)


class _UnresolvedMigration(SchemaManagementError):
    """A pending migration operation could not be resolved statically."""


def _attribute_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    return None


def _literal(node: ast.AST, constants: Mapping[str, object]) -> object:
    """Resolve a literal or a module-level string/simple constant."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.Name):
        if node.id in constants:
            return constants[node.id]
        raise _UnresolvedMigration(f"cannot resolve name {node.id!r}")
    if isinstance(node, (ast.List, ast.Tuple)):
        return [_literal(element, constants) for element in node.elts]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        value = _literal(node.operand, constants)
        if isinstance(value, (int, float)):
            return -value
    raise _UnresolvedMigration(
        f"cannot resolve {type(node).__name__} to a literal value"
    )


def _string(node: ast.AST, constants: Mapping[str, object]) -> str:
    value = _literal(node, constants)
    if not isinstance(value, str):
        raise _UnresolvedMigration(f"expected a string, got {type(value).__name__}")
    return value


def _string_list(node: ast.AST, constants: Mapping[str, object]) -> list[str]:
    value = _literal(node, constants)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise _UnresolvedMigration("expected a list of strings")
    return value


def _column_name(node: ast.AST, constants: Mapping[str, object]) -> str:
    """Return the name argument of a ``sa.Column(...)``/``Column(...)`` call."""
    if not isinstance(node, ast.Call) or _attribute_name(node.func) != "Column":
        raise _UnresolvedMigration("expected a Column(...) call")
    if not node.args:
        raise _UnresolvedMigration("Column(...) has no name argument")
    return _string(node.args[0], constants)


def _sql_text(node: ast.AST, constants: Mapping[str, object]) -> str:
    """Resolve a literal SQL string or ``text("...")``/``sa.text("...")`` call."""
    if isinstance(node, ast.Call) and _attribute_name(node.func) == "text":
        if not node.args:
            raise _UnresolvedMigration("text(...) has no SQL argument")
        return _sql_text(node.args[0], constants)
    value = _literal(node, constants)
    if not isinstance(value, str):
        raise _UnresolvedMigration(
            f"expected a literal SQL string, got {type(value).__name__}"
        )
    return value


def _is_safe_dml(sql: str) -> bool:
    """True when ``sql`` provably begins with a data-only statement keyword.

    DDL (``CREATE``/``ALTER``/``DROP``), ``PRAGMA``, ``ATTACH`` and anything that
    cannot be classified are treated as unsafe so the caller fails closed.
    """
    match = _SQL_LEADING_KEYWORD_RE.match(sql.lstrip())
    if match is None:
        return False
    return match.group(0).upper() in _SAFE_DML_KEYWORDS


def _foreign_keys_in_column(
    column_call: ast.AST,
    table: str,
    local_column: str,
    constants: Mapping[str, object],
) -> list[str]:
    """Return descriptions for inline ``ForeignKey`` objects in an ``add_column``.

    Historical batch migrations add columns together with an inline
    ``sa.ForeignKey`` (for example ``0011``/``0012``). Those foreign keys are real
    schema objects, so pre-upgrade verification must suppress them too.
    """
    if not isinstance(column_call, ast.Call):
        return []
    descriptions: list[str] = []
    nodes = list(column_call.args[1:]) + [
        keyword.value for keyword in column_call.keywords if keyword.arg is not None
    ]
    for node in nodes:
        if not (
            isinstance(node, ast.Call)
            and _attribute_name(node.func) == "ForeignKey"
        ):
            continue
        keywords = {
            keyword.arg: keyword.value
            for keyword in node.keywords
            if keyword.arg is not None
        }
        if node.args:
            target_node = node.args[0]
        elif "column" in keywords:
            target_node = keywords["column"]
        else:
            raise _UnresolvedMigration("ForeignKey(...) has no target column")
        target = _string(target_node, constants)
        parts = target.split(".")
        if len(parts) < 2:
            raise _UnresolvedMigration(
                f"ForeignKey target {target!r} is not in table.column form"
            )
        ondelete = (
            _string(keywords["ondelete"], constants) if "ondelete" in keywords else None
        )
        onupdate = (
            _string(keywords["onupdate"], constants) if "onupdate" in keywords else None
        )
        descriptions.append(
            _foreign_key_description(
                table,
                [local_column],
                parts[-2],
                [parts[-1]],
                ondelete,
                onupdate,
            )
        )
    return descriptions


def _batch_foreign_key_description(
    call: ast.Call,
    table: str,
    constants: Mapping[str, object],
) -> str:
    """Resolve a batch ``create_foreign_key`` call, positional or keyword.

    Alembic's batch signature is ``(constraint_name, referent_table, local_cols,
    remote_cols, ...)`` with the source table implied by the enclosing batch
    context. When ``constraint_name`` is passed as a keyword the positional
    arguments start at ``referent_table`` instead.
    """
    keywords = {
        keyword.arg: keyword.value
        for keyword in call.keywords
        if keyword.arg is not None
    }
    positional = list(call.args)

    def resolve(name: str, index: int) -> ast.AST:
        if name in keywords:
            return keywords[name]
        if index < len(positional) and positional[index] is not None:
            return positional[index]
        raise _UnresolvedMigration(
            f"create_foreign_key(...) does not declare {name!r}"
        )

    offset = 0 if "constraint_name" in keywords else 1
    referent = _string(resolve("referent_table", offset), constants)
    local = _string_list(resolve("local_cols", offset + 1), constants)
    remote = _string_list(resolve("remote_cols", offset + 2), constants)
    ondelete = _string(keywords["ondelete"], constants) if "ondelete" in keywords else None
    onupdate = _string(keywords["onupdate"], constants) if "onupdate" in keywords else None
    return _foreign_key_description(table, local, referent, remote, ondelete, onupdate)


def _module_constants(tree: ast.Module) -> dict[str, object]:
    constants: dict[str, object] = {}
    for statement in tree.body:
        if not isinstance(statement, ast.Assign) or len(statement.targets) != 1:
            continue
        target = statement.targets[0]
        if not isinstance(target, ast.Name):
            continue
        try:
            constants[target.id] = _literal(statement.value, constants)
        except _UnresolvedMigration:
            continue
    return constants


def _collect_pending_operations(
    body: list[ast.stmt],
    *,
    constants: Mapping[str, object],
    batch_table: str | None,
    batch_var: str | None,
    created_tables: set[str],
    added_columns: dict[str, set[str]],
    created_indexes: dict[str, set[str]],
    altered_columns: dict[str, set[str]],
    created_foreign_keys: set[str],
    created_check_constraints: dict[str, set[str]],
) -> None:
    def add_column(table: str, column: str) -> None:
        added_columns.setdefault(table, set()).add(column)

    def add_index(table: str, name: str) -> None:
        created_indexes.setdefault(table, set()).add(name)

    def alter_column(table: str, column: str) -> None:
        altered_columns.setdefault(table, set()).add(column)

    for statement in body:
        if isinstance(statement, ast.With):
            nested_table = batch_table
            nested_var = batch_var
            for item in statement.items:
                expression = item.context_expr
                if (
                    isinstance(expression, ast.Call)
                    and _attribute_name(expression.func) == "batch_alter_table"
                ):
                    nested_table = _string(expression.args[0], constants)
                    nested_var = (
                        item.optional_vars.id
                        if isinstance(item.optional_vars, ast.Name)
                        else None
                    )
            _collect_pending_operations(
                statement.body,
                constants=constants,
                batch_table=nested_table,
                batch_var=nested_var,
                created_tables=created_tables,
                added_columns=added_columns,
                created_indexes=created_indexes,
                altered_columns=altered_columns,
                created_foreign_keys=created_foreign_keys,
                created_check_constraints=created_check_constraints,
            )
            continue
        if isinstance(statement, (ast.If, ast.For, ast.While, ast.AsyncFor)):
            _collect_pending_operations(
                statement.body,
                constants=constants,
                batch_table=batch_table,
                batch_var=batch_var,
                created_tables=created_tables,
                added_columns=added_columns,
                created_indexes=created_indexes,
                altered_columns=altered_columns,
                created_foreign_keys=created_foreign_keys,
                created_check_constraints=created_check_constraints,
            )
            _collect_pending_operations(
                getattr(statement, "orelse", []),
                constants=constants,
                batch_table=batch_table,
                batch_var=batch_var,
                created_tables=created_tables,
                added_columns=added_columns,
                created_indexes=created_indexes,
                altered_columns=altered_columns,
                created_foreign_keys=created_foreign_keys,
                created_check_constraints=created_check_constraints,
            )
            continue
        if isinstance(statement, ast.Try):
            for block in (
                statement.body,
                *[handler.body for handler in statement.handlers],
                statement.orelse,
                statement.finalbody,
            ):
                _collect_pending_operations(
                    block,
                    constants=constants,
                    batch_table=batch_table,
                    batch_var=batch_var,
                    created_tables=created_tables,
                    added_columns=added_columns,
                    created_indexes=created_indexes,
                    altered_columns=altered_columns,
                    created_foreign_keys=created_foreign_keys,
                    created_check_constraints=created_check_constraints,
                )
            continue
        if not isinstance(statement, ast.Expr) or not isinstance(
            statement.value, ast.Call
        ):
            continue

        call = statement.value
        # ``op.execute(...)`` and ``bind.execute(...)`` can hide schema changes in
        # dynamic SQL. Accept only statements that are provably data-only; fail
        # closed for DDL, PRAGMA or anything that cannot be resolved statically.
        if isinstance(call.func, ast.Attribute) and call.func.attr == "execute":
            if not call.args:
                raise _UnresolvedMigration(
                    "execute(...) has no SQL argument in a pending migration; "
                    "refusing to guess which schema objects it affects"
                )
            sql = _sql_text(call.args[0], constants)
            if not _is_safe_dml(sql):
                raise _UnresolvedMigration(
                    "execute(...) in a pending migration runs non-DML SQL "
                    f"({sql.strip()[:60]!r}); refusing to guess which schema "
                    "objects it affects"
                )
            continue

        if not isinstance(call.func, ast.Attribute) or not isinstance(
            call.func.value, ast.Name
        ):
            continue
        root = call.func.value.id
        operation = call.func.attr

        if root == batch_var and batch_table is not None:
            if operation == "add_column":
                local_column = _column_name(call.args[0], constants)
                add_column(batch_table, local_column)
                for description in _foreign_keys_in_column(
                    call.args[0], batch_table, local_column, constants
                ):
                    created_foreign_keys.add(description)
            elif operation == "create_index":
                add_index(batch_table, _string(call.args[0], constants))
            elif operation == "alter_column":
                alter_column(batch_table, _string(call.args[0], constants))
            elif operation == "create_check_constraint":
                name = _string(call.args[0], constants)
                created_check_constraints.setdefault(batch_table, set()).add(name)
            elif operation == "create_foreign_key":
                created_foreign_keys.add(
                    _batch_foreign_key_description(call, batch_table, constants)
                )
            elif operation in {
                "drop_column",
                "drop_index",
                "drop_constraint",
                "drop_table",
            }:
                continue
            else:
                raise _UnresolvedMigration(
                    f"unsupported batch operation {operation!r} in a pending "
                    "migration; refusing to guess which schema objects it affects"
                )
            continue

        if root == "op":
            if operation in _IGNORED_OP_CALLS:
                continue
            if operation == "create_table":
                created_tables.add(_string(call.args[0], constants))
            elif operation == "add_column":
                table = _string(call.args[0], constants)
                local_column = _column_name(call.args[1], constants)
                add_column(table, local_column)
                for description in _foreign_keys_in_column(
                    call.args[1], table, local_column, constants
                ):
                    created_foreign_keys.add(description)
            elif operation == "create_index":
                add_index(
                    _string(call.args[1], constants),
                    _string(call.args[0], constants),
                )
            elif operation == "alter_column":
                alter_column(
                    _string(call.args[0], constants),
                    _string(call.args[1], constants),
                )
            elif operation in {
                "drop_column",
                "drop_index",
                "drop_constraint",
                "drop_table",
            }:
                continue
            else:
                raise _UnresolvedMigration(
                    f"unsupported operation {operation!r} in a pending migration; "
                    "refusing to guess which schema objects it affects"
                )
            continue

        # Calls on any other object (for example ``sa.inspect``) cannot declare
        # schema objects and are deliberately ignored. ``*.execute`` is handled
        # above and always fails closed for non-DML SQL.


def _pending_migration_paths(current: str) -> list[Path]:
    script = script_directory()
    revisions = list(script.walk_revisions())
    revision_ids = [revision.revision for revision in revisions]
    if current not in revision_ids:
        raise SchemaManagementError(
            f"Database records unknown revision {current!r}; cannot determine the "
            "pending migrations."
        )
    # ``walk_revisions`` is newest-first, so everything before ``current`` is a
    # pending revision that will run during the upgrade.
    pending: list[Path] = []
    for revision in revisions[: revision_ids.index(current)]:
        path = Path(revision.path)
        pending.append(path if path.is_absolute() else ALEMBIC_DIR / path)
    return pending


def pending_schema_changes(current: str) -> PendingSchemaChanges:
    """Derive the schema objects that migrations after ``current`` will change.

    Only ``upgrade()`` bodies are inspected. If a pending migration performs an
    operation that cannot be resolved statically, a :class:`SchemaManagementError`
    is raised so pre-upgrade verification fails closed instead of guessing.
    """
    created_tables: set[str] = set()
    added_columns: dict[str, set[str]] = {}
    created_indexes: dict[str, set[str]] = {}
    altered_columns: dict[str, set[str]] = {}
    created_foreign_keys: set[str] = set()
    created_check_constraints: dict[str, set[str]] = {}

    for path in _pending_migration_paths(current):
        tree = ast.parse(
            path.read_text(encoding="utf-8-sig"), filename=str(path)
        )
        upgrades = [
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "upgrade"
        ]
        if not upgrades:
            raise _UnresolvedMigration(
                f"pending migration {path.name!r} has no upgrade() function"
            )
        _collect_pending_operations(
            upgrades[0].body,
            constants=_module_constants(tree),
            batch_table=None,
            batch_var=None,
            created_tables=created_tables,
            added_columns=added_columns,
            created_indexes=created_indexes,
            altered_columns=altered_columns,
            created_foreign_keys=created_foreign_keys,
            created_check_constraints=created_check_constraints,
        )

    return PendingSchemaChanges(
        created_tables=frozenset(created_tables),
        added_columns={
            table: frozenset(columns) for table, columns in added_columns.items()
        },
        created_indexes={
            table: frozenset(names) for table, names in created_indexes.items()
        },
        altered_columns={
            table: frozenset(columns) for table, columns in altered_columns.items()
        },
        created_foreign_keys=frozenset(created_foreign_keys),
        created_check_constraints={
            table: frozenset(names)
            for table, names in created_check_constraints.items()
        },
    )


def current_revision(engine: Engine) -> str | None:
    """Return the revision recorded in the database, or ``None`` when unstamped."""
    with engine.connect() as connection:
        return MigrationContext.configure(connection).get_current_revision()


def database_is_empty(engine: Engine) -> bool:
    """Return True only when the database has no application tables or views.

    SQLite internal objects (``sqlite_sequence`` etc.) are ignored. The presence
    of ``alembic_version`` or any other table makes the database non-empty.
    """
    inspector = sa.inspect(engine)
    tables = [
        name
        for name in inspector.get_table_names()
        if not name.startswith(_SQLITE_INTERNAL_PREFIX)
    ]
    if tables:
        return False
    try:
        views = inspector.get_view_names()
    except NotImplementedError:  # pragma: no cover - defensive for exotic dialects
        views = []
    return not views


def existing_schema_objects(engine: Engine) -> tuple[str, ...]:
    """Return the non-internal table names currently present in the database."""
    inspector = sa.inspect(engine)
    return tuple(
        sorted(
            name
            for name in inspector.get_table_names()
            if not name.startswith(_SQLITE_INTERNAL_PREFIX)
        )
    )


def _stamp_head_after_verification(
    engine: Engine, *, allow_known_behind: bool
) -> tuple[str | None, str]:
    """Verify the live schema and data, then record the Alembic head revision.

    Returns ``(previous_revision, head_revision)``. Verification and
    migration-aware data validation complete *before* the transaction that
    writes ``alembic_version``, so a failed check never modifies the recorded
    revision.

    A known-but-behind revision is rejected unless ``allow_known_behind`` is
    explicitly set by the bootstrap path. Ordinary recovery must never skip
    pending migrations; use ``manage_db upgrade`` for that.
    """
    verify_schema_matches_metadata(engine)
    assert_migration_data_invariants(engine)

    config = alembic_config()
    script = ScriptDirectory.from_config(config)
    head = script.get_current_head()
    if head is None:
        raise SchemaManagementError(
            "Alembic has no head revision; cannot stamp the database."
        )
    revisions = {revision.revision for revision in script.walk_revisions()}

    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        previous = context.get_current_revision()
        if previous is not None and previous not in revisions:
            raise SchemaManagementError(
                f"Database records unknown revision {previous!r}; refusing to "
                "overwrite it with the current head."
            )
        if previous is not None and previous != head and not allow_known_behind:
            raise SchemaManagementError(
                f"Database records known revision {previous!r} but the code head "
                f"is {head!r}. `stamp-head` cannot skip pending migrations; run "
                "`python -m backend.scripts.manage_db upgrade` instead."
            )
        if previous != head:
            context.stamp(script, head)

    logger.info(
        "Stamped database at Alembic head %s after comprehensive schema and data "
        "verification (was %s).",
        head,
        previous,
    )
    return previous, head


def stamp_head_after_verification(engine: Engine) -> tuple[str | None, str]:
    """Recovery path: verify, then stamp head; refuse known-but-behind revisions.

    Use this for a complete schema whose ``alembic_version`` row is missing or
    unknown. A database that records a known older revision must be advanced
    with ``manage_db upgrade`` so the intervening migrations actually run.
    """
    return _stamp_head_after_verification(engine, allow_known_behind=False)


def stamp_head_after_bootstrap_verification(engine: Engine) -> tuple[str | None, str]:
    """Bootstrap-only stamping path.

    ``bootstrap`` has just applied ``0001_baseline`` from the current SQLAlchemy
    metadata, so the live schema is already the current schema. The only
    "pending" revisions are historical DDL migrations already represented in
    metadata plus ``0019``, whose data invariant is validated here. This helper
    is intentionally separate from the operator-facing ``stamp-head`` command.
    """
    return _stamp_head_after_verification(engine, allow_known_behind=True)


def assert_schema_at_head(engine: Engine) -> str:
    """Return the head revision or raise with an actionable remediation message."""
    head = head_revision()
    current = current_revision(engine)

    if current == head:
        return head

    if current is None:
        raise SchemaNotAtHeadError(
            "Database has no Alembic revision recorded. Initialise it explicitly "
            "before starting the API: run "
            "`python -m backend.scripts.manage_db bootstrap` for a fresh install, "
            "`python -m backend.scripts.manage_db bootstrap --adopt-existing` for "
            "an existing complete schema, or "
            "`python -m backend.scripts.manage_db upgrade` for an existing "
            "database."
        )

    raise SchemaNotAtHeadError(
        f"Database schema is at revision {current!r} but the application requires "
        f"{head!r}. Run `python -m backend.scripts.manage_db upgrade` before "
        "starting the API."
    )
