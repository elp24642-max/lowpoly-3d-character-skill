"""Лист для показа автору: сверху с текстурой, снизу серая модель с рёбрами, четыре вида. Вещи отдельно справа.
python show.py персонаж.blend картинка.png [отдельно=sword] [поза=да]
отдельно= вещи, которые снять с персонажа и показать рядом в том же масштабе: плашмя и с ребра. Из пары _L/_R берётся одна.
Без поза=да персонаж стоит в обычной стойке, даже если в файле есть действие. Файл персонажа не меняется."""
import sys, os, math, json
sys.stdout.reconfigure(encoding='utf8'); sys.stderr.reconfigure(encoding='utf8')
try: import bpy
except ImportError: bpy = None
H = 800
if bpy:
    import numpy as np
    from mathutils import Vector, Matrix
    out, apart, pose = sys.argv[sys.argv.index('--') + 1:][:3]; S = bpy.context.scene; O = bpy.data.objects; base = lambda n: n[:-2] if n[-2:] in ('_L', '_R') else n
    for o in O:
        if o.type == 'ARMATURE': o.data.pose_position = 'POSE' if pose == 'да' else 'REST'
        if o.type not in ('MESH', 'LIGHT', 'ARMATURE', 'CAMERA'): o.hide_render = True
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); L = apart.split(','); ALL = [o for o in O if o.type == 'MESH' and not o.hide_render]; BODY = [o for o in ALL if base(o.name) not in L]
    TH = [next((o for o in ALL if o.name in (n, n + '_L', n + '_R')), None) for n in L if n != '-']
    if None in TH: sys.exit('НЕТ ТАКОЙ ВЕЩИ: ' + apart + '. Есть: ' + ', '.join(sorted({base(o.name) for o in ALL})))
    pts = lambda o: np.array([o.evaluated_get(dg).matrix_world @ v.co for v in o.evaluated_get(dg).data.vertices]); A = np.concatenate([pts(o) for o in BODY]); lo, hi = A.min(0), A.max(0); mid = (lo + hi) / 2
    rad = max(np.hypot(A[:, 0] - mid[0], A[:, 1] - mid[1]).max(), .2); tall = max([hi[2] - lo[2] + rad * .36] + [np.ptp(pts(o) @ np.linalg.eigh(np.cov(pts(o).T))[1][:, 2]) for o in TH]); PX = H * .94 / tall; W = int(2 * rad * PX) + 40
    cam = bpy.data.cameras.new('показ'); cam.type = 'ORTHO'; co = O.new('показ', cam); S.collection.objects.link(co); S.camera = co; S.view_settings.view_transform = 'Standard'; S.render.film_transparent = True; S.render.resolution_percentage = 100; S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGBA'; LIST = []
    def shot(n, back, up, c, w):                     # back: от предмета к камере
        z = Vector(back).normalized(); x = Vector(up).cross(z).normalized(); M = Matrix((x, z.cross(x), z)).transposed().to_4x4(); M.translation = Vector(c) + z * 9; co.matrix_world = M; cam.ortho_scale = max(w, H) / PX; S.render.resolution_x, S.render.resolution_y = w, H; S.render.filepath = f'{out}/{n}.png'; bpy.ops.render.render(write_still=True); LIST.append([n, w])
    def only(N):
        for o in list(O):
            if o.type == 'MESH': o.hide_render = o not in N
    def run(k, body, things):
        only(body)
        for i, (y, p) in enumerate(((0, 0), (35, 10), (90, 0), (180, 0))): y, p = math.radians(y), math.radians(p); shot(f'{k}{i}', (math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)), (0, 0, 1), mid, W)
        for j, N in enumerate(things):
            only(N); P = pts(TH[j]); m = (P.max(0) + P.min(0)) / 2; f = np.linalg.norm(P - P.mean(0), axis=1).argmax(); a = P[np.linalg.norm(P - P[f], axis=1).argmax()] - P[f]; a /= np.linalg.norm(a); e = np.linalg.eigh(np.cov((P - np.outer(P @ a, a)).T))[1]; b = e[:, 2]; c = np.cross(a, b); t = P @ a; h = t > (t.max() + t.min()) / 2; wide = lambda q: np.ptp(q @ b) if len(q) else 0
            a = a if wide(P[h]) >= wide(P[~h]) else -a; m = a * ((P @ a).max() + (P @ a).min()) / 2 + b * ((P @ b).max() + (P @ b).min()) / 2 + c * ((P @ c).max() + (P @ c).min()) / 2           # толстым концом вверх
            for i, (q, r) in enumerate(((c, b), (b, c))): shot(f'{k}t{j}_{i}', q, a, m, int(np.ptp(P @ r) * PX) + 70)
    ids = {i.identifier for i in S.render.bl_rna.properties['engine'].enum_items}; S.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in ids else 'BLENDER_EEVEE_NEXT'; run('a', BODY, [[o] for o in TH])
    S.render.engine = 'BLENDER_WORKBENCH'; S.display.shading.light = 'STUDIO'; S.display.shading.color_type = 'MATERIAL'; g, k = bpy.data.materials.new('серый'), bpy.data.materials.new('рёбра'); g.diffuse_color = (.8, .8, .8, 1); k.diffuse_color = (0, 0, 0, 1); E = {}
    for o in BODY + TH:
        c = o.copy(); c.data = o.data.copy(); c.data.materials.clear(); c.data.materials.append(k); S.collection.objects.link(c); c.modifiers.new('T', 'TRIANGULATE'); w = c.modifiers.new('W', 'WIREFRAME'); w.thickness = .0022; w.use_even_offset = False; E[o.name] = c
    for o in BODY + TH: o.data = o.data.copy(); o.data.materials.clear(); o.data.materials.append(g)
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get(); run('b', BODY + [E[o.name] for o in BODY], [[o, E[o.name]] for o in TH]); json.dump(LIST, open(out + '/list.json', 'w', encoding='utf8')); sys.exit()
import subprocess, tempfile
from PIL import Image
from verify import find_blender
if len(sys.argv) < 3: sys.exit(__doc__)
K = dict(a.split('=', 1) for a in sys.argv[3:])
with tempfile.TemporaryDirectory() as T:
    r = subprocess.run([find_blender(), '-b', os.path.abspath(sys.argv[1]), '-P', os.path.abspath(__file__), '--', T, K.get('отдельно', '-'), K.get('поза', 'нет')], capture_output=True, text=True, encoding='utf8', errors='replace')
    if not os.path.exists(T + '/list.json'): sys.exit('Не вышло снять модель:\n' + (r.stdout + r.stderr)[-2500:])
    L = json.load(open(T + '/list.json', encoding='utf8')); o = Image.new('RGB', (sum(w for n, w in L if n[0] == 'a'), H * 2))
    for y, k, bg in ((0, 'a', (203, 208, 224)), (H, 'b', (64, 64, 64))):
        o.paste(bg, (0, y, o.width, y + H)); x = 0
        for n, w in L:
            if n[0] == k: m = Image.open(f'{T}/{n}.png').convert('RGBA'); o.paste(m, (x, y), m); x += w
    o.save(sys.argv[2]); print('ОТКРОЙ', sys.argv[2])
