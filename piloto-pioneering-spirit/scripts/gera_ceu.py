"""Céu de fim de tarde com nuvens volumétricas: raymarching próprio (numba) -> panorama .hdr usado como mundo no EEVEE.
Custo zero por quadro no render. Sol no azimute 0 (+X). Uso: python3 gera_ceu.py <saida.hdr> [largura] [elev_sol_graus] [cobertura]"""
import sys, math, numpy as np
from numba import njit, prange
OUT = sys.argv[1]; W = int(sys.argv[2]) if len(sys.argv) > 2 else 2048
EL = math.radians(float(sys.argv[3]) if len(sys.argv) > 3 else 9.0); COV = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5
H = W // 2

@njit(fastmath=True, inline='always')
def h3(x, y, z):
    n = (x * 374761393 + y * 668265263 + z * 2147483647) & 0xffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffff
    return ((n ^ (n >> 16)) & 0xffff) / 65535.0

@njit(fastmath=True)
def vn(x, y, z):
    ix, iy, iz = math.floor(x), math.floor(y), math.floor(z)
    fx, fy, fz = x - ix, y - iy, z - iz
    ix, iy, iz = int(ix), int(iy), int(iz)
    u = fx * fx * (3 - 2 * fx); v = fy * fy * (3 - 2 * fy); w = fz * fz * (3 - 2 * fz)
    def_ = 0.0
    for a in range(2):
        for b in range(2):
            for c in range(2):
                def_ += (u if a else 1 - u) * (v if b else 1 - v) * (w if c else 1 - w) * h3(ix + a, iy + b, iz + c)
    return def_

Z0, Z1 = 1100.0, 3600.0
@njit(fastmath=True)
def dens(x, y, z, cov, octv):
    hh = (z - Z0) / (Z1 - Z0)
    if hh <= 0 or hh >= 1: return 0.0
    big = vn(x / 6100 + 7, y / 6100 + 3, 0.5) * 0.55 + vn(x / 2300, y / 2300, z / 2600) * 0.45
    prof = min(1.0, hh / 0.10) * (1 - hh) ** 0.55
    base = big * prof - (1 - cov) * 0.86
    if base < -0.2: return 0.0
    f, amp, s = 1 / 900.0, 0.5, 0.0
    tot = 0.0
    for i in range(octv):
        n = vn(x * f + 11 * i, y * f + 5 * i, z * f * 1.25 + 3 * i)
        s += amp * (1 - abs(2 * n - 1)); tot += amp; f *= 2.17; amp *= 0.52
    d = base + (s / tot - 0.60) * 0.62
    return max(0.0, min(1.0, d * 7.0))

@njit(fastmath=True, inline='always')
def hg(c, g): return (1 - g * g) / (4 * math.pi * (1 + g * g - 2 * g * c) ** 1.5)

@njit(parallel=True, fastmath=True)
def render(W, H, el, cov):
    img = np.zeros((H, W, 3), np.float32)
    sx, sy, sz = math.cos(el), 0.0, math.sin(el)
    sun = (9.0, 4.9, 2.35)
    for j in prange(H):
        th = (0.5 - (j + 0.5) / H) * math.pi
        for i in range(W):
            ph = ((i + 0.5) / W - 0.5) * 2 * math.pi
            dx, dy, dz = math.cos(th) * math.cos(ph), math.cos(th) * math.sin(ph), math.sin(th)
            c = dx * sx + dy * sy + dz * sz
            if dz < 0:   # hemisfério de baixo: mar escuro (só ilumina por baixo)
                img[j, i, 0], img[j, i, 1], img[j, i, 2] = 0.035, 0.055, 0.07
                if dz > -0.01:
                    t = 1 + dz / 0.01
                    img[j, i, 0] += t * 0.25; img[j, i, 1] += t * 0.2; img[j, i, 2] += t * 0.18
                continue
            a = max(0.0, c)
            hz = math.exp(-dz * 5.5); hz2 = math.exp(-dz * 16)
            warm = 0.25 + 0.75 * a ** 3
            r = 0.055 + 0.30 * hz * (0.45 + 0.9 * warm) + 0.55 * hz2 * warm
            g = 0.115 + 0.27 * hz * (0.55 + 0.5 * warm) + 0.26 * hz2 * warm
            b = 0.25 + 0.22 * hz * (1.0 - 0.45 * warm) + 0.05 * hz2
            r += 0.50 * a ** 40 + 0.22 * a ** 8; g += 0.27 * a ** 40 + 0.11 * a ** 8; b += 0.10 * a ** 40 + 0.035 * a ** 8
            r += 6 * a ** 1500; g += 4 * a ** 1500; b += 2.2 * a ** 1500
            # cirros altos
            if dz > 0.02:
                q = 8000 / dz; cx, cy = dx * q, dy * q
                s_ = 0.0; f = 1 / 9000; am = 0.55
                for o in range(5):
                    s_ += am * vn(cx * f * 0.45 + 3, cy * f * 1.9 + 9, o * 3.3); f *= 2.1; am *= 0.52
                ci = max(0.0, min(1.0, (s_ - 0.52) * 3.2)) * min(1.0, dz * 5) * 0.55
                r += ci * (0.55 + 0.7 * a ** 4 - r * 0.5); g += ci * (0.42 + 0.35 * a ** 4 - g * 0.5); b += ci * (0.42 + 0.12 * a ** 4 - b * 0.5)
            hr = 0.55 + 0.9 * a ** 4 ; hg_ = 0.44 + 0.38 * a ** 4; hb = 0.42 + 0.1 * a ** 4
            if dz > 0.018:
                # plano com curvatura leve
                t0, t1 = Z0 / (dz + 0.012), Z1 / (dz + 0.012)
                n = 90; st = min((t1 - t0) / n, 330.0)
                jit = h3(i, j, 7)
                T = 1.0; cr = cg = cb = 0.0
                ph1 = hg(c, 0.72) * 0.75 + hg(c, -0.25) * 0.45 + 0.06
                t = t0 + st * jit
                for k in range(n):
                    z = t * (dz + 0.012)
                    if z > Z1: break
                    d = dens(dx * t, dy * t, z, cov, 5)
                    if d > 0.003:
                        od = 0.0; ls = 130.0
                        lx, ly, lz = dx * t, dy * t, z
                        for m in range(5):
                            lx += sx * ls; ly += sy * ls; lz += sz * ls + 6
                            od += dens(lx, ly, lz, cov, 3) * ls; ls *= 1.55
                        ex = 0.0052
                        li = math.exp(-od * ex) + 0.32 * math.exp(-od * ex * 0.22)
                        li *= ph1 * 2.6
                        hh = (z - Z0) / (Z1 - Z0)
                        ar, ag, ab = 0.10 + 0.13 * hh, 0.115 + 0.16 * hh, 0.16 + 0.22 * hh
                        tr = math.exp(-d * st * 0.0065)
                        w = T * (1 - tr)
                        fog = math.exp(-t / 19000)
                        cr += w * ((sun[0] * li + ar) * fog + hr * (1 - fog)); cg += w * ((sun[1] * li + ag) * fog + hg_ * (1 - fog)); cb += w * ((sun[2] * li + ab) * fog + hb * (1 - fog))
                        T *= tr
                        if T < 0.02: break
                    t += st
                ed = min(1.0, (dz - 0.018) / 0.05)
                T = 1 - (1 - T) * ed
                r = r * T + cr * ed; g = g * T + cg * ed; b = b * T + cb * ed
            img[j, i, 0], img[j, i, 1], img[j, i, 2] = r, g, b
    return img

img = render(W, H, EL, COV)
np.save(OUT + '.npy', img[::4, ::4])
m = img.max(2); e = np.ceil(np.log2(np.maximum(m, 1e-9))); f = 256.0 / 2.0 ** e
rgbe = np.zeros((H, W, 4), np.uint8); rgbe[..., :3] = np.clip(img * f[..., None], 0, 255); rgbe[..., 3] = e + 128
with open(OUT, 'wb') as fh:
    fh.write(b'#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y %d +X %d\n' % (H, W)); fh.write(rgbe.tobytes())
from PIL import Image
v = img[:H // 2 + H // 20]; v = v * 1.1; v = v / (1 + v * 0.55); Image.fromarray((np.clip(v, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)).resize((2048, int(2048 * v.shape[0] / W))).save(OUT + '.jpg')
print('ceu ok', img.max(), img.mean())
