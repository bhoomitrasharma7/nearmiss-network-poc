import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from nearmiss import simulate as S
from nearmiss.detector import detect, load_config
from nearmiss.dispatch import plan_dispatch
from nearmiss.geo import Route, haversine
from nearmiss.segments import aggregate

CFG = load_config()
DT = 0.05


def signal(n=400, speed=10.0, f=None):
    """Quiet 20 s ride; f(i, t) -> dict of overrides for ax, ay, az, gz, speed."""
    rows = []
    for i in range(n):
        t = i * DT
        v = dict(ax=0.0, ay=0.0, az=0.0, gz=0.0, speed=speed)
        if f:
            v.update(f(i, t))
        rows.append((t, 28.4, 76.95, v["speed"], v["ax"], v["ay"], v["az"], v["gz"]))
    return rows


class DetectorTests(unittest.TestCase):
    def kinds(self, rows):
        return [e.type for e in detect(rows, CFG)]

    def test_quiet_ride_has_no_events(self):
        self.assertEqual(self.kinds(signal()), [])

    def test_hard_brake_detected(self):
        r = signal(f=lambda i, t: {"ax": -6.0} if 100 <= i < 120 else {})
        self.assertEqual(self.kinds(r), ["hard_brake"])

    def test_gentle_brake_ignored(self):
        r = signal(f=lambda i, t: {"ax": -2.0} if 100 <= i < 140 else {})
        self.assertEqual(self.kinds(r), [])

    def test_brake_ignored_when_slow(self):
        r = signal(speed=2.0, f=lambda i, t: {"ax": -6.0} if 100 <= i < 120 else {})
        self.assertEqual(self.kinds(r), [])

    def test_swerve_detected(self):
        def f(i, t):
            if 100 <= i < 132:
                g = 0.8 * math.sin(2 * math.pi * (t - 5.0) / 1.6)
                return {"gz": g, "ay": 10.0 * g}
            return {}
        self.assertEqual(self.kinds(signal(f=f)), ["swerve"])

    def test_sustained_normal_turn_is_not_a_swerve(self):
        r = signal(f=lambda i, t: {"gz": 0.15, "ay": 1.5} if 50 <= i < 300 else {})
        self.assertEqual(self.kinds(r), [])

    def test_single_direction_sharp_turn_is_not_a_swerve(self):
        r = signal(f=lambda i, t: {"gz": 0.6, "ay": 6.0} if 100 <= i < 120 else {})
        self.assertEqual(self.kinds(r), [])

    def test_pothole_is_not_a_near_miss(self):
        r = signal(f=lambda i, t: {"az": 14.0} if i == 100 else {})
        self.assertEqual(self.kinds(r), ["pothole"])

    def test_crash_needs_stillness_after_impact(self):
        impact = lambda i, t: {"ax": -45.0} if i == 100 else {}
        self.assertNotIn("crash", self.kinds(signal(f=impact)))     # keeps riding: not a crash

        def crash(i, t):
            if i == 100:
                return {"ax": -45.0}
            return {"speed": 0.0} if i > 105 else {}
        self.assertIn("crash", self.kinds(signal(f=crash)))

    def test_crash_suppresses_brake_event_from_same_impact(self):
        def crash(i, t):
            if 100 <= i < 104:
                return {"ax": -45.0}
            return {"speed": 0.0} if i > 110 else {}
        self.assertEqual(self.kinds(signal(f=crash)), ["crash"])


class GeoTests(unittest.TestCase):
    def test_haversine_one_degree_lat(self):
        self.assertAlmostEqual(haversine(0, 0, 1, 0) / 1000, 111.19, delta=0.2)

    def test_route_projection_roundtrip(self):
        r = S.make_route()
        for s in (0, 450, 1700, 3199):
            lat, lon = r.point_at(s)
            s2, off = r.project(lat, lon)
            self.assertAlmostEqual(s, s2, delta=1.0)
            self.assertLess(off, 1.0)


class SegmentTests(unittest.TestCase):
    def test_segment_assignment_and_ranking(self):
        r = S.make_route()

        class E:
            def __init__(self, s, typ="hard_brake"):
                self.lat, self.lon = r.point_at(s)
                self.type = typ
        rides = [[E(650), E(690, "swerve")], [E(655)], []]
        visits = [set(range(16))] * 3
        segs = aggregate(r, rides, visits)
        self.assertEqual(segs[3]["near_misses"], 3)
        self.assertEqual(segs[3]["rank"], 1)
        self.assertEqual(segs[0]["near_misses"], 0)
        self.assertEqual(len(segs), 16)

    def test_potholes_do_not_count_as_near_misses(self):
        r = S.make_route()

        class E:
            lat, lon = r.point_at(500)
            type = "pothole"
        segs = aggregate(r, [[E()]], [set(range(16))])
        self.assertEqual(sum(s["near_misses"] for s in segs), 0)


class DispatchTests(unittest.TestCase):
    R = [
        {"id": "AMB-1", "kind": "ambulance", "name": "far", "lat": 28.50, "lon": 76.95},
        {"id": "B1", "kind": "bystander", "name": "near", "lat": 28.4005, "lon": 76.9500, "trained": True},
        {"id": "B2", "kind": "bystander", "name": "untrained", "lat": 28.4001, "lon": 76.9500, "trained": False},
        {"id": "B3", "kind": "bystander", "name": "too far", "lat": 28.43, "lon": 76.9500, "trained": True},
    ]

    def test_picks_trained_bystanders_within_radius(self):
        p = plan_dispatch(28.4, 76.95, self.R)
        ids = [b["id"] for b in p["bystanders"]]
        self.assertEqual(ids, ["B1"])
        self.assertEqual(p["ambulance"]["id"], "AMB-1")
        self.assertLess(p["first_help_eta_min"], p["ambulance"]["eta_min"])


class PipelineTests(unittest.TestCase):
    def test_simulation_is_deterministic(self):
        r = S.make_route()
        a, _ = S.simulate_ride(r, 5)
        b, _ = S.simulate_ride(r, 5)
        self.assertEqual(a, b)

    def test_detects_most_injected_crashes(self):
        r = S.make_route()
        hits = 0
        for seed in range(5):
            rows, truth = S.simulate_ride(r, 900 + seed, crash=True)
            hits += any(e.type == "crash" for e in detect(rows, CFG))
        self.assertGreaterEqual(hits, 4)


if __name__ == "__main__":
    unittest.main()
