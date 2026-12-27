# AGENTS.md — память проекта

Портфолио и рабочий инструментарий Владимира Анисимова (r1aven15, Красноярск).
Фриланс на удалёнке: посты о технике с инфографикой для Telegram-каналов магазинов.

## Ссылки

- Портфолио: https://r1aven15.github.io/tech-posts-portfolio/
- Репозиторий: https://github.com/r1aven15/tech-posts-portfolio (ветка `main`, Pages собирается сам)
- Бот: @Helping19_bot (Telegram), токен в секрете GitHub `TG_BOT_TOKEN`

## Что здесь лежит

| Путь | Что это |
|---|---|
| `posts/<NN>-<товар>/` | работа: `post.md` (текст) + `cover.png` (инфографика 1080×1350) |
| `assets/gallery.template.html` | шаблон страницы, плейсхолдеры `{{POSTS}}`, `{{COUNT}}` |
| `scripts/build_gallery.py` | собирает `index.html` и таблицу в README из `posts/*/post.md` |
| `scripts/reply.py` | шаблоны откликов: `build_offer()` для площадок, `build_reply()` для Telegram, `detect_kind()` |
| `scripts/radar.py` | поиск по публичным Telegram-каналам (`t.me/s/`), свежесть, стоп-слова |
| `scripts/radar_web.py` + `scripts/feeds.py` | заказы с FL.ru RSS (с GitHub-раннера открывается, из песочницы 403) |
| `scripts/push_digest.py` | рассылка: `next_batch()`, `card()`, `remember_sent()`, флаг `--dry` |
| `scripts/bot_inbox.py` | бот: `/start`, `/day`, `/price`, `/brief`, кнопка «Ещё 3 заказа», предупреждение о разводах |
| `scripts/daily.py`, `scripts/new_order.py` | пачка откликов, папка заказа с брифом |
| `radar/channels.txt`, `radar/keywords.txt` | каналы и слова с весами (минус — стоп-слово) |
| `kwork/listings.md` | три готовых кворка с ценами |
| `pipeline/where-to-look.md`, `pipeline/bot-hosting.md` | где искать заказы, как живёт бот |
| `.agents/skills/` | подключённые навыки (см. ниже) |

## Сборка и проверка

```bash
python3 scripts/build_gallery.py          # пересобрать index.html и README
python3 scripts/radar.py --days 14        # поиск по каналам → radar/latest.json
python3 scripts/radar_web.py --print      # заказы с площадок (нужен доступ к fl.ru: только GitHub Actions)
python3 scripts/push_digest.py --dry      # посмотреть карточки, ничего не отправляя
```

Скриншот страницы без браузера-окна:

```bash
chromium --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
  --window-size=1280,2400 --virtual-time-budget=8000 \
  --screenshot=/tmp/page.png "file:///workspace/project/index.html"
```

## GitHub Actions

- `bot.yml` — смена 335 минут каждые 6 часов, перезапуск на пуш в `main` (`cancel-in-progress`), секреты `TG_BOT_TOKEN`, `GH_PAT`.
- `radar.yml` — рассылка по расписанию 08/14/20 по Красноярску; без `chat_id` печатает карточки в лог (`--dry`).
- `probe.yml` — ручная проверка площадок.

## Дизайн портфолио

Направление — технический паспорт изделия: сериф Literata (единственная гарнитура, есть кириллица),
IBM Plex Mono для данных, тонкие линейки, точечные выноски, оранжевый `#d8401c` только как сигнал.
Работы — строки каталога, а не одинаковые карточки. Нет нумерации 01/02 ради декора,
нет капса в подписях, нет выделенного цветом слова в заголовке.

Правила, которых держимся (из навыков `frontend-design` и `web-design-guidelines`):
alt у картинок, `:focus-visible`, skip-link, `aria-live` для «скопировано», `aria-expanded` у раскрытия,
`prefers-reduced-motion`, анимация только `transform`/`opacity`, контраст текста не ниже 4.5:1.


## Что уже в портфолио

Страницы:
- `index.html` — главная, собирается из `posts/*/post.md` скриптом `scripts/build_gallery.py`
- `card-maker/` — генератор карточки: поля → canvas → PNG 1080×1350, без сервера
- `demo/remont/` — демо-лендинг строительной бригады, заявка уходит в Telegram
- `text-check/` — проверка русского текста на штампы и длинные предложения
- `kp.pdf` — коммерческое предложение на две страницы, собирается из `assets/kp.html`

Восемь работ: шесть постов 1080×1350, карточка маркетплейса 1200×1600, сравнение моделей.

## Как собрать

```bash
python3 scripts/build_gallery.py      # index.html + таблица в README
bash scripts/render.sh                # PNG-обложки из posts/*/cover.html
bash scripts/render.sh marketplace    # только один пост
chromium --headless=new --no-pdf-header-footer \
  --print-to-pdf=kp.pdf assets/kp.html   # КП
```

Формат обложки берётся из `posts/<slug>/cover.size` (по умолчанию 1080x1350).

## Автоматизация поиска заказов

```bash
python3 scripts/radar.py          # Telegram-каналы из radar/channels.txt
python3 scripts/radar_web.py      # FL.ru + Kwork (проекты покупателей)
python3 scripts/make_reply.py 3   # готовый отклик в outbox/
python3 scripts/report.py         # откуда лиды, что с откликами
python3 scripts/report.py --sent <url>
python3 scripts/report.py --status <url> won
python3 scripts/check_channels.py  # какие каналы живые и сколько дают заказов
python3 scripts/push_digest.py --dry   # сводка + 3 отклика, без отправки
python3 scripts/push_digest.py         # отправить в Telegram (TG_BOT_TOKEN, TG_CHAT_ID)
```

Под каждым заказом в боте кнопка «Откликнулся»: пишет url в `radar/applied.json`,
в облаке дублирует через `gh_save`, и заказ больше не приходит.
Дайджест сам прикидывает месячный доход, если в тексте есть цена за пост и объём.

Проверено 27.12.2026: Habr Freelance закрылся, Weblancer отдаёт 404.
Kwork не даёт RSS, но публичная лента проектов отдаёт JSON в `window.stateData` —
парсим оттуда (`feeds.kwork`), вход не нужен.
Profi.ru заказы показывают только после регистрации специалиста — не берём.
Новые источники добавлять только те, где можно откликнуться, а не только прочитать.

## Подключённые навыки

Тексты:
- `copywriting` — структура и приёмы продающего текста
- `taste-copywriting` — язык интерфейсов: кнопки, заголовки, описания
- `humanize-ru` — свой навык: убирает машинные штампы, есть скрипт `check.py`
- `seo-audit` — проверка текста и страницы под поиск

Дизайн:
- `frontend-design` — визуальное направление и типографика
- `web-design-guidelines` — аудит доступности и UX по правилам Vercel

Работа с заказчиком:
- `research` — собрать факты до написания
- `to-spec` — превратить переписку в ТЗ
- `verification-before-completion` — проверка перед сдачей
- `handoff` — передача задачи в новый чат

Документы:
- `pdf`, `docx`, `xlsx` — КП, договор, смета в нужном формате
- `skill-creator` — создание новых навыков

Не ставили: `design-taste-frontend` из leonxlnx/taste-skill — в нём есть блок `hooks`
с запуском стороннего скрипта при остановке агента. Нам это не нужно, риск лишний.

## Честность — жёсткое правило

Владимир начинающий. В портфолио и откликах нельзя писать «пять лет опыта».
Правильная подача: ИИ как инструмент, структура и проверка цифр свои, первый пост бесплатно.
Заказы с прямым запретом ИИ («без нейросетей», «вайбкодер») — пропускаем, их отсекает `radar_web.py`.
Схемы «депозит за трудоустройство» — развод, бот предупреждает, в рассылку не попадают.

## Что в работе

- [ ] Владимир регистрируется на FL.ru (капча не грузится — пробует с компьютера, без VPN и блокировщика)
- [ ] `/start` боту, чтобы рассылка знала `chat_id`
- [ ] Добавить 3 работы других жанров: карточка для маркетплейса, пост-подборка, чистый текст
- [ ] Ответить заказчику по лендингу «ПРО.РЕМОНТ» (@nina_matveeva_zeli) — отклик отправлен, ждём ответ
- [ ] Kwork: заказ «чат-бот в Salebot» — берём только если оплата уже подключена у заказчика
- [ ] Прогнать все посты через `humanize-ru/check.py` и переписать найденные места

## Как продолжить в новом чате

1. Прочитать этот файл и `README.md`.
2. Проверить `git log --oneline -5` — что сделано последним.
3. Навыки уже в репозитории: `.agents/skills/*` подхватываются автоматически.
4. Секреты не в коде: `TG_BOT_TOKEN`, `GH_PAT` — в GitHub Secrets.
