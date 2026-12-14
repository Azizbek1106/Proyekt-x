"""Check ROADMAP.md (20 modules x 25 tasks) and refresh its summary table.

python3 docs/ciber-trade/roadmap.py           # rewrite the summary block
python3 docs/ciber-trade/roadmap.py --check   # fail if the plan or summary is out of date
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROADMAP = Path(__file__).with_name("ROADMAP.md")
MODULES = 20
PER_MODULE = 25
STATUSES = {"✅": "bajarildi", "🟡": "qisman", "⬜": "yo'q", "🔒": "sizdan kerak", "⏸": "keyinroq"}
START, END = "<!-- SUMMARY:START -->", "<!-- SUMMARY:END -->"

MODULE_RE = re.compile(r"^## (\d+)\. (.+)$")
TASK_RE = re.compile(r"^- (\S+) \*\*(\d+)\.(\d+)\*\* ")


def parse(text: str) -> list[tuple[int, str, list[str]]]:
    modules: list[tuple[int, str, list[str]]] = []
    errors: list[str] = []
    for line in text.splitlines():
        if m := MODULE_RE.match(line):
            modules.append((int(m[1]), m[2], []))
        elif m := TASK_RE.match(line):
            status, mod, num = m[1], int(m[2]), int(m[3])
            if not modules or modules[-1][0] != mod:
                errors.append(f"{mod}.{num:02d} is outside module {mod}")
                continue
            if status not in STATUSES:
                errors.append(f"{mod}.{num:02d} has an unknown status {status!r}")
            if num != len(modules[-1][2]) + 1:
                errors.append(f"{mod}.{num:02d} is out of order")
            modules[-1][2].append(status)
    if [m[0] for m in modules] != list(range(1, MODULES + 1)):
        errors.append(f"expected modules 1..{MODULES}, got {[m[0] for m in modules]}")
    errors += [
        f"module {n} has {len(t)} tasks, expected {PER_MODULE}" for n, _, t in modules if len(t) != PER_MODULE
    ]
    if errors:
        sys.exit("ROADMAP.md: " + "; ".join(errors))
    return modules


def summary(modules: list[tuple[int, str, list[str]]]) -> str:
    head = "| # | Modul | " + " | ".join(STATUSES) + " |"
    rows = [head, "|" + "---|" * (len(STATUSES) + 2)]
    total = dict.fromkeys(STATUSES, 0)
    for num, name, tasks in modules:
        counts = [tasks.count(s) for s in STATUSES]
        for s, c in zip(STATUSES, counts, strict=True):
            total[s] += c
        rows.append(f"| {num} | {name} | " + " | ".join(map(str, counts)) + " |")
    rows.append("| | **Jami** | " + " | ".join(f"**{c}**" for c in total.values()) + " |")
    done = total["✅"]
    all_tasks = MODULES * PER_MODULE
    legend = ", ".join(f"{k} {v}" for k, v in STATUSES.items())
    return "\n".join(
        [
            START,
            f"**Holat:** {done} / {all_tasks} bajarildi, {total['🟡']} qisman, {total['⬜']} qilinmagan, "
            f"{total['🔒']} sizga bog'liq, {total['⏸']} keyinroq. ({legend})",
            "",
            *rows,
            END,
        ]
    )


def main() -> None:
    text = ROADMAP.read_text(encoding="utf-8")
    block = summary(parse(text))
    pattern = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
    if not pattern.search(text):
        sys.exit(f"ROADMAP.md: summary markers {START} … {END} are missing")
    new = pattern.sub(lambda _: block, text, count=1)
    if "--check" in sys.argv:
        if new != text:
            sys.exit("ROADMAP.md: summary is stale, run python3 docs/ciber-trade/roadmap.py")
        print(f"ROADMAP.md OK: {MODULES} modules x {PER_MODULE} tasks")
        return
    ROADMAP.write_text(new, encoding="utf-8")
    print(block)


if __name__ == "__main__":
    main()
