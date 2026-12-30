"""Походка по одной линии (как по подиуму) для любого персонажа, у которого уже есть скелет.
blender -b персонаж-со-скелетом.blend -P catwalk.py -- новый-файл.blend [каблук=1] [наклон=9] [руки=.55] [шаг=1] [бёдра=1] [хвост=1] [кадров=28]
Исходный файл не меняется. Персонаж смотрит в -y, верх +z, метры.
Нужны кости: hips spine chest neck head и с .L/.R: shoulder upper_arm forearm hand thigh shin foot ik_foot (голень с IK на ik_foot).
Если есть, тоже оживут: skirt, hair, hair_tip, tail (одна кость, хвост волос), ear.L/.R, ear_tip.L/.R, цепочка tail_00 tail_01 … (настоящий хвост).
Действие «Походка» идёт на месте; сколько метров двигать персонажа за круг, печатается в конце."""
import bpy, sys, os, math, re
sys.stdout.reconfigure(encoding='utf8')
from mathutils import Vector, Quaternion
S = bpy.context.scene; O = bpy.data.objects; arg = sys.argv[sys.argv.index('--') + 1:]; rig = next(o for o in O if o.type == 'ARMATURE'); P = rig.pose.bones; has = lambda n: n in P
NEED = ['hips', 'spine', 'chest', 'neck', 'head'] + [b + s for s in ('.L', '.R') for b in ('shoulder', 'upper_arm', 'forearm', 'hand', 'thigh', 'shin', 'foot', 'ik_foot')]; miss = [n for n in NEED if not has(n)]
if miss: sys.exit('Нет костей: ' + ', '.join(miss))
G = dict(каблук=0, наклон=9, руки=.55 if 'skirt' in O else .42, шаг=1, бёдра=1, хвост=1, кадров=28)
for a in arg[1:]: k, v = a.split('='); assert k in G, ('нет такой настройки', k, list(G)); G[k] = float(v)
N = int(G['кадров']); N += N % 2; LEAN = G['наклон']; TAU = 2 * math.pi; sin = lambda p: math.sin(TAU * p); cos = lambda p: math.cos(TAU * p); sm = lambda t: t * t * (3 - 2 * t)
for b in P: b.rotation_mode = 'QUATERNION'
# колено гнётся только назад, иначе IK выгибает ногу в обратную сторону или дёргает её
for s in ('.L', '.R'):
    b, t = P['shin' + s], P['thigh' + s]; v = b.bone.tail_local - b.bone.head_local; bend = math.degrees(v.angle(t.bone.tail_local - t.bone.head_local)); back = b.bone.matrix_local.to_3x3().col[0].cross(v).y > 0
    b.use_ik_limit_x = True; b.ik_min_x, b.ik_max_x = [math.radians(a) for a in ((2 - bend, 140) if back else (-140, bend - 2))]
    if bend < 6: print('СМОТРИ колено', s, 'в скелете почти прямое (%.0f градусов): вынести его кость вперёд на 1-3 см' % bend)
R3 = {b.name: b.bone.matrix_local.to_3x3() for b in P}; last = {}
eu = lambda x=0, y=0, z=0: Quaternion((0, 0, 1), math.radians(z)) @ Quaternion((0, 1, 0), math.radians(y)) @ Quaternion((1, 0, 0), math.radians(x))      # x плюс: наклон вперёд, висящее уходит назад; y плюс: левый бок вниз
def key(f, n, q=None, loc=None):
    if not has(n): return
    m = R3[n]
    if q is not None:
        r = (m.inverted() @ q.to_matrix() @ m).to_quaternion()
        if n in last and r.dot(last[n]) < 0: r.negate()
        last[n] = r.copy(); P[n].rotation_quaternion = r; P[n].keyframe_insert('rotation_quaternion', frame=f)
    if loc is not None: P[n].location = m.inverted() @ Vector(loc); P[n].keyframe_insert('location', frame=f)
rig.animation_data_create(); rig.animation_data.action = None
for b in P: b.location = (0, 0, 0); b.rotation_quaternion = (1, 0, 0, 0)
rig.data.pose_position = 'REST'; bpy.context.view_layer.update()
def pts(n): e = O[n].evaluated_get(bpy.context.evaluated_depsgraph_get()); return [rig.matrix_world.inverted() @ e.matrix_world @ v.co for v in e.data.vertices]
f0 = pts('foot_L'); pts0 = pts('leg_L'); rig.data.pose_position = 'POSE'; old = bpy.data.actions.get('Походка')
if old: old.name = 'Походка-старая'
act = bpy.data.actions.new('Походка'); act.use_fake_user = True; rig.animation_data.action = act
# ---------- ступни: 0 касание, до ST стоит и едет назад с постоянной скоростью, дальше переносится дугой вокруг опорной ноги
bl = lambda n: P[n].bone; ank = bl('ik_foot.L').head_local.copy(); LEG = bl('thigh.L').length + bl('shin.L').length
ST, HALF, LINE, ARC, FWD = .60, .40 * LEG * G['шаг'], .003, .092 * LEG, .035 * LEG
# узкая обувь: ступни на одной линии. Широкие ботинки и штанины так не разойдутся, для них выходит обычная ходьба рядом
knee = bl('shin.L').head_local.z; WIDE = max(max(v.x for v in q) - min(v.x for v in q) for q in (f0, [v for v in pts0 if v.z < knee]))
if WIDE > .10: ARC, LINE = .02, (WIDE + .012) / 2; print('СМОТРИ обувь или штанины шириной %.0f см: на одну линию не встанут, ступни пойдут рядом, на расстоянии %.0f см' % (WIDE * 100, LINE * 200))
low = min(v.z for v in f0); so = [v for v in f0 if v.z < low + .008]; HEEL = Vector((0, max(v.y for v in so) - ank.y, low - ank.z)); TOE = Vector((0, min(v.y for v in so) - ank.y, low - ank.z))
hit = -6 if G['каблук'] else -15; PITCH = [(0, hit), (.08, 0), (.33, 0), (.60, 32), (.68, 42), (.92, hit), (1, hit)]                       # минус: носок вверх
def lerp(p, K):
    for (a, x), (b, y) in zip(K, K[1:]):
        if a <= p <= b: return x + (y - x) * sm((p - a) / (b - a))
def planted(p): a = lerp(p, PITCH); piv = HEEL if a < 0 else TOE; q = piv - (eu(a) @ piv); return Vector((0, FWD - HALF + 2 * HALF * p / ST + q.y, q.z)), a
def foot(p):
    if p <= ST: return planted(p)
    t = (p - ST) / (1 - ST); A, B = planted(ST)[0], planted(0)[0]; v = 2 * HALF / ST * (1 - ST) * .6; h = lambda a, b, m0, m1: (2 * t**3 - 3 * t**2 + 1) * a + (t**3 - 2 * t**2 + t) * m0 + (-2 * t**3 + 3 * t**2) * b + (t**3 - t**2) * m1
    return Vector((ARC * math.sin(math.pi * t) ** 1.5, h(A.y, B.y, v, v), h(A.z, B.z, .10, -.12) + .015 * math.sin(math.pi * t))), lerp(p, PITCH)
def fpos(p, s): l, a = foot(p % 1); return Vector((s * (l.x + LINE - ank.x), l.y, l.z)), a
SIDES = (('.L', 1, 0), ('.R', -1, .5))
for f in range(N + 1):
    for sd, s, o in SIDES: l, a = fpos(f / N + o, s); key(f + 1, 'ik_foot' + sd, eu(a), l)
# ---------- таз: к опорной ноге и с этой стороны выше; высоту задаёт длина опорной ноги, поэтому полуприседа нет
SWAY, ROLL, YAW = .064 * LEG * G['бёдра'], 9.5 * G['бёдра'], 10.; HP = LEAN / 3
hipq = lambda p: eu(HP, -ROLL * sin(p - .05), -YAW * cos(p)); hipx = lambda p: SWAY * sin(p - .05); bob = lambda p: .031 * LEG * math.cos(2 * TAU * (p - .02)); hh = bl('hips').head_local
def room(p, s, o):
    h = bl('thigh' + ('.L' if s > 0 else '.R')).head_local; q = hh + Vector((hipx(p), 0, 0)) + hipq(p) @ (h - hh); l, _ = fpos(p + o, s); a = Vector((s * ank.x, ank.y, ank.z)) + l; r = (LEG * .999) ** 2 - (a.y - q.y) ** 2 - (a.x - q.x) ** 2; return a.z + math.sqrt(max(r, 0)) - q.z + bob(p)
BASE = min(room(i / 56, s, o) for i in range(56) for _, s, o in SIDES if (i / 56 + o) % 1 < .56)
# ---------- настоящий хвост: спокойная S-образная дуга сбоку от ног и мягкое качание вокруг неё в такт бёдрам
TAIL = sorted(n for n in P.keys() if re.fullmatch(r'tail_\d+', n)); TB = [bl(n) for n in TAIL]; TD = [(b.tail_local - b.head_local).normalized() for b in TB]; _l = [b.length for b in TB]; TU = [(sum(_l[:i]) + _l[i] / 2) / sum(_l) for i in range(len(_l))]
def curve(u, K): i = min(int(u * (len(K) - 1)), len(K) - 2); t = u * (len(K) - 1) - i; g = lambda k: K[max(0, min(len(K) - 1, k))]; a, b, c, d = g(i - 1), g(i), g(i + 1), g(i + 2); return b + .5 * t * (c - a + t * (2 * a - 5 * b + 4 * c - d + t * (3 * (b - c) + d - a)))
POSE, UP, WAVE, LAG = (6, 24, 30, 16, 26), (-52, -38, -2, 48, 26), (6, 9, 12, 16, 22), .42                       # от основания к кончику: увод к левому боку, подъём, размах; отставание кончика
def tail(k, p):
    W = hipq(p)
    for n, D, u in zip(TAIL, TD, TU):
        a = math.radians(curve(u, POSE) + G['хвост'] * curve(u, WAVE) * sin(p - .10 - LAG * u)); e = math.radians(curve(u, UP) + (1 + 4 * u) * cos(p - .30 - LAG * u)); w = (W @ D).rotation_difference(Vector((math.sin(a) * math.cos(e), math.cos(a) * math.cos(e), math.sin(e)))) @ W; key(k, n, W.inverted() @ w); W = w
# ---------- руки: направления плеча и предплечья, качаются навстречу ногам; наклон корпуса возвращён
def swing(ang, side): return eu(-ang) @ Vector((side, 0, -math.sqrt(1 - side * side)))
def limb(f, sd, s, up, fo, hand, sh):
    d0, d1 = [(bl(b + sd).tail_local - bl(b + sd).head_local).normalized() for b in ('upper_arm', 'forearm')]; fl = lambda v: Vector((s * v[0], v[1], v[2]))
    a = d0.rotation_difference(fl(up)); b = (a @ d1).rotation_difference(fl(fo)) @ a; key(f, 'upper_arm' + sd, a); key(f, 'forearm' + sd, a.inverted() @ b); key(f, 'hand' + sd, eu(hand[0], s * hand[1], 0)); key(f, 'shoulder' + sd, eu(0, -s * sh, 0))
for f in range(0, N + 1, 2):
    p = f / N; k = f + 1; b2 = lambda q: math.cos(2 * TAU * (p - q)); r = lambda q: sin(p - .05 - q); y = lambda q: cos(p - q)
    key(k, 'hips', hipq(p), (hipx(p), 0, BASE - bob(p))); key(k, 'spine', eu(LEAN * .39, ROLL * .75 * r(.01), YAW * .75 * y(.01))); key(k, 'chest', eu(LEAN * .28 + .8 * b2(.1), ROLL * .55 * r(.02), YAW * .75 * y(.03)))
    key(k, 'neck', eu(-LEAN * .39, -ROLL * .15 * r(.03), -YAW * .25 * y(.03))); key(k, 'head', eu(-LEAN * .5 - 1.2 * b2(.12), -ROLL * .3 * r(.06), -YAW * .25 * y(.04)))
    key(k, 'skirt', eu(1 - HP + 1.5 * b2(.2), ROLL * .8 * r(.10) - 1.5 * r(.3), YAW * .5 * y(0) - 6 * y(.14))); key(k, 'hair', eu(3 + LEAN + 2.5 * b2(.20), 3.5 * r(.16), 3 * y(.12))); key(k, 'hair_tip', eu(3 + 3.5 * b2(.28), 4.5 * r(.26), 3 * y(.2))); key(k, 'tail', eu(5 * b2(.24), 6 * r(.12), -7 * y(.14))); tail(k, p)
    for sd, s, o in (('.L', 1, .5), ('.R', -1, 0)):
        q = cos(p + o - .02); g = cos(p + o - .10); limb(k, sd, s, swing(LEAN + 1 + 15 * q, G['руки']), swing(LEAN + 16 + 20 * g, G['руки'] * (1 if 'skirt' in O else .8)), (8 * cos(p + o - .22) - 4, -16 - 5 * g), 1.2 * b2(.1))
        key(k, 'ear' + sd, eu(3 * b2(.22), s * 6 * b2(.17), s * 2 * b2(.2))); key(k, 'ear_tip' + sd, eu(3 * b2(.3), s * 8 * b2(.27), 0))
for c in act.fcurves:
    c.modifiers.new('CYCLES')
    for q in c.keyframe_points: q.interpolation = 'BEZIER'; q.handle_left_type = q.handle_right_type = 'AUTO'
    c.update()
S.render.fps = 24; S.frame_start, S.frame_end = 1, N; far = 0
for f in range(1, N + 1): S.frame_set(f); far = max(far, *((P['shin' + d].tail - P['ik_foot' + d].head).length for d in ('.L', '.R')))
if far > .002: print('ОШИБКА нога не дотягивается до ступни на %.0f мм: уменьшить шаг' % (far * 1000))
print('ГОТОВО Походка: кадры 1-%d, за круг двигать вперёд на %.2f м. Теперь запустить verify.py' % (N, 2 * HALF / ST)); S.frame_set(1); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(arg[0]), copy=True)
