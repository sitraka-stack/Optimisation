import math
from copy import deepcopy


def scenario_E1_increase_requests(base, pct=0.20):
    s = deepcopy(base)
    for r in s["demandes"]:
        s["demandes"][r] = int(math.ceil((1 + pct) * s["demandes"][r]))
    s["name"] = f"+{int(pct*100)}% requêtes"
    return s


def scenario_E2_reduce_C2_capacity(base, pct=0.25):
    s = deepcopy(base)
    s["capacites"]["C2"] = int(math.floor((1 - pct) * s["capacites"]["C2"]))
    s["name"] = f"-{int(pct*100)}% capacité C2"
    return s


def scenario_E3_increase_C3_costs(base, pct=0.30):
    s = deepcopy(base)
    for r in s["couts"]["C3"]:
        s["couts"]["C3"][r] = float((1 + pct) * s["couts"]["C3"][r])
    s["name"] = f"+{int(pct*100)}% coûts C3"
    return s


def scenario_E4_disable_center(base, centre="C2"):
    s = deepcopy(base)
    s["name"] = f"Indisponibilité {centre}"
    s["options"] = {"disable_centres": [centre]}
    return s


def scenario_E5_new_business_constraint(base):
    """
    Exemple de contrainte métier: C3 ne peut pas traiter R4 (simple + cohérent).
    Tu peux la remplacer par votre contrainte.
    """
    s = deepcopy(base)
    s["name"] = "Contrainte métier: C3 interdit sur R4"
    s["options"] = {"forbid_pairs": [("C3", "R4")]}
    return s


def build_all_scenarios(base):
    return [
        {"name": "Situation initiale", **deepcopy(base)},
        scenario_E1_increase_requests(base, 0.20),
        scenario_E2_reduce_C2_capacity(base, 0.25),
        scenario_E3_increase_C3_costs(base, 0.30),
        scenario_E4_disable_center(base, "C2"),
        scenario_E5_new_business_constraint(base),
    ]


def compare_runs(base_run, run):
    """
    base_run et run: dict contenant cout_total, centres_satures, solution (imbriqué)
    """
    delta_cost = None
    if base_run.get("cout_total") is not None and run.get("cout_total") is not None:
        delta_cost = run["cout_total"] - base_run["cout_total"]

    return {
        "delta_cost": delta_cost,
        "base_cost": base_run.get("cout_total"),
        "scenario_cost": run.get("cout_total"),
        "base_satures": base_run.get("centres_satures", []),
        "scenario_satures": run.get("centres_satures", []),
    }