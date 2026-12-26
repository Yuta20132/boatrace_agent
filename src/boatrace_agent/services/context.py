"""Compare the predictor's recorded paper decisions to its eight distributions."""

from collections import Counter
from math import isclose, isfinite

from boatrace_agent.schemas.outputs import ObservationItem


def context_observations(evidence, leader):
    by_lane = {(e.entry_number, e.metric): e for e in evidence}
    observations = []
    for lane in leader:
        facts = []
        ids = []
        for metric, label, fmt in [
            ("rank_number", "級別", None),
            ("national_win_rate", "全国勝率", ".2f"),
            ("motor_top_2_percent", "モーター2連率", ".1f"),
            ("boat_top_2_percent", "ボート2連率", ".1f"),
            ("average_st", "平均ST", ".2f"),
            ("exhibition_course", "展示進入", ".0f"),
            ("exhibition_st", "展示ST", ".2f"),
        ]:
            e = by_lane.get((lane, metric))
            if e is None:
                continue
            value = float(e.value)
            if fmt is None:
                display = {1: "A1", 2: "A2", 3: "B1", 4: "B2"}[value]
            elif metric == "exhibition_course":
                display = f"{value:.0f}コース"
            else:
                display = format(value, fmt) + ({"s": "秒", "%": "%", None: ""}[e.unit])
            facts.append(label + display)
            ids.append(e.evidence_id)
        if facts:
            observations.append(
                ObservationItem(text=f"{lane}号艇は" + "、".join(facts) + "。", evidence_ids=ids)
            )

    weather = []
    ids = []
    for metric, label in [
        ("wind_direction_number", "風向"),
        ("wind_speed_mps", "風速"),
        ("wave_height_cm", "波高"),
        ("water_temperature_c", "水温"),
    ]:
        items = [e for e in evidence if e.metric == metric]
        if not items:
            continue
        values = {float(e.value) for e in items}
        if len(values) != 1:
            raise ValueError("inconsistent weather")
        v = values.pop()
        if metric == "wind_direction_number":
            if v not in range(1, 18):
                raise ValueError("invalid wind")
            wind = (
                "無風"
                if v == 17
                else "追い風"
                if 3 <= v <= 7
                else "向かい風"
                if 11 <= v <= 15
                else "横風"
            )
            weather.append(wind)
        else:
            weather.append(f"{label}{v:g}{items[0].unit}")
        ids.append(items[0].evidence_id)
    if weather:
        observations.append(
            ObservationItem(text="展示時は" + "、".join(weather) + "。", evidence_ids=ids)
        )
    return observations


def paper_summary(prediction, family, models, decision):
    """Recompute votes, thresholds and filters before describing a decision."""
    expected = {"-".join(map(str, c.combination)): c.probability for c in prediction.combinations}
    if not isinstance(models, dict) or len(models) != 8 or family not in ("fixed", "quarterly"):
        raise ValueError("unexpected ensemble")
    tops = []
    for dist in models.values():
        if (
            dist.keys() != expected.keys()
            or any(not 0 <= p <= 1 for p in dist.values())
            or not isclose(sum(dist.values()), 1, abs_tol=1e-6)
        ):
            raise ValueError("invalid model distribution")
        ticket = max(dist, key=dist.get)
        if list(dist.values()).count(dist[ticket]) != 1:
            raise ValueError("ambiguous model vote")
        tops.append((ticket, dist[ticket]))
    for combo, p in expected.items():
        if not isclose(sum(d[combo] for d in models.values()) / 8, p, abs_tol=1e-10):
            raise ValueError("ensemble mismatch")
    counts = Counter(t for t, p in tops)
    votes = max(counts.values())
    winners = [t for t, n in counts.items() if n == votes]
    ticket = winners[0] if len(winners) == 1 else None
    band12 = sum(t == ticket and 0.12 <= p < 0.15 for t, p in tops)
    band10 = sum(t == ticket and 0.10 <= p < 0.15 for t, p in tops)

    def six(metric):
        values = [float(e.value) for e in prediction.evidence if e.metric == metric]
        if len(values) != 6 or not all(map(isfinite, values)):
            raise ValueError("missing decision input")
        return values

    ranks = six("rank_number")
    if any(r not in range(1, 5) for r in ranks):
        raise ValueError("invalid class")
    a = sum(r <= 2 for r in ranks)
    wins = six("national_win_rate")
    gap = round(max(wins) - min(wins), 2)
    (direction,) = set(six("wind_direction_number"))
    (speed,) = set(six("wind_speed_mps"))
    flags = {"4-B": band12 >= 4 and a >= 4, "4-C": band12 >= 4 and gap < 4, "7-A": band10 == 8}
    count = sum(flags.values())
    block = None
    if ticket is None:
        block = "tie"
    elif 3 <= direction <= 7:
        block = "tailwind"
    elif speed == 3:
        block = "wind_3"
    selected = (
        {"4-B": flags["4-B"], "at_least_two": count >= 2}
        if family == "fixed"
        else {"all_three": count == 3}
    )
    decisions = {k: block or ("buy" if v else "outside_rule") for k, v in selected.items()}
    if decision != {
        "votes": votes,
        "ticket": ticket,
        "band10": band10,
        "band12": band12,
        "a_class": a,
        "gap": gap,
        "blocked": block,
        "matches": flags,
        "decisions": decisions,
    }:
        raise ValueError("decision mismatch")
    name = "固定版" if family == "fixed" else "四半期版"
    if not ticket:
        return f"{name}では最多票が{votes}票で並び、仮想購入は見送りです。"
    lines = [f"{name}では8モデル中{votes}モデルが{ticket}を首位としました。"]
    if block:
        reason = "追い風" if block == "tailwind" else "風速3m/s"
        return lines[0] + f"{reason}の除外条件に該当し、仮想購入は見送りです。"
    lines.append(f"A級は{a}人、全国勝率の最大差は{gap:.2f}です。")
    if band12 < 4:
        lines.append(
            f"{ticket}を首位とした票のうち、確率12%以上15%未満は{band12}票で、4-Bと4-Cに必要な4票に届きません。"
        )
    else:
        lines.append(f"{ticket}を首位とした票のうち、確率12%以上15%未満が{band12}票あります。")
        lines.append("A級が4人以上で4-Bが成立。" if a >= 4 else "A級が4人未満で4-Bは不成立。")
        lines.append("勝率差が4未満で4-Cが成立。" if gap < 4 else "勝率差が4以上で4-Cは不成立。")
    lines.append(
        "7-Aは10%以上15%未満が8票で成立。"
        if band10 == 8
        else f"10%以上15%未満は{band10}票で、7-Aに必要な8票に届きません。"
    )
    if family == "fixed" and not any(selected.values()):
        lines.append(
            f"成立は3条件中{count}件で、4-B単独と2条件以上一致はともに仮想購入を見送りました。"
        )
    elif family == "fixed":
        first = "購入" if selected["4-B"] else "見送り"
        second = "購入" if selected["at_least_two"] else "見送り"
        lines.append(f"仮想購入の判定は、4-B単独が{first}、2条件以上一致が{second}です。")
    else:
        lines.append(
            "3条件すべてが成立し、仮想購入しました。"
            if count == 3
            else f"成立は3条件中{count}件のため、全条件一致の仮想購入を見送りました。"
        )
    return "".join(lines)
