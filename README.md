# Low-poly 3D персонажи: скилл для Claude

![Путешественница и Луна, обе модели сделаны по этому скиллу](images/banner.png)

Скилл учит Claude делать лоу поли персонажей в Blender по рисунку: дал лист персонажа, получил готовый `.blend` с текстурой. Модель строится с нуля кодом, без скачанных заготовок и генераторов 3D.

*In English: a Claude skill that builds low-poly 3D characters in Blender from a character sheet: mesh, texture, optional rig and walk cycle, with a mandatory self-check. The instructions inside are written in Russian.*

## Что умеет

- **Модель по листу или одной картинке.** Не больше 1000 треугольников на персонажа, если не попросить другое число.
- **Части тела отдельными объектами:** голова, шея, туловище, руки, кисти, штаны, ноги, ступни. Так проще анимировать.
- **Одна текстура, упакованная в файл.** Глаза, швы, складки и ремни нарисованы, а не вылеплены.
- **Скелет, Т-поза, ходьба и поза с картинки,** если попросить.
- **Два стиля текстуры:** обычный гладкий и PS1. Переключаются командой `/style`. В PS1 лицо обычно нужно подправить по пикселям, скилл это знает.
- **Проверка перед показом.** Скрипты ищут дыры в сетке, руки сквозь куртку, вывернутые ступни, лишние треугольники и сравнивают модель с рисунком.
- **Чиби, маски, оружие, шляпы, рога, хвосты, юбки:** для них есть отдельные правила.

## Примеры работ

Обеих сделал по этому скиллу обычный чат Claude.

### Путешественница

Слева лист персонажа, справа модель. 994 треугольника.

![Лист путешественницы и модель по нему](images/traveller-sheet-model.png)

Со всех сторон, с текстурой и сеткой:

![Путешественница со всех сторон](images/traveller-views.png)

### Луна

Самая первая проба, 1408 треугольников. После неё в скилле появились предел в 1000 треугольников и строгая проверка вида сбоку.

![Лист Луны и модель по нему](images/luna-sheet-model.png)

![Луна со всех сторон](images/luna-views.png)

## Что нужно

- [Claude Code](https://claude.com/claude-code)
- [Blender](https://www.blender.org/download/) 3.6 или новее
- Python 3 с библиотеками Pillow и NumPy: `pip install pillow numpy`

Проверено на Windows с Blender 3.6. Если скрипты не находят Blender сами, укажи путь к нему в переменной `BLENDER`.

## Установка

Нужно скопировать папки `lowpoly-character` и `style` в папку скиллов Claude.

**Windows (PowerShell):**

```powershell
git clone https://github.com/elp24642-max/lowpoly-3d-character-skill
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
Copy-Item -Recurse -Force lowpoly-3d-character-skill\lowpoly-character, lowpoly-3d-character-skill\style "$HOME\.claude\skills\"
```

**macOS и Linux:**

```bash
git clone https://github.com/elp24642-max/lowpoly-3d-character-skill
mkdir -p ~/.claude/skills
cp -r lowpoly-3d-character-skill/lowpoly-character lowpoly-3d-character-skill/style ~/.claude/skills/
```

Потом открой новый чат в Claude Code, чтобы скилл появился в списке.

## Как пользоваться

Прикрепи рисунок и напиши обычными словами:

> Сделай лоу поли персонажа по этому листу

> Добавь скелет и ходьбу

> Поставь его в позу с картинки

| Команда | Что делает |
|---|---|
| `/lowpoly-character` | Включает скилл вручную |
| `/style` | Показывает, какой стиль сейчас выбран |
| `/style пс1` | Следующие модели в стиле PS1 |
| `/style гладкий` | Обратно к обычному |

**Какой лист лучше:** персонаж в полный рост спереди, сбоку и сзади, руки чуть в стороны, фон ровный. По одной картинке тоже получится, но спину Claude придумает сам.

## Что внутри

| Папка | Что там |
|---|---|
| [`lowpoly-character/SKILL.md`](lowpoly-character/SKILL.md) | Главные правила и порядок работы |
| [`lowpoly-character/references`](lowpoly-character/references) | Как строить части тела, текстуру, движение, список проверки и разбор ошибок |
| [`lowpoly-character/scripts`](lowpoly-character/scripts) | Проверка модели, сверка с рисунком, лист для показа, смена стиля, походка |
| [`lowpoly-character/examples`](lowpoly-character/examples) | Тестовая модель как образец сетки и заготовка лица |
| [`style`](style) | Команда `/style` |

«Автор» в правилах это тот, кто просит модель, то есть ты.

## Чего ждать

Это помощник, а не кнопка «готово». Рассчитывай на пару кругов правок, особенно со сложным персонажем. Проверка ловит ошибки сетки, но не вкус, так что посмотри модель со всех сторон сам.
