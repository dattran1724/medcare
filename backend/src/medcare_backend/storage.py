"""Small transactional JSON store for the local API; not a medical-record backend."""
import json
import sqlite3
import os
from contextlib import contextmanager
from pathlib import Path
from threading import RLock


class LocalStore:
    def __init__(self, path: str | None = None):
        self.persistent = bool(path and path != ":memory:")
        self.backend = "sqlite" if self.persistent else "memory"
        self._connection = sqlite3.connect(path or ":memory:", timeout=5,
                                            isolation_level=None, check_same_thread=False)
        self._connection.execute("""CREATE TABLE IF NOT EXISTS agent_data (
            namespace TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL,
            PRIMARY KEY(namespace, key))""")
        self._lock = RLock()

    @contextmanager
    def transaction(self):
        # BEGIN IMMEDIATE serializes competing updates even across API instances.
        # Local testing intentionally keeps the transaction across provider calls.
        with self._lock:
            self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield
                self._connection.commit()
            except BaseException:
                self._connection.rollback()
                raise

    def get(self, namespace: str, key, default=None):
        row = self._connection.execute("SELECT value FROM agent_data WHERE namespace=? AND key=?",
            (namespace, json.dumps(key))).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row[0])
        except json.JSONDecodeError:
            raise sqlite3.DatabaseError("Invalid stored JSON") from None

    def put(self, namespace: str, key, value):
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False)
        self._connection.execute("""INSERT INTO agent_data(namespace,key,value) VALUES(?,?,?)
            ON CONFLICT(namespace,key) DO UPDATE SET value=excluded.value""",
            (namespace, json.dumps(key), encoded))

    def close(self):
        with self._lock:
            self._connection.close()

    def occupied_slots(self, date):
        return set(self._connection.execute("""SELECT json_extract(value,'$.doctor_id'), json_extract(value,'$.time')
            FROM agent_data WHERE namespace='appointments' AND json_extract(value,'$.date')=?
            AND json_extract(value,'$.status') IN ('PENDING', 'CONFIRMED')""", (date,)).fetchall())

    def active_appointments(self, from_date):
        return [json.loads(row[0]) for row in self._connection.execute("""
            SELECT value FROM agent_data WHERE namespace='appointments'
            AND json_extract(value,'$.date') >= ?
            AND json_extract(value,'$.status') IN ('PENDING', 'CONFIRMED')
            """, (from_date,))]

    def expired_appointment_ids(self, cutoff):
        return [row[0] for row in self._connection.execute("""
            SELECT json_extract(value,'$.id') FROM agent_data WHERE namespace='appointments'
            AND json_extract(value,'$.status') = 'PENDING'
            AND json_extract(value,'$.confirmation_deadline') <= ?
            """, (cutoff,))]

    def list_appointments(self, offset, limit, *, status, field, owner):
        where = " FROM agent_data WHERE namespace='appointments'"
        params = []
        for key, value in (("status", status), (field, owner if field else None)):
            if value is not None:
                where += " AND json_extract(value, ?) = ?"
                params.extend((f"$.{key}", value))
        total = self._connection.execute("SELECT COUNT(*)" + where, params).fetchone()[0]
        rows = self._connection.execute("SELECT value" + where
            + " ORDER BY json_extract(value,'$.created_at') DESC, key LIMIT ? OFFSET ?", (*params, limit, offset))
        return [json.loads(row[0]) for row in rows], total

    def list_conversations(self, offset, limit, *, patient_id, status, danger, since, until):
        # SQLite sessions written before the admin screen have no update timestamp.
        query = """WITH conversations AS (
            SELECT json_extract(value, '$.conversation.conversation_id') AS conversation_id,
                   json_extract(value, '$.conversation.patient_id') AS patient_id,
                   json_array_length(value, '$.conversation.messages') AS message_count,
                   json_extract(value, '$.conversation.messages[#-1].timestamp') AS updated_at,
                   (SELECT json_extract(c.value, '$.workflow.status')
                    FROM json_each(session.value, '$.conversation.clinical_state.cases') c
                    WHERE json_extract(c.value, '$.case_id') =
                          json_extract(session.value, '$.conversation.clinical_state.current_case_id')) AS status,
                   EXISTS(SELECT 1 FROM json_each(session.value, '$.conversation.clinical_state.cases') c
                          WHERE json_extract(c.value, '$.status') = 'ACTIVE'
                            AND json_extract(c.value, '$.risk_assessment.level') = 'DANGEROUS')
                   OR COALESCE(json_extract(value, '$.unbound_risk.result') = 'DANGEROUS', 0) AS danger
            FROM agent_data session WHERE namespace='sessions'
        ) """
        where = " FROM conversations WHERE conversation_id IS NOT NULL"
        params = []
        for condition, value in (
            ("patient_id = ?", patient_id), ("status = ?", status),
            ("danger = ?", danger),
            ("julianday(updated_at) >= julianday(?)", since.isoformat() if since else None),
            ("julianday(updated_at) < julianday(?)", until.isoformat() if until else None),
        ):
            if value is not None:
                where += f" AND {condition}"
                params.append(value)
        total = self._connection.execute(query + "SELECT COUNT(*)" + where, params).fetchone()[0]
        cursor = self._connection.execute(query + "SELECT *" + where
            + " ORDER BY julianday(updated_at) DESC, conversation_id LIMIT ? OFFSET ?", (*params, limit, offset))
        columns = [column[0] for column in cursor.description]
        return [dict(zip(columns, row)) for row in cursor], total

    def turn_diagnostics(self, conversation_id, message_ids):
        return {message_id: (
            (self.get("replies", (conversation_id, message_id)) or {}).get("result", {}).get("processing_errors", []),
            self.get("retry_counts", (conversation_id, message_id), 0),
        ) for message_id in message_ids}

    def patient_briefs(self, conversation_ids):
        rows = self._connection.execute("""
            WITH selected AS (
                SELECT ids.value AS cid, json_extract(s.value,'$.conversation.patient_id') AS patient_id,
                    json_extract(s.value,'$.conversation.clinical_state.patient_info.age') AS age
                FROM json_each(?) ids
                JOIN agent_data s ON s.namespace='sessions' AND s.key=json_quote(ids.value)
            )
            SELECT c.cid, COALESCE(json_extract(p.value,'$.name'), json_extract(a.value,'$.name')),
                json_extract(p.value,'$.birth_date'), c.age
            FROM selected c
            JOIN agent_data o ON o.namespace='conversation_owners' AND o.key=json_array(c.cid)
                AND json_extract(o.value,'$')=c.patient_id
            LEFT JOIN agent_data p ON p.namespace='patient_profiles' AND p.key=json_array(c.patient_id)
            LEFT JOIN agent_data a ON a.namespace='auth_users' AND json_extract(a.value,'$.role')='PATIENT'
                AND json_extract(a.value,'$.id')=c.patient_id
            """, (json.dumps(list(conversation_ids)),))
        return {cid: (name, birth_date, age) for cid, name, birth_date, age in rows}

    def list_owned_conversations(self, patient_id, offset, limit):
        query = """ FROM agent_data AS session
            JOIN agent_data AS owner ON owner.namespace='conversation_owners' AND owner.key =
                json_array(json_extract(session.value, '$.conversation.conversation_id'))
            WHERE session.namespace='sessions' AND owner.value=?
                AND json_extract(session.value, '$.conversation.patient_id')=?"""
        params = (json.dumps(patient_id, ensure_ascii=False), patient_id)
        total = self._connection.execute("SELECT COUNT(*)" + query, params).fetchone()[0]
        rows = self._connection.execute("SELECT json_extract(session.value, '$.conversation.conversation_id')"
            + query + """ ORDER BY julianday(json_extract(session.value, '$.conversation.messages[#-1].timestamp')) DESC,
                session.key LIMIT ? OFFSET ?""", (*params, limit, offset))
        return [row[0] for row in rows], total

    def list_doctor_notifications(self, offset=0, limit=50, *, status=None, conversation_id=None, case_id=None,
                                  doctor_id=None, pending_cases=False):
        query = " FROM agent_data WHERE namespace='doctor_notifications'"
        parameters = []
        for field, value in (("status", status), ("conversation_id", conversation_id), ("case_id", case_id)):
            if value is not None:
                query += f" AND json_extract(value, '$.{field}')=?"
                parameters.append(value)
        if doctor_id is not None:
            query += """ AND (json_extract(value, '$.doctor_id') = ? OR
                (json_extract(value, '$.status') = 'PENDING' AND json_extract(value, '$.doctor_id') IS NULL))"""
            parameters.append(doctor_id)
        prefix = ""
        value = "value"
        order = " ORDER BY json_extract(value, '$.created_at'), key"
        if pending_cases:
            case = "PARTITION BY json_extract(value, '$.conversation_id'), json_extract(value, '$.case_id')"
            prefix = f"""WITH queued AS (
                SELECT value, key, ROW_NUMBER() OVER ({case} ORDER BY json_extract(value,'$.created_at') DESC, key) AS rank,
                    MAX(json_extract(value, '$.reason') = 'DANGER') OVER ({case}) AS danger{query}
            ) """
            query = " FROM queued WHERE rank=1"
            value = "CASE WHEN danger THEN json_set(value, '$.reason', 'DANGER') ELSE value END"
            order = " ORDER BY json_extract(value, '$.created_at') DESC, key"
        total = self._connection.execute(prefix + "SELECT COUNT(*)" + query, parameters).fetchone()[0]
        if limit is not None:
            order += " LIMIT ? OFFSET ?"
            parameters.extend((limit, offset))
        rows = self._connection.execute(prefix + f"SELECT {value}" + query + order, parameters).fetchall()
        return [json.loads(row[0]) for row in rows], total

    def list_accounts(self, offset, limit, role=None):
        counts = dict(self._connection.execute("""SELECT json_extract(value, '$.role'), COUNT(*)
            FROM agent_data WHERE namespace='auth_users' GROUP BY json_extract(value, '$.role')"""))
        query = "SELECT value FROM agent_data WHERE namespace='auth_users'"
        parameters = []
        if role:
            query += " AND json_extract(value, '$.role')=?"
            parameters.append(role)
        rows = self._connection.execute(query + " ORDER BY key LIMIT ? OFFSET ?",
                                        (*parameters, limit, offset)).fetchall()
        items = [{key: account[key] for key in ("id", "name", "email", "role")}
                 for account in (json.loads(row[0]) for row in rows)]
        return items, counts.get(role, 0) if role else sum(counts.values()), counts


class StorageError(RuntimeError):
    """Safe storage failure; connection strings and driver errors stay private."""


class StorageConflict(StorageError):
    """Another request changed a record while this turn was running."""


def create_store(database_path=None):
    # In a source checkout, keep using the configured environment and SQLite
    # location when the server is launched from the new backend directory.
    backend_dir = Path(__file__).resolve().parents[2]
    chatbot_dir = backend_dir.parent / "ChatBot"
    checkout = backend_dir.name == "backend" and (chatbot_dir / "pyproject.toml").is_file()
    try:
        from dotenv import load_dotenv
        if checkout:
            load_dotenv(backend_dir / ".env", override=False)
            load_dotenv(chatbot_dir / ".env", override=False)
        else:
            load_dotenv(Path.cwd() / ".env", override=False)
    except ImportError:
        pass
    if database_path is not None:
        return LocalStore(database_path)
    uri = os.getenv("MONGODB_URI", "").strip()
    if uri:
        from medcare_backend.mongo_storage import MongoStore
        return MongoStore(uri, os.getenv("MONGODB_DATABASE", "medcare_chatbot"))
    path = os.getenv("MEDCARE_DB_PATH") or "agent1.sqlite3"
    if checkout and Path.cwd().resolve() == backend_dir and path != ":memory:":
        path = str(chatbot_dir / path)
    return LocalStore(path)
