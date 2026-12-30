"""Сверка с листом персонажа. Лист лежит рядом, модель слева направо сравнивается по частям.
1) До начала работы, разобрать лист на крупные куски с координатами:
   python against_sheet.py лист.png папка перед=0,432 бок=435,975
2) Перед каждым показом, сравнить модель с листом:
   python against_sheet.py лист.png папка перед=0,432 бок=435,975 модель=персонаж.blend [смотрит=влево] [сбоку_без=arm,fist] [без=sword]
перед= и бок= это границы видов на листе по x (можно только один вид, можно зад=). смотрит= куда повёрнут персонаж на виде сбоку.
сбоку_без= какие части не рисовать на виде сбоку, если на листе их там нет (рука закрыла бы туловище).
без= какие части не рисовать вообще: например оружие, если на листе его нет. Остальные вещи сверяются вместе с телом.
Строки КУСОК и against_0_*.png: где модель торчит за контур листа (красное) или на листе есть то, чего нет у модели (синее).
Картинки against_N_*.png: слева лист, посередине модель, справа модель с линиями листа (красным). Файл персонажа и лист не меняются."""
import sys, os, math, json, re
sys.stdout.reconfigure(encoding='utf8'); sys.stderr.reconfigure(encoding='utf8')
try: import bpy
except ImportError: bpy = None
YAW = {'перед': 0, 'бок': 90, 'зад': 180}
if bpy:                                             # ---------- внутри Blender: виды целиком, рамки частей, стыки под углом
    from mathutils import Vector
    out, side, views, hide, drop = sys.argv[sys.argv.index('--') + 1:][:5]; S = bpy.context.scene; O = bpy.data.objects
    for o in O:
        if o.type == 'ARMATURE': o.data.pose_position = 'REST'
    bpy.context.view_layer.update(); PART = {n: [n] if n in O else [n + '_L', n + '_R'] for n in ('head', 'neck', 'waist', 'arm', 'fist', 'skirt', 'pants', 'leg', 'foot', 'tail')}; DROP = drop.split(',')
    for o in O:                                     # оружие и другие отдельные вещи тоже сверяются
        q = o.name[:-2] if o.name[-2:] in ('_L', '_R') else o.name
        if o.type == 'MESH' and not o.hide_render and not any(o.name in L for L in PART.values()): PART.setdefault(re.sub(r'[\\/:*?"<>|]', '_', q), []).append(o.name)
    PART = {p: L for p, L in PART.items() if p not in DROP}; ME = [n for N in PART.values() for n in N if n in O]
    def pts(n): e = O[n].evaluated_get(bpy.context.evaluated_depsgraph_get()); return [e.matrix_world @ v.co for v in e.data.vertices]
    V = {n: pts(n) for n in ME}; A = [v for q in V.values() for v in q]; lo, hi = [Vector([f(v[i] for v in A) for i in range(3)]) for f in (min, max)]; C = (lo + hi) / 2; SC = max(hi - lo) * 1.04
    for o in O: o.hide_render = o.name not in ME and o.type in ('MESH', 'CURVE', 'FONT', 'EMPTY', 'GPENCIL')
    S.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in {i.identifier for i in S.render.bl_rna.properties['engine'].enum_items} else 'BLENDER_EEVEE_NEXT'
    S.view_settings.view_transform = 'Standard'; S.render.film_transparent = True; S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGBA'
    cam = bpy.data.cameras.new('сверка'); cam.type = 'ORTHO'; co = O.new('сверка', cam); S.collection.objects.link(co); S.camera = co; R = {}
    def shot(name, c, sc, yaw, size, pit=0):
        y, p = math.radians(yaw), math.radians(pit); q = Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p))); co.location = c + q * 8; co.rotation_euler = (-q).to_track_quat('-Z', 'Y').to_euler(); cam.ortho_scale = sc; S.render.resolution_x = S.render.resolution_y = size; S.render.filepath = f'{out}/{name}.png'; bpy.ops.render.render(write_still=True)
    for v in views.split(','):
        yaw = YAW[v] if v != 'бок' or side == 'влево' else 270; N = 1800; HID = [n for p in hide.split(',') for n in PART.get(p, []) if v == 'бок' and n in O]
        for n in HID: O[n].hide_render = True
        shot('full_' + v, C, SC, yaw, N)
        for n in HID: O[n].hide_render = False
        y = math.radians(yaw); r = Vector((math.cos(y), math.sin(y), 0)); px = lambda q: ((q - C).dot(r) / SC * N + N / 2, N / 2 - (q.z - C.z) / SC * N); B = {}
        for p, L in PART.items():
            q = [px(w) for n in L if n in V and n not in HID for w in V[n]]
            if q: B[p] = [min(a for a, _ in q), min(b for _, b in q), max(a for a, _ in q), max(b for _, b in q)]
        R[v] = B
    for p, L in PART.items():
        q = [w for n in ([L[0]] if p in ('arm', 'fist') else L) if n in V for w in V[n]]
        if q and p != 'neck':
            a, b = [Vector([f(w[i] for w in q) for i in range(3)]) for f in (min, max)]
            for i, yaw in enumerate((20, 50, 75, 135, 225, 310)): shot(f'edge_{p}_{i}', (a + b) / 2, (b - a).length * .95, yaw, 460, 8)
    json.dump(R, open(out + '/boxes.json', 'w', encoding='utf8')); sys.exit()
import subprocess, tempfile, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from verify import find_blender
sheet, out = sys.argv[1:3]; K = dict(a.split('=', 1) for a in sys.argv[3:]); os.makedirs(out, exist_ok=True); VW = {v: [int(x) for x in K[v].split(',')] for v in YAW if v in K}; I = Image.open(sheet).convert('RGB')
if not VW: sys.exit('Нужны границы видов на листе, например перед=0,432 бок=435,975')
def font(s):
    for f in ('arial.ttf', 'DejaVuSans.ttf'):
        try: return ImageFont.truetype(f, s)
        except OSError: pass
    return ImageFont.load_default()
def mask(im):                                        # фон: всё, что соединено с краем листа
    J = Image.new('RGB', (im.width + 2, im.height + 2), im.getpixel((0, 0))); J.paste(im, (1, 1)); ImageDraw.floodfill(J, (0, 0), (1, 254, 3), thresh=45); return ~(np.array(J)[1:-1, 1:-1] == (1, 254, 3)).all(2)
FG = mask(I); a_ = np.array(I)
def body(v):                                         # самый большой кусок в границах вида и всё, что рядом
    x0, x1 = VW[v]; m = FG[:, x0:x1]; r, c = np.where(m.sum(1) > 1)[0], np.where(m.sum(0) > 1)[0]; return x0 + c[0], r[0], x0 + c[-1] + 1, r[-1] + 1
if 'модель' not in K:                                # ---------- разбор листа
    for v in VW:
        x0, y0, x1, y1 = body(v); w = (x1 - x0) / 3; n = max(3, round((y1 - y0) / w)); h = (y1 - y0) / n
        for k in range(n):
            y = y0 + k * h; Z = max(1, round(1500 / (x1 - x0 + 20))); q = I.crop((x0 - 10, int(y - h * .12), x1 + 10, int(y + h * 1.12))); q = q.resize((q.width * Z, q.height * Z), Image.LANCZOS); d = ImageDraw.Draw(q)
            for x in range((x0 // 50) * 50, x1, 50): X = (x - x0 + 10) * Z; d.line((X, 0, X, 12), fill=(255, 0, 0), width=2); d.text((X + 3, 0), str(x), fill=(255, 0, 0), font=font(18))
            for yy in range((y0 // 50) * 50, y1, 50): Y = (yy - int(y - h * .12)) * Z; d.line((0, Y, 12, Y), fill=(255, 0, 0), width=2); d.text((15, Y - 10), str(yy), fill=(255, 0, 0), font=font(18))
            q.save(f'{out}/part_{v}_{k + 1}.png'); print('ОТКРОЙ', f'{out}/part_{v}_{k + 1}.png')
    print('Выпиши по каждому куску ВСЁ, что видно (references/texture.md, «Опись листа»), и только потом начинай модель.'); sys.exit()
T = tempfile.mkdtemp(); r = subprocess.run([find_blender(), '-b', os.path.abspath(K['модель']), '-P', os.path.abspath(__file__), '--', T, K.get('смотрит', 'влево'), ','.join(VW), K.get('сбоку_без', '-'), K.get('без', '-')], capture_output=True, text=True, encoding='utf8', errors='replace')
if not os.path.exists(T + '/boxes.json'): sys.exit('Не вышло снять модель:\n' + (r.stdout + r.stderr)[-2500:])
BX = json.load(open(T + '/boxes.json', encoding='utf8')); NAME = dict(face='лицо', head='голова и волосы', neck='шея', waist='туловище', arm='руки', fist='кисти', skirt='юбка', pants='штаны', leg='ноги', foot='ступни', tail='хвост'); ALL = {}; bad = 0
line = lambda g: (lambda G: (np.minimum.reduce([np.roll(G, s, a) for s, a in ((3, 0), (-3, 0), (3, 1), (-3, 1))]) < 0) | (np.maximum.reduce([np.roll(G, s, a) for s, a in ((2, 0), (-2, 0), (2, 1), (-2, 1))]) - G > 26))(np.asarray(g.convert('L'), 'int16'))
def chunks(v, m, LM, B, top, bot):                    # куски, которыми силуэты не совпали: тонкую кайму убрать, остальное назвать
    global bad
    H = bot - top; pic = np.full(m.shape + (3,), 255, 'uint8'); pic[m & LM] = (190, 190, 190); found = []
    for D, word, col in ((m & ~LM, 'торчит, на листе пусто', (225, 60, 50)), (LM & ~m, 'есть на листе, у модели нет', (50, 90, 225))):
        pic[D] = col; q = Image.fromarray((D * 255).astype('uint8')).filter(ImageFilter.MinFilter(13)).filter(ImageFilter.MaxFilter(13)); d = np.array(q)[::4, ::4] > 127; seen = ~d
        for y, x in zip(*np.where(d)):
            if seen[y, x]: continue
            seen[y, x] = True; st = [(y, x)]; pts = []
            while st:
                a, b = st.pop(); pts.append((a, b))
                for e, f in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                    if 0 <= e < d.shape[0] and 0 <= f < d.shape[1] and not seen[e, f]: seen[e, f] = True; st.append((e, f))
            if len(pts) * 16 < (.012 * H) ** 2 * 1.5: continue
            Y, X = np.array(pts).T * 4; cx, cy = X.mean(), Y.mean(); near = min((p for p in B), key=lambda p: (max(B[p][0] - cx, cx - B[p][2], 0) + max(B[p][1] - cy, cy - B[p][3], 0), (B[p][2] - B[p][0]) * (B[p][3] - B[p][1]))); found.append((len(pts), word, near, X.min(), Y.min(), X.max(), Y.max()))
    im = Image.fromarray(pic); dr = ImageDraw.Draw(im); found.sort(reverse=True)
    for i, (n, word, p, a, b, c, d) in enumerate(found[:12]):
        bad += 1; dr.rectangle((a - 12, b - 12, c + 12, d + 12), outline=(20, 20, 20), width=3); dr.text((a - 8, max(b - 44, 0)), str(i + 1), fill=(20, 20, 20), font=font(30)); print(f'КУСОК  | {v} {i + 1} | около «{NAME.get(p, p)}», {100 * (bot - (b + d) / 2) / H:.0f}% роста от пола, {100 * (c - a) / H:.0f}x{100 * (d - b) / H:.0f}% роста | {word}')
    if len(found) > 12: print(f'КУСОК  | {v} | и ещё {len(found) - 12} мельче, смотри картинку')
    if v == 'перед':                                 # тонкие пальцы среди кусков не видны, поэтому размах рук отдельно
        w = [100 * np.ptp(np.where(q.sum(0) > 2)[0]) / H for q in (LM, m)]
        if w[1] < w[0] - 1.2: bad += 1; print(f'СМОТРИ | размах рук {w[1]:.1f}% роста, на листе {w[0]:.1f}%: кисти короче листа или руки опущены ниже')
    f = f'{out}/against_0_{v}.png'; im.save(f); print('ОТКРОЙ', f, '(красное торчит, синего не хватает)')
for v in VW:
    M = Image.open(f'{T}/full_{v}.png').convert('RGBA'); m = np.array(M)[..., 3] > 127; yy, xx = np.where(m); mx0, my0, mx1, my1 = xx.min(), yy.min(), xx.max() + 1, yy.max() + 1; x0, y0, x1, y1 = body(v); vx0, vx1 = VW[v]; F = np.zeros_like(FG); F[:, vx0:vx1] = FG[:, vx0:vx1]; F2 = F[::2, ::2]; Fs = F2.sum(); H, W = F2.shape
    def fit(m):                                          # масштаб и сдвиг, при которых силуэты совпадают лучше всего
        best = (0,)
        for s in np.linspace(.92, 1.08, 9) * (y1 - y0) / (my1 - my0):
            q = np.array(Image.fromarray(m).resize((round(900 * s), round(900 * s)))); qy, qx = np.where(q); qw = q[qy.min():qy.max() + 1, qx.min():qx.max() + 1]
            for dy in range(-8, 9, 2):
                ty = y1 // 2 - qw.shape[0] + dy
                for tx in range(vx0 // 2 - 30, vx1 // 2 - qw.shape[1] + 31, 2):
                    a, b, c, d = max(tx, 0), max(ty, 0), min(tx + qw.shape[1], W), min(ty + qw.shape[0], H)
                    if c <= a or d <= b: continue
                    i = (F2[b:d, a:c] & qw[b - ty:d - ty, a - tx:c - tx]).sum(); u = i / (Fs + qw.sum() - i)
                    if u > best[0]: best = (u, s, 2 * (tx - qx.min()), 2 * (ty - qy.min()))
        return best
    best = fit(m)
    if len(best) < 2: sys.exit(f'{v}: персонаж не нашёлся в этих границах листа, проверь {v}=')
    if v == 'бок' and fit(m[:, ::-1])[0] > best[0] + .03: now = K.get('смотрит', 'влево'); sys.exit(f'бок: в зеркале силуэт совпадает лучше. Похоже, на листе персонаж смотрит в другую сторону: запусти со словом смотрит={"вправо" if now == "влево" else "влево"}')
    u, s, tx, ty = best; z = 1 / s; print(f'\n{v}: силуэт совпал на {100 * u:.0f}%'); L = I.transform((1800, 1800), Image.AFFINE, (s, 0, tx, 0, s, ty), Image.BICUBIC, fillcolor=I.getpixel((0, 0))); LM = np.array(Image.fromarray(F).transform((1800, 1800), Image.AFFINE, (s, 0, tx, 0, s, ty)))
    chunks(v, m, LM, BX[v], my0, my1)
    P = Image.new('RGB', M.size, 'white'); P.paste(M, (0, 0), M); red = np.array(P) // 2 + 127; red[line(L) & LM] = (225, 20, 20); red = Image.fromarray(red.astype('uint8')); B = BX[v]
    if 'neck' in B and v != 'зад': c = (B['neck'][0] + B['neck'][2]) / 2; t = B['neck'][1]; h = (my1 - my0) * .085; L_, R_ = (1, 1) if v == 'перед' else (1.5, .5) if K.get('смотрит', 'влево') == 'влево' else (.5, 1.5); B = {'face': [c - h * L_, t - 2 * h, c + h * R_, t + h * .15], **B}
    for p, (a, b, c, d) in B.items():
        g = 26; a, b, c, d = [int(q) for q in (max(a - g, 0), max(b - g, 0), min(c + g, 1800), min(d + g, 1800))]; l, o, e = [q.crop((a, b, c, d)) for q in (L, P, red)]; k = 640 / max(l.size); fh = int(l.height * k) + 60; ln, mn = LM[b:d, a:c], m[b:d, a:c]; f = Image.new('RGB', (1980, fh), (60, 60, 60)); dr = ImageDraw.Draw(f)
        for i, q in enumerate((l, o, e)): q = q.resize((int(q.width * k), int(q.height * k)), Image.LANCZOS); f.paste(q, (10 + i * 660 + (640 - q.width) // 2, 50))
        # цвета: сколько места занимает каждый главный цвет листа там и на модели
        la, oa = np.array(l), np.array(o); pal = Image.fromarray(la[ln][None]).quantize(8).convert('RGB') if ln.sum() > 200 else None; notes = []
        if pal:
            cs = np.unique(np.array(pal)[0], axis=0).astype(int); keep = []
            for q in cs: keep.append(q) if all(np.abs(q - w).max() > 30 for w in keep) else None
            cs = np.array(keep); near = lambda A: np.abs(A[:, None].astype(int) - cs[None]).sum(2).argmin(1); X = near(la[ln][::3]); Y = near(oa[mn][::3]) if mn.sum() > 200 else np.array([], int)
            bgc = np.array(I.getpixel((0, 0)))
            for i, q in enumerate(cs):
                if np.abs(q - bgc).max() < 25: continue
                x, y = 100 * (X == i).mean(), 100 * (Y == i).mean() if len(Y) else 0
                if abs(x - y) > 7 and (x > 1.6 * y or y > 1.6 * x): notes.append(f'цвет #{q[0]:02x}{q[1]:02x}{q[2]:02x} на листе {x:.0f}%, на модели {y:.0f}%')
        iou = 100 * (ln & mn).sum() / max((ln | mn).sum(), 1); t = f'{NAME.get(p, p)}, {v}: силуэт {iou:.0f}%'; dr.text((14, 10), t + '    ЛИСТ | МОДЕЛЬ | ЛИНИИ ЛИСТА ПОВЕРХ МОДЕЛИ', fill='white', font=font(22)); ALL.setdefault(p, []).append(f); w = iou < 75 or notes; bad += bool(w); print('СМОТРИ' if w else 'ок    ', t, *notes, sep=' | ')
for p in dict.fromkeys(['head', 'waist', 'arm', 'fist', 'skirt', 'pants', 'leg', 'foot', 'tail'] + [q for B in BX.values() for q in B if q != 'neck']):
    E = [Image.open(f'{T}/edge_{p}_{i}.png').convert('RGBA') for i in range(6) if os.path.exists(f'{T}/edge_{p}_{i}.png')]
    if E:
        f = Image.new('RGB', (1980, 380), (200, 204, 214)); [f.paste(e.resize((325, 325), Image.LANCZOS), (5 + i * 330, 45), e.resize((325, 325), Image.LANCZOS)) for i, e in enumerate(E)]; ImageDraw.Draw(f).text((14, 10), f'{NAME.get(p, p)}: стыки между передом, боком и спиной. Линии и полосы должны продолжаться за ребром', fill=(20, 20, 20), font=font(22)); ALL.setdefault(p, []).append(f)
print()
for i, (p, N) in enumerate(ALL.items()):
    f = Image.new('RGB', (1980, sum(q.height for q in N))); y = 0
    for q in N: f.paste(q, (0, y)); y += q.height
    n = f'{out}/against_{i + 1}_{p}.png'; f.save(n); print('ОТКРОЙ', n)
print(f'\nмест, где модель расходится с листом: {bad}. Каждое либо исправить, либо записать, почему так нарочно. «ок» значит только, что цвета и силуэт близки: рисунок смотреть глазами.')
import shutil; shutil.rmtree(T, ignore_errors=True)
