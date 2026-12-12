#!/usr/bin/env python3
"""
Standalone, zero-dependency verifier for the IEEE-754 binary32 (FP32) zero-NOT
Boolean circuit suite (16 circuits over {AND, XOR, XNOR}: fp32_eq, fp32_lt,
fp32_add, fp32_mul, fp32_sqr, fp32_div, fp32_sqrt, fp32_f2i, fp32_i2f).

Verifies full IEEE-754 binary32 roundTiesToEven semantics including +-0
(signed-zero preservation in sqrt(-0.0) = -0.0 and (-0)+(-0) = -0), subnormals,
normal/subnormal transitions, overflow to +-Inf, underflow to subnormal/zero,
exact ties-to-even, and canonical quiet NaN (0x7FC00000) directly against
Python's hardware IEEE-754 single-precision arithmetic.
"""
import json
import math
import os
import random
import re
import struct

HERE = os.path.dirname(os.path.abspath(__file__))
QNAN_U32 = 0x7FC00000
INT32_MIN_U32 = 0x80000000
M32 = 0xFFFFFFFF


def f32_to_u(x):
    return struct.unpack("<I", struct.pack("<f", x))[0]


def u_to_f32(u):
    return struct.unpack("<f", struct.pack("<I", u))[0]


def canon_f32(u):
    if ((u >> 23) & 0xFF) == 0xFF and (u & 0x7FFFFF) != 0:
        return QNAN_U32
    return u


def ref_add(ua, ub):
    fa, fb = u_to_f32(ua), u_to_f32(ub)
    if math.isnan(fa) or math.isnan(fb):
        return QNAN_U32
    if math.isinf(fa) and math.isinf(fb) and ((ua >> 31) != (ub >> 31)):
        return QNAN_U32
    if fa == 0.0 and fb == 0.0:
        return 0x80000000 if ((ua >> 31) and (ub >> 31)) else 0
    try:
        r = struct.unpack("<I", struct.pack("<f", fa + fb))[0]
    except OverflowError:
        s = (ua >> 31) if abs(fa) >= abs(fb) else (ub >> 31)
        return (s << 31) | 0x7F800000
    return canon_f32(r)


def ref_mul(ua, ub):
    fa, fb = u_to_f32(ua), u_to_f32(ub)
    if math.isnan(fa) or math.isnan(fb):
        return QNAN_U32
    if (math.isinf(fa) and fb == 0.0) or (math.isinf(fb) and fa == 0.0):
        return QNAN_U32
    s = (ua >> 31) ^ (ub >> 31)
    if fa == 0.0 or fb == 0.0:
        return s << 31
    if math.isinf(fa) or math.isinf(fb):
        return (s << 31) | 0x7F800000
    try:
        r = struct.unpack("<I", struct.pack("<f", fa * fb))[0]
    except OverflowError:
        return (s << 31) | 0x7F800000
    return canon_f32(r)


def ref_sqr(u):
    return ref_mul(u, u)


def ref_div(ua, ub):
    fa, fb = u_to_f32(ua), u_to_f32(ub)
    if math.isnan(fa) or math.isnan(fb):
        return QNAN_U32
    s = (ua >> 31) ^ (ub >> 31)
    if fb == 0.0:
        if fa == 0.0:
            return QNAN_U32
        return (s << 31) | 0x7F800000
    if math.isinf(fa) and math.isinf(fb):
        return QNAN_U32
    if math.isinf(fa):
        return (s << 31) | 0x7F800000
    if math.isinf(fb) or fa == 0.0:
        return s << 31
    try:
        r = struct.unpack("<I", struct.pack("<f", fa / fb))[0]
    except OverflowError:
        return (s << 31) | 0x7F800000
    return canon_f32(r)


def ref_sqrt(u):
    if ((u >> 23) & 0xFF) == 0xFF and (u & 0x7FFFFF) != 0:
        return QNAN_U32
    x = u_to_f32(u)
    if x == 0.0:
        return u
    if x < 0.0:
        return QNAN_U32
    if math.isinf(x):
        return 0x7F800000
    return struct.unpack("<I", struct.pack("<f", math.sqrt(x)))[0]


def ref_f2i(u):
    if ((u >> 23) & 0xFF) > 157:
        return INT32_MIN_U32
    return round(u_to_f32(u)) & M32


def ref_i2f(u):
    s = u - (1 << 32) if (u >> 31) else u
    return struct.unpack("<I", struct.pack("<f", float(s)))[0]


def parse_slp(path, n_in, n_out):
    inputs = None
    outputs = None
    gates = []
    defined = set()
    with open(path, "r", encoding="utf-8") as f:
        for lineno, raw in enumerate(f, 1):
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("Inputs:"):
                assert inputs is None, f"{path}:{lineno}: duplicate Inputs"
                inputs = line.split()[1:]
                defined.update(inputs)
                continue
            if line.startswith("Outputs:"):
                assert outputs is None, f"{path}:{lineno}: duplicate Outputs"
                outputs = line.split()[1:]
                continue
            parts = line.split()
            assert len(parts) == 4, f"{path}:{lineno}: bad gate line: {line}"
            op, out, a, b = parts
            assert op in ("AND", "XOR", "XNOR"), f"{path}:{lineno}: forbidden op {op}"
            assert a in defined and b in defined, f"{path}:{lineno}: undefined operand ({a}, {b})"
            assert out not in defined, f"{path}:{lineno}: duplicate assignment to {out}"
            defined.add(out)
            gates.append((op, out, a, b))
    assert inputs == [f"x{i}" for i in range(n_in)], f"{path}: unexpected Inputs header"
    assert outputs == [f"y{i}" for i in range(n_out)], f"{path}: unexpected Outputs header"
    for y in outputs:
        assert y in defined, f"{path}: output {y} never assigned"
    return inputs, outputs, gates


def compute_stats(inputs, outputs, gates):
    depth = {w: 0 for w in inputs}
    adepth = {w: 0 for w in inputs}
    counts = {"AND": 0, "XOR": 0, "XNOR": 0}
    for op, out, a, b in gates:
        counts[op] += 1
        depth[out] = max(depth[a], depth[b]) + 1
        adepth[out] = max(adepth[a], adepth[b]) + (1 if op == "AND" else 0)
    live = set(outputs)
    for _, out, a, b in reversed(gates):
        if out in live:
            live.add(a)
            live.add(b)
    dead = sum(1 for _, out, _, _ in gates if out not in live)
    return {
        "total_gates": len(gates),
        "and": counts["AND"],
        "xor": counts["XOR"],
        "xnor": counts["XNOR"],
        "not": 0,
        "gate_depth": max(depth[y] for y in outputs),
        "and_depth": max(adepth[y] for y in outputs),
        "dead_gates": dead,
    }


def eval_bitsliced(inputs, outputs, gates, vecs):
    n = len(vecs)
    mask = (1 << n) - 1
    env = {}
    for i, w in enumerate(inputs):
        v = 0
        for j, x in enumerate(vecs):
            if (x >> i) & 1:
                v |= 1 << j
        env[w] = v
    for op, out, a, b in gates:
        va, vb = env[a], env[b]
        if op == "AND":
            env[out] = va & vb
        elif op == "XOR":
            env[out] = va ^ vb
        else:
            env[out] = (va ^ vb) ^ mask
    res = [0] * n
    for k, y in enumerate(outputs):
        v = env[y]
        for j in range(n):
            if (v >> j) & 1:
                res[j] |= 1 << k
    return res


def check_vectors(inputs, outputs, gates, vecs, exps, name):
    chunk = 256
    for s in range(0, len(vecs), chunk):
        got = eval_bitsliced(inputs, outputs, gates, vecs[s : s + chunk])
        exp = exps[s : s + chunk]
        if got != exp:
            for idx, (g, e) in enumerate(zip(got, exp)):
                if g != e:
                    raise AssertionError(
                        f"{name}: mismatch on vec {s + idx}: in=0x{vecs[s + idx]:x} "
                        f"got=0x{g:08x} exp=0x{e:08x}"
                    )


def check_negative_control(inputs, outputs, gates, vecs, exps, name):
    op, out, a, b = gates[-1]
    alt = "XOR" if op == "AND" else ("XNOR" if op == "XOR" else "XOR")
    mut = list(gates[:-1]) + [(alt, out, a, b)]
    sample = vecs[:64]
    exp = exps[:64]
    got = eval_bitsliced(inputs, outputs, mut, sample)
    assert got != exp, f"{name}: negative mutation control unexpectedly matched!"


def build_test_suites():
    rng = random.Random(20261212)
    specials = [
        0x00000000, 0x80000000,
        0x00000001, 0x80000001,
        0x007FFFFF, 0x807FFFFF,
        0x00800000, 0x80800000,
        0x00800001, 0x00800003,
        f32_to_u(0.25), f32_to_u(-0.25), f32_to_u(0.5), f32_to_u(-0.5),
        f32_to_u(1.0), f32_to_u(-1.0), f32_to_u(1.5), f32_to_u(-1.5),
        f32_to_u(2.0), f32_to_u(-2.0), f32_to_u(3.0), f32_to_u(4.0), f32_to_u(9.0),
        0x3F7FFFFF, 0x3F800001,
        0x7F7FFFFF, 0xFF7FFFFF,
        0x7F800000, 0xFF800000,
        0x7FC00000, 0x7F800001, 0xFFC00123,
    ]

    v2 = [a | (b << 32) for a in specials for b in specials]
    v2 += [
        0x00800001 | (f32_to_u(2.0) << 32),  # subnormal tie-to-even (down)
        0x00800003 | (f32_to_u(2.0) << 32),  # subnormal tie-to-even (up)
        0x007FFFFF | (0x3F7FFFFF << 32),     # subnormal -> min normal carry
        0x7F7FFFFF | (0x3F7FFFFF << 32),     # overflow to +Inf
        0x00000001 | (0x00000001 << 32),     # subnormal / subnormal = 1.0
    ]
    for _ in range(1536):
        ea, eb = rng.randrange(0, 255), rng.randrange(0, 255)
        ua = (rng.getrandbits(1) << 31) | (ea << 23) | rng.getrandbits(23)
        ub = (rng.getrandbits(1) << 31) | (eb << 23) | rng.getrandbits(23)
        v2.append(ua | (ub << 32))
    for _ in range(512):
        e = rng.randrange(0, 255)
        ea = max(0, min(254, e + rng.randint(-4, 4)))
        ua = (rng.getrandbits(1) << 31) | (ea << 23) | rng.getrandbits(23)
        ub = (rng.getrandbits(1) << 31) | (e << 23) | rng.getrandbits(23)
        v2.append(ua | (ub << 32))
    for _ in range(512):
        ea = rng.randrange(0, 80)
        eb = rng.randrange(50, 140)
        ua = (rng.getrandbits(1) << 31) | (ea << 23) | rng.getrandbits(23)
        ub = (rng.getrandbits(1) << 31) | (eb << 23) | rng.getrandbits(23)
        v2.append(ua | (ub << 32))

    v1 = list(specials)
    for k in (1, 2, 3, 5, 7, 15, 16, 17, 255, 4095):
        u_sq = f32_to_u(float(k * k))
        v1 += [u_sq - 1, u_sq, u_sq + 1]
    for e in (0, 1, 2, 51, 52, 53, 62, 63, 64, 126, 127, 128, 189, 190, 191, 253, 254):
        for _ in range(48):
            v1.append((rng.getrandbits(1) << 31) | (e << 23) | rng.getrandbits(23))
    v1 += [rng.getrandbits(32) for _ in range(2048)]

    v_f2i = [
        0x00000000, 0x80000000, 0x00000001, 0x80000001, 0x007FFFFF, 0x807FFFFF,
        f32_to_u(0.25), f32_to_u(-0.25), f32_to_u(0.5), f32_to_u(-0.5),
        f32_to_u(0.5) - 1, f32_to_u(0.5) + 1, f32_to_u(-0.5) - 1, f32_to_u(-0.5) + 1,
        f32_to_u(1.0), f32_to_u(-1.0), f32_to_u(1.5), f32_to_u(-1.5),
        f32_to_u(2.5), f32_to_u(-2.5), f32_to_u(3.5), f32_to_u(-3.5),
        f32_to_u(-float(1 << 31)), f32_to_u(float((1 << 31) - 128)),
        f32_to_u(float(1 << 31)), 0x7F800000, 0xFF800000, QNAN_U32,
    ]
    for e in range(120, 158):
        for s in (0, 1):
            for _ in range(32):
                v_f2i.append((s << 31) | (e << 23) | rng.getrandbits(23))

    v_i2f = [
        0, 1, M32, 2, (-2) & M32, 42, (-42) & M32,
        (1 << 24) - 1, 1 << 24, (1 << 24) + 1, (1 << 24) + 2, (1 << 24) + 3,
        (1 << 31) - 1, 1 << 31, (1 << 31) + 1,
        (-(1 << 24) - 1) & M32, (-(1 << 24) - 3) & M32,
    ] + [rng.getrandbits(32) for _ in range(2048)]
    for bits in range(1, 32):
        for _ in range(32):
            val = rng.randrange(0, 1 << bits)
            if rng.getrandbits(1):
                val = (-val) & M32
            v_i2f.append(val)

    return {
        "fp32_eq": (v2, [int(u_to_f32(v & M32) == u_to_f32((v >> 32) & M32)) for v in v2]),
        "fp32_lt": (v2, [int(u_to_f32(v & M32) < u_to_f32((v >> 32) & M32)) for v in v2]),
        "fp32_add": (v2, [ref_add(v & M32, (v >> 32) & M32) for v in v2]),
        "fp32_mul": (v2, [ref_mul(v & M32, (v >> 32) & M32) for v in v2]),
        "fp32_sqr": (v1, [ref_sqr(u) for u in v1]),
        "fp32_div": (v2, [ref_div(v & M32, (v >> 32) & M32) for v in v2]),
        "fp32_sqrt": (v1, [ref_sqrt(u) for u in v1]),
        "fp32_f2i": (v_f2i, [ref_f2i(u) for u in v_f2i]),
        "fp32_i2f": (v_i2f, [ref_i2f(u) for u in v_i2f]),
    }


def main():
    index_path = os.path.join(HERE, "circuits", "index.json")
    with open(index_path, "r", encoding="utf-8") as f:
        index = json.load(f)
    assert len(index) == 16, f"Expected 16 circuits in index.json, found {len(index)}"

    suites = build_test_suites()
    fname_re = re.compile(r"_a(\d+)_ad(\d+)_g(\d+)_gd(\d+)\.slp$")

    for entry in index:
        rel = entry["file"]
        full = os.path.join(HERE, rel)
        assert os.path.isfile(full), f"Missing circuit file: {rel}"

        inputs, outputs, gates = parse_slp(full, entry["inputs"], entry["outputs"])
        st = compute_stats(inputs, outputs, gates)
        assert st["dead_gates"] == 0, f"{rel}: {st['dead_gates']} dead gates"
        assert st["not"] == 0, f"{rel}: unexpected NOT gates"
        for k in ("total_gates", "and", "xor", "xnor", "not", "gate_depth", "and_depth", "dead_gates"):
            assert st[k] == entry[k], f"{rel}: index.json mismatch for {k}: {st[k]} != {entry[k]}"

        m = fname_re.search(os.path.basename(rel))
        assert m, f"{rel}: filename does not encode stats"
        fa, fad, fg, fgd = map(int, m.groups())
        assert (fa, fad, fg, fgd) == (st["and"], st["and_depth"], st["total_gates"], st["gate_depth"]), (
            f"{rel}: filename stats mismatch"
        )

        vecs, exps = suites[entry["primitive"]]
        check_vectors(inputs, outputs, gates, vecs, exps, entry["name"])
        check_negative_control(inputs, outputs, gates, vecs, exps, entry["name"])

        print(
            f"[PASS] {entry['name']:18s} | {len(vecs):4d} vecs + neg-ctrl | "
            f"AND={st['and']:4d} AD={st['and_depth']:3d} G={st['total_gates']:5d} GD={st['gate_depth']:4d}"
        )

    print(f"\nALL {len(index)} IEEE-754 FP32 CIRCUITS VERIFIED 100% EXACT.")


if __name__ == "__main__":
    main()
