"""Database, accounts, chats and college entries. Standard library only."""
import hashlib, re, secrets, shutil, sqlite3, time
from contextlib import contextmanager
from pathlib import Path

DB = Path(__file__).resolve().parent.parent / "data" / "delta.db"
CATEGORIES = ("qa", "syllabus", "notes", "timetable", "result", "announcement", "department", "other")

class Problem(Exception):
    def __init__(self, status, message):
        super().__init__(message); self.status, self.message = status, message

@contextmanager
def db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(DB); c.row_factory = sqlite3.Row; c.execute("PRAGMA foreign_keys=ON")
    try:
        with c: yield c
    finally: c.close()

def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,name TEXT,email TEXT UNIQUE,password TEXT,role TEXT DEFAULT 'student',created REAL);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,expires REAL);
        CREATE TABLE IF NOT EXISTS chats(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,title TEXT,updated REAL);
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY,chat_id INTEGER REFERENCES chats(id) ON DELETE CASCADE,role TEXT,text TEXT);
        CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY,category TEXT,title TEXT,body TEXT,source TEXT,link TEXT,updated REAL);
        CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY,text TEXT,created REAL);
        """)
        if not c.execute("SELECT 1 FROM items").fetchone():
            for s in (6, 5, 4):
                c.execute("INSERT INTO items(category,title,body,source,link,updated) VALUES('syllabus',?,?,?,?,?)",
                          (f"S{s} Computer Engineering Syllabus", "Find the syllabus on the SITTTR Kerala website.",
                           "SITTTR Kerala", "https://sitttrkerala.ac.in/", time.time()))

        if not c.execute("PRAGMA user_version").fetchone()[0]:
            for n in ("Computer", "Electronics", "Electrical", "Mechanical", "Civil"):
                c.execute("INSERT INTO items(category,title,body,source,link,updated) VALUES('department',?,?,?,?,?)",
                          (f"{n} Engineering", "Diploma branch.", "College website", "https://sreeramapoly.ac.in/", time.time()))
            c.execute("PRAGMA user_version=1")

def log(c, text): c.execute("INSERT INTO activity(text,created) VALUES(?,?)", (text, time.time()))

def _hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + "$" + hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()

def signup(name, email, password):
    name, email = name.strip()[:60], email.strip().lower()
    if not name or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or not 8 <= len(password) <= 128:
        raise Problem(400, "Enter your name, a valid email and a password of 8 or more characters.")
    with db() as c:
        try: c.execute("INSERT INTO users(name,email,password,created) VALUES(?,?,?,?)", (name, email, _hash(password), time.time()))
        except sqlite3.IntegrityError: raise Problem(409, "An account with this email already exists.")
        log(c, f"New student registered: {name}")

def login(email, password, remember):
    with db() as c:
        u = c.execute("SELECT * FROM users WHERE email=?", (email.strip().lower(),)).fetchone()
        stored = u["password"] if u else _hash("x")
        if not secrets.compare_digest(_hash(password[:128], stored.split("$")[0]), stored) or not u:
            raise Problem(401, "Wrong email or password.")
        token = secrets.token_urlsafe(32)
        c.execute("DELETE FROM sessions WHERE expires<?", (time.time(),))
        c.execute("INSERT INTO sessions VALUES(?,?,?)", (token, u["id"], time.time() + 86400 * (30 if remember else 1)))
    return token

def user_for(token, admin=False):
    with db() as c:
        u = c.execute("SELECT u.id,u.name,u.email,u.role FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=? AND s.expires>?",
                      (token, time.time())).fetchone()
    if not u: raise Problem(401, "Please sign in again.")
    if admin and u["role"] != "admin": raise Problem(403, "Admin only.")
    return dict(u)

def logout(token):
    with db() as c: c.execute("DELETE FROM sessions WHERE token=?", (token,))

def rows(sql, args=()):
    with db() as c: return [dict(r) for r in c.execute(sql, args)]

def own_chat(c, uid, chat_id):
    if not c.execute("SELECT 1 FROM chats WHERE id=? AND user_id=?", (chat_id, uid)).fetchone():
        raise Problem(404, "Chat not found.")

def start_turn(uid, chat_id, message, regenerate=False):
    """Save the question. Returns (chat_id, question, earlier messages)."""
    with db() as c:
        if chat_id:
            own_chat(c, uid, chat_id)
        else:
            if regenerate or not message.strip(): raise Problem(400, "Message cannot be empty.")
            chat_id = c.execute("INSERT INTO chats(user_id,title,updated) VALUES(?,?,?)", (uid, message.strip()[:40], time.time())).lastrowid
        if regenerate:
            last = c.execute("SELECT * FROM messages WHERE chat_id=? ORDER BY id DESC LIMIT 1", (chat_id,)).fetchone()
            if last and last["role"] == "model": c.execute("DELETE FROM messages WHERE id=?", (last["id"],))
        else:
            if not message.strip(): raise Problem(400, "Message cannot be empty.")
            c.execute("INSERT INTO messages(chat_id,role,text) VALUES(?,'user',?)", (chat_id, message.strip()))
        c.execute("UPDATE chats SET updated=? WHERE id=?", (time.time(), chat_id))
        history = [dict(r) for r in c.execute("SELECT role,text FROM messages WHERE chat_id=? ORDER BY id", (chat_id,))]
    if not history or history[-1]["role"] != "user": raise Problem(400, "Nothing to answer.")
    return chat_id, history[-1]["text"], history[:-1]

def save_answer(chat_id, text):
    if text.strip():
        with db() as c:
            if c.execute("SELECT 1 FROM chats WHERE id=?", (chat_id,)).fetchone():
                c.execute("INSERT INTO messages(chat_id,role,text) VALUES(?,'model',?)", (chat_id, text))

STOP = set("the a an is are of in on to for and or what which who how when where do does can i me my you it this that about tell please".split())
def words(t): return {w for w in re.findall(r"\w+", t.lower()) if len(w) > 1 and w not in STOP}

def search_items(query, k=4):
    q = words(query)
    scored = [(len(q & words(i["title"] + " " + i["body"] + " " + i["category"])), i) for i in rows("SELECT * FROM items ORDER BY updated DESC")]
    scored.sort(key=lambda s: s[0], reverse=True)
    return [i for n, i in scored[:k] if n]

def save_item(data, item_id=None):
    cat, title = data.get("category", "qa"), data.get("title", "").strip()[:200]
    body, source, link = (data.get(k, "").strip() for k in ("body", "source", "link"))
    if cat not in CATEGORIES or not title: raise Problem(400, "A title and a valid category are required.")
    if link and not link.startswith(("https://", "http://", "/uploads/")): raise Problem(400, "The link must start with http:// or https://")
    values = (cat, title, body[:8000], source[:100], link[:500], time.time())
    with db() as c:
        if item_id:
            if not c.execute("UPDATE items SET category=?,title=?,body=?,source=?,link=?,updated=? WHERE id=?", values + (item_id,)).rowcount:
                raise Problem(404, "Entry not found.")
        else: c.execute("INSERT INTO items(category,title,body,source,link,updated) VALUES(?,?,?,?,?,?)", values)
        log(c, f"{'Updated' if item_id else 'Added'} {cat}: {title}")

def delete_item(item_id, uploads, docs):
    with db() as c:
        old = c.execute("SELECT title,link FROM items WHERE id=?", (item_id,)).fetchone()
        if not old: raise Problem(404, "Entry not found.")
        c.execute("DELETE FROM items WHERE id=?", (item_id,)); log(c, f"Deleted: {old['title']}")
    sync_files(uploads, docs, old["link"])

def sync_files(uploads, docs, old_link=""):
    """The AI reads an uploaded document only while a saved entry links to it."""
    used = {r["link"][9:] for r in rows("SELECT link FROM items WHERE link LIKE '/uploads/%'")}
    docs.mkdir(parents=True, exist_ok=True)
    for f in docs.iterdir():
        if re.fullmatch(r"[0-9a-f]{16}\.(pdf|txt|md)", f.name) and f.name not in used: f.unlink()
    for name in used:
        src = uploads / Path(name).name
        if src.suffix in (".pdf", ".txt", ".md") and src.is_file() and not (docs / src.name).exists():
            shutil.copy(src, docs / src.name)
    if old_link.startswith("/uploads/") and old_link[9:] not in used:
        (uploads / Path(old_link[9:]).name).unlink(missing_ok=True)

def dashboard():
    count = lambda sql: rows(sql)[0]["n"]
    return {"chats": count("SELECT COUNT(*) n FROM chats"), "students": count("SELECT COUNT(*) n FROM users WHERE role='student'"),
            "resources": count("SELECT COUNT(*) n FROM items WHERE category IN ('syllabus','notes','timetable','result','other')"),
            "activity": rows("SELECT text,created FROM activity ORDER BY id DESC LIMIT 20")}
