[English](README.md) | Русский

# Mind & Craft for OpenCode

mind планирует, craft строит, vision видит, doubt сомневается.

## Идея

- **`mind`** — мозг, отвечающий за планирование и проверку: планирует, принимает решения, пишет файлы задач и управляет исполнителями. Пишет только в `docs/` и работает на модели, выбранной в opencode.
- **`craft`** — инженер-исполнитель: реализует одну задачу или в свежем контексте проверяет и исправляет одно изменение, запускает тесты и коммитит проверенную работу. Никогда не пушит.
- **`vision`** — аналитик изображений: получает пути к изображениям и вопрос, сообщает, что на изображении, как расположены объекты, а также замечания и ограничения. Ничего не меняет.
- **`doubt`** — рецензент фазы: в свежем контексте сверяет законченную фазу со спецификацией, пишет задачи-исправления в `docs/tasks/<phase>-fixes.md` и никогда не исправляет работу сам.

### Известные ограничения

- Файлы `.env` и `.env.*` заблокированы для `read` и `grep` у всех агентов; `*.env.example` остаётся доступен. `craft` может выполнять любую команду shell, поэтому через неё он всё ещё может добраться до заблокированного файла.
- Шаблоны shell «read-only git» в `mind` и `doubt` также допускают ключ `--output` у git, поэтому через них возможна запись из shell.
- Вопрос с git остаётся открытым и ждёт решения владельца.

## Быстрый старт

Нужны OpenCode V2 и Python 3.8+. Инструмент находит `opencode` в PATH или в `~/.opencode/bin/opencode`.

1. Клонируйте репозиторий:
   ```bash
   git clone <repo-url> opencode-agents
   cd opencode-agents
   ```
2. Запустите `./install.sh`. Он создаст `agents.conf` из `agents.example`, выполнит первый deploy (пока это `mind` и `/start`) и предложит установить команду `opencode-agents`. Он спрашивает:
   - `Add the opencode-agents command to your PATH? [y/N]`
   - `Install for every user in /usr/local/bin (uses sudo)? [y/N]`

   По умолчанию ставится в `~/.local/bin`, без sudo. `/usr/local/bin` — отдельный вариант, он требует sudo. Если целевого каталога нет в PATH, установщик допишет строку в `~/.profile`; чтобы команда заработала, откройте новый терминал.
3. Запустите `./agents.py` и назначьте модели (и effort) для `craft`, `vision` и `doubt`. Для `vision` нужна модель, принимающая изображения.
4. В любом проекте выполните `/start` в opencode, чтобы создать `docs/` и `AGENTS.md`, затем общайтесь с `mind`.
5. Выберите `mind` как агента сессии в списке выбора агента (в TUI — `/agents` или **Ctrl+X**, затем **A**). Новая сессия начинается на `build`, а `/start` тоже переключает сессию на `mind`. Чтобы новые сессии начинались на `mind`, задайте `"default_agent": "mind"` в вашем `opencode.jsonc`. `/start` относится к `mind`: когда `mind` выключен, команда не разворачивается, оставшаяся копия завершается ошибкой `Agent not found: mind`, а новые сессии начинаются на `build` — поэтому работайте с `build` или `plan`.

## Цикл и разрешение

`mind` проходит задачи в файлах `docs/tasks/` по одной:
1. **Реализация** — запускает `craft` ровно с одной задачей; тот реализует и не коммитит.
2. **Проверка и исправление** — запускает нового `craft`, который проверяет изменение, исправляет реальные проблемы, запускает тесты и коммитит работу по задаче (сообщение в стиле Conventional Commits, без push).
3. **Исправления и повтор** — ещё проходы, если проблемы остались; реализация и проверка всегда делаются разными исполнителями.
4. **Отметка** — отмечает задачу выполненной в файле задач и переходит к следующей невыполненной.

Когда все задачи фазы готовы, `mind` запускает `doubt` для проверки фазы. Если фаза чистая, ответ — «no fixes needed», а файл не создаётся; иначе задачи-исправления из `docs/tasks/<phase>-fixes.md` проходят тот же цикл. Для работы с UI, вёрсткой и 3D `mind` отправляет скриншоты в `vision` до того, как отметить задачу.

В OpenCode v2.2.0 субагент не может запустить другого (лимит 1), а у встроенного `general` действие `subagent` запрещено. `craft`, `vision` и `doubt` — субагенты, поэтому иерархия остаётся двухуровневой.

### Разрешение

Без явного разрешения никакие изменения кода не начинаются: «implement», «go ahead», «do it», «start the loop», «next task», «next phase». Вопрос, идея, сообщение об ошибке или просьба о ревью — не разрешение; `mind` отвечает текстом или предлагает план либо файлы задач и останавливается. Мелкое исправление может обойтись без файла задачи, но не без разрешения. Не уверены, что это было разрешение? Значит, его не было. «Да» или «go ahead» в ответ на только что предложенное изменение — разрешение только на это изменение. Это правило распространяется на каждого субагента, который может менять файлы (`craft`, `general`), а не только на цикл.

`/start` записывает это разрешение в `AGENTS.md` проекта, в раздел `# Workflow`, поэтому оно действует в каждом проекте, настроенном через `/start`.

## Инструмент настроек

`./agents.py --help`:

```
usage: agents.py [-h] [--config-dir CONFIG_DIR]
                 {models,list,set,enable,disable,deploy} ...

Configure models and effort for this repo's OpenCode agents.

positional arguments:
  {models,list,set,enable,disable,deploy}
    models              show the live model catalog
    list                show agents with state, model and effort
    set                 assign a model and effort to an agent
    enable              enable an agent
    disable             disable an agent
    deploy              write agents and commands to the opencode config dir

options:
  -h, --help            show this help message and exit
  --config-dir CONFIG_DIR
                        opencode config directory (default:
                        ~/.config/opencode)
```

`./agents.py list` (в этом README модели показаны как `provider/model`):

```
craft   on   provider/model  effort: default
doubt   on   (no model)  effort: -
mind    on   uses the model picked in opencode  effort: -
vision  on   (no model)  effort: -  needs image
```

Главный экран:

```
Mind & Craft — agent settings

  1) craft   on   provider/model  effort: default
  2) doubt   on   (no model)  effort: -
  3) mind    on   uses the model picked in opencode  effort: -
  4) vision  on   (no model)  effort: -

  r) refresh models   46 models · 3 providers · fetched just now
  q) quit
```

Число моделей и провайдеров у вас своё; числа в примере взяты с одной машины.

Экран одного агента (`vision`):

```
vision — on
  model    (none)
  effort   –

  1) change model
  2) change effort
  3) back
  4) turn off everywhere
  5) disable in one repo
```

| Команда | Действие |
|---|---|
| `./agents.py` | интерактивное меню |
| `./agents.py list` | агенты с состоянием, моделью и effort; `needs image` помечает агента, которому нужна модель с поддержкой изображений |
| `./agents.py models [filter]` | актуальный каталог: провайдер, модель, варианты, метка image |
| `./agents.py set <agent> <provider/model[#variant]>` | назначить модель и effort с проверкой по каталогу |
| `./agents.py enable <agent>` / `disable <agent>` | включить или выключить везде |
| `./agents.py deploy` | записать включённых агентов и команды в каталог настроек opencode |

`--config-dir <dir>` работает с любой командой (по умолчанию `~/.config/opencode`). `set`, `enable` и `disable` только сохраняют настройки. Применяют их `deploy` или изменение в меню; меню сразу сохраняет и разворачивает изменения, печатает `Applied.` и затем сводку deploy.

`deploy` записывает агента, если он включён и (для назначаемых агентов) у него есть модель; команда разворачивается, только пока развёрнут агент, указанный в её `agent:`. В сводке используются `-> <model>`, `-> (no model)` и `-> off`:

```
craft -> provider/model
doubt -> (no model)
mind -> default
vision -> (no model)
start -> mind
Reloaded opencode configuration.
```

В сводке `mind -> default` — не назначаемый агент: он развёрнут и работает на модели, выбранной в opencode.

В OpenCode v2.2.0 фоновая служба держит старые файлы агентов до `opencode reload`; инструмент запускает его после каждого deploy. Standalone-сессии читают свежие файлы сразу. Перезапуск не нужен. С `--config-dir` перезагрузка не запускается.

## Отключение

- **Везде:** `./agents.py disable <agent>` и `enable <agent>` только сохраняют изменения; чтобы применить их, выполните `./agents.py deploy`. Изменение в меню разворачивается сразу. Выключенный агент не разворачивается. Если выключить `mind`, вместе с ним уйдёт и `/start`, потому что команда разворачивается, только пока развёрнут её агент; вместо этого работайте с `build` или `plan`.
- **В одном репозитории, мягко:** добавьте имя в строку `Disabled:` в разделе `# Subagents` файла `AGENTS.md` этого репозитория. `mind` никогда не запускает агента из этой строки; если нужного агента нет, `mind` обходится без него и сообщает об этом. Пункт меню «disable in one repo» спрашивает путь и дописывает строку:

  ```markdown
  # Subagents

  Disabled: vision
  ```

- **В одном репозитории, жёстко:** жёсткий переключатель — `agents.<id>.disabled: true` в файле `.opencode/opencode.jsonc` этого репозитория. Глобально развёрнутый агент там исчезает:

  ```jsonc
  { "agents": { "vision": { "disabled": true } } }
  ```

  Меню печатает этот фрагмент после записи строки `Disabled:`.

## Свой агент

Агент — это markdown-файл в `agents/` с frontmatter в формате V2: `description`, `mode`, `model` (необязательно) и `permissions`; имя агента берётся из имени файла. `./agents.py` понимает два маркера в строке `model:`:

- `model: {{MODEL}}` — на место `{{MODEL}}` deploy подставляет модель, назначенную вами в `./agents.py`. С ним агент назначаемый: `./agents.py` управляет его моделью, `set` назначает её, а разворачивается агент, только когда модель у него есть.
- `model: {{MODEL}}  # needs: image` — комментарий `# needs: image` помечает агента, чья модель должна принимать изображения. `./agents.py` отклонит модель без поддержки изображений, deploy удалит комментарий, а `list` покажет `needs image`.

Файл без `{{MODEL}}` не назначаемый: `./agents.py set` откажет, а deploy ничего не подставляет. Такой агент разворачивается всегда, когда он включён; если строки `model:` нет, opencode запускает его на модели сессии, как `mind`.

Минимальный файл:

```markdown
---
description: Что делает этот агент
mode: subagent
model: {{MODEL}}
permissions:
  - action: read
    resource: "*"
    effect: allow
---

Промпт агента.
```

`mode: subagent` — для агента, которого запускает другой агент; `mode: primary` — для агента, на которого вы переключаетесь сами, как на `mind`.

Ещё две вещи нужно поправить вручную:

- **Разрешить `mind` его запускать.** `mind` запускает только имена из блока разрешений `subagent` в `agents/mind.md`: `craft`, `doubt`, `vision` и встроенные `explore` и `general`. Пока нового имени там нет, `mind` не сможет запустить агента. `tests/test_prompt_files.py` закрепляет этот список (`test_subagent_allowlist`) и допустимые ключи frontmatter в `agents/` и `commands/` (`test_frontmatter_has_no_v1_or_temperature_keys`), поэтому в том же изменении нужно поправить и тест.
- **Добавить команду, если она нужна.** Команда — это `commands/<name>.md` с `description` и `agent: <name>` во frontmatter. Она разворачивается, только пока развёрнут указанный в ней агент.

Затем выполните `./agents.py deploy`, чтобы opencode увидел нового агента, обновлённый `mind` и команду.

## Переход с set-models.sh

Старого исполнителя звали `hands`. Новый инструмент никогда не удаляет файлы, которые сам не разворачивал, поэтому один раз удалите `~/.config/opencode/agents/hands.md` вручную. Старый файл `models` заменён на `agents.conf` (создаётся из `agents.example`); назначьте модель для `craft` заново в `./agents.py`. При первом deploy, когда манифеста ещё нет, существующие одноимённые файлы — например, старые `mind.md` или `start.md` — копируются в `.tmp/deploy-backup-<timestamp>/` перед перезаписью.

## Файлы

- `agents/mind.md`, `agents/craft.md`, `agents/vision.md`, `agents/doubt.md` — описания агентов.
- `commands/start.md` — команда `/start` для создания структуры проекта.
- `agents.py` — инструмент настроек и deploy.
- `agents.example` — отслеживаемый шаблон настроек.
- `agents.conf` — в `.gitignore`, создаётся `install.sh` или `agents.py`; хранит назначения моделей и список выключенных.
- `install.sh` — первый deploy и опциональная команда `opencode-agents`.
- `README.md`, `README.ru.md` — английская версия и этот файл.
- `tests/` — модульные тесты.
- `docs/` — спецификация, план, файлы задач и записи проверок.

## Устаревшая ветка

В ветке `dark-factory-roles` хранится только старый многоагентный вариант («Dark Factory»), на коммите `d41991c`. Более раннего варианта с одним агентом (`loop`) в ней нет; он сохранился только в истории `main`.
