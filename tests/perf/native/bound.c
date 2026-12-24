// This file is part of the Luau programming language and is licensed under MIT License; see LICENSE for details
//
// How fast could machine code for two loops be, with all of Luau's checks and the memory layout of our VM? Every check leaves to a
// cold function, as machine code would leave to the interpreter. It isn't part of any program: run.sh builds and times it, and
// docs/performance/native.md has the results.
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <string.h>
typedef struct { double n; uint32_t extra, tag; } Val;
typedef struct { Val v; uint64_t key; uint32_t kextra, kn; } Node;
typedef struct { uint8_t f0, tmcache, readonly, safeenv, lsize, mask8, p[2]; int32_t lastfree, metatable; Val *array; uint64_t alen, acap; Node *node; uint64_t nlen, ncap; } Table;
enum { NIL = 0, NUM = 3, STR = 5, TAB = 6 };
static Table *pool; // tables by handle, like the VM
__attribute__((noinline, cold, noreturn)) static void leave(int where) { fprintf(stderr, "left at %d\n", where); exit(1); }
#define CHECK(c, w) do { if (__builtin_expect(!(c), 0)) leave(w); } while (0)

enum { X, Y, Z, VX, VY, VZ, MASS, FIELDS };
static uint8_t slot[FIELDS]; // the cached slots, which the VM keeps in its instructions
static uint64_t name[FIELDS];
static inline __attribute__((always_inline)) Node *field(Table *t, int f) {
    Node *n = t->node + (slot[f] & t->mask8);
    CHECK((n->kn & 15) == STR && n->key == name[f], 1);
    return n;
}
#define GET(t, f) ({ Node *n_ = field(t, f); CHECK(n_->v.tag == NUM, 2); n_->v.n; })
#define SET(t, f, x) ({ Node *n_ = field(t, f); CHECK(n_->v.tag != NIL, 3); n_->v.n = (x); n_->v.tag = NUM; })

__attribute__((noinline)) static void advance(Val bodies, double nbody, double dt) {
    CHECK(bodies.tag == TAB, 0);
    Table *b = &pool[*(uint64_t *)&bodies.n];
    CHECK(b->metatable == -1, 4);
    int64_t count = (int64_t)nbody; CHECK((double)count == nbody, 5);
    for (int64_t i = 0; i < count; i++) {
        CHECK((uint64_t)i < b->alen, 6); CHECK(b->array[i].tag == TAB, 7);
        Table *bi = &pool[*(uint64_t *)&b->array[i].n];
        double bix = GET(bi, X), biy = GET(bi, Y), biz = GET(bi, Z), bim = GET(bi, MASS), vx = GET(bi, VX), vy = GET(bi, VY), vz = GET(bi, VZ);
        for (int64_t j = i + 1; j < count; j++) {
            CHECK((uint64_t)j < b->alen, 6); CHECK(b->array[j].tag == TAB, 7);
            Table *bj = &pool[*(uint64_t *)&b->array[j].n];
            double dx = bix - GET(bj, X), dy = biy - GET(bj, Y), dz = biz - GET(bj, Z);
            double d = sqrt(dx * dx + dy * dy + dz * dz);
            double mag = dt / (d * d * d);
            double bm = bim * mag, jm = GET(bj, MASS) * mag;
            vx = vx - dx * jm; vy = vy - dy * jm; vz = vz - dz * jm;
            CHECK(!bj->readonly, 8);
            SET(bj, VX, GET(bj, VX) + dx * bm); SET(bj, VY, GET(bj, VY) + dy * bm); SET(bj, VZ, GET(bj, VZ) + dz * bm);
        }
        CHECK(!bi->readonly, 8);
        SET(bi, VX, vx); SET(bi, VY, vy); SET(bi, VZ, vz);
    }
    for (int64_t i = 0; i < count; i++) {
        CHECK((uint64_t)i < b->alen, 6); CHECK(b->array[i].tag == TAB, 7);
        Table *bi = &pool[*(uint64_t *)&b->array[i].n];
        CHECK(!bi->readonly, 8);
        SET(bi, X, GET(bi, X) + dt * GET(bi, VX)); SET(bi, Y, GET(bi, Y) + dt * GET(bi, VY)); SET(bi, Z, GET(bi, Z) + dt * GET(bi, VZ));
    }
}

// spectral-norm: A(i, j) inlined, or called with a frame as small as the VM can do with (guard on the function, 32 bytes of frame)
static inline __attribute__((always_inline)) double A(double i, double j) { double ij = i + j - 1; return 1.0 / (ij * (ij - 1) * 0.5 + i); }
typedef struct { uint32_t base, func, top, p, pc, nresults, flags, dest; } Frame;
static Frame frames[8]; static Val stack[64]; static uint32_t depth; static uint32_t callee_proto = 7;
__attribute__((noinline)) static void A_called(Val *base) {
    CHECK(base[0].tag == NUM && base[1].tag == NUM, 10);
    base[-1].n = A(base[0].n, base[1].n); base[-1].tag = NUM;
}
static inline __attribute__((always_inline)) double call_A(double i, double j) {
    CHECK(*(volatile uint32_t *)&callee_proto == 7, 11);
    Val *base = &stack[9]; base[0].n = i; base[0].tag = NUM; base[1].n = j; base[1].tag = NUM;
    Frame *f = &frames[++depth]; *(volatile Frame *)f = (Frame){9, 8, 14, 7, 0, 1, 4, 0};
    A_called(base); depth--;
    CHECK(base[-1].tag == NUM, 12);
    return base[-1].n;
}
#define SPECTRAL(NAME, CALL) \
__attribute__((noinline)) static void NAME(Val vx, Val vy, double N, int turned) { \
    CHECK(vx.tag == TAB && vy.tag == TAB, 0); \
    Table *x = &pool[*(uint64_t *)&vx.n], *y = &pool[*(uint64_t *)&vy.n]; \
    CHECK(x->metatable == -1 && y->metatable == -1 && !y->readonly, 4); \
    int64_t n = (int64_t)N; CHECK((double)n == N, 5); \
    for (int64_t i = 1; i <= n; i++) { \
        double a = 0, id = (double)i, jd = 1; \
        for (int64_t j = 1; j <= n; j++, jd += 1) { \
            CHECK((uint64_t)(j - 1) < x->alen, 6); CHECK(x->array[j - 1].tag == NUM, 7); \
            a = a + x->array[j - 1].n * (turned ? CALL(jd, id) : CALL(id, jd)); \
        } \
        CHECK((uint64_t)(i - 1) < y->alen, 6); \
        y->array[i - 1].n = a; y->array[i - 1].tag = NUM; \
    } \
}
SPECTRAL(product_inline, A)
SPECTRAL(product_called, call_A)

static Val table(uint64_t h) { Val v = {0, 0, TAB}; *(uint64_t *)&v.n = h; return v; }
int main(int argc, char **argv) {
    long reps = atol(argv[2]);
    pool = calloc(64, sizeof(Table));
    for (int i = 0; i < 64; i++) pool[i].metatable = -1;
    if (!strcmp(argv[1], "nbody")) {
        static const double d[5][7] = {{0,0,0,0,0,0,39.478},{4.84,-1.16,-0.10,0.6,2.8,-0.02,0.0377},{8.34,4.12,-0.4,-1.01,1.8,0.008,0.0113},{12.89,-15.11,-0.22,1.08,0.87,-0.01,0.0017},{15.38,-25.9,0.179,0.98,0.59,-0.034,0.002}};
        for (int f = 0; f < FIELDS; f++) { slot[f] = f; name[f] = 100 + f; }
        pool[1].array = calloc(8, sizeof(Val)); pool[1].alen = 5;
        for (int i = 0; i < 5; i++) {
            pool[1].array[i] = table(2 + i);
            Table *t = &pool[2 + i]; t->node = calloc(8, sizeof(Node)); t->mask8 = 7; t->nlen = 8;
            for (int f = 0; f < 7; f++) t->node[f] = (Node){{d[i][f], 0, NUM}, name[f], 0, STR};
        }
        for (long r = 0; r < reps; r++) advance(table(1), 5, 0.01);
        printf("%.9f\n", pool[3].node[X].v.n);
    } else {
        for (int k = 1; k <= 3; k++) { pool[k].array = calloc(128, sizeof(Val)); pool[k].alen = 100; for (int i = 0; i < 100; i++) pool[k].array[i] = (Val){1, 0, NUM}; }
        void (*p)(Val, Val, double, int) = !strcmp(argv[1], "called") ? product_called : product_inline;
        for (long r = 0; r < reps; r++) { p(table(1), table(3), 100, 0); p(table(3), table(2), 100, 1); p(table(2), table(3), 100, 0); p(table(3), table(1), 100, 1); if (r % 10 == 9) for (int i = 0; i < 100; i++) pool[1].array[i].n = 1; }
        printf("%.9f\n", pool[1].array[5].n + pool[2].array[5].n);
    }
}
