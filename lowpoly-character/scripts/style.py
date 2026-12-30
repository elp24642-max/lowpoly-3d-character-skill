"""Смена стиля готовой модели.
python style.py персонаж.blend пс1            -> персонаж-пс1.blend и персонаж-пс1.png рядом
python style.py персонаж.blend пс1 128        -> то же с текстурой 128x128 (можно 64, 128, 256, 512)
python style.py персонаж-пс1.blend гладкий    -> скажет, где лежит гладкая версия
python style.py персонаж.blend                -> стиль из настройки
python style.py выбрать пс1                   -> запомнить стиль для всех следующих моделей
python style.py список                        -> какие стили есть и какой выбран
Исходный файл не меняется. Форма, скелет и анимации остаются теми же, меняются только развёртка и текстура.
Ручные правки по пикселям: персонаж-пс1-правки.png (того же размера, пустое прозрачное), накладываются сами при каждой пересборке."""
import sys, os, re, subprocess, tempfile
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); sys.stdout.reconfigure(encoding='utf8')
STYLES = {'гладкий': ('ровные цвета и чистые линии, большая текстура, обычный вид', ('гладкий', 'обычный', 'плоский', 'flat', 'smooth', 'default')),
          'пс1': ('одна страница 256x256, до 48 цветов, видимые пиксели, тени нарисованы на текстуре', ('пс1', 'ps1', 'psx', 'псх', 'ретро', 'пиксельный'))}
def find_style(t):
    """Понимает «пс1», «PS1», «пс1 128». Возвращает (стиль или None, размер или None)"""
    w = re.sub(r'[#/=:,]', ' ', t.lower()).split(); z = next((int(x) for x in w if x in ('64', '128', '256', '512')), None); return next((n for n, (_, a) in STYLES.items() for x in w if x in a), None), z
CFG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'настройка-стиля.txt')
def current():
    """Выбранный автором стиль, без настройки гладкий"""
    return (open(CFG, encoding='utf8').read().strip() if os.path.exists(CFG) else '') or 'гладкий'
def table(): c = find_style(current())[0]; print('Стили:', *(f'  {"*" if n == c else " "} {n}: {d}' for n, (d, _) in STYLES.items()), sep='\n'); print('Сейчас выбран:', current())
if __name__ == '__main__':
    A = sys.argv[1:]
    if A and A[0] == 'выбрать':
        st, size = find_style(' '.join(A[1:]))
        if not st: print('Не знаю такого стиля:', ' '.join(A[1:]) or '(не назван)'); table(); sys.exit(1)
        open(CFG, 'w', encoding='utf8').write(st + (f' {size}' if size and size != 256 and st != 'гладкий' else '')); print('Выбран стиль:', current()); sys.exit()
    if not A or not A[0].endswith('.blend'): table(); sys.exit()
    src = os.path.abspath(A[0]); st, size = find_style(' '.join(A[1:]) or current())
    if not os.path.exists(src): sys.exit('Нет файла ' + src)
    if not st: print('Не знаю такого стиля:', ' '.join(A[1:]) or '(не назван)'); table(); sys.exit(1)
    base = re.sub(r'-(пс1)(-\d+)?$', '', src[:-6]); flat = base + '.blend'
    if st == 'гладкий': sys.exit(0 if os.path.exists(flat) and not print('Гладкая версия:', flat) else 'Гладкой версии рядом нет: ' + flat)
    if src != flat:
        if not os.path.exists(flat): sys.exit('Стиль делается из гладкой версии, а её рядом нет: ' + flat)
        print('Беру гладкую версию:', flat)
    size = size or 256; out = f'{base}-{st}' + ('' if size == 256 else f'-{size}'); from verify import find_blender
    if os.path.exists(out + '.blend') and not os.path.exists(out + '-развёртка.txt'): sys.exit(f'Не затираю: {out}.blend сделан не этим скриптом. Убери его в папку v1-… и запусти снова')
    r = subprocess.run([find_blender(), '-b', flat, '-P', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'style_blender.py'), '--', out, str(size)], capture_output=True, text=True, encoding='utf8', errors='replace'); L = [l[2:] for l in r.stdout.splitlines() if l.startswith('> ')]; print(*L, sep='\n')
    if not L or not L[-1].startswith('готово'): sys.exit('Не дошло до конца:\n' + (r.stdout + r.stderr)[-2500:])
    print('ДАЛЬШЕ: verify.py на новый файл, открыть все листы, лицо поправить руками, если пиксели легли криво'); sys.exit(any(l.startswith('ОШИБКА') for l in L))
