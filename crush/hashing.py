"""
Hashing for CRUSH

Placement has to be deterministic (same input, same disk, on any machine) but look random and
that job belongs to this hash, which mixes several integers into one 32-bit value
"""

MASK = (1 << 32) - 1

def _jenkins_mix(a, b, c):
    """
    -------------------------------------------------------------------------------------------------------
    Bob Jenkins' 32-bit mix, the function the paper builds its hash on (Section 4.3)
    A fixed series of subtractions, XORs and shifts, so every input bit ends up affecting every output bit
    -------------------------------------------------------------------------------------------------------
    """
    a = (a - b - c) & MASK; a ^= (c >> 13)
    b = (b - c - a) & MASK; b ^= (a << 8) & MASK
    c = (c - a - b) & MASK; c ^= (b >> 13)
    a = (a - b - c) & MASK; a ^= (c >> 12)
    b = (b - c - a) & MASK; b ^= (a << 16) & MASK
    c = (c - a - b) & MASK; c ^= (b >> 5)
    a = (a - b - c) & MASK; a ^= (c >> 3)
    b = (b - c - a) & MASK; b ^= (a << 10) & MASK
    c = (c - a - b) & MASK; c ^= (b >> 15)
    return a, b, c


def crush_hash(*vals):
    """
    -------------------------------------------------------------------------------------------------------
    Hash any number of integers (x, replica number, bucket id, ...) into one 32-bit value.

    The paper only says the hash is "based on" Jenkins' mix, so the chaining below
    (feeding the result back in with each new input) and the constants are our own choices

    Each input goes through two mix rounds. With a single round, items whose ids differ
    by one produced slightly correlated draws, and the per-disk load spread came out
    about twice the binomial prediction of Section 4.1. The second round fixes that
    -------------------------------------------------------------------------------------------------------
    """
    h = 1315423911  # arbitrary non-zero seed
    for v in vals:
        v &= (1 << 64) - 1
        v = (v ^ (v >> 32)) & MASK  # fold the top bits in so big ids aren't truncated
        a, b, h = _jenkins_mix(h, v, 0x9E3779B9)
        _, _, h = _jenkins_mix(a, b, h)  # second round
    return h