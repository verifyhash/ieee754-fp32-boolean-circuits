/* Standalone OpenMP 64-bit bitsliced exhaustive 2^32 verifier for all 8 unary 32-bit FP32 circuits.
 * Build: gcc -O3 -march=native -fopenmp verify_exhaustive_fp32_2p32.c -o verify_exhaustive_fp32_2p32 -lm
 * Usage: ./verify_exhaustive_fp32_2p32 <fp32_sqr|fp32_sqrt|fp32_f2i|fp32_i2f> <circuits/file.slp>
 */
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <math.h>
#include <fenv.h>
#include <omp.h>

typedef struct { uint8_t op; int32_t a, b, out; } Gate;

static inline uint32_t f2u(float f) { uint32_t u; memcpy(&u, &f, 4); return u; }
static inline float u2f(uint32_t u) { float f; memcpy(&f, &u, 4); return f; }
static inline uint32_t canon_f32(uint32_t u) {
    if (((u >> 23) & 0xFFU) == 0xFFU && (u & 0x7FFFFFU) != 0U) return 0x7FC00000U;
    return u;
}

static inline uint32_t ref_fp32_sqr(uint32_t u) {
    if (((u >> 23) & 0xFFU) == 0xFFU && (u & 0x7FFFFFU) != 0U) return 0x7FC00000U;
    float f = u2f(u);
    return canon_f32(f2u(f * f));
}

static inline uint32_t ref_fp32_sqrt(uint32_t u) {
    if (((u >> 23) & 0xFFU) == 0xFFU && (u & 0x7FFFFFU) != 0U) return 0x7FC00000U;
    if ((u & 0x7FFFFFFFU) == 0U) return u; // preserves -0.0
    if (u & 0x80000000U) return 0x7FC00000U;
    if (u == 0x7F800000U) return 0x7F800000U;
    return f2u(sqrtf(u2f(u)));
}

static inline uint32_t ref_fp32_f2i(uint32_t u) {
    if (((u >> 23) & 0xFFU) > 157U) return 0x80000000U;
    return (uint32_t)(int32_t)rintf(u2f(u));
}

static inline uint32_t ref_fp32_i2f(uint32_t u) {
    return f2u((float)(int32_t)u);
}

static int parse_slp(const char *path, Gate **out_gates, int *n_gates, int *n_wires, int out_w[32]) {
    FILE *f = fopen(path, "r");
    if (!f) return -1;
    int cap = 8192, ng = 0;
    Gate *gs = (Gate *)malloc((size_t)cap * sizeof(Gate));
    // x0..31 -> 0..31, y0..31 -> 32..63, tK -> 64+K
    char line[256];
    int max_w = 64;
    while (fgets(line, sizeof(line), f)) {
        char *p = line;
        while (*p == ' ' || *p == '\t') p++;
        if (*p == '#' || *p == '\n' || *p == '\r' || *p == '\0') continue;
        if (strncmp(p, "Inputs:", 7) == 0 || strncmp(p, "Outputs:", 8) == 0) continue;
        char op[16], o[32], a[32], b[32];
        if (sscanf(p, "%15s %31s %31s %31s", op, o, a, b) != 4) continue;
        uint8_t opc = (op[0] == 'A') ? 0 : (op[1] == 'O' ? 1 : 2);
        int id[3];
        char *names[3] = {o, a, b};
        for (int k = 0; k < 3; k++) {
            char c = names[k][0];
            int idx = atoi(names[k] + 1);
            if (c == 'x') id[k] = idx;
            else if (c == 'y') id[k] = 32 + idx;
            else id[k] = 64 + idx;
            if (id[k] + 1 > max_w) max_w = id[k] + 1;
        }
        if (ng >= cap) { cap *= 2; gs = (Gate *)realloc(gs, (size_t)cap * sizeof(Gate)); }
        gs[ng++] = (Gate){opc, id[1], id[2], id[0]};
    }
    fclose(f);
    for (int i = 0; i < 32; i++) out_w[i] = 32 + i;
    *out_gates = gs;
    *n_gates = ng;
    *n_wires = max_w;
    return 0;
}

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "Usage: %s <op> <slp_path>\n", argv[0]); return 2; }
    fesetround(FE_TONEAREST);
    const char *opname = argv[1];
    const char *path = argv[2];
    int op_id = -1;
    if (strcmp(opname, "fp32_sqr") == 0) op_id = 0;
    else if (strcmp(opname, "fp32_sqrt") == 0) op_id = 1;
    else if (strcmp(opname, "fp32_f2i") == 0) op_id = 2;
    else if (strcmp(opname, "fp32_i2f") == 0) op_id = 3;
    else { fprintf(stderr, "Unknown op %s\n", opname); return 2; }

    Gate *gates = NULL;
    int ng = 0, nw = 0, out_w[32];
    if (parse_slp(path, &gates, &ng, &nw, out_w) != 0) return 2;

    uint64_t pat6[6];
    for (int bit = 0; bit < 6; bit++) {
        uint64_t m = 0;
        for (int j = 0; j < 64; j++) if ((j >> bit) & 1) m |= (1ULL << j);
        pat6[bit] = m;
    }

    volatile int fail = 0;
    uint32_t fail_in = 0, fail_got = 0, fail_exp = 0;
    double t0 = omp_get_wtime();

    #pragma omp parallel
    {
        fesetround(FE_TONEAREST);
        uint64_t *w = (uint64_t *)malloc((size_t)nw * sizeof(uint64_t));
        #pragma omp for schedule(static)
        for (uint64_t hi = 0; hi < (1ULL << 26); hi++) {
            if (fail) continue;
            uint32_t base = (uint32_t)(hi << 6);
            for (int b = 0; b < 6; b++) w[b] = pat6[b];
            for (int b = 6; b < 32; b++) w[b] = ((base >> b) & 1U) ? ~0ULL : 0ULL;

            for (int g = 0; g < ng; g++) {
                uint64_t va = w[gates[g].a], vb = w[gates[g].b];
                uint8_t op = gates[g].op;
                w[gates[g].out] = (op == 0) ? (va & vb) : ((op == 1) ? (va ^ vb) : ~(va ^ vb));
            }

            uint64_t exp_p[32] = {0};
            for (uint32_t j = 0; j < 64; j++) {
                uint32_t x = base + j;
                uint32_t e = (op_id == 0) ? ref_fp32_sqr(x) :
                             (op_id == 1) ? ref_fp32_sqrt(x) :
                             (op_id == 2) ? ref_fp32_f2i(x) : ref_fp32_i2f(x);
                uint64_t jm = 1ULL << j;
                for (int k = 0; k < 32; k++) if ((e >> k) & 1U) exp_p[k] |= jm;
            }
            uint64_t diff = 0;
            for (int k = 0; k < 32; k++) diff |= (w[out_w[k]] ^ exp_p[k]);
            if (diff) {
                int j = __builtin_ctzll(diff);
                uint32_t gval = 0, eval = 0;
                for (int k = 0; k < 32; k++) {
                    if ((w[out_w[k]] >> j) & 1ULL) gval |= (1U << k);
                    if ((exp_p[k] >> j) & 1ULL) eval |= (1U << k);
                }
                #pragma omp critical
                {
                    if (!fail) { fail = 1; fail_in = base + (uint32_t)j; fail_got = gval; fail_exp = eval; }
                }
            }
        }
        free(w);
    }

    double dt = omp_get_wtime() - t0;
    free(gates);
    if (fail) {
        printf("[FAIL] %s | in=0x%08x got=0x%08x exp=0x%08x (%.2fs)\n", path, fail_in, fail_got, fail_exp, dt);
        return 1;
    }
    printf("[EXHAUSTIVE 2^32 PASS] 4,294,967,296/4,294,967,296 exact (%.2fs) | %s\n", dt, path);
    return 0;
}
