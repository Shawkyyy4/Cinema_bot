import requests, json, os, re, time

URL = "https://egy.voxcinemas.com/showtimes?c=city-centre-almaza&c=mall-of-egypt&m=avengers-doomsday-infinity-vision"
TOKEN = os.environ["TOKEN"]
CHAT_IDS = [c.strip() for c in os.environ["CHAT_ID"].split(",") if c.strip()]
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
FILE = "seen.json"
TEST = False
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


is_manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"

if is_manual:
    send("البوت شغال ✅")

if TEST and is_manual:
    alert("ده اختبار بس، متقلقش")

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

pattern = r"(?:mon|tue|wed|thu|fri|sat|sun)\s*\d{1,2}\s*(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)"
days = list(dict.fromkeys(re.findall(pattern, clean)))
thu24 = re.search(r"thu\s*24\s*dec", clean) is not None
fri25 = re.search(r"fri\s*25\s*dec", clean) is not None

print("status", r.status_code)
print("الأيام اللي لقيتها:", days)
print("الخميس 24 ظهر بتاريخه:", thu24, "| الجمعة 25 ظهرت:", fri25)

if (thu24 or fri25) and not state.get("thu_open"):
    state["thu_open"] = True
    json.dump(state, open(FILE, "w"))
    if thu24:
        msg = "حفلات Doomsday Infinity Vision يوم الخميس 24 ديسمبر نزلت في الماظة أو مول مصر، افتح وشوف"
    else:
        msg = "ظهر يوم الجمعة 25 ديسمبر في حفلات Doomsday Infinity Vision، يعني الخميس 24 غالباً اتفتح كمان (بيظهر كلمة Tomorrow). افتح وشوف"
    alert(msg)

json.dump(state, open(FILE, "w"))
