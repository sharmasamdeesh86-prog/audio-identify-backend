from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
import os, json, uuid, time

app = FastAPI()

# ---- Settings ----
DATA_DIR = "data"
REF_DIR = os.path.join(DATA_DIR, "ref")
DB_PATH = os.path.join(DATA_DIR, "db.json")
HISTORY_PATH = os.path.join(DATA_DIR, "history.json")

os.makedirs(REF_DIR, exist_ok=True)

def _ensure_json(path: str, default_obj):
    if not os.path.exists(path):
        with open(path, "w") as f:
            json.dump(default_obj, f, indent=2)

_ensure_json(DB_PATH, {"items": []})
_ensure_json(HISTORY_PATH, {"events": []})

# Allow Vercel app to call this API
# (You can lock this down later to your Vercel domain.)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

def load_json(path: str):
    with open(path, "r") as f:
        return json.load(f)

def save_json(path: str, obj):
    with open(path, "w") as f:
        json.dump(obj, f, indent=2)

@app.get("/health")
def health():
    return {"ok": True, "time": int(time.time())}

# ---------- Index reference audio ----------
@app.post("/index")
async def index_reference(
    title: str = Form(...),
    youtube_video_id: str = Form(...),
    start_seconds: int = Form(0),
    clip: UploadFile = File(...),
):
    """
    Upload a reference clip you have permission to index.
    This MVP stores the clip + metadata. (No full YouTube scraping.)
    """
    db = load_json(DB_PATH)
    item_id = str(uuid.uuid4())

    ext = "webm"
    if clip.filename and "." in clip.filename:
        ext = clip.filename.rsplit(".", 1)[-1].lower()

    path = os.path.join(REF_DIR, f"{item_id}.{ext}")
    content = await clip.read()
    with open(path, "wb") as f:
        f.write(content)

    item = {
        "id": item_id,
        "title": title,
        "youtube_video_id": youtube_video_id,
        "start_seconds": int(start_seconds),
        "path": path,
        "created_at": int(time.time()),
    }
    db["items"].append(item)
    save_json(DB_PATH, db)

    return {"indexed": True, "id": item_id, "count": len(db["items"])}

# ---------- Identify (MVP placeholder matcher) ----------
@app.post("/identify")
async def identify(clip: UploadFile = File(...)):
    """
    MVP: Returns the first indexed item.
    Next: replace with fingerprint+embedding matching + timestamp estimation.
    """
    db = load_json(DB_PATH)
    if not db["items"]:
        return {"match": False, "confidence": 0.0, "reason": "No reference clips indexed yet."}

    # Placeholder "match" (replace later)
    best = db["items"][0]

    # YouTube redirect URL with timestamp
    url = f"https://www.youtube.com/watch?v={best['youtube_video_id']}"
    t = max(0, int(best.get("start_seconds", 0)))
    url_with_time = f"{url}&t={t}s" if t else url

    result = {
        "match": True,
        "confidence": 0.55,
        "title": best["title"],
        "youtube_video_id": best["youtube_video_id"],
        "start_seconds": t,
        "url": url_with_time
    }

    # Auto-save to history
    hist = load_json(HISTORY_PATH)
    hist["events"].insert(0, {**result, "saved_at": int(time.time())})
    hist["events"] = hist["events"][:50]  # keep last 50
    save_json(HISTORY_PATH, hist)

    return result

# ---------- History ----------
@app.get("/history")
def history():
    return load_json(HISTORY_PATH)

@app.post("/history")
def save_history(
    title: str,
    url: str,
    confidence: float = 0.0,
    start_seconds: int = 0
):
    hist = load_json(HISTORY_PATH)
    hist["events"].insert(0, {
        "match": True,
        "title": title,
        "url": url,
        "confidence": confidence,
        "start_seconds": start_seconds,
        "saved_at": int(time.time()),
    })
    hist["events"] = hist["events"][:50]
    save_json(HISTORY_PATH, hist)
    return {"saved": True, "count": len(hist["events"])}
