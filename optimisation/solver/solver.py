import pulp

""" def solve_problem(demandes, capacites, couts):
    
    regions = ["R1","R2","R3","R4"]
    centres = ["C1","C2","C3"]

    model = pulp.LpProblem("Optimisation", pulp.LpMinimize)

    x = pulp.LpVariable.dicts("x",(centres,regions),lowBound=0)

    # Fonction objectif
    model += pulp.lpSum(couts[c][r]*x[c][r] for c in centres for r in regions)

    # Contraintes régions
    for r in regions:
        model += pulp.lpSum(x[c][r] for c in centres) == demandes[r]

    # Contraintes centres
    for c in centres:
        model += pulp.lpSum(x[c][r] for r in regions) <= capacites[c]

    model.solve()

    solution = {}
    for c in centres:
        for r in regions:
            solution[(c,r)] = x[c][r].value()

    cout_total = pulp.value(model.objective)

    return solution, cout_total """
    
def solve_problem(demandes, capacites, couts, options=None):
    """
    demandes: dict {"R1":1200,...}
    capacites: dict {"C1":1500,...}
    couts: dict {"C1":{"R1":5,...}, ...}

    options (dict) possible:
      - disable_centres: list[str] (ex ["C2"])
      - forbid_pairs: list[tuple[str,str]] (ex [("C3","R4")])
      - max_share_per_region: float (ex 0.6)
      - fixed_cost: dict[str, float] (ex {"C1":100,"C2":80,"C3":60})
    """
    options = options or {}

    centres = list(capacites.keys())
    regions = list(demandes.keys())

    disable_centres = set(options.get("disable_centres", []))
    forbid_pairs = set(tuple(p) for p in options.get("forbid_pairs", []))
    max_share = options.get("max_share_per_region", None)
    fixed_cost = options.get("fixed_cost", None)  # dict centre -> coût fixe

    # Modèle
    prob = pulp.LpProblem("optimisation_requetes", pulp.LpMinimize)

    # Variables de flux x[c,r] >=0 (entiers si tu veux)
    x = pulp.LpVariable.dicts("x", (centres, regions), lowBound=0, cat=pulp.LpContinuous)

    # Variables d'activation y[c] binaires si coût fixe
    if fixed_cost is not None:
        y = pulp.LpVariable.dicts("y", centres, lowBound=0, upBound=1, cat=pulp.LpBinary)
    else:
        y = None

    # Objectif
    transport_cost = pulp.lpSum(couts[c][r] * x[c][r] for c in centres for r in regions)
    if fixed_cost is not None:
        activation_cost = pulp.lpSum(float(fixed_cost.get(c, 0)) * y[c] for c in centres)
        prob += transport_cost + activation_cost
    else:
        prob += transport_cost

    # Contraintes demandes (chaque région entièrement satisfaite)
    for r in regions:
        prob += pulp.lpSum(x[c][r] for c in centres) == demandes[r], f"demande_{r}"

    # Contraintes capacités
    for c in centres:
        load_c = pulp.lpSum(x[c][r] for r in regions)

        # centre indisponible (E4)
        if c in disable_centres:
            prob += load_c == 0, f"disable_{c}"
        else:
            prob += load_c <= capacites[c], f"cap_{c}"

        # lien activation si coût fixe (F3)
        if y is not None:
            # si y[c]=0 => load_c=0 ; si y[c]=1 => load_c <= capacite
            prob += load_c <= capacites[c] * y[c], f"activate_link_{c}"

    # F1 / paires interdites (ex C3-R4)
    for (c, r) in forbid_pairs:
        if c in centres and r in regions:
            prob += x[c][r] == 0, f"forbid_{c}_{r}"

    # F2 max 60% d'une région par centre
    if max_share is not None:
        for r in regions:
            for c in centres:
                prob += x[c][r] <= float(max_share) * demandes[r], f"share_{c}_{r}"

    # Résolution
    status = prob.solve(pulp.PULP_CBC_CMD(msg=False))

    if pulp.LpStatus[status] != "Optimal":
        # Tu peux renvoyer erreurs + None
        raise ValueError(f"Pas de solution optimale: {pulp.LpStatus[status]}")

    # Sorties
    solution = {}
    for c in centres:
        for r in regions:
            solution[(c, r)] = float(pulp.value(x[c][r]))

    cout_total = float(pulp.value(prob.objective))
    return solution, cout_total