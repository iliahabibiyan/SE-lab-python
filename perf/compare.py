"""The tables "before and after" of session 11, made from the result files, so that no number is typed by hand.

For every pair of names the script takes the median of each metric over the runs of that name
(perf/results/<name>-<time>.json) and prints a table. With --write the tables go into docs/performance.md and
docs/reports/session-11.md, between the markers <!-- compare:begin --> and <!-- compare:end -->:

    python3 perf/compare.py            # only print
    python3 perf/compare.py --write    # print, and write into the two documents
"""

import json
import re
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "perf" / "results"
PRESSURE = ("baseline-600", "after-600")  # the rate of pressure of docs/performance.md, section 2.3
REQUIREMENT = ("baseline-50", "after-50")  # the rate of the requirement
BEGIN, END = "<!-- compare:begin -->", "<!-- compare:end -->"


def load(name: str) -> list[dict]:
    files = sorted(RESULTS.glob(f"{name}-20*.json"))
    if not files:
        sys.exit(f"No result files named {name}-<time>.json in {RESULTS}")
    return [json.loads(f.read_text(encoding="utf-8")) for f in files]


def median(rows: list[dict], key: str) -> float:
    return statistics.median(row[key] for row in rows)


def number(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


def change(before: float, after: float) -> str:
    return "—" if before == 0 else f"{(after - before) / before:+.1%}"


def met(rows: list[dict]) -> str:
    return f"{sum(1 for row in rows if row['nfr_met'])} از {len(rows)}"


def table(title: str, before: list[dict], after: list[dict]) -> str:
    lines = [
        f"### {title}",
        "",
        f"| متریک (میانه‌ی اجراها؛ پیش {len(before)} اجرا، پس {len(after)} اجرا) | پیش | پس | تغییر |",
        "|---|---|---|---|",
    ]
    for label, key in (
        ("p50 (ms)", "p50_ms"),
        ("p95 (ms)", "p95_ms"),
        ("p99 (ms)", "p99_ms"),
        ("Throughput (req/s)", "throughput_rps"),
        ("dropped_iterations", "dropped_iterations"),
    ):
        b, a = median(before, key), median(after, key)
        lines.append(f"| {label} | {number(b)} | {number(a)} | {change(b, a)} |")
    b, a = median(before, "error_rate"), median(after, "error_rate")
    lines.append(f"| نرخ خطا | {b:.2%} | {a:.2%} | — |")
    lines.append(f"| اجراهایی که الزام را برآورده کردند | {met(before)} | {met(after)} | — |")
    return "\n".join(lines)


def report_row() -> str:
    before, after = load(PRESSURE[0]), load(PRESSURE[1])
    ok = all(row["nfr_met"] for row in after)
    rate = int(after[0]["offered_rps"])
    return "\n".join(
        [
            "| الزام | نرخ و حجم داده | p95 پیش | p95 پس | Throughput پیش و پس | وضعیت الزام |",
            "|---|---|---|---|---|---|",
            f"| ACC-NFR-01: p95 زیر 100ms در 50 req/s | {rate} req/s (12 برابر الزام)، 100٬000 کاربر و 200٬000 حساب "
            f"| {number(median(before, 'p95_ms'))} ms | {number(median(after, 'p95_ms'))} ms "
            f"| {number(median(before, 'throughput_rps'))} به {number(median(after, 'throughput_rps'))} req/s "
            f"| {'برآورده شد' if ok else 'برآورده نشد'} |",
        ]
    )


def put(path: Path, text: str) -> None:
    content = path.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(BEGIN) + ".*?" + re.escape(END), re.DOTALL)
    if not pattern.search(content):
        sys.exit(f"{path} has no {BEGIN} ... {END} markers")
    path.write_text(pattern.sub(lambda _: f"{BEGIN}\n{text}\n{END}", content, count=1), encoding="utf-8")


def main() -> None:
    pressure = table("نرخ فشار: 600 req/s (هر اجرا با ری‌استارت `s1`)", load(PRESSURE[0]), load(PRESSURE[1]))
    requirement = table("نرخ الزام: 50 req/s", load(REQUIREMENT[0]), load(REQUIREMENT[1]))
    performance = f"{pressure}\n\n{requirement}"
    print(performance, "\n")
    print(report_row())
    if "--write" in sys.argv:
        put(ROOT / "docs" / "performance.md", performance)
        put(ROOT / "docs" / "reports" / "session-11.md", report_row())
        print("\nWritten into docs/performance.md and docs/reports/session-11.md")


if __name__ == "__main__":
    main()
