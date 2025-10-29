### Date of creation
2024 Nov. 11th

### Author
Adnan Ghribi

### Summary
This folder contains code development for collective effects studies of the FCC-ee high energy booster.

Continuity of v3 - tracking the whole lattice (no linesegmentmap) with different options - wake - ibs - sr

# Content
📦v6
 ┣ 📂classes
 ┃ ┗ 📜fccee_heb_param.py
 ┃ ┗ 📜track.py
 ┣ 📜readme.md
 ┗ 📜test.ipynb

# Usage

# Done
 [20204-11-11/12] Re-organised in classes with functions separation : radiation, wake-field, ibs, damper
 [2024-14-11] Corrected OMP implementation with CPU context for twiss before radiation
 [2024-15-11] reflected ibs at s=min(dx) from feynman implementation
 [2024-15-11] removed particles monitor (takes a lot of memory)
 [2024-15-11] created copies of the main .py script with ibs, no ibs, wake, no wake
 [2024-12-3] added different argv[i] as inputs including computing destination

# To do
