"""Reconstruct the published six-workload dashboard from verified measurement rows."""
import csv
import io
import math
import statistics
from decimal import Decimal, localcontext
from fractions import Fraction

from tools.lab import spec
from tools.protocol import require


def sample_deviation(scores):
    # Python 3.10 rounds the variance before the square root. Preserve the
    # original binary inputs through the variance and round only at the end.
    values = [Fraction(v) for v in scores]
    variance = statistics.variance(values)
    with localcontext() as ctx:
        ctx.prec = 80
        return float((Decimal(variance.numerator) / Decimal(variance.denominator)).sqrt())


def dashboard(studies):
    result = dict(protocol=spec.SPEC["version"], curve=spec.SPEC["curve"], weights=spec.WEIGHTS,
                  workloads={}, overview={}, tools=studies[0][0]["ids"])
    turns = []
    for plan, report in studies:
        name = plan["config"]["workload"]
        work = spec.WORKLOADS[name]
        require(plan["config"] == spec.configuration(name) and plan["ids"] == result["tools"],
                "unexpected pilot configuration")
        require(name not in result["workloads"], "duplicate workload")
        app = dict(weight=work["weight"], title=work["title"], size=f'{work["sizes"][0]} {work["unit"]}',
                   pin=report["plan"], receipts=report["receipts"], definitions=spec.definitions(name), results={})
        result["workloads"][name] = app
        for tool in result["tools"]:
            rows = [r for r in report["rows"] if r["tool"] == tool]
            require(sorted(r["block"] for r in rows) == list(range(1,15)), "missing pilot block")
            for row in rows:
                axes = spec.score(row["metrics"], name)
                require(not row["failed"] and row["session"] == 1 and axes == row["axes"]
                        and math.isclose(row["index"], spec.total(axes)), "invalid turn")
                turns.append({"workload": name, **{k: row[k] for k in ("session","block","position","tool","index")},
                              **axes, **row["metrics"]})
            scores = [r["index"] for r in rows]
            app["results"][tool] = dict(index=statistics.fmean(scores), sd=sample_deviation(scores),
                                        axes=means(rows, "axes"), metrics=means(rows, "metrics"))
    apps = result["workloads"]
    require(apps.keys() == spec.WORKLOADS.keys() and len(turns) == 588, "incomplete release")
    for tool in result["tools"]:
        def combine(get):
            return math.fsum(a["weight"] * get(a["results"][tool]) / 100 for a in apps.values())
        result["overview"][tool] = dict(index=combine(lambda x: x["index"]),
                                         axes={k: combine(lambda x: x["axes"][k]) for k in spec.WEIGHTS})
    table = io.StringIO(newline="")
    writer = csv.DictWriter(table, fieldnames=list(dict.fromkeys(k for row in turns for k in row)))
    writer.writeheader()
    writer.writerows(turns)
    return result, table.getvalue()


def means(rows, key):
    return {name: statistics.fmean(r[key][name] for r in rows) for name in rows[0][key]}
