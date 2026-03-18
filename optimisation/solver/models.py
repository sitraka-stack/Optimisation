
# Create your models here.
from django.db import models

class Scenario(models.Model):
    name = models.CharField(max_length=120, unique=True)

    # Données exactement comme ton formulaire / solveur
    demandes = models.JSONField()   # {"R1":1200,"R2":900,"R3":700,"R4":600}
    capacites = models.JSONField()  # {"C1":1500,"C2":1200,"C3":1000}
    couts = models.JSONField()      # {"C1":{"R1":5,...},"C2":{...},"C3":{...}}

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class CalculationRun(models.Model):
    scenario = models.ForeignKey(Scenario, null=True, blank=True, on_delete=models.SET_NULL)

    demandes = models.JSONField()
    capacites = models.JSONField()
    couts = models.JSONField()

    # Résultats
    cout_total = models.FloatField(null=True, blank=True)
    solution = models.JSONField(null=True, blank=True)  # on stocke dict imbriqué: {"C1":{"R1":..}}
    centres_satures = models.JSONField(default=list, blank=True)

    errors = models.JSONField(default=list, blank=True)  # liste de messages
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        status = "OK" if not self.errors else "ERREUR"
        return f"Run #{self.id} - {status} - {self.created_at:%Y-%m-%d %H:%M}"