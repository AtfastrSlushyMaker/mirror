"""Apple Health: what is taken, what stays closed, and the same walk counted by two devices."""
import json, os, random, tempfile, unittest, zipfile
from datetime import datetime, timedelta
from pathlib import Path
import store
from analysis import PAGES
from sources import health
from topics import topics

Q, C = "HKQuantityTypeIdentifier", "HKCategoryTypeIdentifier"
stamp = lambda t: t.astimezone().strftime("%Y-%m-%d %H:%M:%S %z")


def record(kind, a, b, value, unit="count", device="Ann\u2019s iPhone"): return f' <Record type="{kind}" sourceName="{device}" unit="{unit}" creationDate="{stamp(b)}" startDate="{stamp(a)}" endDate="{stamp(b)}" value="{value}"/>\n'


class Health(unittest.TestCase):
    def load(self, lines, routes=None, name="export.xml"):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); self.addCleanup(tmp.cleanup); root = Path(tmp.name)
        with zipfile.ZipFile(root / "whatever.zip", "w") as z:
            z.writestr(f"apple_health_export/{name}", '<?xml version="1.0"?>\n<HealthData>\n <Me HKCharacteristicTypeIdentifierDateOfBirth="1990-02-03"/>\n' + "".join(lines) + "</HealthData>\n"); z.writestr("apple_health_export/export_cda.xml", "<ClinicalDocument>secret-clinic</ClinicalDocument>" * 5000)
            for n, text in (routes or {}).items(): z.writestr(f"apple_health_export/workout-routes/{n}", text)
        [found] = health.find(root); w = store.Writer(root / "m.db", topics); health.load(found, w); w.finish(); self.db = store.read(root / "m.db"); self.addCleanup(self.db.close); return lambda sql: [tuple(r) for r in self.db.execute(sql)]

    def test_two_devices_count_once(self):
        t = datetime(2024, 5, 4, 10); q = self.load([record(Q + "StepCount", t, t + timedelta(minutes=20), 1000), record(Q + "StepCount", t + timedelta(minutes=2), t + timedelta(minutes=22), 1100, device="Ann\u2019s Apple\xa0Watch"), record(Q + "StepCount", t + timedelta(hours=3), t + timedelta(hours=3, minutes=5), 300), record(Q + "DistanceWalkingRunning", t, t + timedelta(minutes=5), 1, "mi")])
        self.assertEqual(q("select name, day, value from metric order by 1"), [("metres walked", "2024-05-04", 1609), ("steps", "2024-05-04", 1400)])

    def test_over_midnight(self):
        t = datetime(2024, 5, 4, 23, 30); q = self.load([record(Q + "StepCount", t, t + timedelta(hours=1), 1000)]); self.assertEqual(q("select day, value from metric order by 1"), [("2024-05-04", 500), ("2024-05-05", 500)])

    def test_the_rest_stays_closed(self):
        t = datetime(2024, 5, 4, 10); shut = [record(k, t, t, v, "x", "Secret Device") for k, v in ((Q + "HeartRate", 61), (Q + "BodyMass", 70), (C + "MenstrualFlow", "HKCategoryValueSecret"), (Q + "BloodGlucose", 5), (C + "SexualActivity", "HKCategoryValueSecret"))]
        q = self.load([record(Q + "StepCount", t, t, 10), *shut, ' <ClinicalRecord type="secret-clinic" resourceFilePath="/clinical-records/a.json"/>\n']); self.assertEqual((q("select count(*) from rec"), q("select name from metric")), ([(0,)], [("steps",)]))
        everything = "\n".join(str(r) for (n,) in q("select name from sqlite_master where type='table'") for r in self.db.execute(f"select * from {n}")); [self.assertNotIn(x, everything.lower()) for x in ("secret", "1990", "heart", "iphone")]

    def test_workouts(self):
        t = datetime(2024, 5, 4, 18); one = f' <Workout workoutActivityType="HKWorkoutActivityType{{}}" duration="32.4" durationUnit="min" sourceName="{{}}" startDate="{stamp(t)}" endDate="{stamp(t + timedelta(minutes=32))}">\n  <WorkoutStatistics type="{Q}HeartRate" average="150" unit="count/min"/>\n  <WorkoutStatistics type="{Q}DistanceWalkingRunning" sum="2.13" unit="km"/>\n  <WorkoutRoute>\n   <FileReference path="/workout-routes/r.gpx"/>\n  </WorkoutRoute>\n </Workout>\n'
        route = "<gpx>" + "".join(f'<trkpt lon="{4 + i / 100}" lat="{45 + i / 100}"><ele>1</ele></trkpt>' for i in range(5)) + "</gpx>"
        q = self.load([one.format("TraditionalStrengthTraining", "Watch"), one.format("TraditionalStrengthTraining", "Some app"), f' <Workout workoutActivityType="HKWorkoutActivityTypeOther" duration="10" durationUnit="min" startDate="{stamp(t + timedelta(days=1))}" endDate="{stamp(t + timedelta(days=1, minutes=10))}"/>\n'], {"r.gpx": route})
        self.assertEqual(q("select who, text from rec order by ts"), [("Traditional strength training", "32 min, 2.1 km"), ("Workout", "10 min")]); self.assertEqual(q("select lat, lng, how from place"), [(45.02, 4.02, "device")])

    def test_rings_and_nights(self):
        ring = lambda d, move, ex, st_: f' <ActivitySummary dateComponents="{d}" activeEnergyBurned="{move}" activeEnergyBurnedGoal="400" activeEnergyBurnedUnit="Cal" appleExerciseTime="{ex}" appleExerciseTimeGoal="30" appleStandHours="{st_}" appleStandHoursGoal="12"/>\n'; t = datetime(2024, 5, 4, 23, 30)
        bed = [record(C + "SleepAnalysis", t, t + timedelta(hours=4), "HKCategoryValueSleepAnalysisInBed"), record(C + "SleepAnalysis", t + timedelta(hours=4, minutes=20), t + timedelta(hours=8), "HKCategoryValueSleepAnalysisAsleepCore"), record(C + "SleepAnalysis", t + timedelta(hours=14), t + timedelta(hours=15), "HKCategoryValueSleepAnalysisInBed")]
        self.load([ring("2024-05-03", 0, 0, 0), ring("2024-05-04", 500, 40, 12), ring("2024-05-05", 410, 30, 13), ring("2024-05-06", 390, 30, 13), *bed]); q = lambda k: json.loads(self.db.execute("select value from info where key=?", (k,)).fetchone()[0])
        self.assertEqual(len(q("health_rings")), 3); self.assertEqual([b - a for a, b in q("health_nights")], [8 * 3600]); r = PAGES["fitness"](self.db, {})["rings"]; self.assertEqual((r["full"], r["closed"], r["streak"]), (2, [2, 3, 3], [2, "2024-05-04"] if isinstance(r["streak"], list) else (2, "2024-05-04")))
        d = PAGES["health"](self.db, {}); self.assertEqual((d["n"], d["workouts"], [w[7] for w in d["weeks"]], d["rings"]), (3, 0, [2, 0], None)); json.dumps(d)

    def test_translated_name(self):
        t = datetime(2024, 5, 4, 10); self.assertEqual(self.load([record(Q + "StepCount", t, t, 10)], name="exportation.xml")("select value from metric"), [(10,)])

    def person(self, play):
        """400 days with steps. play(steps, usual, r) says how many hours they played that day."""
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); self.addCleanup(tmp.cleanup); w = store.Writer(Path(tmp.name) / "m.db", topics); r = random.Random(4)
        for i in range(400):
            d = datetime(2023, 1, 1) + timedelta(days=i); n = r.randint(1000, 9000); w.measure("google", f"{d:%Y-%m-%d}", "steps", n); w.measure("health", f"{d:%Y-%m-%d}", "steps", n - 100)
            for h in range(play(n, r)): w.add("discord", "game", int((d + timedelta(hours=12 + h)).timestamp()), "Skyforge", "50 min")
        w.finish(); db = store.read(Path(tmp.name) / "m.db"); self.addCleanup(db.close); return PAGES["fitness"](db, {}), PAGES["body"](db, {})

    def test_still_days(self):
        d, body = self.person(lambda n, r: 5 if n < 3500 else r.randint(0, 3)); [x] = d["beside"]; self.assertTrue(x["sure"] and x["still"] > x["active"]); self.assertTrue(any("playing" in t[0].lower() for t in d["told"]))
        self.assertLessEqual(max(v for _, v in d["steps"]), 9000); self.assertEqual([m["best"][1] for m in body["metrics"]], [d["best"][1]])   # two services never add up
        d, _ = self.person(lambda n, r: r.randint(0, 5)); self.assertFalse(any(x["sure"] for x in d["beside"]))   # luck alone says nothing

    def test_service_page(self):
        t = datetime(2024, 5, 6, 10); self.load([record(Q + "StepCount", t + timedelta(days=i), t + timedelta(days=i), 1000 + (4000 if 14 <= i < 21 else 0)) for i in range(70)] + [record(Q + "FlightsClimbed", t + timedelta(days=i), t + timedelta(days=i), 2) for i in range(70)])
        d = PAGES["health"](self.db, {}); self.assertEqual((d["n"], d["steps"], d["floors"], len(d["weeks"]), d["weeks"][2][:3]), (70, 98000, 140, 10, ["2024-05-20", 7, 5000])); self.assertEqual({x[0] for x in d["told"]}, {"Your best week had 5,000 steps a day", "You climbed 140 floors"})

    def test_empty(self): self.assertEqual(PAGES["health"](store.read(self.empty()), {})["n"], 0); self.assertEqual(PAGES["fitness"](store.read(self.empty()), {})["n"], 0)

    def empty(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); self.addCleanup(tmp.cleanup); w = store.Writer(Path(tmp.name) / "m.db", topics); w.finish(); return Path(tmp.name) / "m.db"


if __name__ == "__main__": unittest.main()
