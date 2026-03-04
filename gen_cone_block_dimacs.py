#!/usr/bin/env python3
"""
Generate DIMACS CNF for cone-block band periodicity test (exact)
===============================================================

Encodes existence of a time-wrapped (period M) band solution for Rule 30 on
spatial indices i in [-r..r] (width 2r+1) with existential boundary bits at
i=-r-1 and i=r+1 each step.

Legacy defaults:
- If --period_M is not provided (or 0), use M = lcm(p,2).
- If --radius is not provided (or 0), use r = M (so width 2M+1), matching the
  original encoding.

Constraints at each phase t mod M:
- center X(t,0) = w[t mod p] (or existential word bits W[0..p-1])
- diagonal alternation (optional): X(t, -t+3) = (t - diag_phase) mod 2
  (only enforced when the indexed cell lies within [-r..r])
- right edge (optional): X(t,t)=1 (only enforced when t lies within [-r..r])

Rule 30 dynamics:
X(t+1,i) = X(t,i-1) xor (X(t,i) or X(t,i+1))

All variables are boolean; output is DIMACS CNF.

Usage:
  python3 gen_cone_block_dimacs.py --p 7 --w 0101010 --right_edge --out p7_w0101010.cnf
  python3 gen_cone_block_dimacs.py --p 7 --w 0101010 --right_edge | kissat

Exit codes:
  0: wrote CNF
"""

from __future__ import annotations

import argparse
import itertools
import math
import sys
from typing import List, Optional


def rule30_out(l: int, c: int, r: int) -> int:
    return l ^ (c | r)


def build_cnf(
    p: int,
    w: Optional[str],
    diag_phase: int,
    right_edge: bool,
    existential_word: bool = False,
    period_M: int = 0,
    radius: int = 0,
    no_diag: bool = False,
    no_right_edge: bool = False,
):
    """Return (cnf_clauses, nvars, M, W, r, m0, wbase)."""

    m0 = math.lcm(p, 2)
    M = period_M if period_M and period_M > 0 else m0
    if M % m0 != 0:
        raise ValueError(f"--period_M must be a multiple of lcm(p,2)={m0}, got M={M}")

    r = radius if radius and radius > 0 else M  # legacy default
    W = 2 * r + 1  # sites i in [-r..r] mapped to j=0..W-1 where i=j-r

    # variable ids:
    # X[t][j] for t=0..M-1, j=0..W-1
    def xvar(t: int, j: int) -> int:
        return 1 + t * W + j

    # boundary bits L(t), R(t)
    base = 1 + M * W

    def bLvar(t: int) -> int:
        return base + 2 * t

    def bRvar(t: int) -> int:
        return base + 2 * t + 1

    nvars = base + 2 * M - 1

    # Optional existential word variables W[0..p-1]
    wbase: Optional[int]
    if existential_word:
        wbase = nvars + 1

        def wvar(k: int) -> int:
            return wbase + k

        nvars = nvars + p
    else:
        wbase = None

        def wvar(k: int) -> int:
            raise RuntimeError("wvar called but existential_word is False")

    cnf: List[List[int]] = []

    def add_unit(v: int, val: bool) -> None:
        cnf.append([v if val else -v])

    # phase constraints
    for t in range(M):
        # center i=0 -> j=r
        if existential_word:
            # Link center bit to word variable: X(t,0) <-> W[t mod p]
            a = xvar(t, r)
            b = wvar(t % p)
            cnf.append([-a, b])
            cnf.append([a, -b])
        else:
            assert w is not None
            add_unit(xvar(t, r), w[t % p] == "1")

        # diagonal alternation: i=-t+3 -> j = (-t+3)+r
        if not no_diag:
            i_diag = -t + 3
            if -r <= i_diag <= r:
                j = i_diag + r
                val = ((t - diag_phase) & 1) == 1
                add_unit(xvar(t, j), val)

        # right edge: i=t
        if right_edge and (not no_right_edge):
            i_edge = t
            if -r <= i_edge <= r:
                add_unit(xvar(t, i_edge + r), True)

    # Rule constraints: for each time t and site j, link to next time tn=(t+1)%M
    for t in range(M):
        tn = (t + 1) % M
        for j in range(W):
            l = bLvar(t) if j == 0 else xvar(t, j - 1)
            c = xvar(t, j)
            rgt = bRvar(t) if j == W - 1 else xvar(t, j + 1)
            o = xvar(tn, j)
            # forbid inconsistent assignments: (l,c,r) -> o != f
            for lv, cv, rv in itertools.product([0, 1], [0, 1], [0, 1]):
                f = rule30_out(lv, cv, rv)
                ov = 1 - f
                clause: List[int] = []
                clause.append(l if lv == 0 else -l)
                clause.append(c if cv == 0 else -c)
                clause.append(rgt if rv == 0 else -rgt)
                clause.append(o if ov == 0 else -o)
                cnf.append(clause)

    return cnf, nvars, M, W, r, m0, wbase


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--p", type=int, required=True)
    ap.add_argument("--w", type=str, default=None)

    ap.add_argument(
        "--existential_word",
        action="store_true",
        help="Treat the word bits as existential variables W[0..p-1] instead of a fixed string.",
    )
    ap.add_argument(
        "--emit_w_map",
        action="store_true",
        help="Emit comment lines mapping W[k] to DIMACS variable ids (only meaningful with --existential_word).",
    )

    ap.add_argument("--diag_phase", type=int, default=0)
    ap.add_argument("--right_edge", action="store_true")

    # NEW: decouple wrap length and width
    ap.add_argument(
        "--period_M",
        type=int,
        default=0,
        help="Wrapped time period M. Default 0 => M=lcm(p,2). Must be a multiple of lcm(p,2).",
    )
    ap.add_argument(
        "--radius",
        type=int,
        default=0,
        help="Spatial radius r (window i in [-r..r]). Default 0 => r=M (legacy width=2M+1).",
    )
    ap.add_argument("--no_diag", action="store_true", help="Disable diagonal alternation constraint.")
    ap.add_argument(
        "--no_right_edge",
        action="store_true",
        help="Disable right-edge constraint even if --right_edge is set.",
    )

    ap.add_argument("--out", type=str, default=None)
    args = ap.parse_args()

    if not args.existential_word:
        if args.w is None or len(args.w) != args.p or any(ch not in "01" for ch in args.w):
            raise SystemExit("w must be binary length p (unless --existential_word)")

    w_fixed = None if args.existential_word else args.w

    cnf, nvars, M, W, r, m0, wbase = build_cnf(
        args.p,
        w_fixed,
        args.diag_phase,
        args.right_edge,
        existential_word=args.existential_word,
        period_M=args.period_M,
        radius=args.radius,
        no_diag=args.no_diag,
        no_right_edge=args.no_right_edge,
    )

    nclauses = len(cnf)

    lines: List[str] = []
    lines.append(
        "c "
        + " ".join(
            [
                f"p={args.p}",
                f"m0={m0}",
                f"M={M}",
                f"r={r}",
                f"W={W}",
                f"diag_phase={args.diag_phase}",
                f"right_edge={args.right_edge and (not args.no_right_edge)}",
                f"no_diag={args.no_diag}",
                f"existential_word={args.existential_word}",
            ]
        )
    )

    if args.existential_word:
        assert wbase is not None
        lines.append(f"c W_vars: {wbase}..{wbase + args.p - 1} (W[0..p-1])")
        if args.emit_w_map:
            for k in range(args.p):
                lines.append(f"c W[{k}] = {wbase + k}")

    lines.append(f"p cnf {nvars} {nclauses}")
    for cl in cnf:
        lines.append(" ".join(map(str, cl)) + " 0")
    text = "\n".join(lines) + "\n"

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(text)
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
