# Field data collection protocol

Goal: replace simulated rides with a small set of real, labelled rides on one road stretch.

1. **Pick a route** of 3-10 km you ride anyway. Note the start and end points and any known danger spots
   (school gate, blind bend, market junction, missing signage).
2. **Mount the phone** on the handlebar or in a dash holder, portrait, top edge forward. Start `logger/index.html`
   while stopped (HTTPS or `localhost` is required for motion sensors; GitHub Pages works).
3. **Ride normally** at least 10 times, at different hours. Do not stage dangerous manoeuvres. Never touch the phone while moving.
4. **Label afterwards.** Replay your ride notes (or a helmet-camera clip if you have one) and write down the time of each
   genuine near-miss, hard stop at a hazard and pothole in `labels.csv` (`ride,t_s,type`).
5. **Process.** `python -m nearmiss.detector ride.csv` prints detected events. Compare with your labels to compute real
   precision and recall, and update the Results section of the README.
6. **Privacy.** Store only anonymous ride ids. Do not log names, phone numbers or home addresses. Trim the first and last
   200 m of every ride (home and destination) before sharing data.
7. **Evidence for the idea submission.** Count hard-brake and swerve events per segment and note the local crash history
   for the same stretch (police, hospital or village records) with sources.
