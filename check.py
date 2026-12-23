import requests, json, os, re, time

URL = "https://egy.voxcinemas.com/showtimes?c=city-centre-almaza&m=avengers-doomsday-infinity-vision&d=20261224"
TOKEN = os.environ["TOKEN"]
CHAT_IDS = [c.strip() for c in os.environ["CHAT_ID"].split(",") if c.strip()]
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
FILE = "seen.json"
TEST = False
CINEMA = "city centre almaza"
KNOWN = ["11:15am", "3:00pm", "6:45pm"]
TIME_RE = r"\d{1,2}:\d{2}\s*[ap]m"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
}


def send_telegram(text):
    for cid in CHAT_IDS:
        try:
            requests.get(
                f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                params={"chat_id": cid, "text": text},
                timeout=20,
            )
        except Exception as e:
            print("تليجرام فشل:", type(e).__name__)


def send_ntfy(text, priority=3, click=None):
    if not NTFY_TOPIC:
        return
    body = {
        "topic": NTFY_TOPIC,
        "message": text,
        "title": "Doomsday",
        "priority": priority,
    }
    if click:
        body["click"] = click
    try:
        requests.post("https://ntfy.sh", json=body, timeout=20)
    except Exception as e:
        print("ntfy فشل:", type(e).__name__)


def send(text, priority=3, click=None):
    send_telegram(text)
    send_ntfy(text, priority, click)


def alert(text, times=5, gap=15):
    for i in range(times):
        send(f"🚨 ({i + 1}/{times}) {text}\n{URL}", priority=5, click=URL)
        if i < times - 1:
            time.sleep(gap)


def max_times(clean):
    for m in re.finditer(re.escape(CINEMA), clean):
        chunk = clean[m.end(): m.end() + 800]
        mm = re.search(r"\bmax\b((?:\s*" + TIME_RE + r")+)", chunk)
        if mm:
            found = re.findall(TIME_RE, mm.group(1))
            return [re.sub(r"\s+", "", t) for t in found]
    return None


is_manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"

state = json.load(open(FILE)) if os.path.exists(FILE) else {}

r = None
for attempt in range(3):
    try:
        r = requests.get(URL, headers=HEADERS, timeout=45)
        break
    except Exception as e:
        print("محاولة", attempt + 1, "فشلت:", type(e).__name__)
        time.sleep(5)

if r is None:
    print("الموقع مش بيرد")
    raise SystemExit(0)

clean = re.sub(r"<[^>]+>", " ", r.text)
clean = re.sub(r"\s+", " ", clean).lower()

print("status", r.status_code, "| حجم الصفحة", len(clean))

times = max_times(clean)
print("أوقات MAX في الماظة:", times)

baseline = state.get("almaza_max", KNOWN)
new = []
if times is not None:
    new = [t for t in times if t not in baseline]
    if new:
        baseline = baseline + new

state["almaza_max"] = baseline
json.dump(state, open(FILE, "w"))

if is_manual:
    shown = " ".join(times) if times else "مفيش خانة MAX"
    send(f"البوت شغال ✅\nأوقات MAX في الماظة يوم الخميس 24:\n{shown}")

if TEST and is_manual:
    alert("ده اختبار بس، متقلقش")

if new:
    alert("ظهرت حفلة MAX جديدة في الماظة يوم الخميس 24 ديسمبر ← " + " و ".join(new))
