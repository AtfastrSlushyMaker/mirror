"""Apple Health export, read straight from the zip. Only movement, workouts and sleep are taken. Everything else in it (heart, body, cycle, medicine, medical records, date of birth) is passed over without being read further."""
import io, json, re
from collections import defaultdict
from datetime import datetime
from functools import lru_cache
from . import Box, exports

LABEL = "health"
HOW = {"get": "One zip called export.zip.", "link": "https://support.apple.com/guide/iphone/iph5ede58c3d/ios", "wait": "A few minutes", "steps": ["Open the Health app on your iPhone and tap your picture at the top.", "Scroll down and tap Export All Health Data.", "Send the zip to this computer, for example with AirDrop, iCloud Drive or a cable. Leave it closed."]}
HOME = "apple_health_export/"
SUMS = {"StepCount": "steps", "DistanceWalkingRunning": "metres walked", "FlightsClimbed": "floors climbed"}
READ = re.compile(r'\s*<Record type="HK(?:QuantityTypeIdentifier(StepCount|DistanceWalkingRunning|FlightsClimbed)|CategoryTypeIdentifier(SleepAnalysis))"')
PAIR = re.compile(r'([\w:]+)="([^"]*)"')
METRES = {"m": 1, "km": 1000, "mi": 1609.344, "yd": .9144, "ft": .3048, "cm": .01}
KCAL = {"kcal": 1, "cal": 1, "kj": 1 / 4.184}   # Apple writes a kilocalorie as Cal too
HOUR = 3600


def find(folder): return exports(folder, HOME + r"(?![^/]*_cda)[^/]+\.xml$", HOME)


@lru_cache(50000)
def at(s): return int(datetime.fromisoformat(s[:19] + s[20:]).timestamp())   # 2024-08-04 20:19:46 +0100


def activity(kind):
    """HKWorkoutActivityTypeTraditionalStrengthTraining as Traditional strength training."""
    words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", kind.removeprefix("HKWorkoutActivityType")).capitalize()
    return "Workout" if words in ("", "Other") else words


def busier(parts):
    """{day: total}. An iPhone and a Watch both count the same walk, so in every hour only the device that counted most is used. Shorter steps than an hour would count twice again, because one entry can cover several hours."""
    hours = defaultdict(lambda: defaultdict(float)); days = defaultdict(float)
    for a, b, device, v in parts:
        t, whole = a, max(1, b - a)
        while True:
            end = min((t // HOUR + 1) * HOUR, b); hours[t // HOUR][device] += v * (end - t) / whole if b > a else v; t = end
            if t >= b: break
    for h, d in hours.items(): days[datetime.fromtimestamp(h * HOUR).strftime("%Y-%m-%d")] += max(d.values())
    return days


def nights(parts):
    """Times in bed or asleep, joined where less than an hour lies between them. Naps under three hours are left out."""
    out = []
    for a, b in sorted(parts):
        if out and a - out[-1][1] < HOUR: out[-1][1] = max(b, out[-1][1])
        else: out.append([a, b])
    return [x for x in out if 3 * HOUR <= x[1] - x[0] <= 16 * HOUR]


def workout(w, box, text, before):
    a = dict(PAIR.findall(text[:text.index(">")])); kind = activity(a.get("workoutActivityType", "")); start, end = at(a["startDate"]), at(a["endDate"])
    if any(k == kind and min(end, e) - max(start, s) > (end - start) / 2 for s, e, k in before): return   # the same one, kept by two apps
    before.append((start, end, kind)); far = float(a.get("totalDistance") or 0) * METRES.get(a.get("totalDistanceUnit"), 0)
    for s in re.findall(r"<WorkoutStatistics ([^>]*)>", text):
        s = dict(PAIR.findall(s))
        if "Distance" in s.get("type", ""): far = max(far, float(s.get("sum") or 0) * METRES.get(s.get("unit"), 0))
    long = float(a.get("duration") or 0) * {"s": 1 / 60, "hr": 60}.get(a.get("durationUnit"), 1) or (end - start) / 60
    rec = w.add(LABEL, "workout", start, kind, f"{max(1, round(long))} min" + (f", {far / 1000:.1f} km" if far >= 100 else ""))
    if (m := re.search(r'<FileReference path="/?([^"]+)"', text)) and HOME + m[1] in box.where:
        spots = re.findall(rb'<trkpt\b[^>]*>', box.read(HOME + m[1]))
        if spots: p = dict(PAIR.findall(spots[len(spots) // 2].decode())); w.place(rec, p["lat"], p["lon"], "device")   # the middle of the route: it usually starts at the front door


def load(path, w):
    with Box(path) as box:
        rel = max((n for n in box.where if re.fullmatch(HOME + r"(?![^/]*_cda)[^/]+\.xml", n)), key=box.size); size, seen, sums, bed, rings, done, held = box.size(rel), 0, defaultdict(list), [], [], [], None
        with box.open(rel) as raw:
            for i, line in enumerate(io.TextIOWrapper(raw, "utf-8", "replace")):
                seen += len(line)
                if not i % 50000: w.step(seen, size)
                if held is not None:
                    held.append(line)
                    if "</Workout>" in line: workout(w, box, "".join(held), done); held = None
                elif m := READ.match(line):
                    a = dict(PAIR.findall(line)); start, end = at(a["startDate"]), at(a["endDate"])
                    if m[1]: sums[SUMS[m[1]]].append((start, end, a.get("sourceName", ""), float(a["value"]) * (METRES.get(a.get("unit"), 1) if m[1].startswith("Dist") else 1)))
                    elif "Awake" not in a["value"]: bed.append((start, end))
                elif line.lstrip().startswith("<Workout "):
                    if line.rstrip().endswith("/>"): workout(w, box, line, done)
                    else: held = [line]
                elif line.lstrip().startswith("<ActivitySummary "): rings.append(dict(PAIR.findall(line)))
        for name, parts in sums.items():
            for day, v in busier(parts).items():
                if v > 0: w.measure(LABEL, day, name, round(v))
        out = []
        for r in rings:
            n = lambda k: float(r.get(k) or 0); e = KCAL.get(r.get("activeEnergyBurnedUnit", "kcal").lower(), 1); move = n("activeEnergyBurned") * e; far = (n("appleExerciseTime"), n("appleStandHours"))
            if not r.get("dateComponents") or not (move or any(far)): continue   # days the Watch wasn't worn
            out.append([r["dateComponents"], round(move), round(n("activeEnergyBurnedGoal") * e), round(far[0]), round(n("appleExerciseTimeGoal")), round(far[1]), round(n("appleStandHoursGoal"))])
            if far[0]: w.measure(LABEL, r["dateComponents"], "minutes of exercise", far[0])
        w.note(f"{LABEL}_rings", json.dumps(sorted(out))); w.note(f"{LABEL}_nights", json.dumps(nights(bed)))
