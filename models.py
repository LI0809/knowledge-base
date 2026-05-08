import sqlite3
import uuid
from datetime import datetime, timezone

from config import DB_PATH, NOTES_DIR


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS notes (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        );

        CREATE TABLE IF NOT EXISTS note_tags (
            note_id TEXT NOT NULL REFERENCES notes(id) ON DELETE CASCADE,
            tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
            PRIMARY KEY (note_id, tag_id)
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(
            note_id, title, content, tokenize='unicode61'
        );
    """)
    conn.commit()
    conn.close()


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _read_note_file(note_id: str) -> str:
    path = NOTES_DIR / f"{note_id}.md"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


def _write_note_file(note_id: str, content: str):
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    (NOTES_DIR / f"{note_id}.md").write_text(content, encoding="utf-8")


def _delete_note_file(note_id: str):
    path = NOTES_DIR / f"{note_id}.md"
    if path.exists():
        path.unlink()


def list_notes(tag: str | None = None, search: str | None = None) -> list[dict]:
    conn = get_db()
    if search:
        rows = conn.execute("""
            SELECT n.id, n.title, n.created_at, n.updated_at
            FROM notes n
            JOIN notes_fts fts ON n.id = fts.note_id
            WHERE notes_fts MATCH ?
            ORDER BY rank
        """, (search,)).fetchall()
    elif tag:
        rows = conn.execute("""
            SELECT n.id, n.title, n.created_at, n.updated_at
            FROM notes n
            JOIN note_tags nt ON n.id = nt.note_id
            JOIN tags t ON nt.tag_id = t.id
            WHERE t.name = ?
            ORDER BY n.updated_at DESC
        """, (tag,)).fetchall()
    else:
        rows = conn.execute("""
            SELECT id, title, created_at, updated_at
            FROM notes
            ORDER BY updated_at DESC
        """).fetchall()

    notes = []
    for row in rows:
        note = dict(row)
        note["tags"] = _get_note_tags(conn, note["id"])
        notes.append(note)
    conn.close()
    return notes


def get_note(note_id: str) -> dict | None:
    conn = get_db()
    row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    if not row:
        conn.close()
        return None
    note = dict(row)
    note["content"] = _read_note_file(note_id)
    note["tags"] = _get_note_tags(conn, note_id)
    conn.close()
    return note


def create_note(title: str, content: str = "", tag_names: list[str] | None = None) -> dict:
    note_id = uuid.uuid4().hex[:12]
    now = _now()
    conn = get_db()
    conn.execute(
        "INSERT INTO notes (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
        (note_id, title, now, now)
    )
    conn.execute(
        "INSERT INTO notes_fts (note_id, title, content) VALUES (?, ?, ?)",
        (note_id, title, content)
    )
    _write_note_file(note_id, content)
    if tag_names:
        _set_note_tags(conn, note_id, tag_names)
    conn.commit()
    conn.close()
    return get_note(note_id)


def update_note(note_id: str, title: str | None = None, content: str | None = None,
                tag_names: list[str] | None = None) -> dict | None:
    existing = get_note(note_id)
    if not existing:
        return None

    conn = get_db()
    new_title = title if title is not None else existing["title"]
    new_content = content if content is not None else existing["content"]
    now = _now()

    conn.execute(
        "UPDATE notes SET title = ?, updated_at = ? WHERE id = ?",
        (new_title, now, note_id)
    )
    conn.execute(
        "UPDATE notes_fts SET title = ?, content = ? WHERE note_id = ?",
        (new_title, new_content, note_id)
    )
    _write_note_file(note_id, new_content)

    if tag_names is not None:
        conn.execute("DELETE FROM note_tags WHERE note_id = ?", (note_id,))
        _set_note_tags(conn, note_id, tag_names)

    conn.commit()
    conn.close()
    return get_note(note_id)


def delete_note(note_id: str) -> bool:
    conn = get_db()
    cur = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    if cur.rowcount:
        conn.execute("DELETE FROM notes_fts WHERE note_id = ?", (note_id,))
    conn.commit()
    conn.close()
    if cur.rowcount:
        _delete_note_file(note_id)
        return True
    return False


def list_tags() -> list[dict]:
    conn = get_db()
    rows = conn.execute("""
        SELECT t.id, t.name, COUNT(nt.note_id) AS note_count
        FROM tags t
        LEFT JOIN note_tags nt ON t.id = nt.tag_id
        GROUP BY t.id
        ORDER BY t.name
    """).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def create_tag(name: str) -> dict | None:
    conn = get_db()
    try:
        cur = conn.execute("INSERT INTO tags (name) VALUES (?)", (name,))
        conn.commit()
        tag_id = cur.lastrowid
        conn.close()
        return {"id": tag_id, "name": name, "note_count": 0}
    except sqlite3.IntegrityError:
        conn.close()
        return None


def delete_tag(tag_id: int) -> bool:
    conn = get_db()
    cur = conn.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
    conn.commit()
    conn.close()
    return cur.rowcount > 0


def _get_note_tags(conn: sqlite3.Connection, note_id: str) -> list[dict]:
    rows = conn.execute("""
        SELECT t.id, t.name FROM tags t
        JOIN note_tags nt ON t.id = nt.tag_id
        WHERE nt.note_id = ?
        ORDER BY t.name
    """, (note_id,)).fetchall()
    return [dict(r) for r in rows]


def _set_note_tags(conn: sqlite3.Connection, note_id: str, tag_names: list[str]):
    for name in tag_names:
        name = name.strip()
        if not name:
            continue
        row = conn.execute("SELECT id FROM tags WHERE name = ?", (name,)).fetchone()
        if row:
            tag_id = row["id"]
        else:
            cur = conn.execute("INSERT INTO tags (name) VALUES (?)", (name,))
            tag_id = cur.lastrowid
        conn.execute(
            "INSERT OR IGNORE INTO note_tags (note_id, tag_id) VALUES (?, ?)",
            (note_id, tag_id)
        )
