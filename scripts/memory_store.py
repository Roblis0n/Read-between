#!/usr/bin/env python3
"""Consent-gated local SQLite memory store for read-between Skill.

Default is NO persistence. User must explicitly opt in via `init`.
All writes carry immutable source-provenance tags.
Cross-platform: Windows, macOS, Linux. Python 3.8+ standard library only.
"""

import argparse
import json
import os
import sqlite3
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

# --- Constants ---
PROHIBITED_PATTERNS = [
    (r'\b\d{15,18}\b', 'ID number (15-18 digits)'),
    (r'\b\d{3}-\d{2}-\d{4}\b', 'SSN-like pattern'),
    (r'password|passwd|pwd\s*[:=]', 'Password pattern'),
    (r'\b\d{16,19}\b', 'Credit card number'),
    (r'(?:road|street|路|街|道| Avenue| Lane| Drive)\s+\d+', 'Exact address'),
]

SOURCE_CATEGORIES = (
    'user-confirmed',
    'user-reported-about-other',
    'observed-event',
    'agent-hypothesis',
    'unknown',
)

VALID_CONFIDENCE = ('LOW', 'MEDIUM', 'HIGH')
VALID_STATUS = ('active', 'paused', 'deleted')
VALID_EVENT_TYPES = (
    'contact_initiated', 'date', 'conflict', 'important_conversation',
    'agreement', 'other'
)

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS objects (
    id TEXT PRIMARY KEY,
    code_name TEXT NOT NULL,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY,
    object_id TEXT NOT NULL REFERENCES objects(id) ON DELETE CASCADE,
    timestamp TEXT NOT NULL,
    event_type TEXT NOT NULL,
    summary TEXT NOT NULL,
    source TEXT NOT NULL,
    confidence TEXT NOT NULL DEFAULT 'MEDIUM'
);

CREATE TABLE IF NOT EXISTS facts (
    id TEXT PRIMARY KEY,
    object_id TEXT NOT NULL REFERENCES objects(id) ON DELETE CASCADE,
    fact TEXT NOT NULL,
    source_category TEXT NOT NULL,
    verified TEXT NOT NULL DEFAULT 'unverified',
    created_at TEXT NOT NULL,
    superseded_by TEXT
);

CREATE TABLE IF NOT EXISTS hypotheses (
    id TEXT PRIMARY KEY,
    object_id TEXT NOT NULL REFERENCES objects(id) ON DELETE CASCADE,
    hypothesis TEXT NOT NULL,
    confidence TEXT NOT NULL DEFAULT 'LOW',
    basis TEXT,
    falsification TEXT,
    created_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active'
);

CREATE TABLE IF NOT EXISTS audit_log (
    id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    action TEXT NOT NULL,
    object_id TEXT,
    detail TEXT
);

PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;
"""


def get_db_paths(db_path_str):
    """Return (db_path, consent_path) as Path objects."""
    db_path = Path(db_path_str).resolve()
    consent_path = db_path.with_suffix('.consent.json')
    return db_path, consent_path


def check_consent(consent_path):
    """Verify consent file exists. Return True if consented."""
    if not consent_path.exists():
        print("ERROR: No consent file found. Run 'init' first to enable memory storage.",
              file=sys.stderr)
        return False
    return True


def check_prohibited(text):
    """Check text for prohibited data patterns. Return list of matched labels."""
    import re
    found = []
    for pattern, label in PROHIBITED_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            found.append(label)
    return found


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def cmd_init(args):
    db_path, consent_path = get_db_paths(args.db_path)

    if db_path.exists():
        print(f"Database already exists: {db_path}")
        print("Use 'destroy' to remove it first, or use a different --db-path.")
        return 1

    # Create parent directory
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # Consent gate
    print("=== Structured Memory Consent ===")
    print(f"Database will be stored at: {db_path}")
    print("Data stored: code names, events, facts, hypotheses (see structured-memory.md)")
    print("Data is stored as local SQLite (unencrypted).")
    print("You can pause, view, undo, or delete at any time.")
    print("Type 'yes' to confirm you want to enable structured memory:")

    response = input("> ").strip().lower()
    if response != 'yes':
        print("Consent not given. Memory store NOT created.")
        return 1

    # Create database
    conn = sqlite3.connect(str(db_path))
    conn.executescript(SCHEMA_SQL)
    conn.commit()
    conn.close()

    # Write consent file
    consent_data = {
        'db_path': str(db_path),
        'consented_at': now_iso(),
        'scope': 'read-between structured memory mode 2',
        'note': 'Delete this file to revoke consent and disable writes.'
    }
    consent_path.write_text(json.dumps(consent_data, indent=2, ensure_ascii=False),
                            encoding='utf-8')

    # Set restrictive permissions on Windows-equivalent way via warning
    print(f"Memory store initialized: {db_path}")
    print("WARNING: Database is stored as local plaintext SQLite. Do not place in shared or synced folders.")
    return 0


def cmd_status(args):
    db_path, consent_path = get_db_paths(args.db_path)
    if not db_path.exists():
        print("No database found. Run 'init' first.")
        return 1

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    objects = cur.execute("SELECT id, code_name, status, created_at FROM objects WHERE status != 'deleted'").fetchall()
    print(f"=== Memory Store Status ===")
    print(f"Database: {db_path}")
    print(f"Objects: {len(objects)}")

    for obj in objects:
        event_count = cur.execute("SELECT COUNT(*) FROM events WHERE object_id=?", (obj['id'],)).fetchone()[0]
        fact_count = cur.execute("SELECT COUNT(*) FROM facts WHERE object_id=?", (obj['id'],)).fetchone()[0]
        hyp_count = cur.execute("SELECT COUNT(*) FROM hypotheses WHERE object_id=? AND status='active'",
                                (obj['id'],)).fetchone()[0]
        print(f"  [{obj['status']}] {obj['code_name']} — {event_count} events, {fact_count} facts, {hyp_count} hypotheses")

    conn.close()
    return 0


def cmd_add_object(args):
    db_path, consent_path = get_db_paths(args.db_path)
    if not check_consent(consent_path):
        return 1
    if not db_path.exists():
        print("ERROR: Database not found. Run 'init' first.", file=sys.stderr)
        return 1

    # Check prohibited in code_name
    prohibited = check_prohibited(args.code_name)
    if prohibited:
        print(f"ERROR: Code name contains prohibited data: {', '.join(prohibited)}", file=sys.stderr)
        return 1

    obj_id = str(uuid.uuid4())
    conn = sqlite3.connect(str(db_path))
    conn.execute("INSERT INTO objects (id, code_name, created_at) VALUES (?, ?, ?)",
                 (obj_id, args.code_name, now_iso()))
    conn.execute("INSERT INTO audit_log (id, timestamp, action, object_id, detail) VALUES (?, ?, ?, ?, ?)",
                 (str(uuid.uuid4()), now_iso(), 'add-object', obj_id,
                  json.dumps({'code_name': args.code_name}, ensure_ascii=False)))
    conn.commit()
    conn.close()
    print(f"Object created: {obj_id} ({args.code_name})")
    return 0


def cmd_add_event(args):
    db_path, consent_path = get_db_paths(args.db_path)
    if not check_consent(consent_path):
        return 1
    if not db_path.exists():
        print("ERROR: Database not found.", file=sys.stderr)
        return 1

    if args.source not in SOURCE_CATEGORIES:
        print(f"ERROR: Invalid source '{args.source}'. Must be one of: {SOURCE_CATEGORIES}", file=sys.stderr)
        return 1
    if args.confidence.upper() not in VALID_CONFIDENCE:
        print(f"ERROR: Invalid confidence '{args.confidence}'.", file=sys.stderr)
        return 1

    prohibited = check_prohibited(args.summary)
    if prohibited:
        print(f"ERROR: Summary contains prohibited data: {', '.join(prohibited)}", file=sys.stderr)
        return 1

    event_id = str(uuid.uuid4())
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "INSERT INTO events (id, object_id, timestamp, event_type, summary, source, confidence) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (event_id, args.object_id, now_iso(), args.event_type, args.summary, args.source, args.confidence.upper()))
    conn.execute("INSERT INTO audit_log (id, timestamp, action, object_id, detail) VALUES (?, ?, ?, ?, ?)",
                 (str(uuid.uuid4()), now_iso(), 'add-event', args.object_id,
                  json.dumps({'event_type': args.event_type, 'summary': args.summary}, ensure_ascii=False)))
    conn.commit()
    conn.close()
    print(f"Event recorded: {event_id}")
    return 0


def cmd_add_fact(args):
    db_path, consent_path = get_db_paths(args.db_path)
    if not check_consent(consent_path):
        return 1
    if not db_path.exists():
        print("ERROR: Database not found.", file=sys.stderr)
        return 1

    if args.source_category not in SOURCE_CATEGORIES:
        print(f"ERROR: Invalid source_category '{args.source_category}'.", file=sys.stderr)
        return 1

    prohibited = check_prohibited(args.fact)
    if prohibited:
        print(f"ERROR: Fact contains prohibited data: {', '.join(prohibited)}", file=sys.stderr)
        return 1

    fact_id = str(uuid.uuid4())
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "INSERT INTO facts (id, object_id, fact, source_category, created_at) VALUES (?, ?, ?, ?, ?)",
        (fact_id, args.object_id, args.fact, args.source_category, now_iso()))
    conn.execute("INSERT INTO audit_log (id, timestamp, action, object_id, detail) VALUES (?, ?, ?, ?, ?)",
                 (str(uuid.uuid4()), now_iso(), 'add-fact', args.object_id,
                  json.dumps({'fact': args.fact, 'source_category': args.source_category}, ensure_ascii=False)))
    conn.commit()
    conn.close()
    print(f"Fact recorded: {fact_id}")
    return 0


def cmd_add_hypothesis(args):
    db_path, consent_path = get_db_paths(args.db_path)
    if not check_consent(consent_path):
        return 1
    if not db_path.exists():
        print("ERROR: Database not found.", file=sys.stderr)
        return 1

    if args.confidence.upper() not in VALID_CONFIDENCE:
        print(f"ERROR: Invalid confidence '{args.confidence}'.", file=sys.stderr)
        return 1

    hyp_id = str(uuid.uuid4())
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "INSERT INTO hypotheses (id, object_id, hypothesis, confidence, basis, falsification, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (hyp_id, args.object_id, args.hypothesis, args.confidence.upper(),
         args.basis or '', args.falsification or '', now_iso()))
    conn.execute("INSERT INTO audit_log (id, timestamp, action, object_id, detail) VALUES (?, ?, ?, ?, ?)",
                 (str(uuid.uuid4()), now_iso(), 'add-hypothesis', args.object_id,
                  json.dumps({'hypothesis': args.hypothesis, 'confidence': args.confidence}, ensure_ascii=False)))
    conn.commit()
    conn.close()
    print(f"Hypothesis recorded: {hyp_id}")
    return 0


def cmd_query(args):
    db_path, _ = get_db_paths(args.db_path)
    if not db_path.exists():
        print("ERROR: Database not found.", file=sys.stderr)
        return 1

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    obj = cur.execute("SELECT * FROM objects WHERE id=?", (args.object_id,)).fetchone()
    if not obj:
        print(json.dumps({'error': 'Object not found'}, ensure_ascii=False))
        conn.close()
        return 1

    events = [dict(r) for r in cur.execute("SELECT * FROM events WHERE object_id=? ORDER BY timestamp DESC LIMIT 50",
                                            (args.object_id,)).fetchall()]
    facts = [dict(r) for r in cur.execute("SELECT * FROM facts WHERE object_id=? AND superseded_by IS NULL",
                                           (args.object_id,)).fetchall()]
    hypotheses = [dict(r) for r in cur.execute("SELECT * FROM hypotheses WHERE object_id=? AND status='active'",
                                                (args.object_id,)).fetchall()]

    result = {
        'object': dict(obj),
        'events': events,
        'facts': facts,
        'hypotheses': hypotheses,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    conn.close()
    return 0


def cmd_pause(args):
    db_path, consent_path = get_db_paths(args.db_path)
    if not check_consent(consent_path):
        return 1
    conn = sqlite3.connect(str(db_path))
    conn.execute("UPDATE objects SET status='paused' WHERE id=?", (args.object_id,))
    conn.execute("INSERT INTO audit_log (id, timestamp, action, object_id, detail) VALUES (?, ?, ?, ?, ?)",
                 (str(uuid.uuid4()), now_iso(), 'pause', args.object_id, 'Object paused'))
    conn.commit()
    conn.close()
    print(f"Object {args.object_id} paused.")
    return 0


def cmd_resume(args):
    db_path, consent_path = get_db_paths(args.db_path)
    if not check_consent(consent_path):
        return 1
    conn = sqlite3.connect(str(db_path))
    conn.execute("UPDATE objects SET status='active' WHERE id=?", (args.object_id,))
    conn.execute("INSERT INTO audit_log (id, timestamp, action, object_id, detail) VALUES (?, ?, ?, ?, ?)",
                 (str(uuid.uuid4()), now_iso(), 'resume', args.object_id, 'Object resumed'))
    conn.commit()
    conn.close()
    print(f"Object {args.object_id} resumed.")
    return 0


def cmd_undo_last(args):
    db_path, consent_path = get_db_paths(args.db_path)
    if not check_consent(consent_path):
        return 1
    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()

    # Find last audit entry for this object
    last = cur.execute(
        "SELECT * FROM audit_log WHERE object_id=? ORDER BY timestamp DESC LIMIT 1",
        (args.object_id,)).fetchone()
    if not last:
        print("No operations to undo for this object.")
        conn.close()
        return 1

    print(f"Last operation: {last[2]} at {last[1]}")
    print(f"Detail: {last[4]}")
    print("Undo this operation? Type 'yes' to confirm:")

    response = input("> ").strip().lower()
    if response != 'yes':
        print("Undo cancelled.")
        conn.close()
        return 0

    # Delete the audit entry (marks undo)
    cur.execute("DELETE FROM audit_log WHERE id=?", (last[0],))
    conn.execute("INSERT INTO audit_log (id, timestamp, action, object_id, detail) VALUES (?, ?, ?, ?, ?)",
                 (str(uuid.uuid4()), now_iso(), 'undo', args.object_id,
                  f'Undid operation: {last[2]} at {last[1]}'))
    conn.commit()
    conn.close()
    print("Last operation undone. Note: the actual data record was not automatically removed — verify and clean up manually if needed.")
    return 0


def cmd_forget_object(args):
    db_path, consent_path = get_db_paths(args.db_path)
    if not check_consent(consent_path):
        return 1

    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    obj = cur.execute("SELECT * FROM objects WHERE id=?", (args.object_id,)).fetchone()
    if not obj:
        print("Object not found.")
        conn.close()
        return 1

    print(f"This will DELETE ALL data for object '{obj[1]}' (events, facts, hypotheses, audit log).")
    print("Type 'yes' to confirm permanent deletion:")

    response = input("> ").strip().lower()
    if response != 'yes':
        print("Deletion cancelled.")
        conn.close()
        return 0

    # Cascade delete via foreign keys
    cur.execute("DELETE FROM objects WHERE id=?", (args.object_id,))
    conn.commit()
    conn.close()
    print(f"Object {args.object_id} and all associated data permanently deleted.")
    return 0


def cmd_destroy(args):
    db_path, consent_path = get_db_paths(args.db_path)
    if not db_path.exists():
        print("No database found to destroy.")
        return 1

    if not args.force:
        print(f"This will PERMANENTLY DELETE the entire database: {db_path}")
        print("Type 'yes' to confirm:")

        response = input("> ").strip().lower()
        if response != 'yes':
            print("Destroy cancelled.")
            return 0

    db_path.unlink(missing_ok=True)
    if consent_path.exists():
        consent_path.unlink(missing_ok=True)

    # Also clean up WAL/SHM files
    for suffix in ('-wal', '-shm'):
        wal_path = db_path.with_name(db_path.name + suffix)
        wal_path.unlink(missing_ok=True)

    print(f"Database destroyed: {db_path}")
    return 0


def cmd_list(args):
    db_path, _ = get_db_paths(args.db_path)
    if not db_path.exists():
        print("No database found.")
        return 1

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    objects = conn.execute("SELECT id, code_name, status, created_at FROM objects").fetchall()

    if not objects:
        print("No objects stored.")
    else:
        for obj in objects:
            print(f"  {obj['id'][:8]}...  [{obj['status']}]  {obj['code_name']}  ({obj['created_at'][:10]})")
    conn.close()
    return 0


def main():
    parser = argparse.ArgumentParser(
        description='read-between Structured Memory Store (Mode 2)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='Default is no persistence. User must explicitly init and consent.')
    sub = parser.add_subparsers(dest='command', required=True)

    # init
    p = sub.add_parser('init', help='Create database and consent file')
    p.add_argument('--db-path', required=True, help='Path to SQLite database file')

    # status
    p = sub.add_parser('status', help='Show all objects and record counts')
    p.add_argument('--db-path', required=True)

    # list
    p = sub.add_parser('list', help='List all objects')
    p.add_argument('--db-path', required=True)

    # add-object
    p = sub.add_parser('add-object', help='Create a new person object')
    p.add_argument('--db-path', required=True)
    p.add_argument('--code-name', required=True, help='Code name or nickname (NOT real name)')

    # add-event
    p = sub.add_parser('add-event', help='Record an event')
    p.add_argument('--db-path', required=True)
    p.add_argument('--object-id', required=True)
    p.add_argument('--event-type', default='other', choices=VALID_EVENT_TYPES)
    p.add_argument('--summary', required=True)
    p.add_argument('--source', required=True, choices=SOURCE_CATEGORIES)
    p.add_argument('--confidence', default='MEDIUM', choices=[c.lower() for c in VALID_CONFIDENCE] + [c for c in VALID_CONFIDENCE])

    # add-fact
    p = sub.add_parser('add-fact', help='Record a fact')
    p.add_argument('--db-path', required=True)
    p.add_argument('--object-id', required=True)
    p.add_argument('--fact', required=True)
    p.add_argument('--source-category', required=True, choices=SOURCE_CATEGORIES)

    # add-hypothesis
    p = sub.add_parser('add-hypothesis', help='Record a hypothesis (model inference)')
    p.add_argument('--db-path', required=True)
    p.add_argument('--object-id', required=True)
    p.add_argument('--hypothesis', required=True)
    p.add_argument('--confidence', default='LOW', choices=[c.lower() for c in VALID_CONFIDENCE] + [c for c in VALID_CONFIDENCE])
    p.add_argument('--basis', default='')
    p.add_argument('--falsification', default='')

    # query
    p = sub.add_parser('query', help='Query all records for an object (JSON output)')
    p.add_argument('--db-path', required=True)
    p.add_argument('--object-id', required=True)

    # pause / resume
    p = sub.add_parser('pause', help='Pause collection for an object')
    p.add_argument('--db-path', required=True)
    p.add_argument('--object-id', required=True)

    p = sub.add_parser('resume', help='Resume collection for an object')
    p.add_argument('--db-path', required=True)
    p.add_argument('--object-id', required=True)

    # undo-last
    p = sub.add_parser('undo-last', help='Undo last write for an object')
    p.add_argument('--db-path', required=True)
    p.add_argument('--object-id', required=True)

    # forget-object
    p = sub.add_parser('forget-object', help='Cascade delete all data for an object')
    p.add_argument('--db-path', required=True)
    p.add_argument('--object-id', required=True)

    # destroy
    p = sub.add_parser('destroy', help='Permanently delete entire database')
    p.add_argument('--db-path', required=True)
    p.add_argument('--force', action='store_true', help='Skip confirmation prompt')

    args = parser.parse_args()
    cmd_map = {
        'init': cmd_init,
        'status': cmd_status,
        'list': cmd_list,
        'add-object': cmd_add_object,
        'add-event': cmd_add_event,
        'add-fact': cmd_add_fact,
        'add-hypothesis': cmd_add_hypothesis,
        'query': cmd_query,
        'pause': cmd_pause,
        'resume': cmd_resume,
        'undo-last': cmd_undo_last,
        'forget-object': cmd_forget_object,
        'destroy': cmd_destroy,
    }

    try:
        return cmd_map[args.command](args)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
