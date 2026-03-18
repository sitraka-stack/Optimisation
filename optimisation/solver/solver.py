import pulp

DEFAULT_ENERGY_PER_REQ = {"C1": 2.0, "C2": 1.5, "C3": 2.5}

DEFAULT_LATENCY_MS = {
    "R1": {"C1": 20, "C2": 30, "C3": 40},
    "R2": {"C1": 25, "C2": 15, "C3": 35},
    "R3": {"C1": 30, "C2": 20, "C3": 25},
    "R4": {"C1": 50, "C2": 30, "C3": 15},
}


def solve_problem(demandes, capacites, couts, options=None):
    """
    Extensions implémentées:
      - Panne centre: disable_centres -> load_c == 0
      - Latence max: x[c,r] = 0 si latency_ms[r][c] > latency_max
      - Energie globale: sum_c,r energy[c] * x[c,r] <= emax

    Options (dict):
      - disable_centres: list[str]                 ex ["C2"]
      - forbid_pairs: list[tuple[str,str]]         ex [("C3","R4")]
      - max_share_per_region: float | None         ex 0.6

      - use_latency_max: bool                      ex True
      - latency_max: float                         ex 35
      - latency_ms: dict                           ex DEFAULT_LATENCY_MS

      - use_energy: bool                           ex True
      - emax: float                                ex 8000
      - energy_per_req: dict                       ex DEFAULT_ENERGY_PER_REQ
    """
    options = options or {}

    centres = list(capacites.keys())
    regions = list(demandes.keys())

    # Options existantes
    disable_centres = set(options.get("disable_centres", []))
    forbid_pairs = set(tuple(p) for p in options.get("forbid_pairs", []))
    max_share = options.get("max_share_per_region", None)

    # Latence
    use_latency_max = bool(options.get("use_latency_max", False))
    latency_max = float(options.get("latency_max", 35))
    latency_ms = options.get("latency_ms", None) or DEFAULT_LATENCY_MS

    # Energie
    use_energy = bool(options.get("use_energy", False))
    emax = options.get("emax", None)
    energy_per_req = options.get("energy_per_req", None) or DEFAULT_ENERGY_PER_REQ

    # Modèle
    prob = pulp.LpProblem("optimisation_requetes", pulp.LpMinimize)

    # Variables de flux
    x = pulp.LpVariable.dicts("x", (centres, regions), lowBound=0, cat=pulp.LpContinuous)

    # Objectif
    prob += pulp.lpSum(couts[c][r] * x[c][r] for c in centres for r in regions)

    # Contraintes demandes
    for r in regions:
        prob += pulp.lpSum(x[c][r] for c in centres) == demandes[r], f"demande_{r}"

    # Contraintes capacités + panne
    for c in centres:
        load_c = pulp.lpSum(x[c][r] for r in regions)
        if c in disable_centres:
            prob += load_c == 0, f"disable_{c}"
        else:
            prob += load_c <= capacites[c], f"cap_{c}"

    # Paires interdites (optionnel)
    for (c, r) in forbid_pairs:
        if c in centres and r in regions:
            prob += x[c][r] == 0, f"forbid_{c}_{r}"

    # Latence max (35ms)
    if use_latency_max:
        for r in regions:
            for c in centres:
                if r in latency_ms and c in latency_ms[r]:
                    if float(latency_ms[r][c]) > latency_max:
                        prob += x[c][r] == 0, f"latency_forbid_{c}_{r}"

    # Part max par région (optionnel)
    if max_share is not None:
        for r in regions:
            for c in centres:
                prob += x[c][r] <= float(max_share) * demandes[r], f"share_{c}_{r}"

    # Energie globale
    if use_energy:
        if emax is None:
            raise ValueError("use_energy=True mais emax n'est pas fourni.")
        prob += (
            pulp.lpSum(float(energy_per_req[c]) * x[c][r] for c in centres for r in regions)
            <= float(emax),
            "energy_max",
        )

    # Solve
    status = prob.solve(pulp.PULP_CBC_CMD(msg=False))
    if pulp.LpStatus[status] != "Optimal":
        raise ValueError(f"Pas de solution optimale: {pulp.LpStatus[status]}")

    solution = {(c, r): float(pulp.value(x[c][r])) for c in centres for r in regions}
    cout_total = float(pulp.value(prob.objective))
    return solution, cout_total