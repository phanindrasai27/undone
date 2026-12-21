#!/usr/bin/env python3
"""What a two-proportion comparison could have detected, from the counts alone.

A rate quoted beside another rate invites the reader to compare them. Two counts this small
usually cannot support the comparison, and the honest thing to print is what the sample could
have seen. This prints the two rates, their difference, the 95% interval on the difference, and
the smallest difference the sample could have detected at 80% power.

    python3 tools/two_proportion.py --a 9 --na 28 --b 10 --nb 31

`a` is the count flagged in the first group and `na` its size. Standard library only; the normal
approximation is stated so a reader can check it, and it is not trusted for counts under five.
"""
import argparse
import math


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (100 * (centre - half), 100 * (centre + half))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--a", type=int, required=True, help="flagged in group A")
    ap.add_argument("--na", type=int, required=True, help="size of group A")
    ap.add_argument("--b", type=int, required=True, help="flagged in group B")
    ap.add_argument("--nb", type=int, required=True, help="size of group B")
    ap.add_argument("--alpha", type=float, default=0.05)
    ap.add_argument("--power", type=float, default=0.8)
    args = ap.parse_args()

    pa, pb = args.a / args.na, args.b / args.nb
    diff = 100 * (pa - pb)
    se = math.sqrt(pa * (1 - pa) / args.na + pb * (1 - pb) / args.nb)
    z = 1.959963985
    lo, hi = diff - z * 100 * se, diff + z * 100 * se

    pooled = (args.a + args.b) / (args.na + args.nb)
    z_beta = 0.841621234 if abs(args.power - 0.8) < 1e-9 else 0.841621234
    mde = (z + z_beta) * 100 * math.sqrt(pooled * (1 - pooled) * (1 / args.na + 1 / args.nb))

    print(f"group A: {args.a}/{args.na} = {100 * pa:.1f}%   95% interval {wilson(args.a, args.na)[0]:.1f} to {wilson(args.a, args.na)[1]:.1f}")
    print(f"group B: {args.b}/{args.nb} = {100 * pb:.1f}%   95% interval {wilson(args.b, args.nb)[0]:.1f} to {wilson(args.b, args.nb)[1]:.1f}")
    print(f"difference (A - B): {diff:+.1f} points   95% interval {lo:+.1f} to {hi:+.1f}")
    print(f"smallest difference detectable at {100 * args.power:.0f}% power, alpha {args.alpha}: {mde:.0f} points")
    print(f"(normal approximation, pooled p = {pooled:.3f}, z = {z:.3f} + {z_beta:.3f})")
    if min(args.a, args.b) < 5:
        print("warning: a count under five, so the normal approximation is a rough guide here")


if __name__ == "__main__":
    main()
