"""DELTA entry point.  Run from the project root:  python -m uvicorn backend.main:app --reload"""
import logging, secrets, time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, File, Header, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend import core, rag
from backend.config import FRONTEND_DIR, ROOT_DIR, settings
from backend.models import HistoryItem
from backend.services import gemini_service

log = logging.getLogger("delta")
UPLOADS = ROOT_DIR / "uploads"
UPLOADS.mkdir(exist_ok=True)

@asynccontextmanager
async def lifespan(app):
    core.init()
    try: rag.ensure_index()
    except Exception: log.exception("Knowledge index not ready; continuing")
    yield

app = FastAPI(title="DELTA", description=settings.tagline, lifespan=lifespan)

@app.exception_handler(core.Problem)
async def problem(_, exc): return JSONResponse({"detail": exc.message}, status_code=exc.status)

_hits = defaultdict(deque)
def limit(key, per_minute):
    now, window = time.monotonic(), _hits[key]
    while window and now - window[0] > 60: window.popleft()
    if len(window) >= per_minute: raise core.Problem(429, "Too many requests. Wait a minute and try again.")
    window.append(now)

def token(authorization: str = Header("")): return authorization.removeprefix("Bearer ")
def user(t: str = Depends(token)): return core.user_for(t)
def admin(t: str = Depends(token)): return core.user_for(t, admin=True)

class Signup(BaseModel): name: str; email: str; password: str
class Login(BaseModel): email: str; password: str; remember: bool = False
class Chat(BaseModel):
    message: str = Field("", max_length=settings.max_message_chars)
    chat_id: int | None = None
    regenerate: bool = False
    context: str = Field("", max_length=80)
class Rename(BaseModel): title: str = Field(..., min_length=1, max_length=60)
class Item(BaseModel): category: str = "qa"; title: str; body: str = ""; source: str = ""; link: str = ""

@app.post("/api/signup")
def signup(x: Signup, request: Request):
    limit(("signup", request.client.host), 5); core.signup(x.name, x.email, x.password); return {"ok": True}

@app.post("/api/login")
def login(x: Login, request: Request):
    limit(("login", request.client.host), 10); return {"token": core.login(x.email, x.password, x.remember)}

@app.post("/api/logout")
def logout(t: str = Depends(token)): core.logout(t); return {"ok": True}

@app.get("/api/me")
def me(u=Depends(user)): return u

@app.get("/api/chats")
def chats(u=Depends(user)): return core.rows("SELECT id,title FROM chats WHERE user_id=? ORDER BY updated DESC", (u["id"],))

@app.get("/api/chats/{cid}")
def messages(cid: int, u=Depends(user)):
    with core.db() as c: core.own_chat(c, u["id"], cid)
    return core.rows("SELECT role,text FROM messages WHERE chat_id=? ORDER BY id", (cid,))

@app.put("/api/chats/{cid}")
def rename(cid: int, x: Rename, u=Depends(user)):
    with core.db() as c: core.own_chat(c, u["id"], cid); c.execute("UPDATE chats SET title=? WHERE id=?", (x.title, cid))
    return {"ok": True}

@app.delete("/api/chats/{cid}")
def remove(cid: int, u=Depends(user)):
    with core.db() as c: core.own_chat(c, u["id"], cid); c.execute("DELETE FROM chats WHERE id=?", (cid,))
    return {"ok": True}

@app.post("/api/chat")
async def chat(x: Chat, u=Depends(user)):
    limit(("chat", u["id"]), settings.rate_limit_per_minute)
    cid, question, history = core.start_turn(u["id"], x.chat_id, x.message, x.regenerate)
    items = core.search_items(question)
    chunks = [{"title": i["title"], "url": i["link"], "text": i["body"] or i["title"]} for i in items]
    try: chunks += await rag.retrieve(question)
    except Exception: log.exception("Retrieval failed")

    async def body():
        answer = ""
        try:
            if settings.gemini_api_key:
                past = [HistoryItem(role=h["role"], text=h["text"][:20000]) for h in history]
                prompt = f"(Selected class: {x.context}) {question}" if x.context else question
                async for piece in gemini_service.stream_reply(prompt, past, chunks):
                    answer += piece; yield piece
            else:
                best = items[0] if items else None
                answer = (f"{best['title']}\n{best['body']}\n{best['link']}".strip() if best
                          else "I could not find verified information. AI replies are off until the admin adds a Gemini API key.")
                yield answer
        except Exception:
            log.exception("Gemini failed"); yield "\n\nThe AI service could not finish this reply. Try Regenerate."
        finally:
            core.save_answer(cid, answer)   # also keeps a partial answer after Stop

    return StreamingResponse(body(), media_type="text/plain; charset=utf-8", headers={"X-Chat-Id": str(cid), "Cache-Control": "no-cache"})

@app.get("/api/items")
def items(u=Depends(user)): return core.rows("SELECT * FROM items ORDER BY updated DESC")

def refresh(old_link=""):
    core.sync_files(UPLOADS, rag.DOCS_DIR, old_link)
    try: rag.ensure_index()
    except Exception: log.exception("Indexing failed")

@app.post("/api/items")
def add(x: Item, u=Depends(admin)): core.save_item(x.model_dump()); refresh(); return {"ok": True}

@app.put("/api/items/{iid}")
def edit(iid: int, x: Item, u=Depends(admin)):
    old = core.rows("SELECT link FROM items WHERE id=?", (iid,))
    core.save_item(x.model_dump(), iid); refresh(old[0]["link"]); return {"ok": True}

@app.delete("/api/items/{iid}")
def delete(iid: int, u=Depends(admin)):
    core.delete_item(iid, UPLOADS, rag.DOCS_DIR); refresh()
    return {"ok": True}

@app.post("/api/upload")
def upload(file: UploadFile = File(...), u=Depends(admin)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in {".pdf", ".txt", ".md", ".png", ".jpg", ".jpeg"}: raise core.Problem(400, "Use PDF, TXT, MD, PNG or JPG.")
    data = file.file.read(10_000_001)
    if len(data) > 10_000_000: raise core.Problem(400, "File must be under 10 MB.")
    name = secrets.token_hex(8) + ext
    (UPLOADS / name).write_bytes(data)
    return {"link": f"/uploads/{name}"}

@app.get("/api/admin/dashboard")
def dash(u=Depends(admin)): return core.dashboard()

@app.get("/api/admin/students")
def students(u=Depends(admin)): return core.rows("SELECT id,name,email FROM users WHERE role='student' ORDER BY id DESC")

@app.delete("/api/admin/students/{sid}")
def remove_student(sid: int, u=Depends(admin)):
    with core.db() as c: c.execute("DELETE FROM users WHERE id=? AND role='student'", (sid,)); core.log(c, "Removed a student account")
    return {"ok": True}

app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")
app.mount("/uploads", StaticFiles(directory=UPLOADS), name="uploads")

@app.get("/", include_in_schema=False)
def index(): return FileResponse(FRONTEND_DIR / "index.html")
