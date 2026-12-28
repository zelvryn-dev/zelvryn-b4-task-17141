# Checkpoint M3: Adaptive ladder and contact sheet

Seed: 17141. Replay command: python3 -m unittest discover -s tests -p test_m3_ladder.py

Invariants:
- top rung equals source bitrate capped by budget
- rung bitrates strictly decrease and widths stay even
- contact sheet timestamps stay inside the 5 to 95 percent window
