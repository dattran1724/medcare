"""List MedCare's code-defined MongoDB references and optionally check stored values."""

import argparse
import json
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Reference:
    source: str
    target: str
    fields: tuple[tuple[str, str], ...]
    array: str | None = None
    exclude_demo: bool = False

    def describe(self) -> str:
        source = ", ".join(f"{self.source}.{field}" for field, _ in self.fields)
        target = ", ".join(f"{self.target}.{field}" for _, field in self.fields)
        return f"{source} -> {target}"


REFERENCES = (
    # Projection and snapshot references from MongoStore._commit and _transform.
    *(Reference(name, "conversations", (("conversation_id", "_id"),)) for name in (
        "sessions", "turns", "messages", "facts", "message_versions", "fact_versions",
    )),
    Reference("sessions", "message_versions", (("value.conversation.messages_refs", "_id"),),
              array="value.conversation.messages_refs"),
    Reference("sessions", "fact_versions", (("value.facts_refs", "_id"),),
              array="value.facts_refs"),
    Reference("facts", "messages", (
        ("conversation_id", "conversation_id"), ("source.message_id", "message_id"),
    )),
    Reference("conversations", "auth_users", (("patient_id", "value.id"),)),
    Reference("auth_sessions", "auth_users", (("value.email", "value.email"),)),
    # Booking records may reference sample clinicians that have no account.
    Reference("appointments", "auth_users", (("value.patient_id", "value.id"),)),
    Reference("appointments", "auth_users", (("value.doctor_id", "value.id"),), exclude_demo=True),
    Reference("appointment_slots", "appointments", (("value", "value.id"),)),
    Reference("appointment_requests", "appointments", (("value.id", "value.id"),)),
)


def reference_pipeline(reference: Reference, limit: int) -> list[dict]:
    pipeline = []
    if reference.exclude_demo:
        pipeline.append({"$match": {"value.is_demo": {"$ne": True}}})
    if limit:
        pipeline.extend(({"$sort": {"_id": 1}}, {"$limit": limit}))
    if reference.array:
        pipeline.append({"$unwind": f"${reference.array}"})

    variables = {}
    predicates = []
    for index, (source, target) in enumerate(reference.fields):
        variables[f"key{index}"] = f"${source}"
        predicates.append({"$eq": [f"${target}", f"$$key{index}"]})

    pipeline.extend((
        {"$match": {source: {"$type": "string", "$ne": ""} for source, _ in reference.fields}},
        {"$lookup": {"from": reference.target, "let": variables,
                     "pipeline": [{"$match": {"$expr": {"$and": predicates}}},
                                  {"$limit": 2}, {"$project": {"_id": 1}}],
                     "as": "matching_records"}},
        {"$project": {"count": {"$size": "$matching_records"}}},
        {"$group": {"_id": None,
                    "checked": {"$sum": 1},
                    "matched": {"$sum": {"$cond": [{"$eq": ["$count", 1]}, 1, 0]}},
                    "missing": {"$sum": {"$cond": [{"$eq": ["$count", 0]}, 1, 0]}},
                    "multiple": {"$sum": {"$cond": [{"$gt": ["$count", 1]}, 1, 0]}}}},
        {"$project": {"_id": 0}},
    ))
    return pipeline


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-atlas", action="store_true", help="Run read-only checks using MONGODB_URI.")
    parser.add_argument("--limit", type=int, default=100, help="Source documents per check. Use 0 for all.")
    args = parser.parse_args()
    if args.limit < 0:
        parser.error("--limit must be zero or positive")

    if not args.check_atlas:
        for reference in REFERENCES:
            print(reference.describe())
        return 0

    from dotenv import load_dotenv
    from pymongo import MongoClient
    from pymongo.errors import PyMongoError

    project_dir = Path(__file__).resolve().parents[1]
    load_dotenv(project_dir.parent / "backend" / ".env", override=False)
    load_dotenv(project_dir / ".env", override=False)
    uri = os.getenv("MONGODB_URI", "").strip()
    if not uri:
        parser.error("MONGODB_URI is required with --check-atlas")
    database = os.getenv("MONGODB_DATABASE", "medcare_chatbot")
    print(json.dumps({"source_document_limit": args.limit, "mode": "read_only"}))
    try:
        with MongoClient(uri, serverSelectionTimeoutMS=10000) as client:
            db = client[database]
            for reference in REFERENCES:
                default = {"checked": 0, "matched": 0, "missing": 0, "multiple": 0}
                counts = next(db[reference.source].aggregate(reference_pipeline(reference, args.limit),
                                                           maxTimeMS=20000), default)
                print(json.dumps({"reference": reference.describe(), **counts}))
    except (PyMongoError, ValueError) as error:
        # Provider exceptions may contain connection information.
        parser.exit(1, f"MongoDB check failed ({type(error).__name__}).\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
