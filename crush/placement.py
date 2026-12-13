"""
Placement: how CRUSH picks disks for an object (paper Sections 3.2 and 3.4.4)

Two pieces: a straw bucket that picks one item by weight, 
and the rule that uses it to pick n disks in n different racks
"""
import math
from .hashing import crush_hash, MASK


def straw_choose(items, bucket_id, x, r):
    """
    -------------------------------------------------------------------------------------------------------
    Pick one item from a bucket with the "draw straws" idea of Section 3.4.4: every item
    gets a pseudo-random straw, heavier items tend to get longer ones, the longest wins

    We use the straw2 variant (ln(u) / weight) rather than the paper's original formula,
    since the paper says no simple closed form exists for that one. Same idea, same
    benefit: when an item is added, removed or rejected, only the data on it moves
    -------------------------------------------------------------------------------------------------------
    """
    best, best_draw = None, -math.inf
    for it in items:
        # each item hashes (x, r, bucket, item) on its own, so draws are independent
        u = (crush_hash(x, r, bucket_id, it.id) + 1) / (MASK + 2)  # strictly inside (0, 1)
        draw = math.log(u) / it.weight
        if draw > best_draw:
            best, best_draw = it, draw
    return best


def crush_place(cmap, x, n, mode="firstn", max_tries=100):
    """
    -------------------------------------------------------------------------------------------------------
    Place object x on n disks, each in a different rack. Same as the paper's rule:
    take(root), select(n, rack), select(1, disk), emit.

    On a collision (rack already used) or a failed disk we retry with a new r', as in Algorithm 1
    The two modes only differ in how r' grows (Section 3.2.2):
      firstn: r' = r + f       for replication, a failure just shifts everything along
      indep:  r' = r + f_r * n for erasure coding, each rank keeps its own candidates
    -------------------------------------------------------------------------------------------------------
    """
    out, used_racks = [], set()
    f = 0  # failures so far across all replicas
    for r in range(n):
        fr = 0  # failures on this replica only
        while True:
            rp = r + f if mode == "firstn" else r + fr * n
            rack = straw_choose(cmap.racks, 0, x, rp)  # root level: choose a rack
            if rack.id in used_racks:
                # collision, two replicas can't share a rack
                f += 1
                fr += 1
            else:
                disk = straw_choose(rack.disks, 1000 + rack.id, x, rp)  # then a disk in it
                if disk.id in cmap.failed:
                    # failed disks stay in the map but get rejected here (Section 3.2.1)
                    f += 1
                    fr += 1
                else:
                    break
            if f + fr > max_tries:
                raise RuntimeError("placement failed (too many retries)")
        used_racks.add(rack.id)
        out.append(disk)
    return out