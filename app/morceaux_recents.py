"""1.4.68 (Philippe, 08/12 23h : « je ne trouve plus mes recherches sur les musiques libres ») : les morceaux choisis pour
s'inspirer ou pour une voix de référence (fichier de ce poste, musiques libres, en ligne) sont gardés dans une liste « Morceaux
récents » (les 20 derniers), commune à la Fabrique musique et à l'assistant. Rien n'est envoyé : seulement le chemin du fichier
sur ce poste et d'où il vient."""
import json
import os
import time

from .config import dossier_donnees

MAX = 20
ORIGINES = ("poste", "en_ligne", "bibliotheque")


def _fichier():
    return os.path.join(dossier_donnees(), "morceaux_recents.json")


def liste():
    """[{chemin, nom, origine, quand}] du plus récent au plus ancien ; seulement les fichiers encore présents."""
    try:
        with open(_fichier(), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return []
    return [x for x in d if isinstance(x, dict) and x.get("chemin") and os.path.exists(x["chemin"])][:MAX]


def noter(chemin, origine="poste"):
    if not chemin or not os.path.exists(chemin):
        return
    d = [x for x in liste() if os.path.normcase(x["chemin"]) != os.path.normcase(chemin)]
    d.insert(0, {"chemin": chemin, "nom": os.path.basename(chemin), "origine": origine if origine in ORIGINES else "poste",
                 "quand": time.strftime("%Y-%m-%d %H:%M")})
    try:
        os.makedirs(os.path.dirname(_fichier()), exist_ok=True)
        with open(_fichier(), "w", encoding="utf-8") as f:
            json.dump(d[:MAX], f, ensure_ascii=False, indent=1)
    except OSError:
        pass


def menu(parent_menu, choisir):
    """Remplit un QMenu avec les morceaux récents ; choisir(chemin) au clic."""
    from .langue import _
    parent_menu.clear()
    rec = liste()
    if not rec:
        a = parent_menu.addAction(_("Aucun morceau récent"))
        a.setEnabled(False)
        return
    ico = {"poste": "💻", "en_ligne": "🌐", "bibliotheque": "📚"}
    for x in rec:
        parent_menu.addAction(f"{ico.get(x['origine'], '')} {x['nom']}  ·  {x['quand']}", lambda c=x["chemin"]: choisir(c))
