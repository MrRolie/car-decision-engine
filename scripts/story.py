"""Build docs/story/: four charts and STORY.md, every number taken from the engine on the worked example.

Run from the repo root:  uv run --with matplotlib python scripts/story.py
A contributor tool, not part of the engine: nothing on a user's path depends on it.
"""

import tomllib
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

from cde import report, scenario  # noqa: E402
from cde.engine import central_values, evaluate_choice  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "story"
EXAMPLE = ROOT / "examples" / "keep-or-replace.toml"

# reference palette, light mode (validated: blue and orange pass CVD and normal-vision separation;
# orange is below 3:1 on white, so every orange mark is direct-labelled)
BLUE, ORANGE = "#257de0", "#f47230"
TEXT, TEXT2, GRID, SURFACE = "#191919", "#666666", "#e6e6e6", "#ffffff"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": TEXT, "axes.labelcolor": TEXT2,
    "axes.edgecolor": GRID, "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.spines.top": False,
    "axes.spines.right": False, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.dpi": 160,
})


def money(x):
    return f"-${-x:,.0f}" if x < 0 else f"${x:,.0f}"


def hbars(ax, labels, values, color, fmt=money):
    """Horizontal bars, thin, rounded data-end, square at the baseline, value at the tip."""
    ys = list(range(len(labels)))[::-1]
    span = max(abs(v) for v in values) or 1
    for y, v in zip(ys, values):
        h = 0.42
        ax.add_patch(FancyBboxPatch((min(0, v), y - h / 2), abs(v), h,
                                    boxstyle=f"round,pad=0,rounding_size={min(0.08 * span, abs(v) / 2)}",
                                    mutation_aspect=h / span * 6, color=color, linewidth=0))
        if v:  # square the baseline end
            ax.add_patch(plt.Rectangle((0 if v > 0 else v * 0.5, y - h / 2), abs(v) * 0.5, h, color=color, lw=0))
        ax.text(v + (0.015 * span if v >= 0 else -0.015 * span), y, fmt(v), va="center",
                ha="left" if v >= 0 else "right", color=TEXT, fontsize=10)
    ax.set_yticks(ys)
    ax.set_yticklabels(labels)
    ax.tick_params(axis="y", length=0)
    lo = min(0, min(values))
    ax.set_xlim(lo - (0.25 * span if lo < 0 else 0), max(values) * 1.28 if max(values) > 0 else 0.1 * span)
    ax.set_ylim(-0.6, len(labels) - 0.4)
    ax.axvline(0, color=TEXT2, lw=1)
    ax.xaxis.grid(True, color=GRID, lw=1)
    ax.set_axisbelow(True)
    ax.spines["left"].set_visible(False)
    ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(4))
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: compact(x)))


def compact(x):
    if abs(x) >= 10_000:
        return f"-${-x / 1000:,.0f}K" if x < 0 else f"${x / 1000:,.0f}K"
    return money(x)


def short(name):
    return (name.replace("Keep the 2006 Toyota Corolla", "Keep the 2006 Corolla")
            .replace("No car: rent and car-share", "No car (rent, share)"))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sc = scenario.load(EXAMPLE)
    out = report.run(sc)
    ch = out["choices"]  # sorted cheapest first
    ver = out["verdict"]

    # 1. the yearly cost, cheapest first
    fig, ax = plt.subplots(figsize=(8, 3.4))
    hbars(ax, [short(c["name"]) for c in ch], [c["per_year"] for c in ch], BLUE)
    ax.set_title("True cost per year, in today's dollars, over 5 years", loc="left", fontsize=12, pad=12)
    ax.text(0, -0.28, f"Verdict: {ver['state']}. The two cheapest are {money(ver['gap_per_year'])} a year apart.",
            transform=ax.transAxes, color=TEXT2, fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "act1_the_yearly_cost.png")
    plt.close(fig)

    # 2. cash out against true cost: two panels, same order
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 3.4), sharey=True)
    names = [short(c["name"]) for c in ch]
    hbars(a1, names, [c["cash_out"]["day_one"] for c in ch], BLUE)
    a1.set_title("Cash out on day one", loc="left", fontsize=11)
    hbars(a2, names, [c["per_year"] for c in ch], BLUE)
    a2.set_title("True cost per year (after resale)", loc="left", fontsize=11)
    a2.tick_params(axis="y", labelleft=False)
    fig.suptitle("What you pay up front is not what it costs", x=0.02, ha="left", fontsize=12)
    fig.text(0.02, 0.01, "Day one is after selling the Corolla; a negative figure is cash in hand.", color=TEXT2,
             fontsize=9)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(OUT / "act2_cash_out_vs_true_cost.png")
    plt.close(fig)

    # 3. keep or buy: the break-even on the old car's repairs (the case without the no-car choice)
    raw = tomllib.loads(EXAMPLE.read_text())
    raw["choices"] = [c for c in raw["choices"] if c["how"] != "rent"]
    sc3 = scenario.build(raw)
    out3 = report.run(sc3)
    kb = out3["verdict"]["keep_break_even"]
    keep = sc3.choices[0]
    rival = next(c for c in sc3.choices if c.name == kb["against"])
    v0 = central_values(sc3)
    xs = list(range(0, 6001, 250))
    yk = [evaluate_choice(sc3, keep, {**v0, "car.current.upkeep": x})["per_year"] for x in xs]
    yr = evaluate_choice(sc3, rival, v0)["per_year"]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.plot(xs, yk, color=BLUE, lw=2, solid_capstyle="round")
    ax.plot([xs[0], xs[-1]], [yr, yr], color=ORANGE, lw=2, solid_capstyle="round")
    ax.text(xs[-1], yk[-1], "  keep the Corolla", color=TEXT, va="center", fontsize=10)
    ax.text(xs[-1], yr, "  " + short(rival.name).lower().replace("used 2022 civic, cash", "buy the used Civic"),
            color=TEXT, va="center", fontsize=10)
    be = kb["break_even"]
    ax.plot([be], [yr], "o", ms=8, color=TEXT, mec=SURFACE, mew=2)
    ax.annotate(f"break-even: {money(be)} a year of repairs", (be, yr), xytext=(0, 14),
                textcoords="offset points", ha="center", fontsize=9, color=TEXT)
    given = v0["car.current.upkeep"]
    yg = evaluate_choice(sc3, keep, v0)["per_year"]
    ax.plot([given], [yg], "o", ms=8, color=BLUE, mec=SURFACE, mew=2)
    ax.annotate(f"the figure given: {money(given)}", (given, yg), xytext=(8, -16), textcoords="offset points",
                fontsize=9, color=TEXT)
    ax.set_xlabel("repairs on the old car, dollars a year")
    ax.set_ylabel("true cost per year")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: money(x)))
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: money(x)))
    ax.yaxis.grid(True, color=GRID, lw=1)
    ax.set_axisbelow(True)
    ax.set_xlim(0, xs[-1] * 1.32)
    ax.set_title("Keep or buy used: how bad would repairs have to get?", loc="left", fontsize=12, pad=12)
    fig.tight_layout()
    fig.savefig(OUT / "act3_the_break_even.png")
    plt.close(fig)

    # 4. no car or keep: the car-share hours that decide it
    flip = next(f for f in ver["flips"] if f["break_even"] is not None and f["key"].startswith("choice."))
    nocar = next(c for c in sc.choices if c.how == "rent")
    keep4 = sc.choices[0]
    v0 = central_values(sc)
    p = sc.params[flip["key"]]
    hs = [p.low + (p.high - p.low) * i / 40 for i in range(41)]
    yn = [evaluate_choice(sc, nocar, {**v0, flip["key"]: h})["per_year"] for h in hs]
    yk4 = evaluate_choice(sc, keep4, v0)["per_year"]
    fig, ax = plt.subplots(figsize=(8, 3.8))
    ax.axvspan(p.low, p.high, color="#000000", alpha=0.03, lw=0)
    ax.plot(hs, yn, color=ORANGE, lw=2)  # keep the Corolla stays blue, as in act 3
    ax.plot([hs[0], hs[-1]], [yk4, yk4], color=BLUE, lw=2)
    ax.text(hs[-1], yn[-1], "  no car", color=TEXT, va="center")
    ax.text(hs[-1], yk4, "  keep the Corolla", color=TEXT, va="center")
    ax.plot([flip["break_even"]], [yk4], "o", ms=8, color=TEXT, mec=SURFACE, mew=2)
    ax.annotate(f"break-even: {flip['break_even']:,.0f}", (flip["break_even"], yk4), xytext=(-10, -18),
                textcoords="offset points", ha="right", fontsize=9)
    lo_y, hi_y = ax.get_ylim()
    ax.set_ylim(lo_y, hi_y + (hi_y - lo_y) * 0.12)
    ax.text(p.low, ax.get_ylim()[0], "  the range given: " f"{p.low:,.0f} to {p.high:,.0f}", va="bottom",
            fontsize=9, color=TEXT2)
    ax.set_xlabel(flip["input"].split(",")[0])
    ax.set_ylabel("true cost per year")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda x, _: money(x)))
    ax.yaxis.grid(True, color=GRID, lw=1)
    ax.set_axisbelow(True)
    ax.set_xlim(p.low, p.high * 1.22)
    ax.set_title("No car or keep the old one: too close to call, and why", loc="left", fontsize=12, pad=12)
    fig.tight_layout()
    fig.savefig(OUT / "act4_too_close_to_call.png")
    plt.close(fig)

    (OUT / "STORY.md").write_text(story(out, out3, kb, flip))
    print("wrote", ", ".join(sorted(x.name for x in OUT.iterdir())))


def story(out, out3, kb, flip):
    ch, ver = out["choices"], out["verdict"]
    rows = "\n".join(
        f"| {c['name']} | {money(c['cash_out']['day_one'])} | {money(c['cash_out']['per_month_by_year'][0])} | "
        f"{money(c['total'])} | {money(c['per_year'])} | "
        + ("—" if i == 0 else f"+{money(c['per_year'] - ch[0]['per_year'])}") + " |"
        for i, c in enumerate(ch))
    loan = next(c for c in ch if c["debt"] and "months_in_debt" in c["debt"])
    keep = next(c for c in ch if c["how"] == "keep")
    grow = (loan["total"] - keep["total"]) * (1 + out["discount_rate"]) ** out["years"]
    num = lambda x: f"{x:,.0f}" if abs(x) >= 1000 else f"{x:,.4g}"  # noqa: E731
    inputs = "\n".join(f"| {i['input']} | {num(i['central'])} | "
                       + (f"{num(i['low'])} to {num(i['high'])}" if i["low"] != i["high"] else "—")
                       + f" | {i['source_class']} | {i['band_source'] or '—'} |" for i in out["inputs"])
    flips = "; ".join(f"{f['input'].split(',')[0]} (now {f['central']:,.4g}, flips at {f['break_even']:,.4g})"
                      for f in ver["flips"] if f["break_even"] is not None)
    return f"""# The worked example, told in four charts

Generated by `scripts/story.py` from `examples/keep-or-replace.toml`; every figure is the engine's own output.
The household is made up and every figure is invented for illustration: a 2006 Toyota Corolla, 15,000 km a year
in Quebec, fuel at $1.60 a litre, five years. All figures are in today's dollars.

## 1. The yearly difference comes first

![Horizontal bars of true cost per year for each choice, cheapest first: {', '.join(f"{c['name']} {money(c['per_year'])}" for c in ch)}. Verdict: {ver['state']}.](act1_the_yearly_cost.png)

Fuel and insurance are paid whichever car you drive, so totals hide the gap; the engine leads with the yearly
difference. Here going without a car is cheapest by best guess, {money(ver['gap_per_year'])} a year ahead of
keeping the Corolla, and the verdict is **{ver['state']}**. With every uncertain input set against it at once,
going without a car loses to: {', '.join(f['rival'] for f in ver['failures'])}.

## 2. Cash out is not the cost

![Two panels. Left: cash out on day one per choice. Right: true cost per year per choice, same order.](act2_cash_out_vs_true_cost.png)

A seller quotes the monthly payment. The new Civic on a loan takes {money(loan['cash_out']['day_one'])} on day
one (after selling the Corolla) and {money(loan['debt']['payment_on_contract'])} a month for
{loan['debt']['months_in_debt']} months, {money(loan['debt']['interest_on_contract'])} in interest over the contract. Its true
cost, after what the car is worth at the end, is {money(loan['per_year'])} a year.

Keeping the Corolla instead costs {money(loan['per_year'] - keep['per_year'])} a year less. Set that money aside
as it is saved and grow it at the {out['discount_rate']:.0%} real rate the comparison already uses, and it comes to
**{money(grow)}** by the end of year {out['years']}, in today's dollars. The engine prints this "if set aside" figure for every choice
against the cheapest; the rate is the same discount rate the true cost already uses, so the ranking does not
change, only what the gap is worth to you at the end.

## 3. How bad would the old car's repairs have to get?

![Line chart: the yearly cost of keeping the Corolla rises with its repair bill and crosses the flat cost of buying the used Civic at {money(kb['break_even'])} a year.](act3_the_break_even.png)

Against buying the used Civic (the same case without the no-car choice), keeping the Corolla stays cheapest while
its repairs stay below **{money(kb['break_even'])} a year**; the figure given was {money(kb['central'])}. That
verdict is **{out3['verdict']['state']}**. A break-even turns your own judgment of your car into the decision; it
holds the other inputs at their central values, so it moves if they move.

## 4. Too close to call, and what would narrow it

![Line chart: the yearly cost of going without a car rises with {flip['input'].split(',')[0]} and crosses keeping the Corolla at {flip['break_even']:,.0f}.](act4_too_close_to_call.png)

Each of these inputs, moved alone within its range, would put keeping the Corolla ahead: {flips}. The engine will
not pick. Firmer figures for these narrow the question; the verdict also rests on the other ranges and estimates
its answer lists, so it can stay too close to call even then.

## Every number in the table

| Choice | Day one | Per month, year 1 | True cost, 5 years | Per year | Per year more than the cheapest |
|---|---|---|---|---|---|
{rows}

## Every input, with its source

`user` is the household's own figure, `cited` a pinned public source, `estimate` a labelled judgment. "Range from"
says where a range came from: the household's own range, or the engine's judgment around a single figure.

| Input | Central | Range | Source | Range from |
|---|---|---|---|---|
{inputs}

Not priced, and named in every answer: {'; '.join(out['not_priced'])}.
"""


if __name__ == "__main__":
    main()
