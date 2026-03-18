from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse

from .solver import solve_problem
from .models import Scenario, CalculationRun

import csv

# PDF (ReportLab)
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

REGIONS = ["R1", "R2", "R3", "R4"]
CENTRES = ["C1", "C2", "C3"]


def _read_int(request, errors, field, label, *, min_value=0, max_value=None, required=True):
    raw = request.POST.get(field, "").strip()
    if raw == "":
        if required:
            errors.append(f"Le champ {label} est requis.")
        return None
    try:
        val = int(raw)
    except ValueError:
        errors.append(f"Le champ {label} doit être un entier.")
        return None
    if val < min_value:
        errors.append(f"Le champ {label} doit être ≥ {min_value}.")
        return None
    if max_value is not None and val > max_value:
        errors.append(f"Le champ {label} doit être ≤ {max_value}.")
        return None
    return val

def index(request):
    solution = None
    cout = None
    centres_satures = []
    errors = []
    selected_scenario = None

    # Liste des scénarios pour le select
    scenarios = Scenario.objects.order_by("-updated_at", "name")

    # Valeurs par défaut (affichage initial)
    form_defaults = {
        "r1": 1200, "r2": 900, "r3": 700, "r4": 600,
        "c1": 1500, "c2": 1200, "c3": 1000,
    }

    # Coûts par défaut (si tu ne les édites pas dans le form)
    default_couts = {
        "C1": {"R1": 5, "R2": 6, "R3": 7, "R4": 8},
        "C2": {"R1": 4, "R2": 5, "R3": 6, "R4": 7},
        "C3": {"R1": 6, "R2": 4, "R3": 5, "R4": 6},
    }

    if request.method == "POST":
        action = request.POST.get("action", "calculer")

        # ---- Charger scénario
        if action == "charger":
            sid = request.POST.get("scenario_id")
            if not sid:
                errors.append("Choisis un scénario à charger.")
            else:
                selected_scenario = get_object_or_404(Scenario, pk=sid)
                demandes = selected_scenario.demandes
                capacites = selected_scenario.capacites
                # Remplir les champs de formulaire
                form_defaults.update({
                    "r1": demandes.get("R1", 0),
                    "r2": demandes.get("R2", 0),
                    "r3": demandes.get("R3", 0),
                    "r4": demandes.get("R4", 0),
                    "c1": capacites.get("C1", 0),
                    "c2": capacites.get("C2", 0),
                    "c3": capacites.get("C3", 0),
                })
                # On n’exécute pas le solver sur "charger"
            return render(request, "solver/index.html", {
                "solution": None,
                "cout": None,
                "centres_satures": [],
                "centres_list": CENTRES,
                "regions_list": REGIONS,
                "errors": errors,
                "scenarios": scenarios,
                "selected_scenario": selected_scenario,
                "form": form_defaults,
            })

        # ---- Lire + valider entrées
        demandes = {
            "R1": _read_int(request, errors, "r1", "R1", min_value=0),
            "R2": _read_int(request, errors, "r2", "R2", min_value=0),
            "R3": _read_int(request, errors, "r3", "R3", min_value=0),
            "R4": _read_int(request, errors, "r4", "R4", min_value=0),
        }
        capacites = {
            "C1": _read_int(request, errors, "c1", "C1", min_value=1),
            "C2": _read_int(request, errors, "c2", "C2", min_value=1),
            "C3": _read_int(request, errors, "c3", "C3", min_value=1),
        }

        # Conserver les valeurs saisies pour ré-affichage en cas d’erreur
        form_defaults.update({
            "r1": request.POST.get("r1", ""),
            "r2": request.POST.get("r2", ""),
            "r3": request.POST.get("r3", ""),
            "r4": request.POST.get("r4", ""),
            "c1": request.POST.get("c1", ""),
            "c2": request.POST.get("c2", ""),
            "c3": request.POST.get("c3", ""),
        })

        if not errors:
            if sum(demandes.values()) == 0:
                errors.append("La somme des demandes doit être > 0.")
            if sum(capacites.values()) < sum(demandes.values()):
                errors.append("Impossible : somme des capacités < somme des demandes.")

        # Coûts (dans ta demande: scénario avec coûts)
        # Ici, on utilise la matrice fixe, mais on la sauvegarde en base avec le scénario/run.
        couts = default_couts

        # Run historique (même si erreur, on le garde)
        run = CalculationRun(
            demandes=demandes,
            capacites=capacites,
            couts=couts,
            errors=errors.copy(),
        )

        # ---- Sauvegarder scénario (avant / sans calcul possible si tu veux)
        if action == "sauvegarder":
            name = (request.POST.get("scenario_name") or "").strip()
            if not name:
                errors.append("Donne un nom au scénario.")
            if errors:
                run.errors = errors
                run.save()
            else:
                scenario, _created = Scenario.objects.update_or_create(
                    name=name,
                    defaults={"demandes": demandes, "capacites": capacites, "couts": couts},
                )
                run.scenario = scenario
                run.save()
            return redirect("index")

        # ---- Calculer / Export CSV / PDF : seulement si pas d’erreurs
        if not errors:
            solution_tuple, cout = solve_problem(demandes, capacites, couts)

            # solution dict imbriqué pour le template + stockage
            solution = {c: {r: 0 for r in REGIONS} for c in CENTRES}
            for (c, r), val in solution_tuple.items():
                solution[c][r] = val

            # centres saturés
            centres_satures = []
            for c in capacites:
                total = sum(solution[c][r] for r in demandes)
                if total >= capacites[c]:
                    centres_satures.append(c)

            # stocker run OK
            run.cout_total = float(cout)
            run.solution = solution
            run.centres_satures = centres_satures
            run.save()

            # Export CSV
            if "export_csv" in request.POST:
                response = HttpResponse(content_type="text/csv")
                response["Content-Disposition"] = 'attachment; filename="solution.csv"'
                writer = csv.writer(response)
                writer.writerow(["Centre", "Région", "Quantité"])
                for (c, r), val in solution_tuple.items():
                    writer.writerow([c, r, val])
                writer.writerow([])
                writer.writerow(["Coût total", cout])
                return response

            # Export PDF (rapport propre du dernier run)
            if "export_pdf" in request.POST:
                return export_pdf_run(request, run_id=run.id)

        else:
            run.save()

    return render(request, "solver/index.html", {
        "solution": solution,
        "cout": cout,
        "centres_satures": centres_satures,
        "centres_list": CENTRES,
        "regions_list": REGIONS,
        "errors": errors,
        "scenarios": scenarios,
        "selected_scenario": selected_scenario,
        "form": form_defaults,
    })


def historique(request):
    runs = CalculationRun.objects.order_by("-created_at")[:50]
    return render(request, "solver/historique.html", {"runs": runs})


def export_pdf_run(request, run_id: int):
    run = get_object_or_404(CalculationRun, pk=run_id)

    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="rapport_run_{run.id}.pdf"'

    doc = SimpleDocTemplate(
        response,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Rapport Run {run.id}",
    )

    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("Rapport d’optimisation des requêtes", styles["Title"]))
    story.append(Spacer(1, 6 * mm))

    story.append(Paragraph(f"<b>Run:</b> #{run.id}", styles["Normal"]))
    story.append(Paragraph(f"<b>Date:</b> {run.created_at}", styles["Normal"]))
    if run.scenario_id:
        story.append(Paragraph(f"<b>Scénario:</b> {run.scenario.name}", styles["Normal"]))
    story.append(Spacer(1, 4 * mm))

    # Erreurs
    if run.errors:
        story.append(Paragraph("<b>Statut:</b> ERREUR", styles["Normal"]))
        for e in run.errors:
            story.append(Paragraph(f"- {e}", styles["Normal"]))
        doc.build(story)
        return response

    # Résumé OK
    story.append(Paragraph("<b>Statut:</b> OK", styles["Normal"]))
    story.append(Paragraph(f"<b>Coût total:</b> {run.cout_total}", styles["Normal"]))
    cs = ", ".join(run.centres_satures) if run.centres_satures else "Aucun"
    story.append(Paragraph(f"<b>Centres saturés:</b> {cs}", styles["Normal"]))
    story.append(Spacer(1, 6 * mm))

    # Tableau solution Centre x Région
    centres = CENTRES
    regions = REGIONS

    header = ["Centre \\ Région"] + regions
    data = [header]

    # run.solution est un dict imbriqué: {"C1":{"R1":..}}
    for c in centres:
        row = [c]
        for r in regions:
            val = 0
            if run.solution and c in run.solution:
                val = run.solution[c].get(r, 0)
            row.append(val)
        data.append(row)

    table = Table(data, hAlign="LEFT")

    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEF2FF")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),
        ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#9CA3AF")),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F9FAFB")]),
    ]

    # Colorer les lignes saturées (rouge clair)
    for i, c in enumerate(centres, start=1):  # start=1 car ligne 0 = header
        if run.centres_satures and c in run.centres_satures:
            style_cmds.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#FFE1E1")))

    table.setStyle(TableStyle(style_cmds))
    story.append(table)

    doc.build(story)
    return response