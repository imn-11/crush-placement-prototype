# CRUSH prototype (Rack → Disk)

A simplified Python implementation of **CRUSH** (_Controlled Replication Under
Scalable Hashing_) from Weil, Brandt, Miller and Maltzahn, SC'06, plus an
evaluation of how much data moves when a disk fails.

## What is CRUSH?

In a large storage cluster, you must decide which disks hold each object.
Classic approaches use a lookup table (a central directory) or a plain
`hash(x) mod N`. The first does not scale, and the second reshuffles almost
everything when a disk is added or removed.

CRUSH instead **computes** the location from the object id `x`, using:

1. a **hash function** (deterministic, looks random),
2. a **cluster map** (a weighted hierarchy of racks and disks),
3. **placement rules** (for example: 3 replicas, each in a different rack).

Any machine can recompute where an object lives without asking anyone. When a
disk fails, only the data on that disk needs to move.

## What this prototype does

- Builds a 2-level hierarchy: **root → racks → disks**, with weights.
- Places each object's replicas with the rule
  `take(root) → select(n, rack) → select(1, disk) → emit`,
  so replicas always land in **different racks** (the failure domain).
- Picks racks and disks with **straw buckets**: every item "draws a straw"
  `ln(u)/weight` from the hash and the longest wins.
- Keeps failed disks in the map and **retries** with a new draw (paper 3.2.1).
- Supports two retry modes (paper 3.2.2):
  - `firstn`: `r' = r + f`, for plain replication.
  - `indep`: `r' = r + f_r * n`, where each rank has its own retry sequence
    (for erasure coding).
- Evaluates load distribution (equal and mixed weights) and the **% of data
  moved when a disk fails**, against the theoretical optimum and a naive
  `hash mod N` baseline.

Simplifications compared with the paper: only one bucket type (straw), only
two levels, no overload correction, no placement-rule scripting language.

## Folder structure

```
crush_project/
├── README.md
├── main.py            # entry point: runs the experiments, prints results
├── evaluation.py      # measurement functions (distribution, data movement)
├── plots.py           # generates the report figures with matplotlib
├── crush/             # the algorithm itself (a Python package)
│   ├── __init__.py    # exposes the public names
│   ├── hashing.py     # MASK, _mix, crush_hash (deterministic randomness)
│   ├── cluster.py     # Disk, Rack, ClusterMap, build_cluster (cluster map)
│   └── placement.py   # straw_choose, crush_place (the placement rule)
└── plots/             # generated figures (PNG), created by plots.py
    ├── fig1_distribution.png
    ├── fig2_movement_comparison.png
    └── fig3_movement_per_disk.png
```

- `crush/` contains the algorithm only and does not import the evaluation code.
- `evaluation.py` and `main.py` use the algorithm to run the experiments.
- `plots.py` makes the figures. It can be run on its own (`python plots.py`)
  or imported (`from plots import make_plots`).
- `plots/` is output: it is recreated each time you run `plots.py`.

## How to run

Requirements: Python 3.8+. The algorithm and `main.py` use only the standard
library. Only `plots.py` needs matplotlib.

Run everything **from inside the `crush_project` folder** (the `crush`
package is found relative to it).

PowerShell (Windows):

```powershell
cd crush_project

# 1) Run the experiments
python main.py

# faster, smaller test
python main.py --objects 5000 --trials 3

# 2) Generate the figures
python -m pip install matplotlib
python plots.py
```

`main.py` and `plots.py` are independent. If you change the cluster size,
pass the same `--racks`, `--disks`, `--objects` and `--replicas` to both so
the numbers and the figures describe the same cluster.

### Options

| Option       | Default | Meaning                                         | Used by    |
| ------------ | ------- | ----------------------------------------------- | ---------- |
| `--racks`    | 8       | number of racks                                 | both       |
| `--disks`    | 5       | disks per rack                                  | both       |
| `--objects`  | 10000   | number of objects to place                      | both       |
| `--replicas` | 3       | replicas per object (must be ≤ number of racks) | both       |
| `--trials`   | 4       | random failed disks tested                      | `main.py`  |
| `--seed`     | 1       | random seed for choosing failed disks           | `main.py`  |
| `--out`      | plots   | output folder for the figures                   | `plots.py` |


## Figures

- **Fig. 1 `fig1_distribution.png`**: load of each disk divided by its fair
  share, for equal and mixed weights. The orange band is ±1σ of a perfectly
  random placement.
- **Fig. 2 `fig2_movement_comparison.png`**: average % of data moved when one
  disk fails (all disks), for CRUSH firstn, CRUSH indep, the optimum and
  `hash mod N`. The y axis is logarithmic.
- **Fig. 3 `fig3_movement_per_disk.png`**: % of copies moved for each possible
  failed disk, with the average optimum as a dashed line.

## Reference

S. A. Weil, S. A. Brandt, E. L. Miller, C. Maltzahn. _CRUSH: Controlled,
Scalable, Decentralized Placement of Replicated Data._ SC'06, Tampa, FL, 2006.
