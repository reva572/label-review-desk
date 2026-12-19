"""Review uncertain classifier predictions and export corrected labels."""
import argparse
import csv
import json
import math
import sqlite3
import sys
from contextlib import closing

SCHEMA = """CREATE TABLE IF NOT EXISTS tickets (
    id TEXT PRIMARY KEY, message TEXT NOT NULL, prediction TEXT NOT NULL,
    confidence REAL NOT NULL, label TEXT
)"""


def ingest(db, source):
    added = 0
    for line, row in enumerate(csv.DictReader(source), 2):
        ticket = tuple(row[key].strip() for key in ("id", "message", "prediction"))
        confidence = float(row["confidence"])
        if not all(ticket) or not math.isfinite(confidence) or not 0 <= confidence <= 1:
            raise ValueError(f"Invalid prediction at line {line}")
        values = (*ticket, confidence)
        old = db.execute("SELECT id,message,prediction,confidence FROM tickets WHERE id=?", ticket[:1]).fetchone()
        if old == values:
            continue
        if old:
            raise ValueError(f"Conflicting prediction for {ticket[0]}")
        db.execute("INSERT INTO tickets VALUES (?,?,?,?,NULL)", values)
        added += 1
    return added


def pending(db, cutoff):
    return db.execute("""SELECT id,message,prediction,confidence FROM tickets
        WHERE label IS NULL AND confidence <= ? ORDER BY confidence,id""", (cutoff,))


def review(db, ticket, label):
    if not label.strip():
        raise ValueError("Provide a nonempty label")
    changed = db.execute("UPDATE tickets SET label=? WHERE id=? AND label IS NULL",
                         (label.strip(), ticket))
    if not changed.rowcount:
        raise ValueError("Ticket is missing or already reviewed")


def review_report(db):
    counts = {}
    reviewed = 0
    corrected = 0
    for ticket, prediction, label in db.execute(
            "SELECT id,prediction,label FROM tickets WHERE label IS NOT NULL ORDER BY id"):
        reviewed += 1
        if prediction != label:
            corrected += 1
            counts.setdefault((prediction, label), []).append(ticket)
    yield f"Reviewed: {reviewed} | Corrected: {corrected} | Confirmed: {reviewed - corrected}"
    for pair, tickets in sorted(counts.items(), key=lambda item: (-len(item[1]), item[0])):
        prediction, label = pair
        yield f"{prediction} -> {label}: {len(tickets)} ({', '.join(tickets)})"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="reviews.sqlite")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("import").add_argument("csv_file")
    commands.add_parser("queue").add_argument("--cutoff", type=float, default=0.7)
    spot = commands.add_parser("spot-check", help="Sample unreviewed tickets above the queue cutoff")
    spot.add_argument("--cutoff", type=float, default=0.7)
    spot.add_argument("--limit", type=int, default=5)
    decision = commands.add_parser("review")
    decision.add_argument("id")
    decision.add_argument("label")
    commands.add_parser("export")
    commands.add_parser("report", help="Summarize reviewed tickets and list recurring corrections")
    args = parser.parse_args()
    with closing(sqlite3.connect(args.db)) as db, db:
        db.execute(SCHEMA)
        if args.command == "import":
            with open(args.csv_file, newline="", encoding="utf-8") as source:
                print(f"Added {ingest(db, source)} predictions")
        elif args.command in ("queue", "spot-check"):
            if not 0 <= args.cutoff <= 1:
                raise ValueError("Cutoff must be between zero and one")
            if args.command == "spot-check":
                if args.limit < 1:
                    raise ValueError("Limit must be positive")
                rows = db.execute("""SELECT id,message,prediction,confidence FROM tickets
                    WHERE label IS NULL AND confidence > ?
                    ORDER BY random() LIMIT ?""", (args.cutoff, args.limit)).fetchall()
                if not rows:
                    print("No unreviewed tickets above the cutoff.")
            else:
                rows = pending(db, args.cutoff)
            for ticket, message, prediction, confidence in rows:
                print(f"{ticket}  {confidence:.0%}  {prediction}  {message}")
        elif args.command == "review":
            review(db, args.id, args.label)
            print("Saved review")
        elif args.command == "report":
            for line in review_report(db):
                print(line)
        else:
            for ticket, message, label in db.execute(
                    "SELECT id,message,label FROM tickets WHERE label IS NOT NULL ORDER BY id"):
                print(json.dumps(dict(id=ticket, text=message, label=label)))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, AttributeError, TypeError, OSError, sqlite3.Error) as error:
        sys.exit(f"Error: {error}")
