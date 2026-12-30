# Checkpoint M3: Adaptive ladder and contact sheet

Seed: 17141. Replay command: python3 -m unittest discover -s tests -p test_m3_ladder.py

Modules:
1. workspace/streamforge/abr_ladder.py

Invariants:
1. top rung equals source bitrate capped by budget
2. rung bitrates strictly decrease and widths stay even
3. contact sheet timestamps stay inside the 5 to 95 percent window
