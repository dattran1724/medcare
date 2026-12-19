"""Export the MedCare MongoDB schema as a logical DBML diagram."""

import argparse
import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from check_mongo_relationships import REFERENCES, reference_pipeline


ROOT = Path(__file__).resolve().parents[1]
BSON_TO_DBML = {
    "string": "varchar",
    "int": "int",
    "long": "bigint",
    "double": "float",
    "decimal": "decimal",
    "bool": "boolean",
    "date": "datetime",
    "objectId": "objectid",
}
TABLE_NOTES = {
    "appointment_slots": "The value is the appointment ID while held and null when released.",
    "appointments": "Doctor IDs on demo bookings refer to sample doctors rather than accounts.",
    "turns": "Valid conversation_id values refer to conversations._id. Some envelope values "
             "can differ from the conversation ID stored in the encoded _id.",
}


def ident(name: str) -> str:
    return name if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) else json.dumps(name)


def note(text: str) -> str:
    return "'" + text.replace("\\", "\\\\").replace("'", "\\'") + "'"


def sampled_fields(collection, limit: int, nested_paths: set[str]) -> dict[str, str]:
    # Aggregate field names and types on MongoDB without exporting document contents.
    nested = [{"k": {"$literal": path}, "v": f"${path}"} for path in sorted(nested_paths)]
    rows = collection.aggregate([
        {"$sort": {"_id": 1}},
        {"$limit": limit},
        {"$project": {"fields": {"$concatArrays": [{"$objectToArray": "$$ROOT"}, nested]}}},
        {"$unwind": "$fields"},
        {"$group": {"_id": "$fields.k", "types": {"$addToSet": {"$type": "$fields.v"}}}},
        {"$sort": {"_id": 1}},
    ], maxTimeMS=20000)
    fields = {}
    for row in rows:
        if row["types"] == ["missing"]:
            continue
        types = set(row["types"]) - {"null", "missing"}
        fields[row["_id"]] = BSON_TO_DBML.get(next(iter(types)), "json") if len(types) == 1 else "json"
    return fields


def endpoint(table: str, paths: tuple[str, ...]) -> str:
    fields = [ident(path) for path in paths]
    columns = fields[0] if len(fields) == 1 else f"({', '.join(fields)})"
    return f"{ident(table)}.{columns}"


def build_dbml(db, limit: int) -> str:
    indexes = {name: list(db[name].list_indexes()) for name in sorted(db.list_collection_names())}
    paths = {table: {path for index in metadata for path in index["key"]}
             for table, metadata in indexes.items()}
    relations = [r for r in REFERENCES if r.source in indexes and r.target in indexes]
    for relation in relations:
        for local, remote in relation.fields:
            paths[relation.source].add(local)
            paths[relation.target].add(remote)

    fields = {table: sampled_fields(db[table], limit, {path for path in keys if "." in path})
              for table, keys in paths.items()}
    column_notes = {}
    refs = []
    for relation in relations:
        source, target = relation.source, relation.target
        source_paths = tuple(local for local, _ in relation.fields)
        target_paths = tuple(remote for _, remote in relation.fields)
        left, right = endpoint(source, source_paths), endpoint(target, target_paths)
        counts = next(db[source].aggregate(reference_pipeline(relation, 0), maxTimeMS=20000), {})
        checked, matched = counts.get("checked", 0), counts.get("matched", 0)
        verified = checked > 0 and matched == checked
        for table, paths in ((source, source_paths), (target, target_paths)):
            for path in paths:
                fields[table].setdefault(path, "varchar" if verified else "json")
        scope = " (non-demo records)" if relation.exclude_demo else ""
        label = "References for array elements" if relation.array else "Logical reference"
        column_notes[source, source_paths[-1]] = (
            f"{label} to {right}{scope}. Atlas matches: {matched}/{checked}."
        )
        if relation.array or not verified:
            continue
        refs.append(f"Ref: {right} - {left}" if source == "sessions" else f"Ref: {left} > {right}")

    description = ("Logical view of MongoDB collections. Dotted columns show nested fields. "
                   "Keys and indexes come from Atlas index metadata. Ref lines are application-managed "
                   "references checked against stored values. Field types are sampled.")
    lines = [
        "Project MedCare_MongoDB {",
        f"  Note: {note(description)}",
        "}",
        "",
    ]
    for table, columns in fields.items():
        index_metadata = indexes[table]
        for index in index_metadata:
            for path in index["key"]:
                columns.setdefault(path, "json")
        primary = any(index["name"] == "_id_" and dict(index["key"]) == {"_id": 1}
                      for index in index_metadata)
        lines.append(f"Table {ident(table)} {{")
        for path, kind in sorted(columns.items(), key=lambda item: (item[0] != "_id", item[0])):
            settings = ["pk"] if primary and path == "_id" else []
            description = column_notes.get((table, path))
            if description is None and "." in path:
                description = "Nested document field."
            if description:
                settings.append(f"note: {note(description)}")
            options = f" [{', '.join(settings)}]" if settings else ""
            lines.append(f"  {ident(path)} {kind}{options}")

        secondary = [index for index in index_metadata if not (primary and index["name"] == "_id_")]
        if secondary:
            lines.append("  indexes {")
            for index in sorted(secondary, key=lambda item: item["name"]):
                columns_text = ", ".join(ident(path) for path in index["key"])
                keys = columns_text if len(index["key"]) == 1 else f"({columns_text})"
                options = [f"name: {note(index['name'])}"]
                order = ", ".join(f"{path} {direction}" for path, direction in index["key"].items())
                qualifiers = [key for key in ("sparse", "partialFilterExpression") if key in index]
                if index.get("unique") and not qualifiers:
                    options.append("unique")
                if index.get("unique") and qualifiers:
                    qualifiers.append("unique")
                details = ", ".join([f"MongoDB keys: {order}", *qualifiers])
                options.append(f"note: {note(details)}")
                lines.append(f"    {keys} [{', '.join(options)}]")
            lines.append("  }")
        if table in TABLE_NOTES:
            lines.append(f"  Note: {note(TABLE_NOTES[table])}")
        lines.extend(("}", ""))
    return "\n".join(lines + refs) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "docs" / "medcare-schema.dbml")
    parser.add_argument("--sample-size", type=int, default=100, help="Source documents sampled per collection.")
    args = parser.parse_args()
    if args.sample_size < 1:
        parser.error("--sample-size must be positive")

    load_dotenv(ROOT.parent / "backend" / ".env", override=False)
    load_dotenv(ROOT / ".env", override=False)
    uri = os.getenv("MONGODB_URI", "").strip()
    if not uri:
        parser.error("Set MONGODB_URI in the environment or in the project's .env file.")

    try:
        with MongoClient(uri, serverSelectionTimeoutMS=10000) as client:
            dbml = build_dbml(client[os.getenv("MONGODB_DATABASE", "medcare_chatbot")], args.sample_size)
        args.output.write_text(dbml, encoding="utf-8")
    except (PyMongoError, ValueError, OSError) as error:
        parser.exit(1, f"DBML export failed ({type(error).__name__}).\n")
    print(f"Exported DBML to {args.output.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
