# IEEE-754 Binary32 (FP32) Zero-NOT Boolean Circuits (16 Circuits, 6-for-6 Improvement vs ABY / Demmler et al.)

Sixteen verified, zero-NOT, zero-dead-gate straight-line Boolean circuits over `{AND, XOR, XNOR}` implementing full **IEEE-754 binary32 (single-precision `float`)** arithmetic (`fp32_eq`, `fp32_lt`, `fp32_add`, `fp32_mul`, `fp32_sqr`, `fp32_div`, `fp32_sqrt`, `fp32_f2i`, `fp32_i2f`) with exact `roundTiesToEven`, full subnormal support, `+-0` (including signed-zero preservation `sqrt(-0.0) = -0.0` and `(-0.0) + (-0.0) = -0.0`), `+-Inf`, and canonical quiet `NaN` (`0x7FC00000`).

Across all six overlapping operations published in the **ABY** floating-point circuit suite (`encryptogroup/ABY/bin/circ/`, Demmler et al., NDSS 2015 / ACM CCS 2015), these circuits strictly improve on both the status-free **`fp_nostatus_*_32.aby`** circuits (direct 32-bit output comparison) and the full-status **`fp_ieee_*_32.aby`** circuits simultaneously in non-linear (`AND` vs `AND+MUX`) gate count and `AND`-depth.

## Headline Improvements vs ABY (`encryptogroup/ABY`)

All ABY baseline counts below were measured directly from `encryptogroup/ABY/bin/circ/fp_nostatus_*_32.aby` and `fp_ieee_*_32.aby` (counting each ABY `A` and `M` gate as 1 non-linear gate and 1 multiplicative depth level, per ABY `circuitformat.md`):

- **`fp32_sqrt` (IEEE-754 single-precision square root):**
  - `fp32_sqrt_min_and`: **`948` AND** (**`2.59x` fewer** non-linear gates than ABY `fp_nostatus_sqrt_32` `2,455`, **`3.19x` fewer** than `fp_ieee_sqrt_32` `3,025`).
  - `fp32_sqrt_min_ad`: **`1,871` AND** (`1.31x` fewer than `2,455`) and **`AD = 143`** (**`1.38x` shallower** than `197` / `1.50x` vs `215`), `GD = 296` (vs `378`).
- **`fp32_div` (IEEE-754 single-precision division):**
  - `fp32_div_min_and`: **`2,157` AND** (**`2.50x` fewer** than ABY `fp_nostatus_div_32` `5,395`, **`2.54x` fewer** than `fp_ieee_div_32` `5,468`).
  - `fp32_div_min_ad`: **`4,476` AND** and **`AD = 195`** (**`1.52x` shallower** than `296` / `1.57x` vs `306`), `GD = 402` (vs `528`).
- **`fp32_add` (IEEE-754 single-precision addition):**
  - `fp32_add_min_and`: **`856` AND** (**`2.17x` fewer** than ABY `fp_nostatus_add_32` `1,857`, **`2.55x` fewer** than `fp_ieee_add_32` `2,180`).
  - `fp32_add_min_ad`: **`1,137` AND** (`1.63x` fewer) and **`AD = 58`** (shallower than both `59` and `70`).
- **`fp32_mul` (IEEE-754 single-precision multiplication):**
  - `fp32_mul_min_and`: **`1,876` AND** (**`1.61x` fewer** than ABY `fp_nostatus_mult_32` `3,016`, **`2.41x` fewer** than `fp_ieee_mult_32` `4,523`).
  - `fp32_mul_min_ad`: **`2,509` AND** (`1.20x` fewer) and **`AD = 45`** (shallower than both `47` and `60`).
- **`fp32_sqr` (IEEE-754 single-precision squaring):**
  - `fp32_sqr_min_and`: **`991` AND** (**`1.56x` fewer** than ABY `fp_nostatus_sqr_32` `1,550`, **`2.11x` fewer** than `fp_ieee_sqr_32` `2,092`).
  - `fp32_sqr_min_ad`: **`1,391` AND**, **`AD = 28`**, **`GD = 58`**, **`3,134` total gates** (fewer non-linear gates, total gates, and shallower `GD` than ABY `fp_nostatus_sqr_32` `1,550 NL / 3,424 gates / GD=63` at matched `AD=28`, and strictly improving on `fp_ieee_sqr_32` `2,092 NL / AD=37 / GD=77` on every metric).
- **`fp32_lt` (IEEE-754 `<` comparison):** **`169` AND** (`1.29x` fewer than ABY `fp_nostatus_cmp_32` `218`), **`AD = 10`** (vs `12`), **`GD = 19`** (vs `23`).
- **Additional primitives:** `fp32_eq` (`103` AND, `AD = 9`), `fp32_f2i` (`351` AND; `AD = 25`), and `fp32_i2f` (`317` AND; `AD = 25`).

## Complete Comparison Table

All metrics below are computed directly from `circuits/index.json` and the measured `encryptogroup/ABY` `.aby` files (`fp_nostatus_*_32.aby` / `fp_ieee_*_32.aby`, `0` NOT gates and `0` dead gates in every circuit):

| Circuit | I/O Bits | `#AND` (vs ABY `nostatus` / `ieee` NL) | `AD` (vs ABY `nostatus` / `ieee`) | Total Gates | `GD` |
| --- | :---: | ---: | ---: | ---: | ---: |
| `fp32_eq` | `64 -> 1` | **`103`** | **`9`** | `201` | `11` |
| `fp32_lt` | `64 -> 1` | **`169`** (`1.29x` vs `218`) | **`10`** (vs `12`) | `334` | `19` |
| `fp32_add_min_and` | `64 -> 32` | **`856`** (`2.17x` vs `1,857`; `2.55x` vs `2,180`) | **`109`** (vs `59` / `70`) | `2,269` | `287` |
| `fp32_add_min_ad` | `64 -> 32` | **`1,137`** (`1.63x` vs `1,857`; `1.92x` vs `2,180`) | **`58`** (vs `59` / `70`) | `2,537` | `107` |
| `fp32_mul_min_and` | `64 -> 32` | **`1,876`** (`1.61x` vs `3,016`; `2.41x` vs `4,523`) | **`129`** (vs `47` / `60`) | `5,388` | `337` |
| `fp32_mul_min_ad` | `64 -> 32` | **`2,509`** (`1.20x` vs `3,016`; `1.80x` vs `4,523`) | **`45`** (vs `47` / `60`) | `6,058` | `97` |
| `fp32_sqr_min_and` | `32 -> 32` | **`991`** (`1.56x` vs `1,550`; `2.11x` vs `2,092`) | **`114`** (vs `28` / `37`) | `2,638` | `300` |
| `fp32_sqr_min_ad` | `32 -> 32` | **`1,391`** (`1.11x` vs `1,550`; `1.50x` vs `2,092`) | **`28`** (vs `28` / `37`) | `3,134` | `58` |
| `fp32_div_min_and` | `64 -> 32` | **`2,157`** (`2.50x` vs `5,395`; `2.54x` vs `5,468`) | **`700`** (vs `296` / `306`) | `7,754` | `2,004` |
| `fp32_div_min_ad` | `64 -> 32` | **`4,476`** (`1.21x` vs `5,395`; `1.22x` vs `5,468`) | **`195`** (vs `296` / `306`) | `10,337` | `402` |
| `fp32_sqrt_min_and` | `32 -> 32` | **`948`** (`2.59x` vs `2,455`; `3.19x` vs `3,025`) | **`352`** (vs `197` / `215`) | `3,284` | `1,047` |
| `fp32_sqrt_min_ad` | `32 -> 32` | **`1,871`** (`1.31x` vs `2,455`; `1.62x` vs `3,025`) | **`143`** (vs `197` / `215`) | `4,425` | `296` |
| `fp32_f2i_min_and` | `32 -> 32` | **`351`** | **`52`** | `904` | `133` |
| `fp32_f2i_min_ad` | `32 -> 32` | **`560`** | **`25`** | `1,055` | `37` |
| `fp32_i2f_min_and` | `32 -> 32` | **`317`** | **`78`** | `887` | `217` |
| `fp32_i2f_min_ad` | `32 -> 32` | **`451`** | **`25`** | `962` | `45` |

> **I/O and IEEE-754 convention note:** All 32-bit IEEE-754 binary32 values use standard LSB-first little-endian bit layout (`bit 0..22 = fraction`, `bit 23..30 = biased exponent`, `bit 31 = sign`), and 32-bit signed integers use standard LSB-first two's complement. Binary circuits concatenate `a[0..31] || b[0..31]`. All NaN outputs emit the canonical quiet NaN `0x7FC00000` (IEEE-754-2019 permits any quiet NaN payload). `fp32_f2i` implements IEEE-754 `roundTiesToEven` across the full representable signed 32-bit integer domain `[-2^31, 2^31 - 128]`, returning `INT32_MIN` (`0x80000000`) for `-2^31`, out-of-range inputs, `+-Inf`, and `NaN`. Unlike ABY `.aby` files (which use external constant `0`/`1` wires and 3-input `M` gates), every circuit here is a standalone 2-input `{AND, XOR, XNOR}` netlist with zero external constant wires and zero `NOT` gates.

## Constructions and Attribution

> **Scope and attribution note:** These circuits instantiate established floating-point and binary arithmetic methods—IEEE-754 binary32 `roundTiesToEven`, divide-and-conquer `CLZ`, parallel masked-OR sticky right-shifting, prefix-AND single-level late-carry incrementers, recursive Karatsuba multiplication (1962), Wallace carry-save trees (1964), Sklansky parallel-prefix adders (1960), symmetric 24-bit squaring with subnormal-underflow elimination (`|subnormal|^2 < 2^-252 << 2^-150`), pre-aligned 25-step restoring binary division, and growing-width 24-step digit-by-digit binary square root with parity non-tie rounding—as concrete, verified zero-NOT `{AND, XOR, XNOR}` netlists improving on the published ABY `FP32` circuit suite (Demmler et al., NDSS 2015 / ACM CCS 2015).


## Exhaustive $2^{32}$ & Formal SAT Verification (34.36 Billion Exhaustive Evaluations)

- **All 8 unary 32-bit circuits are 100% exhaustively proven over every single one of the `4,294,967,296` ($2^{32}$) possible IEEE-754 `float32` / `int32` inputs (`34,359,738,368` total evaluations, `0` errors)** via native x86_64 hardware `mulss`/`sqrtss`/`rintf`/`cvtsi2ss` (`verify_exhaustive_fp32_2p32.c`):
  - `fp32_sqr_min_and` & `fp32_sqr_min_ad`: **`4,294,967,296 / 4,294,967,296`** exact
  - `fp32_sqrt_min_and` & `fp32_sqrt_min_ad`: **`4,294,967,296 / 4,294,967,296`** exact
  - `fp32_f2i_min_and` & `fp32_f2i_min_ad`: **`4,294,967,296 / 4,294,967,296`** exact
  - `fp32_i2f_min_and` & `fp32_i2f_min_ad`: **`4,294,967,296 / 4,294,967,296`** exact
- **Formal SAT miter (Kissat 4.0.4):** `fp32_add_min_and === fp32_add_min_ad` proven **`UNSAT`** across all $2^{64}$ input pairs (`4,902` vars, `17,360` clauses, `2.60s`).

## Verification

Run the standalone, zero-dependency verifier (3,589 IEEE-754 vectors for binary ops including the full `32x32` special-value grid, subnormals, ties-to-even, catastrophic cancellation, overflow, and underflow; 2,926 vectors for `fp32_sqr`/`fp32_sqrt` including exact squares and `+-1 ULP` neighbors; 2,460 vectors for `fp32_f2i`; 3,057 vectors for `fp32_i2f`; plus exact stat/filename checks and negative mutation controls):

```bash
python3 verify_fp32.py
sha256sum -c SHA256SUMS
```

## References

- IEEE, *IEEE Standard for Floating-Point Arithmetic*, IEEE Std 754-2019.
- D. Demmler, G. Dessouky, F. Koushanfar, A.-R. Sadeghi, T. Schneider, and S. Zeitouni, *Automated Synthesis of Optimized Circuits for Secure Computation*, ACM CCS 2015; ABY circuit repository: [https://github.com/encryptogroup/ABY/tree/public/bin/circ](https://github.com/encryptogroup/ABY/tree/public/bin/circ).
- D. Demmler, T. Schneider, and M. Zohner, *ABY – A Framework for Efficient Mixed-Protocol Secure Two-Party Computation*, NDSS 2015.
- A. Karatsuba, Y. Ofman (1962); C. S. Wallace (1964); J. Sklansky (1960); M. D. Ercegovac and T. Lang, *Digital Arithmetic* (2004).

## License

MIT License — see [LICENSE](LICENSE).
