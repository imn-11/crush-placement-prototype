"""Entry point: python main.py [--racks 8 --disks 5 --objects 10000 ]
Figures are made separately: python plots.py"""
import argparse
import random
from crush import build_cluster
from evaluation import eval_distribution, eval_failure, eval_naive


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--racks", type=int, default=8)
    ap.add_argument("--disks", type=int, default=5, help="disks per rack")
    ap.add_argument("--objects", type=int, default=10000)
    ap.add_argument("--replicas", type=int, default=3)
    ap.add_argument("--trials", type=int, default=4, help="failed disks tested")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()

    # stop early with a clear message if the settings can't work
    if a.replicas > a.racks:
        ap.error("--replicas cannot exceed --racks (each copy needs its own rack)")
    if a.trials > a.racks * a.disks:
        ap.error("--trials cannot exceed the number of disks")
    random.seed(a.seed)  # only decides which disks we make fail, placement itself is fixed

    cmap = build_cluster(a.racks, a.disks)
    nd = a.racks * a.disks
    print(f"Cluster: {a.racks} racks x {a.disks} disks = {nd} disks, "
          f"{a.objects} objects, {a.replicas} replicas")
    print(f"Each object is stored {a.replicas} times, always in {a.replicas} different "
          f"racks, so losing a whole rack never loses an object.\n")

    # ---- 1) is the data spread evenly?
    print("1) Is the data spread evenly?")
    print("   Each disk's load is compared with its fair share (1.000 = exactly fair).")
    print("   Violations must be 0: it means no two copies ever share a rack.")
    print("   Equal weights (all disks the same size):")
    eval_distribution(cmap, a.objects, a.replicas)
    print("   -> min/max close to 1 and std close to the binomial value means the data")
    print("      is as even as pure chance allows.\n")

    print("   Mixed weights (even racks have disks twice as big, so they should hold twice the data):")
    eval_distribution(build_cluster(a.racks, a.disks, hetero=True),
                      a.objects, a.replicas)
    print("   -> a little less even, because the copies must go to different racks.\n")

    # ---- 2) what happens when a disk fails?
    print(f"2) What happens when ONE disk fails? (average over {a.trials} random disks)")
    print(f"   Best possible: only the dead disk's own data is recreated elsewhere,")
    print(f"   i.e. its share of the cluster ({100 / nd:.2f}% for 1 disk out of {nd}).")
    print("   'data moved' = copies that must be recreated on another disk.")
    print("   'positions changed' = copies whose place in the list changed (not extra data).")
    disks = random.sample(cmap.all_disks(), a.trials)
    moved = {}
    for mode, what in (("firstn", "plain replication"), ("indep", "erasure coding")):
        s, r, opt = eval_failure(cmap, a.objects, a.replicas, mode, disks)
        moved[mode] = s
        print(f"   CRUSH {mode:6s} ({what}):  data moved {s:5.2f}%   "
              f"positions changed {r:5.2f}%   best possible {opt:.2f}%")
    naive = eval_naive(a.objects, nd)
    print(f"   Simple method (hash mod N, 1 copy):  {naive:5.2f}% of the data moves\n")

    # ---- summary in one place
    times = naive / moved["firstn"] if moved["firstn"] > 0 else float("inf")
    print("Summary")
    print(f"   After one disk failure CRUSH (firstn) moves about {moved['firstn']:.2f}% of the data,")
    print(f"   very close to the best possible ({100 / nd:.2f}%). The simple hash mod N")
    print(f"   method moves about {naive:.0f}%, roughly {times:.0f} times more.")

if __name__ == "__main__":
    main()