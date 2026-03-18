# Projet Django — Optimisation des requêtes (PuLP + Sensibilité)

## Prérequis
- Python 3.10+ (recommandé)
- `pip` (ou `pip3`)
- (Optionnel) `virtualenv` / `venv`

## 1) Créer et activer un environnement virtuel

### Windows (PowerShell)
```powershell
python -m venv env
.\env\Scripts\Activate.ps1
```

### macOS / Linux
```bash
python3 -m venv env
source env/bin/activate
```

## 2) Installer les bibliothèques Python utilisées
Ce projet utilise principalement :
- **Django** (serveur web)
- **PuLP** (optimisation linéaire)
- **ReportLab** (export PDF)
- (Optionnel) **python-dateutil** si tu en as besoin ailleurs

Installation :
```bash
pip install django pulp reportlab
```

> Si tu veux figer les versions (recommandé pour rendre), tu peux ensuite faire :
```bash
pip freeze > requirements.txt
```

Et sur une autre machine :
```bash
pip install -r requirements.txt
```

## 3) Initialiser la base de données (migrations)
Dans le dossier où se trouve `manage.py` :
```bash
python manage.py makemigrations
python manage.py migrate
```

## 4) Lancer le serveur Django
```bash
python manage.py runserver
```

Puis ouvrir :
- Page principale : `http://127.0.0.1:8000/`
- Historique : `http://127.0.0.1:8000/historique/`
- Sensibilité : via le lien "Analyse de sensibilité" après avoir chargé un scénario

## 5) Dépannage (problèmes fréquents)

### a) PuLP / Solveur
PuLP utilise généralement le solveur CBC inclus avec PuLP.  
Si tu as une erreur liée au solveur, essaie :
```bash
pip install --upgrade pulp
```

### b) Fichiers statiques (CSS)
Si le CSS ne se charge pas, vérifier :
- `STATIC_URL` dans `settings.py`
- le dossier `static/` et le chemin `static/css/style.css`

### c) Erreur "TemplateDoesNotExist"
Vérifier que les templates sont dans :
- `solver/templates/solver/index.html`
- `solver/templates/solver/sensitivity.html`
- `solver/templates/solver/historique.html`

## 6) Bibliothèques utilisées (résumé)
- Django : framework web Python
- PuLP : modélisation et résolution de problèmes d’optimisation linéaire
- ReportLab : génération de PDF (export rapport)