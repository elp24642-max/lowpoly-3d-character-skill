"""Обязательная проверка персонажа перед показом.
python verify.py персонаж.blend папка_для_листов [потолок треугольников, обычно 1000]
Печатает отчёт по каждой части тела и собирает листы sheet_*.png. Файл персонажа не меняется.
Нужны Blender 3.6+ (переменная BLENDER, PATH или обычные места установки) и Pillow."""
import sys, os, json, glob, shutil, subprocess, tempfile
from pathlib import Path
from PIL import Image, ImageChops
sys.stdout.reconfigure(encoding='utf8')
def find_blender():
    for p in (os.environ.get('BLENDER'), shutil.which('blender')):
        if p and os.path.exists(p): return p
    pats = [os.path.join(os.environ.get('ProgramFiles', ''), 'Blender Foundation', '*', 'blender.exe')] + [str(Path.home() / d / 'blender.exe') for d in ('Desktop/*', 'Desktop/*/*')] + ['/Applications/Blender.app/Contents/MacOS/Blender']
    f = [x for p in pats for x in sorted(glob.glob(p), reverse=True)]
    if not f: sys.exit('Blender не найден: задай переменную BLENDER')
    return f[0]
if __name__ == '__main__':
    blend, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]); os.makedirs(out, exist_ok=True); here = os.path.dirname(os.path.abspath(__file__))
    with tempfile.TemporaryDirectory() as T:
        r = subprocess.run([find_blender(), '-b', blend, '-P', os.path.join(here, 'verify_blender.py'), '--', T, *sys.argv[3:4]], capture_output=True, text=True, encoding='utf8', errors='replace')
        if not os.path.exists(f'{T}/report.json'): sys.exit('Проверка не дошла до конца:\n' + (r.stdout + r.stderr)[-3000:])
        d = json.load(open(f'{T}/report.json', encoding='utf8')); G = {}
        for n in d['shots']: G.setdefault(n.split('_')[0], []).append(n)
        for g, N in G.items():
            I = [Image.open(f'{T}/{n}.png').convert('RGB') for n in N]
            if g.startswith('path'):                       # наложить кадры, чтобы видеть путь рук, ног, хвоста
                J = {}
                for n, i in zip(N, I): y = n.split('_')[1]; J[y] = ImageChops.darker(J[y], i) if y in J else i
                I = list(J.values())
            w = I[0].width; c = min(4, len(I)); o = Image.new('RGB', (c * w, -(-len(I) // c) * w), (64, 64, 64)); [o.paste(i, (k % c * w, k // c * w)) for k, i in enumerate(I)]; o.save(f'{out}/sheet_{g}.png')
    M = {1: 'ок     ', 0: 'ОШИБКА ', 2: 'СМОТРИ '}
    for ok, part, text in sorted(d['report'], key=lambda r: (r[0] != 0, r[0] != 2)): print(M[ok], f'{part:9}', text)
    print('\nошибок', sum(r[0] == 0 for r in d['report']), '| действия:', ', '.join(f'pose{i} = {a}' for i, a in enumerate(d['actions'])) or 'нет'); print('ОТКРОЙ КАЖДЫЙ ЛИСТ:', *(f'{out}/sheet_{g}.png' for g in G), sep='\n  ')
    sys.exit(any(r[0] == 0 for r in d['report']))
