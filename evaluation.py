"""
Evaluation: how well CRUSH spreads data, and how much of it moves when a disk fails

Three things are measured: the load per disk, the percentage of copies moved after
a failure (compared with the optimal w_failed / W of Section 3.3) and a naive
hash-mod-N baseline to show what CRUSH is avoiding
"""
import math
import statistics
from collections import Counter
from crush import crush_hash, crush_place


def eval_distribution(cmap, n_objects, n_rep):
    """Place every object and check two things: replicas never share a rack,
    and each disk holds roughly its fair share (proportional to its weight)."""
    counts = Counter()
    rack_of = {d.id: r.id for r in cmap.racks for d in r.disks}
    violations = 0
    for x in range(n_objects):
        res = crush_place(cmap, x, n_rep)
        counts.update(d.id for d in res)
        if len({rack_of[d.id] for d in res}) != n_rep:
            violations += 1
    total = n_objects * n_rep
    W = cmap.total_weight
    print(f"  failure-domain violations (replicas sharing a rack): {violations}")

    # a ratio of 1.0 means the disk holds exactly its fair share
    ratios = [counts[d.id] / (total * d.weight / W) for d in cmap.all_disks()]
    print(f"  actual/expected load per disk: min={min(ratios):.3f} "
          f"max={max(ratios):.3f} std={statistics.pstdev(ratios):.3f}")

    # Section 4.1: a perfectly random process gives a relative std of about 1/sqrt(mu)
    # That only holds when all disks have the same weight, so we skip it otherwise
    if len({d.weight for d in cmap.all_disks()}) == 1:
        mu = total / len(cmap.all_disks())
        print(f"  (binomial prediction for relative std: {1 / math.sqrt(mu):.3f})")


def eval_failure(cmap, n_objects, n_rep, mode, failed_disks):
    """Mean % of replica copies moved when each disk in failed_disks fails (one at a time).
    Returns (moved by set, moved by rank, optimal), all in percent."""
    W = cmap.total_weight
    before = {x: crush_place(cmap, x, n_rep, mode) for x in range(n_objects)}
    set_moved, rank_moved, optimals = [], [], []
    try:
        for d in failed_disks:
            cmap.failed = {d.id}  # flag the disk but keep it in the hierarchy (Section 3.3)
            sm = rm = 0
            for x in range(n_objects):
                old = [a.id for a in before[x]]
                new = [a.id for a in crush_place(cmap, x, n_rep, mode)]
                assert d.id not in new  # a failed disk must never be chosen
                # by set: how many copies must be created on a new disk
                sm += len(set(new) - set(old))
                # by rank: how many positions changed (higher in firstn mode, since ranks shift)
                rm += sum(1 for a, b in zip(old, new) if a != b)
            total = n_objects * n_rep
            set_moved.append(100 * sm / total)
            rank_moved.append(100 * rm / total)
            # the ideal case: only the data that was on the failed disk moves
            optimals.append(100 * d.weight / W)
    finally:
        cmap.failed = set()  # always leave the cluster healthy, even after an error
    return (statistics.mean(set_moved), statistics.mean(rank_moved),
            statistics.mean(optimals))


def eval_naive(n_objects, n_disks):
    """Baseline without CRUSH: disk = hash(x) mod N. When one disk dies, N becomes N-1
    and almost every object ends up on a different disk (single copy per object)"""
    ids = list(range(n_disks))
    failed = n_disks // 2
    survivors = [i for i in ids if i != failed]
    moved = 0
    for x in range(n_objects):
        h = crush_hash(x)
        if ids[h % n_disks] != survivors[h % (n_disks - 1)]:
            moved += 1
    return 100 * moved / n_objects


def load_ratios(cmap, n_objects, n_rep):
    """Per-disk load divided by the fair share (expected load is proportional to weight)"""
    counts = Counter()
    for x in range(n_objects):
        counts.update(d.id for d in crush_place(cmap, x, n_rep))
    total, W = n_objects * n_rep, cmap.total_weight
    return [counts[d.id] / (total * d.weight / W) for d in cmap.all_disks()]


def per_disk_movement(cmap, n_objects, n_rep, mode):
    """% of replica copies that must be created when each disk fails, for every disk
    Returns {disk_id: percent_moved}

    Shortcut to keep this fast: placement is deterministic, and a failed disk is only
    ever seen by objects that already had a copy on it. Every other object keeps
    exactly the same placement, so we only recompute those objects
    (We checked this against a full recompute and the results are identical)"""
    before = {x: [d.id for d in crush_place(cmap, x, n_rep, mode)]
              for x in range(n_objects)}

    # which objects live on each disk
    on_disk = {d.id: [] for d in cmap.all_disks()}
    for x, ids in before.items():
        for i in ids:
            on_disk[i].append(x)

    total = n_objects * n_rep
    result = {}
    try:
        for d in cmap.all_disks():
            cmap.failed = {d.id}
            moved = 0
            for x in on_disk[d.id]:
                new = [a.id for a in crush_place(cmap, x, n_rep, mode)]
                moved += len(set(new) - set(before[x]))
            result[d.id] = 100 * moved / total
    finally:
        cmap.failed = set()
    return result