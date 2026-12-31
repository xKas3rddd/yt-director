/* Fast software rasterizer for the yt-director 3D short.
 * Compiled: gcc -O3 -shared -fPIC -o target/libraster.so src/raster.c
 * 2x2 MSAA (SS=2) into supersampled z/color buffers, downsampled to output RGB.
 */
#include <math.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>

/* 19 floats = 76 bytes per triangle */
typedef struct {
    float x0, y0, z0, x1, y1, z1, x2, y2, z2;
    float r0, g0, b0, r1, g1, b1, r2, g2, b2;
    float alpha;
} Tri;

/* cx, cy, rx, ry, alpha, angle */
typedef struct {
    float cx, cy, rx, ry, alpha, angle;
} Blob;

static float *g_zbuf = NULL;
static float *g_cbuf = NULL;
static int g_cap_w = 0, g_cap_h = 0;

void raster_frame(
    int W, int H, int SS,
    const float *bg,            /* W*H*3, 0..1 */
    const Blob *blobs, int nblobs,
    const Tri *tris, int ntris,
    uint8_t *out                /* W*H*3 */
) {
    int SW = W * SS, SH = H * SS;
    int npix = SW * SH;
    if (SW != g_cap_w || SH != g_cap_h) {
        free(g_zbuf); free(g_cbuf);
        g_zbuf = (float *)malloc((size_t)npix * sizeof(float));
        g_cbuf = (float *)malloc((size_t)npix * 3 * sizeof(float));
        g_cap_w = SW; g_cap_h = SH;
    }
    /* initialize supersampled buffers from background (bilinear-free nearest replicate) */
    for (int y = 0; y < SH; y++) {
        int by = y / SS;
        float *cz = g_zbuf + (size_t)y * SW;
        float *cc = g_cbuf + (size_t)y * SW * 3;
        const float *brow = bg + (size_t)by * W * 3;
        for (int x = 0; x < SW; x++) {
            int bx = x / SS;
            cz[x] = 1e6f;
            cc[x * 3 + 0] = brow[bx * 3 + 0];
            cc[x * 3 + 1] = brow[bx * 3 + 1];
            cc[x * 3 + 2] = brow[bx * 3 + 2];
        }
    }

    /* soft floor shadows */
    for (int k = 0; k < nblobs; k++) {
        Blob b = blobs[k];
        if (b.alpha <= 0.002f || b.rx < 1.0f) continue;
        float pad = (b.rx > b.ry ? b.rx : b.ry) * 1.6f + 2.0f;
        int x0 = (int)(b.cx - pad), x1 = (int)(b.cx + pad) + 1;
        int y0 = (int)(b.cy - pad), y1 = (int)(b.cy + pad) + 1;
        if (x0 < 0) x0 = 0; if (y0 < 0) y0 = 0;
        if (x1 > SW) x1 = SW; if (y1 > SH) y1 = SH;
        float c = cosf(b.angle), s = sinf(b.angle);
        float irx = 1.0f / b.rx, iry = 1.0f / b.ry;
        for (int y = y0; y < y1; y++) {
            float dy = (float)y + 0.5f - b.cy;
            float *cc = g_cbuf + (size_t)y * SW * 3;
            for (int x = x0; x < x1; x++) {
                float dx = (float)x + 0.5f - b.cx;
                float Xr = (c * dx + s * dy) * irx;
                float Yr = (-s * dx + c * dy) * iry;
                float r2 = Xr * Xr + Yr * Yr;
                float a = (expf(-r2 * 2.2f) - 0.02f) * b.alpha;
                if (a <= 0.0f) continue;
                int i = x * 3;
                cc[i]     = cc[i]     * (1.0f - a) + 0.16f * a;
                cc[i + 1] = cc[i + 1] * (1.0f - a) + 0.13f * a;
                cc[i + 2] = cc[i + 2] * (1.0f - a) + 0.20f * a;
            }
        }
    }

    /* triangles */
    for (int t = 0; t < ntris; t++) {
        const Tri *tr = tris + t;
        float x0 = tr->x0 * SS, y0 = tr->y0 * SS, z0 = tr->z0;
        float x1 = tr->x1 * SS, y1 = tr->y1 * SS, z1 = tr->z1;
        float x2 = tr->x2 * SS, y2 = tr->y2 * SS, z2 = tr->z2;
        if (z0 < 0.06f || z1 < 0.06f || z2 < 0.06f) continue;
        float denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2);
        if (fabsf(denom) < 1e-5f) continue;
        float invd = 1.0f / denom;
        int xmin = (int)floorf(fminf(x0, fminf(x1, x2)));
        int xmax = (int)ceilf(fmaxf(x0, fmaxf(x1, x2)));
        int ymin = (int)floorf(fminf(y0, fminf(y1, y2)));
        int ymax = (int)ceilf(fmaxf(y0, fmaxf(y1, y2)));
        if (xmin < 0) xmin = 0; if (ymin < 0) ymin = 0;
        if (xmax > SW) xmax = SW; if (ymax > SH) ymax = SH;
        if (xmin >= xmax || ymin >= ymax) continue;

        float a01 = (y1 - y2) * invd, b01 = (x2 - x1) * invd;
        float a12 = (y2 - y0) * invd, b12 = (x0 - x2) * invd;
        float c0 = a01 * x0 + b01 * y0;
        float c1 = a12 * x1 + b12 * y1;
        int transparent = tr->alpha < 0.995f;

        for (int y = ymin; y < ymax; y++) {
            float py = (float)y + 0.5f;
            float w0row = a01 * ((float)xmin + 0.5f - x2) + b01 * (py - y2);
            float w1row = a12 * ((float)xmin + 0.5f - x2) + b12 * (py - y2);
            float *cz = g_zbuf + (size_t)y * SW + xmin;
            float *cc = g_cbuf + ((size_t)y * SW + xmin) * 3;
            for (int x = xmin; x < xmax; x++, cz++, cc += 3) {
                float w0 = w0row, w1 = w1row;
                float w2 = 1.0f - w0 - w1;
                if (w0 >= 0.0f && w1 >= 0.0f && w2 >= 0.0f) {
                    float z = w0 * z0 + w1 * z1 + w2 * z2;
                    if (z < *cz) {
                        float r = w0 * tr->r0 + w1 * tr->r1 + w2 * tr->r2;
                        float g = w0 * tr->g0 + w1 * tr->g1 + w2 * tr->g2;
                        float b = w0 * tr->b0 + w1 * tr->b1 + w2 * tr->b2;
                        if (transparent) {
                            float a = tr->alpha;
                            cc[0] = cc[0] * (1.0f - a) + r * a;
                            cc[1] = cc[1] * (1.0f - a) + g * a;
                            cc[2] = cc[2] * (1.0f - a) + b * a;
                        } else {
                            *cz = z;
                            cc[0] = r; cc[1] = g; cc[2] = b;
                        }
                    }
                }
                w0row += a01; w1row += a12;
            }
        }
    }

    /* resolve 2x2 MSAA to output */
    for (int y = 0; y < H; y++) {
        uint8_t *o = out + (size_t)y * W * 3;
        for (int x = 0; x < W; x++) {
            float r = 0, g = 0, b = 0;
            for (int sy = 0; sy < SS; sy++) {
                const float *cc = g_cbuf + ((size_t)(y * SS + sy) * SW + x * SS) * 3;
                for (int sx = 0; sx < SS; sx++) {
                    r += cc[sx * 3 + 0];
                    g += cc[sx * 3 + 1];
                    b += cc[sx * 3 + 2];
                }
            }
            float inv = 1.0f / (SS * SS);
            int R = (int)(r * inv * 255.0f + 0.5f);
            int G = (int)(g * inv * 255.0f + 0.5f);
            int B = (int)(b * inv * 255.0f + 0.5f);
            o[x * 3 + 0] = R < 0 ? 0 : (R > 255 ? 255 : R);
            o[x * 3 + 1] = G < 0 ? 0 : (G > 255 ? 255 : G);
            o[x * 3 + 2] = B < 0 ? 0 : (B > 255 ? 255 : B);
        }
    }
}
