from copy import deepcopy
from django.shortcuts import render, get_object_or_404

from .models import Scenario
from .solver import solve_problem

REGIONS = ["R1", "R2", "R3", "R4"]
CENTRES = ["C1", "C2", "C3"]


def _fmt_pct(x: float) -> str:
    return f"{x * 100:.1f}%"


def _make_commentary(name, base_cost, cost, base_satures, satures, ok, error_msg=""):
    if not ok:
        return (
            f"Pas de solution ({error_msg}). "
            "Interprétation: contraintes/capacités incompatibles avec les demandes."
        )

    if base_cost is None:
        return "Référence invalide: impossible de comparer car la situation initiale n’a pas de solution."

    delta = cost - base_cost
    delta_pct = (delta / base_cost) if base_cost != 0 else None

    if abs(delta) < 1e-9:
        cost_part = "Coût identique à l'initial."
    elif delta > 0:
        cost_part = f"Coût en hausse de {delta:.2f}"
        cost_part += f" ({_fmt_pct(delta_pct)})." if delta_pct is not None else "."
    else:
        cost_part = f"Coût en baisse de {abs(delta):.2f}"
        cost_part += f" ({_fmt_pct(abs(delta_pct))})." if delta_pct is not None else "."

    base_set = set(base_satures or [])
    now_set = set(satures or [])
    added = sorted(now_set - base_set)
    removed = sorted(base_set - now_set)

    if not base_set and not now_set:
        sat_part = "Aucun centre saturé (avant/après)."
    else:
        parts = []
        if added:
            parts.append("nouveaux saturés: " + ", ".join(added))
        if removed:
            parts.append("moins saturés: " + ", ".join(removed))
        if not parts and base_set == now_set:
            parts.append("saturations inchangées")
        sat_part = "Saturation: " + "; ".join(parts) + "."

    if name.startswith("E1"):
        why = (
            "Cause probable: demandes plus élevées ⇒ plus de volume à traiter, "
            "centres plus chargés, coût souvent plus élevé."
        )
    elif name.startswith("E2"):
        why = (
            "Cause probable: C2 a moins de capacité ⇒ report de charge vers C1/C3, "
            "ce qui peut augmenter le coût et la saturation."
        )
    elif name.startswith("E3"):
        why = (
            "Cause probable: C3 devient plus cher ⇒ l’optimisation évite C3 si possible, "
            "report vers C1/C2."
        )
    elif name.startswith("E4"):
        why = (
            "Cause probable: centre indisponible ⇒ redistribution complète, "
            "risque d’infeasibility si capacité restante < demande."
        )
    elif name.startswith("E5"):
        why = (
            "Cause probable: contrainte(s) métier + contraintes supplémentaires ⇒ "
            "solution plus chère ou impossible, mais plus réaliste métier."
        )
    else:
        why = "Interprétation basée sur l'écart de coût et les saturations."

    return f"{cost_part} {sat_part} {why}"


def _tuple_to_nested(solution_tuple):
    nested = {c: {r: 0 for r in REGIONS} for c in CENTRES}
    for (c, r), v in solution_tuple.items():
        nested[c][r] = v
    return nested


def _centres_satures(solution_nested, capacites):
    satures = []
    for c in CENTRES:
        load = sum(solution_nested[c][r] for r in REGIONS)
        if load >= capacites[c]:
            satures.append(c)
    return satures


def _make_scenarios(base_data):
    base = deepcopy(base_data)
    scenarios = []

    scenarios.append({
        "name": "Situation initiale",
        "demandes": deepcopy(base["demandes"]),
        "capacites": deepcopy(base["capacites"]),
        "couts": deepcopy(base["couts"]),
        "options": {},
    })

    s1 = deepcopy(base)
    for r in s1["demandes"]:
        s1["demandes"][r] = int(round(1.2 * s1["demandes"][r]))
    scenarios.append({"name": "E1: +20% requêtes", **s1, "options": {}})

    s2 = deepcopy(base)
    s2["capacites"]["C2"] = int(round(0.75 * s2["capacites"]["C2"]))
    scenarios.append({"name": "E2: -25% capacité C2", **s2, "options": {}})

    s3 = deepcopy(base)
    for r in s3["couts"]["C3"]:
        s3["couts"]["C3"][r] = float(1.3 * s3["couts"]["C3"][r])
    scenarios.append({"name": "E3: +30% coûts C3", **s3, "options": {}})

    s4 = deepcopy(base)
    scenarios.append({
        "name": "E4: C2 indisponible",
        **s4,
        "options": {"disable_centres": ["C2"]},
    })

    s5 = deepcopy(base)
    scenarios.append({
        "name": "E5: Energie + Latence (35ms)",
        **s5,
        "options": {
            "use_latency_max": True,
            "latency_max": 35,

            "use_energy": True,
            "emax": 8000,  # ajuste si besoin (voir notes ci-dessous)
        },
    })

    return scenarios


def sensitivity(request, scenario_id: int):
    base = get_object_or_404(Scenario, pk=scenario_id)

    base_data = {"demandes": base.demandes, "capacites": base.capacites, "couts": base.couts}
    scenarios = _make_scenarios(base_data)

    results = []
    base_result = None

    for s in scenarios:
        options = s.get("options", {})
        try:
            sol_t, cost = solve_problem(s["demandes"], s["capacites"], s["couts"], options=options)
            sol = _tuple_to_nested(sol_t)
            satures = _centres_satures(sol, s["capacites"])
            run = {"cout_total": cost, "centres_satures": satures, "ok": True}
        except Exception as e:
            run = {"cout_total": None, "centres_satures": [], "ok": False, "error": str(e)}

        if s["name"] == "Situation initiale":
            base_result = run

        results.append({
            "name": s["name"],
            "ok": run["ok"],
            "cost": run["cout_total"],
            "centres_satures": run["centres_satures"],
            "error": run.get("error", ""),
        })

    # Comparaison vs base
    comparisons = []
    base_cost = base_result["cout_total"] if (base_result and base_result.get("ok")) else None
    base_satures = base_result["centres_satures"] if base_result else []

    for r in results:
        if r["name"] == "Situation initiale":
            delta = 0
        else:
            delta = None if (base_cost is None or r["cost"] is None) else (r["cost"] - base_cost)

        comparisons.append({"name": r["name"], "delta_cost": delta})

        safe_cost = r["cost"] if r["cost"] is not None else 0
        r["commentaire"] = _make_commentary(
            r["name"],
            base_cost=base_cost,
            cost=safe_cost,
            base_satures=base_satures,
            satures=r["centres_satures"],
            ok=r["ok"],
            error_msg=r.get("error", ""),
        )

    return render(request, "solver/sensitivity.html", {
        "scenario": base,
        "results": results,
        "comparisons": comparisons,
        "base_cost": base_cost,
    })