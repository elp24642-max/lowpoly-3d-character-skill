# Перекраска модели в стиль PS1. Запускает style.py, отдельно вызывать не нужно.
import bpy, sys, os, hashlib, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.stdout.reconfigure(encoding='utf8'); out, SZ = sys.argv[-2], int(sys.argv[-1]); S = bpy.context.scene; say = lambda *a: print('>', *a); NC = 48 if SZ >= 256 else 32
for o in bpy.data.objects:
    if o.type == 'ARMATURE': o.data.pose_position = 'REST'
bpy.context.view_layer.update()
OB = sorted((o for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render and o.data.uv_layers and o.data.materials), key=lambda o: o.name)
tex = [n for m in {m for o in OB for m in o.data.materials if m and m.use_nodes} for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image]; ims = {n.image for n in tex}
if len(ims) != 1: say('ОШИБКА на персонажа нужна одна общая текстура, а их', len(ims)); sys.exit()
im0 = ims.pop(); TW, TH = im0.size; P0 = np.empty(TW * TH * 4, np.float32); im0.pixels.foreach_get(P0); P0 = (P0.reshape(TH, TW, 4)[..., :3] * 255 + .5).astype(np.uint8)
# ---------- грани: место на теле, старая развёртка, направление
F = []                                                                                     # объект, номер грани, точки на теле, развёртка, вершины
for oi, o in enumerate(OB):
    me, M = o.data, np.array(o.matrix_world); V = np.array([v.co for v in me.vertices]) @ M[:3, :3].T + M[:3, 3]; U = np.array([l.uv for l in me.uv_layers.active.data])
    for p in me.polygons: F.append((oi, p.index, V[list(p.vertices)], U[list(p.loop_indices)], tuple(p.vertices)))
def nrm(P): n = sum((np.cross(P[a] - P[0], P[a + 1] - P[0]) for a in range(1, len(P) - 1)), np.zeros(3)); return n
def ar2(U): return abs(sum((U[a][0] - U[0][0]) * (U[a + 1][1] - U[0][1]) - (U[a + 1][0] - U[0][0]) * (U[a][1] - U[0][1]) for a in range(1, len(U) - 1))) / 2
N = np.array([nrm(f[2]) for f in F]); AR = np.linalg.norm(N, axis=1) / 2; N /= np.linalg.norm(N, axis=1)[:, None] + 1e-12; DN = np.array([(ar2(f[3]) * TW * TH / max(a, 1e-9)) ** .5 for f, a in zip(F, AR)]); med = np.sort(DN)[np.searchsorted(np.cumsum(AR[np.argsort(DN)]), AR.sum() / 2)]
par = list(range(len(F)))
def root(i):
    while par[i] != i: par[i] = par[par[i]]; i = par[i]
    return i
own = DN < med * .28; HEAD = np.array([OB[f[0]].name.startswith('head') for f in F])      # own: грань брала цвет из крошечного кусочка, ей нужна своя развёртка
E = {}
for i, f in enumerate(F):
    n = len(f[4])
    for a in range(n): E.setdefault((f[0],) + tuple(sorted((f[4][a], f[4][(a + 1) % n]))), []).append((i, a))
for L in E.values():
    for (i, a), (j, b) in zip(L, L[1:]):
        if own[i] or own[j]: continue
        U, W = F[i][3], F[j][3]; n, m = len(U), len(W); s = F[i][4][a] == F[j][4][b]; e = (W[b], W[(b + 1) % m]) if s else (W[(b + 1) % m], W[b])
        if abs(U[a] - e[0]).max() < 2e-4 and abs(U[(a + 1) % n] - e[1]).max() < 2e-4: par[root(j)] = root(i)
def raster(tri, w, h, grow=0.):
    """Точки внутри треугольника (в пикселях) и их доли от вершин"""
    e = np.array([tri[1] - tri[0], tri[2] - tri[0]]).T; d = np.linalg.det(e)
    if abs(d) < 1e-7: return None
    lo, hi = np.maximum(np.floor(tri.min(0) - 1 - grow), 0).astype(int), np.minimum(np.ceil(tri.max(0) + 1 + grow), (w, h)).astype(int)
    if (lo >= hi).any(): return None
    X, Y = np.meshgrid(np.arange(lo[0], hi[0]), np.arange(lo[1], hi[1])); X, Y = X.ravel(), Y.ravel(); ei = np.linalg.inv(e); u = (ei @ (np.stack((X + .5, Y + .5)) - tri[0][:, None])).T; b = np.column_stack((1 - u.sum(1), u)); hgt = abs(d) / np.array([np.linalg.norm(tri[2] - tri[1]), np.linalg.norm(tri[2] - tri[0]), np.linalg.norm(tri[1] - tri[0])]); dist = (np.maximum(-b, 0) * hgt).max(1); k = dist <= grow + 1e-9; return X[k], Y[k], b[k], dist[k], ei
# куски, лежащие на старой картинке друг на друге (левая и правая рука), остаются общими
G = 512; own_px = {}
for i in np.where(~own)[0]:
    U = F[i][3] * G
    for a in range(1, len(U) - 1):
        r = raster(U[[0, a, a + 1]], G, G)
        if r: own_px.setdefault(root(i), set()).update((r[1] * G + r[0]).tolist())
first = {}
for i, s in sorted(own_px.items(), key=lambda t: -len(t[1])):
    c = {}
    for p in s:
        if p in first: j = root(first[p]); c[j] = c.get(j, 0) + 1
    for j, k in c.items():
        if k > .25 * len(s): par[root(i)] = root(j)
    for p in s: first.setdefault(p, i)
# мелочь без своей развёртки: соседние грани в одну сторону складываются в кусок, правая сторона берёт кусок левой
key = lambda i, s: (round(float(F[i][2][:, 0].mean() * s), 3), round(float(F[i][2][:, 1].mean()), 3), round(float(F[i][2][:, 2].mean()), 3)); mir = {key(i, 1): i for i in np.where(own)[0]}; TW2 = {}
for i in np.where(own)[0]:
    j = mir.get(key(i, -1))
    if j is not None and j != i and len(F[i][4]) == len(F[j][4]) and F[i][2][:, 0].mean() < -1e-4: TW2[i] = j
adj = {}
for L in E.values():
    for (i, _) in L: adj.setdefault(i, set()).update(j for j, _ in L if j != i)
free = [i for i in np.where(own)[0] if i not in TW2]; seen = set(); OWN = []
for i in sorted(free, key=lambda i: -AR[i]):
    if i in seen: continue
    q, g = [i], [i]; seen.add(i)
    while q:
        for j in adj.get(q.pop(), ()):
            if j not in seen and own[j] and j not in TW2 and N[j] @ N[i] > .8: seen.add(j); q.append(j); g.append(j)
    OWN.append(g)
# ---------- куски: грани и их точки в метрах
CH = []; R_ = {}
for i in np.where(~own)[0]: R_.setdefault(root(i), []).append(i)
for g in R_.values():
    d = np.average(DN[g], weights=AR[g] + 1e-9); CH.append(dict(f=g, uv=[F[i][3] * (TW, TH) / d for i in g], w=1.))
for g in OWN:
    n = N[g[0]]; u = np.cross((0, 0, 1), n); u = u / np.linalg.norm(u) if np.linalg.norm(u) > .2 else np.array((1., 0, 0)); v = np.cross(n, u); CH.append(dict(f=list(g), uv=[np.column_stack((F[i][2] @ u, F[i][2] @ v)) for i in g], w=.8))
for i, j in TW2.items():
    c = next(c for c in CH if j in c['f']); w = c['uv'][c['f'].index(j)]; m = F[i][2] * (-1, 1, 1); c['f'].append(i); c['uv'].append(np.array([w[np.linalg.norm(F[j][2] - p, axis=1).argmin()] for p in m]))
face = None; best = 0
for c in CH:                                                                             # лицо: кусок головы, который смотрит вперёд много разных цветов и есть тёмные глаза
    c['lo'] = np.min([u.min(0) for u in c['uv']], 0); c['hi'] = np.max([u.max(0) for u in c['uv']], 0); g = c['f']
    if HEAD[g].mean() > .5 and np.average(N[g][:, 1], weights=AR[g] + 1e-9) < -.45:
        U = np.concatenate([F[i][3] for i in g]); a, b = U.min(0), U.max(0); q = P0[int(a[1] * TH):int(b[1] * TH) + 1:3, int(a[0] * TW):int(b[0] * TW) + 1:3].reshape(-1, 3) >> 4; k = AR[g].sum() ** .5 * len({tuple(x) for x in q}) * ((q @ (.299, .587, .114) < 4.5).mean() + .002)
        if k > best: best, face = k, c
if face: face['w'] = 1.75
def pack(s):
    fr = [(0, 0, SZ, SZ)]; pos = {}; wh = [tuple(int(np.ceil(x)) + 2 for x in np.maximum((c['hi'] - c['lo']) * s * c['w'], 1)) for c in CH]
    if sum(a * b for a, b in wh) > SZ * SZ: return None
    for n in sorted(range(len(CH)), key=lambda n: (-max(wh[n]), -min(wh[n]))):
        w, h = wh[n]; ok = [(min(r[2] - w, r[3] - h), r[1], r[0]) for r in fr if r[2] >= w and r[3] >= h]
        if not ok: return None
        _, y, x = min(ok); pos[n] = (x, y); new = []
        for a, b, c, d in fr:
            if x >= a + c or x + w <= a or y >= b + d or y + h <= b: new.append((a, b, c, d)); continue
            if x > a: new.append((a, b, x - a, d))
            if x + w < a + c: new.append((x + w, b, a + c - x - w, d))
            if y > b: new.append((a, b, c, y - b))
            if y + h < b + d: new.append((a, y + h, c, b + d - y - h))
        new = sorted(set(new), key=lambda r: -r[2] * r[3]); fr = []
        for r in new:
            if not any(q[0] <= r[0] and q[1] <= r[1] and q[0] + q[2] >= r[0] + r[2] and q[1] + q[3] >= r[1] + r[3] for q in fr): fr.append(r)
    return pos
lo, hi = 1., 4000.
for _ in range(13):
    m = (lo * hi) ** .5; p = pack(m); lo, hi = (m, hi) if p else (lo, m)
s_ = lo; pos = pack(s_)
if pos is None: say('ОШИБКА не помещается на', SZ); sys.exit()
NEW = {}                                                                                 # грань -> новые точки в пикселях, низ картинки внизу
for n, c in enumerate(CH):
    for i, u in zip(c['f'], c['uv']): NEW[i] = (u - c['lo']) * s_ * c['w'] + np.array(pos[n]) + 1
# ---------- что лежит под каждым пикселем
own_id = np.full((SZ, SZ), -1); near = np.full((SZ, SZ), 9.); SS = 4; SUB = np.zeros((SZ, SZ, SS * SS, 3), np.uint8); PX = []
clip = lambda b: np.maximum(b, 0) / np.maximum(b, 0).sum(1, keepdims=True)
for n, c in enumerate(CH):
    for i in c['f']:
        T = NEW[i]
        for a in range(1, len(T) - 1):
            I = [0, a, a + 1]; r = raster(T[I], SZ, SZ, 1.2)
            if not r: continue
            X, Y, b, ds, ei = r; b = clip(b); PX.append((X, Y, b @ F[i][2][I], np.repeat(N[i][None], len(X), 0), ds, np.full(len(X), n))); k = ds < near[Y, X] - 1e-9; X, Y = X[k], Y[k]; near[Y, X] = ds[k]; own_id[Y, X] = n; U = F[i][3][I] * (TW, TH)
            for m in range(SS * SS): u = (ei @ (np.stack((X + (m % SS + .5) / SS, Y + (m // SS + .5) / SS)) - T[0][:, None])).T; q = clip(np.column_stack((1 - u.sum(1), u))) @ U; SUB[Y, X, m] = P0[np.clip(q[:, 1].astype(int), 0, TH - 1), np.clip(q[:, 0].astype(int), 0, TW - 1)]
on = own_id >= 0
# ---------- свет сверху и тени в щелях
VV, FF = [], []
for f in F: k = len(VV); VV += [Vector(p) for p in f[2]]; FF.append(tuple(range(k, k + len(f[2]))))
T = BVHTree.FromPolygons(VV, FF); RY = np.random.default_rng(1).normal(size=(20, 3)); RY /= np.linalg.norm(RY, axis=1)[:, None]; LT = np.array((0, -.55, .84)); LT /= np.linalg.norm(LT)
hgt = max(v.z for v in VV) - min(v.z for v in VV); DD = hgt * .09; VN = {}
for f, n, a in zip(F, N, AR):
    for v, p in zip(f[4], f[2]): VN[f[0], v] = VN.get((f[0], v), 0) + n * a
SH, AO, WG, ZP = (np.zeros((SZ, SZ)) for _ in range(4)); PP = np.zeros((SZ, SZ, 3)); bay_ = np.zeros((SZ, SZ), int)
for X, Y, P, NN, ds, cn in PX:
    k = (own_id[Y, X] == cn) & (ds <= np.maximum(near[Y, X], .35)) & (bay_[Y, X] < 2)
    for x, y, p, n in zip(X[k], Y[k], P[k], NN[k]):
        o = Vector(p + n * hgt * .0012); s = w = 0
        for r in RY:
            c = r @ n; d = r if c > 0 else -r; c = abs(c); h = T.ray_cast(o, Vector(d), DD); w += c; s += c * (1 if h[0] is None else (h[3] / DD) ** .8)
        SH[y, x] += .5 + .5 * (n @ LT); AO[y, x] += s / w; WG[y, x] += 1; PP[y, x] += p * ((1 if p[0] >= 0 else -1), 1, 1); bay_[y, x] += 1
W1 = np.maximum(WG, 1); SH /= W1; AO /= W1; PP /= W1[..., None]
def soft(A, k=2):                                                                        # грани внутри куска переходят мягче
    for _ in range(k):
        t, w = A.copy(), np.ones_like(A)
        for d in ((0, 1), (0, -1), (1, 0), (-1, 0)): q = np.roll(own_id, d, (0, 1)) == own_id; t += np.where(q, np.roll(A, d, (0, 1)), 0); w += q
        A = t / w
    return A
SH = soft(SH, 1); AO = soft(AO); lit = SH * (.45 + .55 * AO)
# ---------- краски: самые частые цвета старой текстуры, у каждой пять ступеней от тени к свету
sub = SUB[on].reshape(-1, 3); q = (sub >> 2).astype(int); code = q[:, 0] << 12 | q[:, 1] << 6 | q[:, 2]; vals, inv, cnt = np.unique(code, return_inverse=True, return_counts=True); BASE = []
for v in np.argsort(-cnt):
    if cnt[v] < .0004 * len(sub) or len(BASE) >= 26: break
    c = sub[np.where(inv == v)[0][0]].astype(float)
    if all(np.abs(c - b).sum() > 40 for b in BASE): BASE.append(c)
BASE = np.array(BASE); lum = BASE @ (.299, .587, .114) / 255; vals_c = np.stack((vals >> 12, vals >> 6 & 63, vals & 63), 1) * 4. + 2; near_b = np.abs(vals_c[:, None] - BASE[None]).sum(-1).argmin(1); lab = np.zeros((SZ, SZ, SS * SS), int); lab[on] = near_b[inv].reshape(-1, SS * SS)
share = np.bincount(near_b[inv], minlength=len(BASE)) / len(sub); w = 1 + 1.3 * ((lum < .25) & (share < .08)) + .2 * (share < .02); isf = on & (own_id == next((n for n, c in enumerate(CH) if c is face), -2)); VT = np.stack([(lab == i).mean(-1) * np.where(isf, 1 + (w[i] - 1) * .4, w[i]) for i in range(len(BASE))], -1); C = VT.argmax(-1); YY, XX = np.mgrid[:SZ, :SZ]; B4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 + 1 / 32; bay = B4[YY % 4, XX % 4]
mean = SUB.astype(float).mean(2); calm = SUB.astype(float).std(2).sum(-1) < 14; dd = np.linalg.norm(mean[:, :, None] - BASE, axis=-1); two = np.argsort(dd, -1)[..., :2]; b1, b2 = BASE[two[..., 0]], BASE[two[..., 1]]; ab = b2 - b1; t = ((mean - b1) * ab).sum(-1) / np.maximum((ab ** 2).sum(-1), 1); off = np.linalg.norm(mean - b1 - t[..., None] * ab, axis=-1); GR = on & ~isf & calm & (np.linalg.norm(mean - b1, axis=-1) > 9) & (off < 16) & (np.abs(ab).sum(-1) < 170); C = np.where(GR, np.where(t > bay, two[..., 1], two[..., 0]), C)   # плавный переход цвета: точками
C[~on] = -1                                                                              # тонким тёмным линиям запас, чтобы не рвались
for lim in (5, 7):                                                                       # обрывки линий и одиночные точки убрать: на маленькой картинке это грязь
    seen_ = ~on | GR
    for y0, x0 in zip(*np.where(on)):
        if seen_[y0, x0]: continue
        c, q, g = C[y0, x0], [(y0, x0)], [(y0, x0)]; seen_[y0, x0] = True
        while q:
            y, x = q.pop()
            for d in range(9):
                a, b = y + d // 3 - 1, x + d % 3 - 1
                if 0 <= a < SZ and 0 <= b < SZ and not seen_[a, b] and C[a, b] == c and own_id[a, b] == own_id[y, x]: seen_[a, b] = True; q.append((a, b)); g.append((a, b))
        if len(g) < (2 if isf[y0, x0] else lim):
            for y, x in g:
                t = [C[a, b] for a, b in ((y, x + 1), (y, x - 1), (y + 1, x), (y - 1, x)) if 0 <= a < SZ and 0 <= b < SZ and own_id[a, b] == own_id[y, x] and C[a, b] != c]
                if t: C[y, x] = max(set(t), key=t.count)
C[~on] = 0
def ramp(c):
    c = np.array(c, float); L = c @ (.299, .587, .114) / 255; sat = (c.max() - c.min()) / max(c.max(), 1); cool = sat < .12; a, b = ((.52, .50, .60), (.76, .75, .82)) if cool else ((.50, .38, .40), (.78, .68, .64)); up = np.array((240, 242, 252) if cool else (255, 248, 200)); k = np.clip((L - .4) * .5, 0, .18); g = lambda f, e, j: np.minimum(c * min(f, 255 / max(c.max(), 1)) + e * (L < .8), 255) * (1 - k * j) + up * k * j; return np.array([c * a, c * b, c, g(1.16, 5, 1), g(1.32, 12, 2)])
RM = np.array([ramp(c) for c in BASE]); med_ = np.median(lit[on]); sd = max(np.percentile(lit[on], 90) - np.percentile(lit[on], 10), .05); v = 2 + (lit - med_) / sd * 2.3 - .9 * (AO < .5)
rng = np.random.default_rng(7); v += .07 * rng.normal(size=v.shape); hd = np.array([HEAD[c['f']].mean() > .5 for c in CH] + [False])[own_id]; tl = np.array([np.mean([OB[F[i][0]].name.startswith('tail') for i in c['f']]) > .5 for c in CH] + [False])[own_id]
if (hd & ~isf).any():                                                                     # волосы и хвост: пряди сверху вниз
    hb = np.bincount(C[hd & ~isf & on], minlength=len(BASE)).argmax(); g = np.random.default_rng(3).normal(size=(97, 97)); an = np.arctan2(PP[..., 0], -PP[..., 1] + np.median(PP[hd & on][:, 1])); u1 = np.floor(an * 34).astype(int); z1 = np.floor(PP[..., 2] / hgt * 26).astype(int); st = .55 * g[u1 % 97, z1 % 97] + .45 * g[(u1 // 2) % 97, (z1 // 2 + 40) % 97]; v = np.where((hd | tl) & (C == hb), v + .42 * st, v)
thin = (lum < .25) & (share < .08); v = np.where(thin[C], 2, v); v = np.where((lum[C] > .9), np.where(AO < .45, 1, 2), v); fl = np.zeros_like(on)
if isf.any(): sk = np.bincount(C[isf], minlength=len(BASE)).argmax(); fl = isf | (C == sk); v = np.where(isf, np.where((C == sk) & (lit < np.percentile(lit[isf], 14)), 1, 2), v)   # лицо ровное: точки на коже похожи на щетину
v = np.clip(v, 0, 4); fr = np.clip((v % 1 - .5) * 2.4 + .5, 0, 1); i = np.clip(np.floor(v) + (fr > np.where(fl, .5, bay)), 0, 4).astype(int); im = RM[C, i]; im = np.clip(im, 0, 255).astype(int); im = (im >> 3 << 3) | (im >> 5)
# ---------- лишние цвета сливаются с соседними
cols, inv, cnt = np.unique(im[on], axis=0, return_inverse=True, return_counts=True); inv = inv.ravel(); mp = np.arange(len(cols)); alive = list(range(len(cols))); cnt = cnt.astype(float); D = np.abs(cols[:, None] - cols[None]).sum(-1).astype(float)
while len(alive) > NC:
    A_ = np.array(alive); m = D[np.ix_(A_, A_)] + np.eye(len(A_)) * 1e9; m = m * np.minimum(cnt[A_][:, None], cnt[A_][None]) ** .25; a, b = np.unravel_index(m.argmin(), m.shape); a, b = A_[a], A_[b]; a, b = (a, b) if cnt[a] >= cnt[b] else (b, a); mp[mp == b] = a; cnt[a] += cnt[b]; alive.remove(b)
im[on] = cols[mp[inv]]
# ---------- правки руками
RGBA = np.dstack((im, np.full((SZ, SZ), 255))); fill = on.copy(); H = hashlib.md5(np.concatenate([np.round(NEW[i], 1).ravel() for i in sorted(NEW)]).tobytes()).hexdigest()[:10]; fx, hf = out + '-правки.png', out + '-развёртка.txt'; oldh = open(hf, encoding='utf8').read().strip() if os.path.exists(hf) else H
if os.path.exists(fx):
    g = bpy.data.images.load(fx); q = np.array(g.pixels[:]).reshape(g.size[1], g.size[0], 4); bpy.data.images.remove(g) if False else None
    if q.shape[:2] != (SZ, SZ): say('ОШИБКА правки не того размера, не наложены:', q.shape[1], 'x', q.shape[0])
    elif oldh != H: say('ОШИБКА развёртка изменилась, старые правки легли бы мимо и не наложены: перерисовать', os.path.basename(fx))
    else: k = q[..., 3] > .5; RGBA[k, :3] = (q[k][:, :3] * 255 + .5).astype(int); fill |= k; say('правки наложены, пикселей', int(k.sum()))
    bpy.data.images.remove(g)
if not os.path.exists(fx) or oldh == H: open(hf, 'w', encoding='utf8').write(H)
for _ in range(3):                                                                       # пустоту вокруг кусков заполнить соседями
    for d in ((0, 1), (0, -1), (1, 0), (-1, 0)): q = np.roll(fill, d, (0, 1)) & ~fill; RGBA[q] = np.roll(RGBA, d, (0, 1))[q]; fill |= q
u, n = np.unique(im[on], axis=0, return_counts=True); RGBA[~fill, :3] = u[n.argmax()]
# ---------- запись
g = bpy.data.images.new(os.path.basename(out) + '.png', SZ, SZ, alpha=False); g.pixels.foreach_set((RGBA / 255.).astype(np.float32).ravel()); g.filepath_raw = out + '.png'; g.file_format = 'PNG'; g.save(); g.pack(); g.filepath_raw = '//' + os.path.basename(out) + '.png'
for n in tex: n.image = g; n.interpolation = 'Closest'
bpy.data.images.remove(im0)
for (oi, pi, *_), i in zip(F, range(len(F))):
    me = OB[oi].data
    for l, (x, y) in zip(me.polygons[pi].loop_indices, NEW[i]): me.uv_layers.active.data[l].uv = (x / SZ, y / SZ)
for o in bpy.data.objects:
    if o.type == 'ARMATURE': o.data.pose_position = 'POSE'
S['стиль'] = 'пс1'; bpy.context.preferences.filepaths.save_version = 0; bpy.ops.wm.save_as_mainfile(filepath=out + '.blend')
say('текстура', SZ, 'цветов', len(np.unique(RGBA[..., :3].reshape(-1, 3), axis=0)), 'кусков', len(CH), 'занято %.0f%%' % (100 * on.mean()), 'пикселей на метр %.0f' % s_, 'лицо найдено' if face else 'СМОТРИ лицо не найдено, проверить голову'); say('готово', out + '.blend')
