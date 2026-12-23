import requests, json, os, re, time

URL = "https://egy.voxcinemas.com/showtimes?c=city-centre-almaza&c=mall-of-egypt&m=avengers-doomsday-infinity-vision&d=20261224"
TOKEN = os.environ["TOKEN"]
CHAT_IDS = [c.strip() for c in os.environ["CHAT_ID"].split(",") if c.strip()]
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
FILE = "seen.json"
TEST = False
CINEMAS = ["city centre almaza", "mall of egypt"]
NAMES = {"city centre almaza": "الماظة", "mall of egypt": "مول مصر"}
INITIAL = {"city centre almaza": ["11:15am", "3:00pm", "6:45pm"]}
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


def max_times(clean, cinema):
    for m in re.finditer(re.escape(cinema), clean):
        chunk = clean[m.end(): m.end() + 800]
        for other in CINEMAS:
            if other != cinema:
                i = chunk.find(other)
                if i != -1:
                    chunk = chunk[:i]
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

current = {c: max_times(clean, c) for c in CINEMAS}
baseline = state.get("max_times", {})
for c, t in INITIAL.items():
    if c not in baseline:
        baseline[c] = t

summary = []
new_alerts = []
for c in CINEMAS:
    times = current[c]
    print(NAMES[c], "- أوقات MAX:", times)
    if times is None:
        summary.append(f"{NAMES[c]}: مفيش خانة MAX")
        continue
    summary.append(f"{NAMES[c]}: {' '.join(times)}")
    if c not in baseline:
        baseline[c] = times
        continue
    new = [t for t in times if t not in baseline[c]]
    if new:
        new_alerts.append(f"{NAMES[c]}: {' و '.join(new)}")
        baseline[c] = baseline[c] + new

state["max_times"] = baseline
json.dump(state, open(FILE, "w"))

if is_manual:
    send("البوت شغال ✅\nأوقات MAX الحالية يوم الخميس 24:\n" + "\n".join(summary))

if TEST and is_manual:
    alert("ده اختبار بس، متقلقش")

if new_alerts:
    alert("ظهرت حفلة MAX جديدة يوم الخميس 24 ديسمبر ← " + " | ".join(new_alerts))
