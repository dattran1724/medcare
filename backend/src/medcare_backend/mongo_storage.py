"""Atlas persistence. Model calls run outside short version-checked transactions."""
import json
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
from datetime import datetime, timezone
from threading import RLock, local

from medcare_backend.storage import StorageConflict, StorageError

SEPARATE_COLLECTIONS = {"auth_users", "auth_sessions", "auth_login_limits", "patient_profiles",
                        "clinic_catalog", "appointments", "appointment_slots", "appointment_requests"}


class MongoStore:
    backend = "mongodb"
    persistent = True

    def __init__(self, uri, database):
        if not database or any(c in database for c in '/\\. "$*<>:|?'):
            raise StorageError("Invalid MONGODB_DATABASE")
        self._uri, self._name = uri, database
        self._client = None
        self._local = local()
        self._lock = RLock()

    def initialize(self):
        with self._lock:
            if self._client is not None:
                return
            try:
                from pymongo import MongoClient
                from pymongo.errors import PyMongoError
            except ImportError:
                raise StorageError('Install the mongodb extra: pip install -e ".[mongodb]"') from None
            client = None
            try:
                client = MongoClient(self._uri, serverSelectionTimeoutMS=10000,
                                     connectTimeoutMS=10000, socketTimeoutMS=20000,
                                     appname="MedCare-Agent1")
                client.admin.command("ping")
                database = client[self._name]
                for name in ("sessions", "turns", "conversations", "messages", "facts", "message_versions", "fact_versions"):
                    # Create collections/indexes outside application transactions.
                    database[name].create_index("conversation_id")
                database.messages.create_index([("conversation_id", 1), ("message_id", 1)], unique=True)
                database.messages.create_index([("conversation_id", 1), ("sequence", 1)], unique=True)
                database.facts.create_index([("conversation_id", 1), ("fact_id", 1)], unique=True)
                database.conversations.create_index([("patient_id", 1), ("updated_at", -1)])
                database.turns.create_index([("namespace", 1), ("value.status", 1), ("value.created_at", 1)])
                for name in SEPARATE_COLLECTIONS:
                    database[name].create_index("namespace")
                database.auth_users.create_index("value.id")
                database.appointments.create_index([("value.status", 1), ("value.confirmation_deadline", 1)])
                for owner in ("patient_id", "doctor_id"):
                    database.appointments.create_index([(f"value.{owner}", 1), ("value.created_at", -1)])
                database.appointments.create_index([("value.date", 1), ("value.status", 1)])
            except (PyMongoError, ValueError):
                if client is not None:
                    client.close()
                raise StorageError("MongoDB unavailable; check URI, database user and Atlas IP access") from None
            self._client, self._db, self._errors = client, database, PyMongoError

    @staticmethod
    def _identity(namespace, key):
        return json.dumps([namespace, key], ensure_ascii=False, separators=(",", ":"))

    def _collection(self, namespace):
        if namespace in SEPARATE_COLLECTIONS:
            return self._db[namespace]
        return self._db.sessions if namespace == "sessions" else self._db.turns

    def _context(self):
        context = getattr(self._local, "context", None)
        if context is None:
            raise StorageError("Storage access requires a transaction")
        return context

    @contextmanager
    def transaction(self):
        self.initialize()
        if getattr(self._local, "context", None) is not None:
            raise StorageError("Nested storage transaction is unsupported")
        self._local.context = {"reads": {}, "writes": {}}
        try:
            yield
            if self._context()["writes"]:
                # The callback only performs DB operations, never invokes Gemini.
                with self._client.start_session() as session:
                    from pymongo.read_concern import ReadConcern
                    from pymongo.write_concern import WriteConcern
                    session.with_transaction(self._commit, max_commit_time_ms=10000,
                        read_concern=ReadConcern("snapshot"), write_concern=WriteConcern("majority"))
        except self._errors as error:
            if getattr(error, "code", None) == 11000:
                raise StorageConflict("Concurrent update; read the latest session and retry") from None
            raise StorageError("MongoDB operation failed; no successful commit was confirmed") from None
        finally:
            self._local.context = None

    def get(self, namespace, key, default=None):
        context = self._context()
        identity = self._identity(namespace, key)
        if identity in context["writes"]:
            return deepcopy(context["writes"][identity][2])
        if identity not in context["reads"]:
            record = self._collection(namespace).find_one({"_id": identity})
            try:
                value = self._transform(namespace, record["value"], unpack=True) if record else None
                context["reads"][identity] = (namespace, record["version"] if record else None, value)
            except (KeyError, TypeError):
                raise StorageError("Stored MongoDB record is incompatible or incomplete") from None
        version, value = context["reads"][identity][1:]
        return deepcopy(default if version is None else value)

    def put(self, namespace, key, value):
        identity = self._identity(namespace, key)
        if identity not in self._context()["reads"]:
            self.get(namespace, key)
        # Match SQLite's JSON contract; reject NaN and arbitrary Python objects.
        value = json.loads(json.dumps(value, allow_nan=False))
        self._context()["writes"][identity] = (namespace, key, value)

    def list_accounts(self, offset, limit, role=None):
        self._context()
        collection = self._db.auth_users
        counts = {row["_id"]: row["count"] for row in collection.aggregate([
            {"$match": {"namespace": "auth_users"}},
            {"$group": {"_id": "$value.role", "count": {"$sum": 1}}},
        ])}
        query = {"namespace": "auth_users"}
        if role:
            query["value.role"] = role
        fields = {f"value.{key}": 1 for key in ("id", "name", "email", "role")}
        items = [row["value"] for row in collection.find(query, fields).sort("_id", 1).skip(offset).limit(limit)]
        return items, counts.get(role, 0) if role else sum(counts.values()), counts

    def occupied_slots(self, date):
        self._context()
        rows = self._db.appointments.find({"value.date": date, "value.status": {"$in": ["PENDING", "CONFIRMED"]}},
                                         {"value.doctor_id": 1, "value.time": 1})
        return {(row["value"]["doctor_id"], row["value"]["time"]) for row in rows}

    def active_appointments(self, from_date):
        self._context()
        rows = self._db.appointments.find(
            {"value.date": {"$gte": from_date}, "value.status": {"$in": ["PENDING", "CONFIRMED"]}},
            {"value": 1},
        )
        return [row["value"] for row in rows]

    def expired_appointment_ids(self, cutoff):
        self._context()
        rows = self._db.appointments.find(
            {"value.status": "PENDING", "value.confirmation_deadline": {"$lte": cutoff}},
            {"value.id": 1},
        )
        return [row["value"]["id"] for row in rows]

    def list_appointments(self, offset, limit, *, status, field, owner):
        self._context()
        query = {f"value.{key}": value for key, value in (("status", status), (field, owner if field else None))
                 if value is not None}
        records = self._db.appointments.find(query, {"value": 1}).sort(
            [("value.created_at", -1), ("_id", 1)]).skip(offset).limit(limit)
        return [record["value"] for record in records], self._db.appointments.count_documents(query)

    def list_doctor_notifications(self, offset=0, limit=50, *, status=None, conversation_id=None, case_id=None,
                                  doctor_id=None, pending_cases=False):
        self._context()
        query = {"namespace": "doctor_notifications"}
        query.update({f"value.{key}": value for key, value in (
            ("status", status), ("conversation_id", conversation_id), ("case_id", case_id)) if value is not None})
        if doctor_id is not None:
            query["$or"] = [{"value.doctor_id": doctor_id}, {"value.status": "PENDING", "value.doctor_id": None}]
        collection = self._collection("doctor_notifications")
        if pending_cases:
            page = [{"$sort": {"value.created_at": -1, "key": 1}}, {"$skip": offset}]
            if limit is not None:
                page.append({"$limit": limit})
            pipeline = [
                {"$match": query},
                {"$sort": {"value.created_at": -1, "_id": 1}},
                {"$group": {"_id": {"conversation": "$value.conversation_id", "case": "$value.case_id"},
                            "value": {"$first": "$value"}, "key": {"$first": "$_id"},
                            "danger": {"$max": {"$eq": ["$value.reason", "DANGER"]}}}},
                {"$facet": {"items": page, "count": [{"$count": "total"}]}},
            ]
            output = next(collection.aggregate(pipeline))
            for row in output["items"]:
                if row["danger"]:
                    row["value"]["reason"] = "DANGER"
            return [row["value"] for row in output["items"]], (output["count"] or [{"total": 0}])[0]["total"]
        records = collection.find(query, {"value": 1}).sort([("value.created_at", 1), ("_id", 1)]).skip(offset)
        if limit is not None:
            records = records.limit(limit)
        return [record["value"] for record in records], collection.count_documents(query)

    def patient_briefs(self, conversation_ids):
        self._context()
        if not conversation_ids:
            return {}
        owners = {r["conversation_id"]: r["value"] for r in self._db.turns.find(
            {"conversation_id": {"$in": list(conversation_ids)}, "namespace": "conversation_owners"},
            {"conversation_id": 1, "value": 1})}
        states = {}
        for row in self._db.sessions.find({"conversation_id": {"$in": list(owners)}},
                {"conversation_id": 1, "value.conversation.patient_id": 1,
                 "value.conversation.clinical_state.patient_info.age": 1}):
            cid, conversation = row["conversation_id"], row["value"]["conversation"]
            if conversation["patient_id"] == owners[cid]:
                states[cid] = conversation.get("clinical_state", {}).get("patient_info", {}).get("age")
        patient_ids = {owners[cid] for cid in states}
        profile_keys = {self._identity("patient_profiles", (pid,)): pid for pid in patient_ids}
        profiles = {profile_keys[p["_id"]]: p["value"] for p in self._db.patient_profiles.find(
            {"_id": {"$in": list(profile_keys)}}, {"value.name": 1, "value.birth_date": 1})}
        names = {a["value"]["id"]: a["value"]["name"] for a in self._db.auth_users.find(
            {"value.id": {"$in": list(patient_ids)}, "value.role": "PATIENT"}, {"value.id": 1, "value.name": 1})}
        return {cid: (profiles.get(pid, {}).get("name") or names.get(pid), profiles.get(pid, {}).get("birth_date"), age)
                for cid, age in states.items() for pid in (owners[cid],)}

    def list_owned_conversations(self, patient_id, offset, limit):
        self._context()
        pipeline = [
            {"$match": {"patient_id": patient_id}},
            {"$lookup": {"from": "turns", "localField": "_id", "foreignField": "conversation_id",
                         "pipeline": [{"$match": {"namespace": "conversation_owners", "value": patient_id}},
                                      {"$limit": 1}, {"$project": {"_id": 1}}], "as": "owner"}},
            {"$match": {"owner.0": {"$exists": True}}},
            {"$facet": {"items": [{"$sort": {"updated_at": -1, "_id": 1}}, {"$skip": offset},
                                   {"$limit": limit}, {"$project": {"_id": 1}}],
                        "count": [{"$count": "total"}]}},
        ]
        result = next(self._db.conversations.aggregate(pipeline))
        return [row["_id"] for row in result["items"]], (result["count"] or [{"total": 0}])[0]["total"]

    def list_conversations(self, offset, limit, *, patient_id, status, danger, since, until):
        self._context()
        match = {"patient_id": patient_id} if patient_id is not None else {}
        dates = {operator: value for operator, value in (("$gte", since), ("$lt", until)) if value is not None}
        if dates:
            match["updated_at"] = dates
        state_path = "value.conversation.clinical_state"
        state = f"$session.{state_path}"
        filters = {key: value for key, value in (("status", status), ("danger", danger)) if value is not None}
        pipeline = [
            {"$match": match},
            {"$lookup": {"from": "sessions", "localField": "_id", "foreignField": "conversation_id",
                         "pipeline": [{"$project": {f"{state_path}.current_case_id": 1,
                                                    f"{state_path}.cases.case_id": 1,
                                                    f"{state_path}.cases.status": 1,
                                                    f"{state_path}.cases.workflow.status": 1,
                                                    f"{state_path}.cases.risk_assessment.level": 1,
                                                    "value.unbound_risk.result": 1}}], "as": "session"}},
            {"$unwind": "$session"},
            {"$project": {
                "_id": 0, "conversation_id": "$_id", "patient_id": 1, "updated_at": 1, "message_count": 1,
                "status": {"$ifNull": [{"$first": {"$map": {
                    "input": {"$filter": {"input": {"$ifNull": [f"{state}.cases", []]}, "as": "case",
                                          "cond": {"$eq": ["$$case.case_id", f"{state}.current_case_id"]}}},
                    "as": "case", "in": "$$case.workflow.status",
                }}}, None]},
                "danger": {"$or": [
                    {"$eq": ["$session.value.unbound_risk.result", "DANGEROUS"]},
                    {"$anyElementTrue": [{"$map": {
                        "input": {"$ifNull": [f"{state}.cases", []]}, "as": "case",
                        "in": {"$and": [{"$eq": ["$$case.status", "ACTIVE"]},
                                        {"$eq": ["$$case.risk_assessment.level", "DANGEROUS"]}]},
                    }}]},
                ]},
            }},
            {"$match": filters},
            {"$facet": {
                "items": [{"$sort": {"updated_at": -1, "conversation_id": 1}}, {"$skip": offset}, {"$limit": limit}],
                "count": [{"$count": "total"}],
            }},
        ]
        result = next(self._db.conversations.aggregate(pipeline))
        for row in result["items"]:
            if row.get("updated_at") and row["updated_at"].tzinfo is None:
                row["updated_at"] = row["updated_at"].replace(tzinfo=timezone.utc)
        return result["items"], result["count"][0]["total"] if result["count"] else 0

    def turn_diagnostics(self, conversation_id, message_ids):
        self._context()
        if not message_ids:
            return {}
        replies = {self._identity("replies", (conversation_id, mid)): mid for mid in message_ids}
        counts = {self._identity("retry_counts", (conversation_id, mid)): mid for mid in message_ids}
        results = {message_id: ([], 0) for message_id in message_ids}
        for record in self._db.turns.find(
            {"_id": {"$in": list(replies)}}, {"value.result.processing_errors": 1}
        ):
            message_id = replies[record["_id"]]
            results[message_id] = (record.get("value", {}).get("result", {}).get("processing_errors", []), 0)
        for record in self._db.turns.find({"_id": {"$in": list(counts)}}, {"value": 1}):
            message_id = counts[record["_id"]]
            results[message_id] = (results[message_id][0], record["value"])
        return results

    def _commit(self, session):
        context = self._context()
        for identity, (namespace, version, _) in context["reads"].items():
            current = self._collection(namespace).find_one({"_id": identity}, {"version": 1}, session=session)
            if (current["version"] if current else None) != version:
                raise StorageConflict("Session changed while processing; read latest state before retrying")
        for identity, (namespace, key, value) in context["writes"].items():
            version = context["reads"][identity][1]
            encoded = self._transform(namespace, value, session=session)
            conversation_id = key if namespace == "sessions" else key[0]
            record = {"_id": identity, "namespace": namespace, "conversation_id": conversation_id,
                      "version": (version or 0) + 1, "value": encoded}
            if namespace.startswith("auth_") or namespace in SEPARATE_COLLECTIONS:
                record.pop("conversation_id")
            if version is None:
                self._collection(namespace).insert_one(record, session=session)
            else:
                result = self._collection(namespace).replace_one({"_id": identity, "version": version}, record, session=session)
                if result.matched_count != 1:
                    raise StorageConflict("Concurrent session update")
            if namespace == "sessions":
                conversation = value["conversation"]
                now = datetime.now(timezone.utc)
                self._db.conversations.update_one({"_id": conversation_id}, {
                    "$set": {"conversation_id": conversation_id, "patient_id": conversation["patient_id"],
                        "version": record["version"], "updated_at": now,
                        "message_count": len(conversation["messages"])},
                    "$setOnInsert": {"created_at": now}}, upsert=True, session=session)
                previous = context["reads"][identity][2]
                self._project_history(value, previous, session)

    def _project_history(self, value, previous, session):
        """Queryable current history; immutable versions below preserve old retry snapshots."""
        cid = value["conversation"]["conversation_id"]
        for collection, items, old_items, id_field in (
            (self._db.messages, value["conversation"]["messages"],
             previous["conversation"]["messages"] if previous else [], "message_id"),
            (self._db.facts, value["facts"], previous["facts"] if previous else [], "fact_id"),
        ):
            old = {item[id_field]: (sequence, item) for sequence, item in enumerate(old_items)}
            current_ids = set()
            for sequence, item in enumerate(items):
                current_ids.add(item[id_field])
                if old.get(item[id_field]) == (sequence, item):
                    continue
                identity = self._identity("history", [cid, item[id_field]])
                collection.replace_one({"_id": identity}, {"_id": identity,
                    **item, "conversation_id": cid, "sequence": sequence}, upsert=True, session=session)
            removed = set(old) - current_ids
            if removed:
                collection.delete_many({"conversation_id": cid, id_field: {"$in": list(removed)}}, session=session)

    def history(self, conversation_id, offset, limit):
        records, _ = self.history_page(conversation_id, offset, limit)
        return records

    def history_page(self, conversation_id, offset, limit):
        self._context()
        conversation = self._db.conversations.find_one({"_id": conversation_id}, {"message_count": 1})
        if conversation is None:
            return None, 0
        query = {"conversation_id": conversation_id}
        records = self._db.messages.find(query, {"_id": 0, "conversation_id": 0, "sequence": 0})
        total = conversation.get("message_count")
        if total is None:
            total = self._db.messages.count_documents(query)
        return list(records.sort("sequence", 1).skip(offset).limit(limit)), total

    def _transform(self, namespace, value, *, unpack=False, session=None):
        value = deepcopy(value)
        if namespace in {"sessions", "before_turns"}:
            target = value
        elif namespace == "replies":
            target = value["result"]["session"]
        elif namespace == "retry_replies":
            target = value["session"]
        else:
            return value
        cid = target["conversation"]["conversation_id"]
        for collection, container, field, id_field in (
            (self._db.message_versions, target["conversation"], "messages", "message_id"),
            (self._db.fact_versions, target, "facts", "fact_id"),
        ):
            if unpack:
                refs = container.pop(field + "_refs")
                records = {r["_id"]: r["value"] for r in collection.find({"_id": {"$in": refs}}, session=session)}
                if any(ref not in records for ref in refs):
                    raise StorageError("Stored session has missing message/fact references")
                container[field] = [records[ref] for ref in refs]
            else:
                refs = []
                for item in container.pop(field):
                    encoded = json.dumps([cid, item], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                    reference = sha256(encoded.encode("utf-8")).hexdigest()
                    collection.update_one({"_id": reference}, {"$setOnInsert": {
                        "conversation_id": cid, id_field: item[id_field], "value": item}}, upsert=True, session=session)
                    refs.append(reference)
                container[field + "_refs"] = refs
        return value

    def close(self):
        with self._lock:
            if self._client is not None:
                self._client.close()
                self._client = None
