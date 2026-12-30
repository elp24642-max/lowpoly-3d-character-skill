"""Когда листа с видами нет, а есть только картинка в позе: модель под тем же углом поверх картинки.
python over_picture.py картинка.png папка персонаж.blend угол=20,28,36 рамка=x0,y0,x1,y1 [часть=head] [наклон=-4] [без=sword,arm] [поза=да]
рамка= где на картинке эта часть (в точках картинки). Её высота задаёт размер, а сдвиг ищется сам, чтобы силуэты совпали лучше.
угол= с какой стороны смотрит камера: 0 спереди, плюс это левый бок персонажа. Дать несколько и выбрать, где совпало.
Выходит over_picture.png: слева картинка, дальше модель поверх неё. Сверять только то, что в позе не сдвинуто: голову, туловище, таз."""
import sys, os, math, json
sys.stdout.reconfigure(encoding='utf8'); sys.stderr.reconfigure(encoding='utf8')
try: import bpy
except ImportError: bpy = None
if bpy:
    from mathutils import Vector
    out, yaws, pit, part, drop, pose = sys.argv[sys.argv.index('--') + 1:][:6]; S = bpy.context.scene; O = bpy.data.objects; own = lambda o, L: o.name in L or o.name[:-2] in L and o.name[-2:] in ('_L', '_R')
    for o in O:
        if o.type == 'ARMATURE': o.data.pose_position = 'POSE' if pose == 'да' else 'REST'
    bpy.context.view_layer.update(); ME = [o for o in O if o.type == 'MESH' and not o.hide_render and not own(o, drop.split(','))]; dg = bpy.context.evaluated_depsgraph_get()
    V = {o.name: [o.evaluated_get(dg).matrix_world @ v.co for v in o.evaluated_get(dg).data.vertices] for o in ME}; A = [v for q in V.values() for v in q]; P = [v for o in ME if own(o, [part]) for v in V[o.name]]
    if not P: sys.exit(f'НЕТ ЧАСТИ {part}')
    for o in O: o.hide_render = o not in ME and o.type in ('MESH', 'CURVE', 'FONT', 'EMPTY', 'GPENCIL')
    lo, hi = [Vector([f(v[i] for v in A) for i in range(3)]) for f in (min, max)]; C = (lo + hi) / 2; SC = (hi - lo).length * 1.02; N = 1600
    S.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in {i.identifier for i in S.render.bl_rna.properties['engine'].enum_items} else 'BLENDER_EEVEE_NEXT'
    S.view_settings.view_transform = 'Standard'; S.render.film_transparent = True; S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGBA'; S.render.resolution_x = S.render.resolution_y = N; S.render.resolution_percentage = 100
    cam = bpy.data.cameras.new('картинка'); cam.type = 'ORTHO'; cam.ortho_scale = SC; co = O.new('картинка', cam); S.collection.objects.link(co); S.camera = co; R = {}; p = math.radians(float(pit))
    for a in yaws.split(','):
        y = math.radians(float(a)); q = Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p))); r = Vector((math.cos(y), math.sin(y), 0)); u = q.cross(r); co.location = C + q * 8; co.rotation_euler = (-q).to_track_quat('-Z', 'Y').to_euler()
        X = [((v - C).dot(r) / SC + .5) * N for v in P]; Y = [(.5 - (v - C).dot(u) / SC) * N for v in P]; R[a] = [min(X), min(Y), max(X), max(Y)]; S.render.filepath = f'{out}/o{a}.png'; bpy.ops.render.render(write_still=True)
    json.dump(R, open(out + '/box.json', 'w', encoding='utf8')); sys.exit()
import subprocess, tempfile, numpy as np
from PIL import Image, ImageDraw
from verify import find_blender
def mask(im): J = Image.new('RGB', (im.width + 2, im.height + 2), im.getpixel((0, 0))); J.paste(im, (1, 1)); ImageDraw.floodfill(J, (0, 0), (1, 254, 3), thresh=45); return ~(np.array(J)[1:-1, 1:-1] == (1, 254, 3)).all(2)
pic, out, blend = [os.path.abspath(a) for a in sys.argv[1:4]]; K = dict(a.split('=', 1) for a in sys.argv[4:])
if 'рамка' not in K: sys.exit('Нужна рамка=x0,y0,x1,y1: где на картинке голова (или другая часть=)')
I = Image.open(pic).convert('RGBA'); w = Image.new('RGBA', I.size, 'white'); w.alpha_composite(I); I = w.convert('RGB'); x0, y0, x1, y1 = map(float, K['рамка'].split(',')); os.makedirs(out, exist_ok=True)
with tempfile.TemporaryDirectory() as T:
    r = subprocess.run([find_blender(), '-b', blend, '-P', os.path.abspath(__file__), '--', T, K.get('угол', '20,30,40'), K.get('наклон', '0'), K.get('часть', 'head'), K.get('без', '-'), K.get('поза', 'нет')], capture_output=True, text=True, encoding='utf8', errors='replace')
    if not os.path.exists(T + '/box.json'): sys.exit('Не вышло снять модель:\n' + (r.stdout + r.stderr)[-2500:])
    R = json.load(open(T + '/box.json', encoding='utf8')); o = Image.new('RGB', (I.width * (len(R) + 1), I.height), 'white'); o.paste(I, (0, 0)); FG = mask(I); q = max(1, round(max(I.size) / 350)); small = FG[::q, ::q]
    for i, (a, b) in enumerate(R.items()):
        k = ((y1 - y0) / (b[3] - b[1])); dw = 100 * ((b[2] - b[0]) * k / (x1 - x0) - 1); m = Image.open(f'{T}/o{a}.png').resize((round(1600 * k),) * 2, Image.LANCZOS); X, Y = round((x0 + x1) / 2 - (b[0] + b[2]) / 2 * k), round(y0 - b[1] * k); best = (-1, 0, 0); n = round((x1 - x0) * .35 / q); h = round((y1 - y0) * .1 / q)
        lay = Image.new('L', I.size); lay.paste(m.getchannel('A'), (X, Y)); g = np.array(lay)[::q, ::q] > 127; g = np.pad(g, ((h, h), (n, n))); s = np.pad(small, ((h, h), (n, n)))
        for dy in range(-h, h + 1):
            for dx in range(-n, n + 1): u = np.roll(g, (dy, dx), (0, 1)); v = (u & s).sum() / (u | s).sum(); best = max(best, (v, dx * q, dy * q))
        lay = Image.new('RGBA', I.size); lay.paste(m, (X + best[1], Y + best[2]))
        c = np.array(I).astype(float); g = np.array(lay)[..., 3] > 127; c[g] = c[g] * .45 + np.array((255, 70, 60)) * .55; e = g & ~(np.roll(g, 2, 0) & np.roll(g, -2, 0) & np.roll(g, 2, 1) & np.roll(g, -2, 1)); c[e] = (150, 0, 0); f = Image.fromarray(c.astype('uint8')); ImageDraw.Draw(f).text((6, 6), a, fill=(0, 0, 0)); o.paste(f, (I.width * (i + 1), 0)); print(f'угол {a}: силуэт совпал на {100 * best[0]:.0f}%, ширина части против рамки {dw:+.0f}%')
    f = os.path.join(out, 'over_picture.png'); o.save(f); print('ОТКРОЙ', f)
