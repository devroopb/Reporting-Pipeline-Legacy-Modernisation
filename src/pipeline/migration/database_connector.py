
from __future__ import annotations

import re
import sqlite3
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Mapping, Sequence


class DatabaseConnector(ABC):
    """Common interface for supported database destinations."""

    dialect = "generic"

    TYPE_MAPPING = {}

    def __init__(self, **config):
        self.config = config

    @abstractmethod
    def connect(self):
        """Establish a database connection."""
        raise NotImplementedError

    def quote_identifier(self, identifier: str) -> str:
        """Validate and quote a SQL identifier."""

        if not isinstance(identifier, str):
            raise ValueError("SQL identifiers must be strings.")

        identifier = identifier.strip()

        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", identifier):
            raise ValueError(f"Invalid SQL identifier: {identifier!r}")

        if self.dialect == "sqlserver":
            return f"[{identifier}]"

        return f'"{identifier}"'

    def _execute(self, connection, sql, parameters=None):
        cursor = connection.cursor()

        if parameters is None:
            cursor.execute(sql)
        else:
            cursor.execute(sql, parameters)

        return cursor

    
    def _placeholder(self, position: int) -> str:
        if self.dialect in ("sqlite", "sqlserver"):
            return "?"

        if self.dialect == "oracle":
            return f":{position}"

        return "%s"


    def _normalise_schema(
        self,
        target_schema: Any,
        dataframe_columns: Sequence[str],
    ) -> list[dict]:
        """Normalise supported target schema representations."""

        if isinstance(target_schema, Mapping):
            if isinstance(target_schema.get("columns"), (list, tuple)):
                raw_fields = target_schema["columns"]
            elif isinstance(target_schema.get("fields"), (list, tuple)):
                raw_fields = target_schema["fields"]
            else:
                raw_fields = []

                for name, definition in target_schema.items():
                    if isinstance(definition, Mapping):
                        field = dict(definition)
                        field.setdefault("name", name)
                    elif isinstance(definition, str):
                        field = {"name": name, "type": definition}
                    else:
                        field = {"name": name}

                    raw_fields.append(field)

        elif isinstance(target_schema, (list, tuple)):
            raw_fields = list(target_schema)
        else:
            raw_fields = []

        fields = []

        for item in raw_fields:
            if isinstance(item, str):
                definition = {"name": item}
            elif isinstance(item, Mapping):
                definition = dict(item)
            else:
                continue

            name = (
                definition.get("name")
                or definition.get("field")
                or definition.get("target_field")
                or definition.get("column")
            )

            if not name:
                continue

            fields.append({
                "name": str(name),
                "type": (
                    definition.get("data_type")
                    or definition.get("type")
                    or definition.get("dtype")
                    or "string"
                ),
                "nullable": definition.get("nullable", True),
                "unique": definition.get("unique", False),
                "primary_key": (
                    definition.get("primary_key", False)
                    or definition.get("is_primary_key", False)
                ),
            })

        if not fields:
            fields = [
                {
                    "name": str(column),
                    "type": "string",
                    "nullable": True,
                    "unique": False,
                    "primary_key": False,
                }
                for column in dataframe_columns
            ]

        names = [field["name"] for field in fields]

        if len(names) != len(set(names)):
            raise ValueError("Target schema contains duplicate columns.")

        return fields

    def _column_type(self, declared_type: Any) -> str:
        normalised = str(declared_type).strip().lower()
        base_type = normalised.split("(", maxsplit=1)[0].strip()

        return self.TYPE_MAPPING.get(base_type, self.TYPE_MAPPING["default"])

    def create_table(
        self,
        connection,
        table_name: str,
        target_schema: Any,
        dataframe_columns: Sequence[str],
    ) -> None:
        """Create a destination table using the target schema."""

        table = self.quote_identifier(table_name)

        fields = self._normalise_schema(
            target_schema,
            dataframe_columns,
        )

        definitions = []
        primary_keys = []
        unique_columns = []

        for field in fields:
            column = self.quote_identifier(field["name"])
            sql_type = self._column_type(field["type"])

            definition = f"{column} {sql_type}"

            if field["primary_key"]:
                primary_keys.append(column)
            elif not field["nullable"]:
                definition += " NOT NULL"

            if field["unique"] and not field["primary_key"]:
                unique_columns.append(column)

            definitions.append(definition)

        if primary_keys:
            definitions.append(
                f"PRIMARY KEY ({', '.join(primary_keys)})"
            )

        for column in unique_columns:
            definitions.append(f"UNIQUE ({column})")

        if not definitions:
            raise ValueError("Cannot create a table without columns.")

        body = ", ".join(definitions)

        if self.dialect in ("sqlite", "mysql"):
            sql = f"CREATE TABLE IF NOT EXISTS {table} ({body})"

        elif self.dialect == "postgresql":
            sql = f"CREATE TABLE IF NOT EXISTS {table} ({body})"

        elif self.dialect == "sqlserver":
            sql = (
                f"IF OBJECT_ID(N'{table_name}', N'U') IS NULL "
                f"CREATE TABLE {table} ({body})"
            )

        elif self.dialect == "oracle":
            sql = f"CREATE TABLE {table} ({body})"

        else:
            raise ValueError(f"Unsupported dialect: {self.dialect}")

        try:
            self._execute(connection, sql)
        except Exception as error:
            # Oracle does not support CREATE TABLE IF NOT EXISTS.
            # ORA-00955 means the destination table already exists.
            if self.dialect == "oracle" and "ORA-00955" in str(error):
                return
            raise

    def insert_record(
        self,
        connection,
        table_name: str,
        record: Mapping[str, Any],
    ) -> None:
        """Insert one record using parameterised SQL."""

        if not record:
            raise ValueError("Cannot insert an empty record.")

        table = self.quote_identifier(table_name)
        columns = list(record.keys())

        quoted_columns = [
            self.quote_identifier(str(column))
            for column in columns
        ]

        placeholders = ", ".join(
            self._placeholder(index + 1)
            for index in range(len(columns))
        )

        sql = (
            f"INSERT INTO {table} "
            f"({', '.join(quoted_columns)}) "
            f"VALUES ({placeholders})"
        )

        values = tuple(
            self._convert_value(record[column])
            for column in columns
        )

        self._execute(connection, sql, values)

    def _convert_value(self, value):
        """Convert common Python values into database-compatible values."""

        import json
        import pandas as pd
        from datetime import date, datetime
        from decimal import Decimal

        if value is None:
            return None

        if isinstance(value, (dict, list, tuple)):
            return json.dumps(value, default=str, ensure_ascii=False)

        if isinstance(value, Decimal):
            return str(value)

        if isinstance(value, (datetime, date, pd.Timestamp)):
            return value.to_pydatetime() if isinstance(value, pd.Timestamp) else value

        if isinstance(value, pd.Timedelta):
            return str(value)

        try:
            missing = pd.isna(value)
            if hasattr(missing, "item"):
                missing = missing.item()
            if isinstance(missing, bool) and missing:
                return None
        except (TypeError, ValueError):
            pass

        if hasattr(value, "item"):
            try:
                value = value.item()
            except (TypeError, ValueError):
                pass

        if isinstance(value, bool):
            return int(value) if self.dialect == "sqlite" else value

        return value

    def get_record_count(self, connection, table_name: str) -> int:
        table = self.quote_identifier(table_name)
        cursor = self._execute(
            connection,
            f"SELECT COUNT(*) FROM {table}",
        )
        return int(cursor.fetchone()[0])

    def get_table_columns(self, connection, table_name: str) -> list[str]:
        if self.dialect == "sqlite":
            cursor = self._execute(
                connection,
                f"PRAGMA table_info({self.quote_identifier(table_name)})",
            )
            return [row[1] for row in cursor.fetchall()]

        if self.dialect == "postgresql":
            cursor = self._execute(
                connection,
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = current_schema()
                  AND table_name = %s
                ORDER BY ordinal_position
                """,
                (table_name,),
            )

        elif self.dialect == "mysql":
            cursor = self._execute(
                connection,
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = DATABASE()
                  AND table_name = %s
                ORDER BY ordinal_position
                """,
                (table_name,),
            )

        elif self.dialect == "sqlserver":
            cursor = self._execute(
                connection,
                """
                SELECT COLUMN_NAME
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE TABLE_NAME = ?
                ORDER BY ORDINAL_POSITION
                """,
                (table_name,),
            )

        elif self.dialect == "oracle":
            cursor = self._execute(
                connection,
                """
                SELECT COLUMN_NAME
                FROM USER_TAB_COLUMNS
                WHERE TABLE_NAME = :1
                ORDER BY COLUMN_ID
                """,
                (table_name.upper(),),
            )

        else:
            raise ValueError("Unsupported database dialect.")

        return [row[0] for row in cursor.fetchall()]

    def table_exists(self, connection, table_name: str) -> bool:
        try:
            self.get_table_columns(connection, table_name)
            return True
        except Exception:
            return False


class SQLiteConnector(DatabaseConnector):
    dialect = "sqlite"

    TYPE_MAPPING = {
        "string": "TEXT", "str": "TEXT", "text": "TEXT",
        "varchar": "TEXT", "char": "TEXT",
        "integer": "INTEGER", "int": "INTEGER",
        "bigint": "INTEGER", "smallint": "INTEGER",
        "boolean": "INTEGER", "bool": "INTEGER",
        "float": "REAL", "double": "REAL", "real": "REAL",
        "decimal": "NUMERIC", "numeric": "NUMERIC",
        "number": "NUMERIC", "date": "TEXT",
        "datetime": "TEXT", "timestamp": "TEXT",
        "blob": "BLOB", "binary": "BLOB",
        "default": "TEXT",
    }

    def __init__(self, database_path="data/migration.db", **kwargs):
        super().__init__(database_path=database_path, **kwargs)
        self.database_path = str(database_path)

    def connect(self):
        if self.database_path != ":memory:":
            Path(self.database_path).parent.mkdir(
                parents=True,
                exist_ok=True,
            )

        connection = sqlite3.connect(
            self.database_path,
            timeout=30,
        )
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection


class PostgreSQLConnector(DatabaseConnector):
    dialect = "postgresql"

    TYPE_MAPPING = {
        "string": "TEXT", "str": "TEXT", "text": "TEXT",
        "varchar": "VARCHAR(255)", "char": "CHAR(1)",
        "integer": "INTEGER", "int": "INTEGER",
        "bigint": "BIGINT", "smallint": "SMALLINT",
        "boolean": "BOOLEAN", "bool": "BOOLEAN",
        "float": "DOUBLE PRECISION", "double": "DOUBLE PRECISION",
        "real": "REAL", "decimal": "NUMERIC", "numeric": "NUMERIC",
        "number": "NUMERIC", "date": "DATE",
        "datetime": "TIMESTAMP", "timestamp": "TIMESTAMP",
        "default": "TEXT",
    }

    def connect(self):
        try:
            import psycopg
        except ImportError as error:
            raise ImportError(
                "PostgreSQL driver missing. Install with: "
                "pip install psycopg[binary]"
            ) from error

        return psycopg.connect(
            host=self.config["host"],
            port=self.config.get("port", 5432),
            dbname=self.config["database"],
            user=self.config["username"],
            password=self.config["password"],
            connect_timeout=15,
        )


class MySQLConnector(DatabaseConnector):
    dialect = "mysql"

    TYPE_MAPPING = {
        "string": "TEXT", "str": "TEXT", "text": "TEXT",
        "varchar": "VARCHAR(255)", "char": "CHAR(1)",
        "integer": "INT", "int": "INT",
        "bigint": "BIGINT", "smallint": "SMALLINT",
        "boolean": "BOOLEAN", "bool": "BOOLEAN",
        "float": "FLOAT", "double": "DOUBLE", "real": "DOUBLE",
        "decimal": "DECIMAL(18,6)", "numeric": "DECIMAL(18,6)",
        "number": "DECIMAL(18,6)", "date": "DATE",
        "datetime": "DATETIME", "timestamp": "TIMESTAMP",
        "default": "TEXT",
    }

    def connect(self):
        try:
            import pymysql
        except ImportError as error:
            raise ImportError(
                "MySQL driver missing. Install with: pip install pymysql"
            ) from error

        return pymysql.connect(
            host=self.config["host"],
            port=int(self.config.get("port", 3306)),
            database=self.config["database"],
            user=self.config["username"],
            password=self.config["password"],
            connect_timeout=15,
            charset="utf8mb4",
        )


class SQLServerConnector(DatabaseConnector):
    dialect = "sqlserver"

    TYPE_MAPPING = {
        "string": "NVARCHAR(MAX)", "str": "NVARCHAR(MAX)",
        "text": "NVARCHAR(MAX)", "varchar": "NVARCHAR(255)",
        "char": "NCHAR(1)", "integer": "INT", "int": "INT",
        "bigint": "BIGINT", "smallint": "SMALLINT",
        "boolean": "BIT", "bool": "BIT",
        "float": "FLOAT", "double": "FLOAT", "real": "REAL",
        "decimal": "DECIMAL(18,6)", "numeric": "DECIMAL(18,6)",
        "number": "DECIMAL(18,6)", "date": "DATE",
        "datetime": "DATETIME2", "timestamp": "DATETIME2",
        "default": "NVARCHAR(MAX)",
    }

    def connect(self):
        try:
            import pyodbc
        except ImportError as error:
            raise ImportError(
                "SQL Server driver missing. Install with: pip install pyodbc"
            ) from error

        driver = self.config.get(
            "driver",
            "ODBC Driver 18 for SQL Server",
        )

        connection_string = (
            f"DRIVER={{{driver}}};"
            f"SERVER={self.config['host']},{self.config.get('port', 1433)};"
            f"DATABASE={self.config['database']};"
            f"UID={self.config['username']};"
            f"PWD={self.config['password']};"
            "Encrypt=yes;"
            "TrustServerCertificate=yes;"
            "Connection Timeout=15;"
        )

        return pyodbc.connect(connection_string)


class OracleConnector(DatabaseConnector):
    dialect = "oracle"

    TYPE_MAPPING = {
        "string": "VARCHAR2(4000)", "str": "VARCHAR2(4000)",
        "text": "CLOB", "varchar": "VARCHAR2(255)",
        "char": "CHAR(1)", "integer": "NUMBER(10)",
        "int": "NUMBER(10)", "bigint": "NUMBER(19)",
        "smallint": "NUMBER(5)", "boolean": "NUMBER(1)",
        "bool": "NUMBER(1)", "float": "BINARY_DOUBLE",
        "double": "BINARY_DOUBLE", "real": "BINARY_FLOAT",
        "decimal": "NUMBER", "numeric": "NUMBER",
        "number": "NUMBER", "date": "DATE",
        "datetime": "TIMESTAMP", "timestamp": "TIMESTAMP",
        "default": "VARCHAR2(4000)",
    }

    def connect(self):
        try:
            import oracledb
        except ImportError as error:
            raise ImportError(
                "Oracle driver missing. Install with: pip install oracledb"
            ) from error

        dsn = oracledb.makedsn(
            self.config["host"],
            int(self.config.get("port", 1521)),
            service_name=self.config["service_name"],
        )

        return oracledb.connect(
            user=self.config["username"],
            password=self.config["password"],
            dsn=dsn,
        )


def create_connector(database_type: str, **config) -> DatabaseConnector:
    """Factory for the five supported database destinations."""

    connectors = {
        "SQLite": SQLiteConnector,
        "PostgreSQL": PostgreSQLConnector,
        "MySQL": MySQLConnector,
        "Microsoft SQL Server": SQLServerConnector,
        "Oracle Database": OracleConnector,
    }

    connector_class = connectors.get(database_type)

    if connector_class is None:
        raise ValueError(
            f"Unsupported database destination: {database_type}"
        )

    return connector_class(**config)