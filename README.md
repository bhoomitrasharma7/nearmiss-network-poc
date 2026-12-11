# Near-Miss Network: Proof of Concept

> **We map where people almost died, so no one dies there.**

Road Safety Hackathon 2027 (PanIIT and Centre of Excellence for Road Safety, IIT Madras).
A working, tested pipeline that turns phone sensor data into a ranked road-risk map and a crash alert, built with the Python standard library only.

**Honesty note:** all quantitative results below come from **simulated rides with known ground truth**, because they let us measure precision, recall and failure modes exactly. They are not field results. The phone logger in `logger/` and the protocol in `docs/DATA_COLLECTION.md` are how real rides replace the simulation; the same code processes both. Where we have not yet measured something, we say so.

---

## 1. Theme and problem

**Theme:** Protecting two-wheeler riders and pedestrians (primary). The same data layer also serves *Safer speeds on rural roads and highways* and *Emergency care that saves crash victims*.

**Problem:** Black spots are found from crash records that arrive months or years late, after people have died there. Near-misses (hard braking, sudden swerves) mark the same dangerous places, are far more frequent than crashes, and are not collected at scale. After a crash, help is slow because location and severity are reported late.

## 2. Solution overview

A phone (or a low-cost handlebar sensor) detects near-miss events and crash signatures from its accelerometer, gyroscope and GPS. Events are aggregated into a **risk score per 200 m road segment**, producing a ranked fix list for road authorities (signage, speed breaker, rumble strips, speed limit) and warnings for riders. If a crash signature is detected, the system selects the nearest ambulance and trained bystanders within 2 km and builds an alert with the exact location.

Users: riders and pedestrians (safer roads), road authorities (evidence-based fix list), emergency responders and village first-aiders (faster help).

## 3. How it works

```
 phone / sensor          detector.py               segments.py              dashboard + dispatch
 ax ay az gz GPS  --->  hard_brake, swerve  --->  200 m segments   --->   ranked fix list, heat map,
 (20 Hz, offline        pothole (kept apart),     risk per 100 passes      crash alert -> ambulance
  queue, 1 Hz GPS)      crash (impact + stillness) (smoothed, ranked)       + trained bystanders
```

| Module | What it does |
|---|---|
| `nearmiss/detector.py` | Rule-based detector. **Hard brake:** smoothed forward deceleration beyond a threshold for at least 0.25 s while moving. **Swerve:** two opposite yaw lobes within 1 s (swerve and recover), which separates it from a normal sustained turn. **Pothole/road jolt:** vertical spike with no brake or swerve, kept out of near-miss counts. **Crash:** impact magnitude spike followed by speed collapse and stillness; this also suppresses the brake event produced by the same impact. |
| `nearmiss/segments.py` | Snaps events to the road centreline, counts passes per segment, and scores risk as near-misses per 100 passes with empirical-Bayes smoothing so segments with few passes are not over-ranked. Segments with fewer than 10 passes are flagged low confidence. |
| `nearmiss/dispatch.py` | Builds the crash alert: nearest ambulance plus up to 3 trained bystanders within 2 km, with modelled ETAs. |
| `nearmiss/simulate.py` | Ground-truth simulator: 20 Hz IMU, 1 Hz GPS, sensor noise, potholes, firm-but-normal braking, lane changes, a slow market junction, and three planted hazard zones. |
| `nearmiss/evaluate.py`, `tune.py` | Precision/recall against truth. Thresholds are **tuned on a dev set (seed 101) and scored on a separate test set (seed 202)**. |
| `logger/index.html` | Browser-based field logger (no app install). Records ride CSV in the detector schema, flags events live, keeps an **offline event queue** in local storage. |
| `dashboard/index.html` | Self-contained risk map (no internet needed), top-5 fix list, and a "Simulate crash alert" button. |

## 4. Setup and run

Requirements: Python 3.9+ (no packages to install). Optional: any modern browser.

```bash
unzip nearmiss-network-poc.zip && cd nearmiss-network-poc
python3 -m unittest discover -s tests -v     # 17 tests, about 1 s
python3 -m nearmiss.run_demo                 # about 10 s: regenerates results/ and dashboard/
python3 -m nearmiss.tune                     # optional: dev-set threshold search
python3 -m nearmiss.detector data/sample/rides/ride_000.csv   # detect events on one ride
open dashboard/index.html                    # or double-click it
```

`make demo`, `make test` and `make tune` do the same. Runs are deterministic (fixed seeds); last-digit differences across platforms are possible.

**Field use:** host `logger/index.html` over HTTPS (for example GitHub Pages; motion sensors need HTTPS or localhost), mount the phone portrait with the top edge forward, press Start while stopped, ride, press Stop, and download the CSV. Then run `python3 -m nearmiss.detector yourride.csv`. Read the safety and privacy notes in `docs/DATA_COLLECTION.md` first.

## 5. Data or components

| Item | Source | Notes |
|---|---|---|
| `data/sample/rides/ride_00{0,1,2}.csv` | Simulated | Three of the 40 test rides (ride_000 contains a crash). Schema: `t, lat, lon, speed_mps, ax, ay, az, gz` |
| `data/sample/route.json` | Synthetic | 3.2 km route with a sharp bend; coordinates are arbitrary, not a real road |
| `data/sample/responders.json` | Synthetic | 2 ambulance bases, 14 bystander volunteers (about 85% marked trained) |
| `data/sample/hazard_zones_ground_truth.json` | Simulator setting | Planted hazards: school crossing, blind curve, market junction (segments 3, 8, 12) |
| `results/` | Generated | `metrics.json`, `events.csv`, `segment_ranking.csv`, `dispatch_example.json`, `tuning_dev.json` |

**Components (software PoC, no hardware needed):** any Android or iOS phone with an IMU and GPS. A dedicated handlebar sensor (IMU, microcontroller, Bluetooth, battery) is a roadmap item; we target roughly ₹300-500 per unit but have **not yet validated a bill of materials**, so treat the cost as an estimate.

## 6. Results

Setup: 40 simulated rides (6 end in a crash) on a 3.2 km route, 54 true near-miss events. Thresholds chosen on a separate 40-ride dev set. Matching tolerance 1.5 s.

**Detection (test set)**

| Event | Precision | Recall | F1 | TP / FP / FN |
|---|---|---|---|---|
| Hard brake | 0.86 | 0.83 | 0.85 | 25 / 4 / 5 |
| Swerve | 0.96 | 0.96 | 0.96 | 23 / 1 / 1 |
| **Near-miss combined** | **0.91** | **0.89** | **0.90** | 48 / 5 / 6 |
| Crash | 1.00 | 1.00 | 1.00 | 6 / 0 / 0 |
| Pothole / road jolt | 1.00 | 0.97 | 0.98 | 325 / 0 / 10 |

**Risk map.** The 3 planted hazard segments (school crossing, blind curve, market junction) were ranked 1st, 2nd and 3rd out of 16 (top-3 hit rate 1.00). With only 5 rides the hit rate was 0.67; with 10 or more rides it was 1.00, so hotspots appear after about 10 passes in this simulation.

**Where it fails (measured)**

- **False alarms (5):** 4 were firm but normal braking that crossed the threshold, 1 was a lane change read as a swerve. Braking intensity genuinely overlaps between "firm" and "near-miss", so a single threshold trades precision against recall (dev-set grid in `results/tuning_dev.json`).
- **Missed events (6 near-misses, 10 potholes):** mostly marginal brakes just under the threshold and weak road jolts.
- **Phone mounting rotation.** The detector assumes the phone's forward axis matches the vehicle's. Combined near-miss F1 versus rotation: 0 deg 0.90, 15 deg 0.91, 30 deg 0.78, 45 deg 0.60, 90 deg 0.00. **Mounting must be correct until automatic orientation alignment is added** (roadmap).
- **Sensor noise.** At 3 times the baseline noise, precision fell from 0.91 to 0.79 (recall held at 0.89). Results at 1x and 2x differ by small-sample variation (about 54 events), so treat the numbers as indicative, not exact.
- **Sample rate.** Crash spikes last milliseconds; at 20 Hz the simulation uses 100 ms impulses. Real devices need 50-100 Hz IMU sampling for reliable impact detection.
- **Not yet validated on real roads.** Real rider behaviour, vehicle types, road surfaces and phone placement will move these numbers. Collecting a first real route is the next step.

**Emergency dispatch (modelled, not measured).** On the synthetic layout, the modelled median time to first help at crash points along the route was 1.4 min with trained bystanders versus 6.5 min ambulance-only. This depends entirely on our assumed responder placement (14 volunteers near a 3 km route), speeds (ambulance 40 km/h, bystander 20 km/h) and a 1.3 road detour factor, and it ignores alert latency and responder availability. It shows the mechanism, not a real-world gain; a pilot would measure real arrival times.

## 7. Demo and pitch links

- Demo video: *not submitted.* The pipeline and dashboard are fully reproducible with `python3 -m nearmiss.run_demo`; open `dashboard/index.html` and press **Simulate crash alert**.
- Idea submission: [paste Google Drive link]
- Pitch deck: [paste Google Drive link]

## 8. Team

| Name | Role |
|---|---|
| [Name] | [e.g. detection logic and logger] |
| [Name] | [e.g. dashboard and data] |
| [Name] | [e.g. research, evidence and pitch] |

---

## Appendix A: idea summary for reviewers

**Novelty.** Predictive (near-miss) rather than reactive (crash-record) hazard mapping; phone-first and low-cost; offline store-and-forward by design; one data layer serving speed management, vulnerable-user protection and emergency response; community first responders in addition to ambulances.

**Road safety impact and how we measure it.** Target: fewer crashes at treated hotspots and faster first help. Measures: near-miss events per 1,000 passes before and after a fix on the same segment; overlap between top-ranked segments and later crash records; minutes from crash detection to first responder arrival; false-positive and missed-event rates on labelled rides.

**Evidence.** Add verified sources before submission: national and state road-death figures (MoRTH *Road Accidents in India*), the share of two-wheeler rider and pedestrian deaths, and your own field observation from a real route. This repository deliberately does not quote statistics it cannot source.

**Feasibility.** Deployers: a state road safety authority, district road safety committee, or highway agency. Pilot: one 10-20 km corridor, 50-100 opted-in riders, 2-3 months, 3-5 interventions measured before and after. Software cost is near zero per phone rider.

## Appendix B: limitations and ethics

- Rule-based detector tuned on simulated data; thresholds must be re-tuned on real rides, and a learned model may do better once labelled field data exists.
- Risk scores need exposure (passes) data; segments with fewer than 10 passes are flagged low confidence.
- Privacy: opt-in only, anonymous ride ids, trimmed ride ends, no personal data. Alerts to bystanders need consent, verified training and a safeguarding process before any real deployment.
- Never interact with the phone while riding.

## Repository layout

```
config/thresholds.json      detector thresholds (tuned on dev set)
nearmiss/                   detector, simulator, segments, dispatch, evaluate, tune, run_demo, dashboard builder
logger/index.html           browser field logger with offline event queue
dashboard/index.html        pre-built risk map (regenerated by run_demo)
data/sample/                route, responders, three sample rides, simulator ground truth
results/                    metrics.json, events.csv, segment_ranking.csv, dispatch_example.json, tuning_dev.json
tests/test_core.py          17 unit tests
docs/DATA_COLLECTION.md     field protocol, labelling, privacy
```

MIT licensed (see `LICENSE`).
