# Проверка персонажа изнутри Blender. Запускает verify.py, отдельно вызывать не нужно.
import bpy, sys, os, math, json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
sys.stdout.reconfigure(encoding='utf8')
out = sys.argv[sys.argv.index('--') + 1]; S = bpy.context.scene; O = bpy.data.objects; R = []; shots = []
def say(ok, part, text): R.append([ok, part, text])            # ok: 1 хорошо, 0 ошибка, 2 посмотреть глазами
ME = {o.name: o for o in O if o.type == 'MESH' and not o.hide_render}
rig = next((o for o in O if o.type == 'ARMATURE'), None)
NEED = ['head', 'neck', 'waist', 'pants'] + [p + s for p in ('arm', 'fist', 'leg', 'foot') for s in ('_L', '_R')]
def rest(on):
    if rig: rig.data.pose_position = 'REST' if on else 'POSE'
    bpy.context.view_layer.update()
def geo(n):
    e = ME[n].evaluated_get(bpy.context.evaluated_depsgraph_get()); return [e.matrix_world @ v.co for v in e.data.vertices], [tuple(p.vertices) for p in e.data.polygons]
rest(True)
for n in NEED: n in ME or n == 'pants' and 'skirt' in ME or say(0, n, 'такого объекта нет: части тела должны быть отдельными объектами с этими именами')
# ---------- сетка
total = 0
for n, o in ME.items():
    m = o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data; t = sum(len(p.vertices) - 2 for p in m.polygons); total += t; bad = []
    used = {v for p in m.polygons for v in p.vertices}; z = sum(p.area < 1e-8 for p in m.polygons); s = len(m.vertices) - len(used)
    if z: bad.append(f'граней без площади {z}')
    if s: bad.append(f'лишних точек {s}')
    if not m.uv_layers: bad.append('нет развёртки')
    elif any(not -.001 <= c <= 1.001 for l in m.uv_layers[0].data for c in l.uv): bad.append('развёртка вылезла за картинку')
    if not m.materials or not m.materials[0]: bad.append('нет материала')
    say(0 if bad else 1, n, f'{t} треугольников' + (': ' + ', '.join(bad) if bad else ''))
LIM = int((sys.argv[sys.argv.index('--') + 2:] or [1000])[0]); big = sorted(((sum(len(p.vertices) - 2 for p in o.data.polygons), n) for n, o in ME.items()), reverse=True)[:3]
say(0 if total > LIM else 1 if total >= 350 else 2, 'всё тело', f'{total} треугольников, потолок {LIM}' + (f': лишних {total - LIM}, больше всего в ' + ', '.join(f'{n} {t}' for t, n in big) if total > LIM else ''))
if bpy.data.version[0] >= 5: say(2, 'файл', f'сохранён в Blender {bpy.data.version[0]}.{bpy.data.version[1]}, в 3.6 не откроется: положить рядом персонаж.glb')
for i in bpy.data.images:
    if i.users and i.type == 'IMAGE' and i.name != 'Render Result': say(1 if i.packed_file else 0, 'текстура', f'{i.name} {i.size[0]}x{i.size[1]} ' + ('внутри файла' if i.packed_file else 'НЕ упакована в файл'))
G = {n: geo(n) for n in ME}; J = {n: ME[n].matrix_world.translation.copy() for n in ME}
if 'head' in G:
    E = {}
    for f in G['head'][1]:
        for a, b in zip(f, f[1:] + f[:1]): E[frozenset((a, b))] = E.get(frozenset((a, b)), 0) + 1
    k = sum(v == 1 for v in E.values()); say(1 if not k else 2, 'head', 'голова и волосы одним закрытым мешем' if not k else f'в голове {k} открытых рёбер: должна быть одна закрытая сетка')
# ---------- стороны, направления, суставы
mid = lambda P: sum(P, Vector()) / len(P)
for p in ('arm', 'fist', 'leg', 'foot'):
    a, b = p + '_L', p + '_R'
    if a in G and b in G:
        q = [Vector((-v.x, v.y, v.z)) for v in G[b][0]]; d = max(min((v - w).length for w in q) for v in G[a][0]); say(1 if d < .002 else 2, p, 'левая и правая одинаковые' if d < .002 else f'левая и правая отличаются до {d * 100:.1f} см: это задумано?')
        say(1 if J[a].x > 0 > J[b].x else 0, p, '_L слева от персонажа (+x), _R справа' if J[a].x > 0 > J[b].x else 'перепутаны стороны _L и _R')
for s in ('_L', '_R'):
    if 'foot' + s in G:
        V = G['foot' + s][0]; lo = min(v.z for v in V); so = [v for v in V if v.z < lo + .015]; y0, y1 = min(v.y for v in so), max(v.y for v in so); w = max(v.x for v in so) - min(v.x for v in so)
        box = lambda P: Vector(((min(v.x for v in P) + max(v.x for v in P)) / 2, (min(v.y for v in P) + max(v.y for v in P)) / 2))
        small = y1 - y0 < .02 or len(so) < 3           # остриё: носка и пятки нет, мерить нечего
        toe, heel = (box(so),) * 2 if small else (box([v for v in so if v.y < y0 + (y1 - y0) * .3]), box([v for v in so if v.y > y1 - (y1 - y0) * .3])); ang = 0 if small else math.degrees(math.atan2(toe.x - heel.x, heel.y - toe.y)); off = (box(so).x - J['foot' + s].x) * 100
        if small: say(2, 'foot' + s, f'опора почти точка, {100 * w:.0f}x{100 * (y1 - y0):.0f} см: так задумано (остриё)? Носок не проверялся')
        else: say(1 if abs(ang) < 6 else 0, 'foot' + s, f'носок повёрнут на {ang:.0f}° от прямого' + ('' if abs(ang) < 6 else ': на листе ноги развёрнуты из-за позы, в модели ставить прямо'))
        say(1 if abs(off) < 2.5 else 0, 'foot' + s, f'подошва смещена от щиколотки вбок на {off:.1f} см' + ('' if abs(off) < 2.5 else ': ботинок съехал в сторону'))
        if not small: say(1 if y1 - y0 > w * 1.2 else 2, 'foot' + s, f'длина подошвы {100 * (y1 - y0):.0f} см, ширина {100 * w:.0f} см')
        say(1 if abs(lo) < .02 else 2, 'foot' + s, f'низ подошвы на высоте {lo * 100:.1f} см')
    if 'arm' + s in G and 'fist' + s in G:
        a = J['fist' + s] - J['arm' + s]; k = mid(G['fist' + s][0]) - J['arm' + s]; d = (k - k.project(a)).length * 100; say(1 if d < 4 else 2, 'arm' + s, f'кисть отходит от прямой плечо-запястье на {d:.1f} см (рука прямая, сгиб только в локте)')
if 'neck' in G and 'waist' in G and 'head' in G: say(2, 'neck', 'шею должно быть видно между подбородком и воротником: смотри лист neck')
if 'arm_L' in G and 'neck' in G: d = (max(v.z for v in G['neck'][0]) - J['arm_L'].z) * 100; say(1 if 4 < d < 22 else 2, 'плечи', f'плечевой сустав на {d:.0f} см ниже верха шеи (слишком низкие плечи уже были ошибкой)')
# ---------- части насквозь друг через друга, во всех действиях
SL = {}                                              # сколько граней рукава у плеча задевает туловище с курткой
HAIR = {}                                            # волосы и рукав
LONG = {}                                            # то же у плеча, но грани длинные: режем их помельче, иначе такое касание не видно
HAND = {}                                            # кисть с кистью и с чужим предплечьем: бывает нарочно
THING = {}                                           # оружие, сумка и прочие отдельные вещи: чего касаются
EX = [n for n in ME if n not in NEED + ['skirt', 'tail']]
def fine(V, F, t, lim):                              # грани делятся на 16, остаются куски дальше lim по длине руки
    P, Q = [], []
    def cut(a, b, c, k):
        if k == 0:
            if min(a[1], b[1], c[1]) > lim: Q.append((len(P), len(P) + 1, len(P) + 2)); P.extend((a[0], b[0], c[0]))
            return
        m = lambda x, y: ((x[0] + y[0]) / 2, (x[1] + y[1]) / 2); d, e, f = m(a, b), m(b, c), m(c, a)
        for q in ((a, d, f), (d, b, e), (f, e, c), (d, e, f)): cut(*q, k - 1)
    for f in F:
        for i in range(1, len(f) - 1): cut(*[(V[j], t[j]) for j in (f[0], f[i], f[i + 1])], 2)
    return BVHTree.FromPolygons(P or [Vector()], Q or [(0, 0, 0)])
def hits(tag):
    g = {n: geo(n) for n in NEED + ['skirt', 'tail'] + EX if n in ME}; c = {}; FO = {}
    if rig and rig.data.pose_position == 'POSE' and 'forearm.L' not in rig.pose.bones: c['нет костей forearm: руки проверены грубо'] = 0
    T = lambda n, keep=lambda V, f: True: BVHTree.FromPolygons(g[n][0], [f for f in g[n][1] if keep(g[n][0], f)] or [(0, 0, 0)])
    def pair(a, b, ta, tb): c[f'{a} x {b}'] = len(ta.overlap(tb))
    for s, o in (('_L', '_R'), ('_R', '_L')):
        if 'arm' + s in g:
            base = G['arm' + s][0]; base0 = {'arm' + s: base}; ax = J['fist' + s] - J['arm' + s] if 'fist' + s in J else Vector((1, 0, 0)); L = ax.length; far = [(v - J['arm' + s]).dot(ax) / L / L > .5 for v in base]
            fore = FO[s] = T('arm' + s, lambda V, f: all(far[i] for i in f))
            for b in ('waist', 'pants', 'skirt', 'tail', 'head', 'leg' + s): b in g and pair('предплечье' + s, b, fore, T(b))
            # рукав у плеча: дальше 30% длины руки он куртку задевать не должен никогда, дальше 25% не должен, когда рука поднята
            k = lambda lim: len(T('waist').overlap(T('arm' + s, lambda V, f: min((base0['arm' + s][i] - J['arm' + s]).dot(ax) / L / L for i in f) > lim)))
            if 'waist' in g and 'fist' + s in g: up = mid(g['fist' + s][0]).z > J['arm' + s].z - .12; SL.setdefault(tag, []).append((k(.30) or (k(.25) if up and k(.25) > 3 else 0), k(.25))); LONG.setdefault(tag, []).append(len(T('waist').overlap(fine(*g['arm' + s], [(v - J['arm' + s]).dot(ax) / L / L for v in base], .32))))
        if 'fist' + s in g:
            for b in ('waist', 'pants', 'skirt', 'tail', 'head', 'leg' + s): b in g and pair('fist' + s, b, T('fist' + s), T(b))
        for b in ('leg' + s, 'foot' + s): 'tail' in g and b in g and pair(b, 'tail', T(b), T('tail'))
        if 'head' in g and 'arm' + s in g: HAIR.setdefault(tag, []).append(len(T('head').overlap(T('arm' + s))))
        if 'foot' + s in g and 'leg' + o in g: pair('foot' + s, 'leg' + o, T('foot' + s), T('leg' + o))
    if 'leg_L' in g and 'leg_R' in g: KZ = rig.data.bones['shin.L'].head_local.z if rig and 'shin.L' in rig.data.bones else .5; lowleg = lambda V, f: all(V[i].z < KZ for i in f); pair('голень_L', 'голень_R', T('leg_L', lowleg), T('leg_R', lowleg))       # штанины у развилки касаться могут, ниже колена нет
    if 'foot_L' in g and 'foot_R' in g: pair('foot_L', 'foot_R', T('foot_L'), T('foot_R'))
    if len(FO) == 2: pair('предплечье_L', 'предплечье_R', FO['_L'], FO['_R'])
    H = HAND.setdefault(tag, set())
    for a, b in (('fist_L', 'fist_R'), ('fist_L', '_R'), ('fist_R', '_L')):
        if a in g and (b in g or b in FO) and T(a).overlap(FO[b] if b in FO else T(b)): H.add(f'{a} x ' + ('предплечье' + b if b in FO else b))
    W = THING.setdefault(tag, set()); tr = {n: T(n) for n in g} if EX else {}
    for i, n in enumerate(EX): W |= {(n, b) for b in [x for x in g if x not in EX] + EX[i + 1:] if tr[n].overlap(tr[b])}
    return {k: v for k, v in c.items() if v}
acts = [a for a in bpy.data.actions if rig and any('pose.bones' in c.data_path for c in a.fcurves)]
h = hits('стойка'); say(0 if h else 1, 'насквозь', 'обычная стойка: ' + (json.dumps(h, ensure_ascii=False) if h else 'чисто'))
if rig:
    rest(False); rig.animation_data_create()
    for a in acts:
        rig.animation_data.action = a; f0, f1 = map(int, a.frame_range); f1 = f0 if f1 - f0 < 2 else f1; st = max(1, (f1 - f0) // 48); tot = {}; low = []; 
        for f in range(f0, f1 + 1, st):
            S.frame_set(f)
            for k, v in hits(a.name).items(): tot.setdefault(k, []).append(f)
            low.append(min(v.z for n in ('foot_L', 'foot_R') if n in ME for v in geo(n)[0]))
        say(0 if tot else 1, 'насквозь', f'«{a.name}» кадры {f0}-{f1}: ' + ('; '.join(f'{k}: кадры {v[:12]}' for k, v in tot.items()) if tot else 'чисто')); say(1 if min(low) > -.012 else 0, 'пол', f'«{a.name}»: нижняя точка ступней {min(low) * 100:.1f} см')
for k, v in HAIR.items():
    if k != 'стойка' and max(v) > max(HAIR['стойка']): say(2, 'волосы', f'«{k}»: волосы цепляют рукав, граней до {max(v)}: отвести волосы назад или руку вперёд')
for k, v in HAND.items():
    if v: say(2, 'кисти', f'«{k}»: ' + ', '.join(sorted(v)) + ': касаются, так задумано?')
for k, v in THING.items():                           # в стойке перечислить всё, в действиях только новое
    v = {q for q in v if k == 'стойка' or q not in THING['стойка']}
    if v: say(2, 'вещи', f'«{k}»: ' + ', '.join(f'{a} x {b}' for a, b in sorted(v)) + (': вещь касается этих частей. Держится за них или прошла насквозь?' if k == 'стойка' else ': раньше не касались, проверь, не насквозь ли'))
# ---------- само движение: ступни, колени, осанка, круг
def motion(a):
    f0, f1 = map(int, a.frame_range); PB = rig.pose.bones; M = rig.matrix_world
    if f1 - f0 < 8 or f1 - f0 > 200: return
    ok = lambda *n: all(x in PB for x in n); F = {'_L': [], '_R': []}; KN = {'.L': [], '.R': []}; back = set(); lean = []; far = 0; first = None
    for f in range(f0, f1 + 1):
        S.frame_set(f); al = {n: geo(n)[0] for n in ME}; first = first or al
        for s in F: 'foot' + s in al and F[s].append(al['foot' + s])
        for s in KN:
            if ok('thigh' + s, 'shin' + s):
                h, k, e = M @ PB['thigh' + s].head, M @ PB['shin' + s].head, M @ PB['shin' + s].tail; KN[s].append(math.degrees((k - h).angle(e - k))); t = (e - h); q = k - h - (k - h).project(t)
                if q.y > .012: back.add(f)
        if ok('hips', 'neck'): v = M @ PB['neck'].head - M @ PB['hips'].head; lean.append(math.degrees(math.atan2(-v.y, v.z)))
    gap = max((x - y).length for n in ME for x, y in zip(first[n], al[n])) * 1000; say(1 if gap < 3 else 2, 'круг', f'«{a.name}»: ' + ('последний кадр совпадает с первым' if gap < 3 else f'первый и последний кадр расходятся на {gap:.0f} мм (для движения по кругу это рывок)'))
    if back: say(0, 'колени', f'«{a.name}»: колено выгнуто назад, кадры {sorted(back)[:12]}')
    for s, K in KN.items():
        if not K: continue
        d = [abs(x - y) for x, y in zip(K, K[1:])]; j = max(d)
        if j > 30: say(0, 'колени', f'«{a.name}»: колено{s} дёргается, {j:.0f}° за кадр {f0 + d.index(j)}')
        elif min(K) > 24: say(2, 'колени', f'«{a.name}»: колено{s} ни разу не выпрямляется (от {min(K):.0f}°): похоже на полуприсед')
        else: say(1, 'колени', f'«{a.name}»: колено{s} от {min(K):.0f}° до {max(K):.0f}°, рывков нет')
    mid_ = {}
    for s, V in F.items():
        if not V: continue
        lo = min(v.z for v in V[0]); lo = min(min(v.z for v in q) for q in V); sp = []; xs = []
        for q, w in zip(V, V[1:]):
            i = [i for i in range(len(q)) if q[i].z < lo + .003 and w[i].z < lo + .003]
            if len(i) > 2: sp.append(sum(w[j].y - q[j].y for j in i) / len(i)); xs.append(sum(q[j].x for j in i) / len(i))
        if len(sp) > 2: e = (max(sp) - min(sp)) * 1000; say(1 if e < 4 else 2, 'ступни', f'«{a.name}»: foot{s} на земле едет ' + ('ровно, не скользит' if e < 4 else f'неровно, разница {e:.0f} мм за кадр: будет скользить')); mid_[s] = sum(xs) / len(xs)
    if len(mid_) == 2: say(1, 'ступни', f'«{a.name}»: между линиями левой и правой ступни {100 * (mid_["_L"] - mid_["_R"]):.1f} см (походка по одной линии: около 0)')
    if lean and ok('hips', 'neck'): r = PB['neck'].bone.head_local - PB['hips'].bone.head_local; e = sum(lean) / len(lean) - math.degrees(math.atan2(-r.y, r.z)); say(1 if e > 2 else 2, 'осанка', f'«{a.name}»: корпус наклонён вперёд на {e:.0f}° от обычной стойки' + ('' if e > 2 else ': мало для ходьбы, сбоку кажется, что ноги тянут персонажа (нужно 4-9°)'))
if rig:
    for a in acts: rig.animation_data.action = a; motion(a)
for k, v in LONG.items():
    if max(v) > (1.5 * max(LONG['стойка']) + 3 if k != 'стойка' else 0) and not max(a for a, _ in SL[k]): say(2, 'плечи', f'«{k}»: рука задевает одежду дальше плеча, кусков {max(v)}: ' + ('под объёмной курткой это нормально, под накидкой нет, посмотри крупно' if k == 'стойка' else 'больше, чем в стойке: открой крупно локоть и край накидки или рукава'))
for k, v in SL.items(): e, w = max(a for a, _ in v), max(b for _, b in v); say(0 if e else 2 if w else 1, 'плечи', f'«{k}»: ' + (f'рука идёт сквозь куртку у плеча, граней {e}' if e else f'край рукава уходит под куртку ({w} граней), это нормально, но смотри плечи крупно' if w else 'рукав куртку не задевает'))
# ---------- снимки
S.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in {i.identifier for i in S.render.bl_rna.properties['engine'].enum_items} else 'BLENDER_EEVEE_NEXT'
S.view_settings.view_transform = 'Standard'; S.render.image_settings.file_format = 'PNG'; S.render.film_transparent = False
if not S.world: S.world = bpy.data.worlds.new('w')
S.world.use_nodes = True; S.world.node_tree.nodes['Background'].inputs[0].default_value = (.42, .42, .45, 1) if 'Background' in S.world.node_tree.nodes else None
cam = bpy.data.cameras.new('проверка'); cam.type = 'ORTHO'; co = O.new('проверка', cam); S.collection.objects.link(co); S.camera = co
def shot(name, c, sc, yaw, pit=0, size=420, only=None):
    y, p = math.radians(yaw), math.radians(pit); q = Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p))); co.location = Vector(c) + q * 8; co.rotation_euler = (-q).to_track_quat('-Z', 'Y').to_euler(); cam.ortho_scale = sc
    for n, o in ME.items(): o.hide_render = bool(only) and n not in only
    S.render.resolution_x = S.render.resolution_y = size; S.render.filepath = os.path.join(out, name + '.png'); bpy.ops.render.render(write_still=True); shots.append(name)
def frame(N):
    P = [v for n in N if n in ME for v in geo(n)[0]]; lo = Vector([min(v[i] for v in P) for i in range(3)]); hi = Vector([max(v[i] for v in P) for i in range(3)]); return (lo + hi) / 2, (hi - lo).length * 1.02
rest(True); AN = ((0, 0), (40, 15), (90, 0), (180, 0)); bc, bs = frame(list(ME)); bs *= .92
for i in range(8): shot(f'body_{i}', bc, bs, i * 45, 0)
for i, y in enumerate((90, 270)): shot(f'side_{i}', bc, bs, y, 0, 1000)
# отдельные куски на голове и туловище (коса, уши, сумка, ремень): каждый крупно с четырёх сторон
def loose(n):
    V, F = G[n]; k = [tuple(round(x, 4) for x in v) for v in V]; up = {x: x for x in k}
    def root(x):
        while up[x] != x: x = up[x]
        return x
    for f in F:
        for a in f[1:]: up[root(k[a])] = root(k[f[0]])
    H = {}
    for f in F: H.setdefault(root(k[f[0]]), []).append(f)
    return [[V[i] for f in q for i in f] for q in sorted(H.values(), key=len, reverse=True)[1:]]
for n in ('head', 'waist'):
    for j, P in enumerate(loose(n)[:6] if n in G else []):
        lo, hi = [Vector([f(v[i] for v in P) for i in range(3)]) for f in (min, max)]
        for i, y in enumerate((0, 90, 180, 270)): shot(f'loose_{n}{j}_{i}', (lo + hi) / 2, max((hi - lo).length * 1.5, .3), y)
for part, N, an in (('head', ['head'], AN), ('neck', ['neck'], ((0, 0), (35, 10), (90, 0), (0, 40))), ('waist', ['waist'], AN), ('arm', ['arm_L'], ((0, 0), (60, 10), (180, 0), (0, 80))), ('fist', ['fist_L'], ((0, 0), (90, 0), (180, 0), (0, 80))), ('pants', ['pants'], AN), ('skirt', ['skirt'], AN), ('tail', ['tail'], AN), ('leg', ['leg_L', 'leg_R'], AN), ('foot', ['foot_L', 'foot_R'], ((0, 0), (40, 25), (90, 0), (0, 85)))):
    if not any(n in ME for n in N): continue
    c, s = frame(N); s = max(s, .5 if part == 'neck' else 0)
    for i, (y, p) in enumerate(an): shot(f'{part}_{i}', c, s, y, p, only=N if part == 'foot' and p > 60 or part in ('leg', 'fist') and y in (90,) else None)
for j, q in enumerate(sorted({n[:-2] if n[-2:] in ('_L', '_R') else n for n in EX})[:8]):          # отдельные вещи крупно
    N = [n for n in (q, q + '_L') if n in ME][:1] or [q + '_R']; c, s = frame(N)
    for i, (y, p) in enumerate(AN): shot(f'thing{j}_{i}', c, s, y, p)
    say(2, 'вещи', f'{q}: смотри лист thing{j}')
if rig:
    rest(False)
    for k, a in enumerate(acts):
        rig.animation_data.action = a; f0, f1 = map(int, a.frame_range); f1 = f0 if f1 - f0 < 2 else f1; F = [f0] if f1 == f0 else [round(f0 + (f1 - f0) * t) for t in (0, .25, .5, .75)]
        for f in F:
            S.frame_set(f); c, s = frame([n for n in ('arm_L', 'arm_R', 'neck') if n in ME]) if f1 > f0 else (J['neck'], .9); s = min(s, 1.0); c = Vector((c.x, c.y, geo('neck')[0][0].z - .05)) if 'neck' in ME else c
            for i, y in enumerate((0, 45, 180, 315)): shot(f'pose{k}s_{f:03d}_{i}', c, s, y, 10)
            for i, y in enumerate((25, 90)): shot(f'pose{k}b_{f:03d}_{i}', bc, bs, y)
        if f1 - f0 >= 8:                             # путь: кадры накладываются друг на друга в verify.py
            for i in range(8):
                S.frame_set(round(f0 + (f1 - f0) * i / 8))
                for y in (0, 35, 90, 180): shot(f'path{k}_{y:03d}_{i}', bc, bs, y)
    rest(True)
# вид без текстуры с рёбрами
S.render.engine = 'BLENDER_WORKBENCH'; S.display.shading.light = 'STUDIO'; S.display.shading.color_type = 'MATERIAL'
gm, bm = bpy.data.materials.new('серый'), bpy.data.materials.new('рёбра'); gm.diffuse_color = (.8, .8, .8, 1); bm.diffuse_color = (0, 0, 0, 1)
for n, o in list(ME.items()):
    k = o.copy(); k.data = o.data.copy(); k.data.materials.clear(); k.data.materials.append(bm); S.collection.objects.link(k); w = k.modifiers.new('W', 'WIREFRAME'); w.thickness = .004; w.use_even_offset = False
    o.data.materials.clear(); o.data.materials.append(gm)
for i, y in enumerate((0, 35, 90, 180)): shot(f'wire_{i}', bc, bs, y, 0, 560)
json.dump(dict(report=R, shots=shots, actions=[a.name for a in acts]), open(os.path.join(out, 'report.json'), 'w', encoding='utf8'), ensure_ascii=False)
