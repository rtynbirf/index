#!/usr/bin/env python3
"""metrics.py — АВТОМАТ живых цифр аккаунта rtynbirf (живёт в репо index).
Каждый час GitHub Actions вызывает его: меряет все репо через API и коммитит
STATUS.md (человекочитаемый реестр) + metrics.json (машинный SSOT).
Токен: env METRICS_TOKEN (PAT, видит всё) или GITHUB_TOKEN (Actions). stdlib only."""
import base64, json, os, sys, time, urllib.request, urllib.error

OWNER = "rtynbirf"
# Урок 2026-12-31 (index#17): мёртвый METRICS_TOKEN (HTTP 401, прогон 52947127796)
# валил ежечасный орган молча с 2026-12-29 — STATUS.md протух, СТОРОЖ (karta) честно
# краснел. Канон порядка: PAT первым, Actions GITHUB_TOKEN — ГРОМКИЙ фолбэк.
# Полнота фолбэка доказана 2026-12-31: GET /user/repos?affiliation=owner = 95 тел,
# приватных 0 = публичный листинг /users/rtynbirf/repos, значит GITHUB_TOKEN видит
# все тела — ложной полноты STATUS нет (диспозиция index#17 исполнена).
SOURCES = [(n, os.environ[n]) for n in ("METRICS_TOKEN", "GITHUB_TOKEN") if os.environ.get(n)]
_src = {"i": 0}
API = "https://api.github.com"

def api(method, path, body=None, retries=3):
    """Живой вызов API. Транзиенты (429/403-вторичный/5xx/сеть) — ретраи с
    бэкоффом; каждый отказ печатается со своим HTTP-кодом (ПРАВДА-2:
    молчаливая смерть крона от одиночного транзиента = ложный красный).
    401/404/422 — не транзиенты, отдаём сразу; 401 при живом следующем
    источнике — громкий фолбэк на него (index#17), не тихий отказ."""
    last_st, last_err = None, None
    for attempt in range(retries):
        name, tok = SOURCES[_src["i"]]
        req = urllib.request.Request(API + path, method=method, headers={
            "Authorization": f"token {tok}", "Accept": "application/vnd.github+json",
            "User-Agent": "rtynbirf-metrics-bot"},
            data=json.dumps(body).encode() if body is not None else None)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
                return r.status, (json.loads(b) if b else None)
        except urllib.error.HTTPError as e:
            last_st, last_err = e.code, None
            print(f"API {method} {path} -> HTTP {e.code} (попытка {attempt + 1}/{retries})", file=sys.stderr)
            if e.code == 401 and _src["i"] + 1 < len(SOURCES):
                _src["i"] += 1
                print(f"источник {name} отклонён (401) — ГРОМКИЙ фолбэк на "
                      f"{SOURCES[_src['i']][0]} (index#17; полнота доказана: приватных тел нет)",
                      file=sys.stderr)
                continue
            if e.code in (401, 404, 422):
                return e.code, None
        except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
            last_err = e
            print(f"API {method} {path} -> сеть: {e} (попытка {attempt + 1}/{retries})", file=sys.stderr)
        time.sleep(5 * (attempt + 1))
    print(f"API {method} {path} -> отказ после {retries} попыток "
          f"(последний код {last_st}, сеть: {last_err})", file=sys.stderr)
    return last_st or 0, None


def main():
    # index#17: METRICS_TOKEN 401 — честная (не молчаливая) деградация на GITHUB_TOKEN.
    # Доказательство охвата: у владельца 95 репо, приватных 0 (замер 2026-12-31) —
    # /users/rtynbirf/repos отдаёт полный список владельца любому валидному токену.
    global TOKEN
    if os.environ.get("METRICS_TOKEN"):
        st, _ = api("GET", f"/users/{OWNER}")
        if st == 401 and os.environ.get("GITHUB_TOKEN"):
            print("METRICS_TOKEN отклонён (HTTP 401) — деградация на GITHUB_TOKEN "
                  "(95/95 репо публичные, приватных 0; доказательство в index#17)")
            TOKEN = os.environ["GITHUB_TOKEN"]

    repos, page = [], 1
    while True:
        st, chunk = api("GET", f"/users/{OWNER}/repos?per_page=100&page={page}")
        if st != 200 or not chunk:
            break
        repos += chunk
        if len(chunk) < 100:
            break
        page += 1
    if not repos:
        print("не удалось получить список репо (ретраи исчерпаны — см. HTTP-коды выше)"); sys.exit(1)
    if len(repos) < 95:
        # fail-closed (план index#17): частичный инвентарь не публикуем никогда.
        print(f"инвентарь неполный: {len(repos)} < 95 (база 2026-12-31, index#17) — "
              "отказываюсь публиковать частичный STATUS/metrics.json"); sys.exit(1)

    items = []
    for r in repos:
        items.append({
            "name": r["name"], "size_kb": r["size"], "archived": r["archived"],
            "fork": r["fork"], "description": (r.get("description") or "").strip(),
            "topics": r.get("topics") or [], "pushed_at": r["pushed_at"][:10],
        })
    items.sort(key=lambda x: (x["archived"], -x["size_kb"]))

    live = [x for x in items if not x["archived"]]
    arch = [x for x in items if x["archived"]]
    mb = lambda kb: kb / 1024.0
    total_kb = sum(x["size_kb"] for x in items)
    now = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())

    # недоделки: топики<3, нет описания, ЖИР>1МБ
    todo = []
    t_short = [x["name"] for x in live if len(x["topics"]) < 3]
    if t_short:
        todo.append(("детелинг", f"topics<3: {len(t_short)} живых — " + ", ".join(t_short[:6]) + ("…" if len(t_short) > 6 else "")))
    no_desc = [x["name"] for x in live if not x["description"]]
    if no_desc:
        todo.append(("детелинг", "нет описания: " + ", ".join(no_desc)))
    fat = [x for x in live if x["size_kb"] > 1024]
    if fat:
        todo.append(("клининг", "FAT>1МБ: " + ", ".join(f"{x['name']} {mb(x['size_kb']):.0f}МБ" for x in fat)))

    L = []
    L.append(f"# STATUS — живой реестр аккаунта rtynbirf")
    L.append("")
    L.append(f"Пересчитано автоматом: **{now}** (cron каждый час). Это не декларация — это замер.")
    L.append("")
    L.append(f"**Репо: {len(items)}** (живых {len(live)}, архив {len(arch)}) · **Вес: {mb(total_kb):.0f} МБ**")
    L.append("")
    L.append("## Живые")
    L.append("")
    L.append("| Репо | МБ | topics | описание, зн | push |")
    L.append("|---|---|---|---|---|")
    for x in live:
        L.append(f"| [{x['name']}](https://github.com/rtynbirf/{x['name']}) | {mb(x['size_kb']):.1f} | {len(x['topics'])} | {len(x['description'])} | {x['pushed_at']} |")
    L.append("")
    L.append("## Недоделки (авто-контроль)")
    L.append("")
    if todo:
        for kind, what in todo:
            L.append(f"- **{kind}:** {what}")
    else:
        L.append("- пусто — всё по канону")
    L.append("")
    L.append(f"## Архив ({len(arch)})")
    L.append("")
    L.append("<details><summary>развернуть</summary>")
    L.append("")
    L.append("| Репо | МБ |")
    L.append("|---|---|")
    for x in arch:
        L.append(f"| {x['name']} | {mb(x['size_kb']):.1f} |")
    L.append("")
    L.append("</details>")
    L.append("")
    L.append("---")
    L.append("Канон правил: [`.github/AGENTS.md`](https://github.com/rtynbirf/.github/blob/main/AGENTS.md) · "
             "SSOT: [`projects.json`](./projects.json) · Протокол клининга v4.")
    status_md = "\n".join(L) + "\n"

    metrics = {"schema": 1, "owner": OWNER, "measured": now,
               "total_repos": len(items), "live": len(live), "archived": len(arch),
               "total_kb": total_kb, "todo": [{"kind": k, "what": w} for k, w in todo],
               "repos": items}

    def commit_all(files, msg):
        """ОДИН коммит на все файлы (Git Data API) — один пуш, одна ковка паспорта.
        Урок 2026-11-17: два contents-PUT = два пуша = два РЕВО-прогона = конфликт
        паспорта (README.md/revo-page.svg) и честный красный стража."""
        st1, ref = api("GET", f"/repos/{OWNER}/index/git/ref/heads/main")
        if st1 != 200 or not ref:
            print(f"git/ref: HTTP {st1}", file=sys.stderr); return False
        base_sha = ref["object"]["sha"]
        st2, base_commit = api("GET", f"/repos/{OWNER}/index/git/commits/{base_sha}")
        if st2 != 200 or not base_commit:
            print(f"git/commits: HTTP {st2}", file=sys.stderr); return False
        base_tree = base_commit["tree"]["sha"]
        tree_items = []
        for path, text in files:
            st3, blob = api("POST", f"/repos/{OWNER}/index/git/blobs",
                            {"content": base64.b64encode(text.encode()).decode(), "encoding": "base64"})
            if st3 not in (200, 201):
                print(f"blob {path}: HTTP {st3}", file=sys.stderr); return False
            tree_items.append({"path": path, "mode": "100644", "type": "blob", "sha": blob["sha"]})
        st4, tree = api("POST", f"/repos/{OWNER}/index/git/trees",
                        {"base_tree": base_tree, "tree": tree_items})
        if st4 not in (200, 201):
            print(f"tree: HTTP {st4}", file=sys.stderr); return False
        st5, commit = api("POST", f"/repos/{OWNER}/index/git/commits",
                          {"message": msg, "tree": tree["sha"], "parents": [base_sha],
                           "committer": {"name": "metrics-bot", "email": "metrics-bot@users.noreply.github.com"}})
        if st5 not in (200, 201):
            print(f"commit: HTTP {st5}", file=sys.stderr); return False
        st6, _ = api("PATCH", f"/repos/{OWNER}/index/git/refs/heads/main",
                     {"sha": commit["sha"], "force": False})
        if st6 != 200:
            print(f"ref update: HTTP {st6} — ветка ушла, нога честная, такт повторит", file=sys.stderr); return False
        print(f"один коммит {commit['sha'][:7]}: STATUS.md + metrics.json — один пуш")
        return True

    ok = commit_all(
        [("STATUS.md", status_md),
         ("metrics.json", json.dumps(metrics, ensure_ascii=False, indent=1))],
        f"metrics: автообновление {now}")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
