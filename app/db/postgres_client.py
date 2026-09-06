import json
import re
from contextlib import contextmanager
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

import psycopg2
import psycopg2.extras
from psycopg2 import sql


@dataclass
class QueryResult:
    data: list[dict[str, Any]] = field(default_factory=list)


def _quote_table(name: str) -> str:
    if re.match(r"^[a-z_][a-z0-9_]*$", name):
        return name
    return f'"{name}"'


def _adapt_value(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return psycopg2.extras.Json(value)
    return value


class PostgresTableQuery:
    def __init__(self, pool: "PostgresClient", table_name: str):
        self._pool = pool
        self._table = _quote_table(table_name)
        self._select = "*"
        self._filters: list[tuple[str, str, Any]] = []
        self._limit: int | None = None
        self._operation: str | None = None
        self._payload: dict[str, Any] | list[dict[str, Any]] | None = None
        self._on_conflict: str | None = None

    def select(self, columns: str = "*") -> "PostgresTableQuery":
        self._operation = "select"
        self._select = columns
        return self

    def insert(self, payload: dict[str, Any]) -> "PostgresTableQuery":
        self._operation = "insert"
        self._payload = payload
        return self

    def upsert(
        self, payload: dict[str, Any], on_conflict: str | None = None
    ) -> "PostgresTableQuery":
        self._operation = "upsert"
        self._payload = payload
        self._on_conflict = on_conflict
        return self

    def update(self, payload: dict[str, Any]) -> "PostgresTableQuery":
        self._operation = "update"
        self._payload = payload
        return self

    def delete(self) -> "PostgresTableQuery":
        self._operation = "delete"
        return self

    def eq(self, column: str, value: Any) -> "PostgresTableQuery":
        self._filters.append((column, "=", value))
        return self

    def neq(self, column: str, value: Any) -> "PostgresTableQuery":
        self._filters.append((column, "!=", value))
        return self

    def is_(self, column: str, value: str) -> "PostgresTableQuery":
        if value == "null":
            self._filters.append((column, "IS", None))
        else:
            self._filters.append((column, "IS", value))
        return self

    def in_(self, column: str, values: list[Any]) -> "PostgresTableQuery":
        self._filters.append((column, "IN", values))
        return self

    def limit(self, count: int) -> "PostgresTableQuery":
        self._limit = count
        return self

    def _build_where(self) -> tuple[str, list[Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        for column, op, value in self._filters:
            if op == "IS" and value is None:
                clauses.append(f'"{column}" IS NULL')
            elif op == "IN":
                placeholders = ", ".join(["%s"] * len(value))
                clauses.append(f'"{column}" IN ({placeholders})')
                params.extend(value)
            else:
                clauses.append(f'"{column}" {op} %s')
                params.append(value)
        if not clauses:
            return "", params
        return " WHERE " + " AND ".join(clauses), params

    def execute(self) -> QueryResult:
        if self._operation == "select":
            return self._execute_select()
        if self._operation == "insert":
            return self._execute_insert()
        if self._operation == "upsert":
            return self._execute_upsert()
        if self._operation == "update":
            return self._execute_update()
        if self._operation == "delete":
            return self._execute_delete()
        raise ValueError("No operation defined on query")

    def _execute_select(self) -> QueryResult:
        where_sql, params = self._build_where()
        limit_sql = f" LIMIT {self._limit}" if self._limit is not None else ""
        query = f"SELECT {self._select} FROM {self._table}{where_sql}{limit_sql}"
        rows = self._pool.fetchall(query, params)
        return QueryResult(data=rows)

    def _execute_insert(self) -> QueryResult:
        assert isinstance(self._payload, dict)
        columns = list(self._payload.keys())
        values = [_adapt_value(self._payload[col]) for col in columns]
        cols_sql = ", ".join(f'"{c}"' for c in columns)
        placeholders = ", ".join(["%s"] * len(columns))
        query = (
            f"INSERT INTO {self._table} ({cols_sql}) "
            f"VALUES ({placeholders}) RETURNING *"
        )
        rows = self._pool.fetchall(query, values)
        return QueryResult(data=rows)

    def _execute_upsert(self) -> QueryResult:
        assert isinstance(self._payload, dict)
        columns = list(self._payload.keys())
        values = [_adapt_value(self._payload[col]) for col in columns]
        cols_sql = ", ".join(f'"{c}"' for c in columns)
        placeholders = ", ".join(["%s"] * len(columns))
        conflict_col = self._on_conflict or columns[0]
        updates = ", ".join(
            f'"{c}" = EXCLUDED."{c}"' for c in columns if c != conflict_col
        )
        query = (
            f"INSERT INTO {self._table} ({cols_sql}) VALUES ({placeholders}) "
            f'ON CONFLICT ("{conflict_col}") DO UPDATE SET {updates} RETURNING *'
        )
        rows = self._pool.fetchall(query, values)
        return QueryResult(data=rows)

    def _execute_update(self) -> QueryResult:
        assert isinstance(self._payload, dict)
        set_parts = [f'"{k}" = %s' for k in self._payload]
        values = [_adapt_value(v) for v in self._payload.values()]
        where_sql, where_params = self._build_where()
        query = f"UPDATE {self._table} SET {', '.join(set_parts)}{where_sql} RETURNING *"
        rows = self._pool.fetchall(query, values + where_params)
        return QueryResult(data=rows)

    def _execute_delete(self) -> QueryResult:
        where_sql, params = self._build_where()
        query = f"DELETE FROM {self._table}{where_sql} RETURNING *"
        rows = self._pool.fetchall(query, params)
        return QueryResult(data=rows)


class PostgresRpcQuery:
    def __init__(self, pool: "PostgresClient", function_name: str, params: dict[str, Any]):
        self._pool = pool
        self._function_name = function_name
        self._params = params

    def execute(self) -> QueryResult:
        keys = list(self._params.keys())
        values: list[Any] = []
        placeholders: list[str] = []

        for key in keys:
            value = self._params[key]
            if key == "query_embedding" and isinstance(value, list):
                placeholders.append("%s::vector")
                values.append(str(value))
            else:
                placeholders.append("%s")
                values.append(_adapt_value(value))

        query = (
            f"SELECT * FROM {self._function_name}("
            + ", ".join(placeholders)
            + ")"
        )
        rows = self._pool.fetchall(query, values)
        return QueryResult(data=rows)


class PostgresClient:
    def __init__(self, database_url: str):
        self._database_url = database_url
        self._sslmode = "prefer"
        if "localhost" in database_url or "127.0.0.1" in database_url:
            self._sslmode = "disable"

    @contextmanager
    def _connection(self):
        conn = psycopg2.connect(self._database_url, sslmode=self._sslmode)
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def fetchall(self, query: str, params: list[Any] | None = None) -> list[dict[str, Any]]:
        with self._connection() as conn:
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(query, params or [])
                rows = cur.fetchall()
                return [dict(row) for row in rows]

    def table(self, table_name: str) -> PostgresTableQuery:
        return PostgresTableQuery(self, table_name)

    def rpc(self, function_name: str, params: dict[str, Any]) -> PostgresRpcQuery:
        return PostgresRpcQuery(self, function_name, params)


@lru_cache
def get_postgres_client(database_url: str) -> PostgresClient:
    return PostgresClient(database_url)
