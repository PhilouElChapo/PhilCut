"""Mes enchaînements (1.4.64, Philippe, 08/12) : une suite d'actions enregistrée sous un nom et relancée d'un clic.

Les étapes sont des commandes du registre (app/commandes.py) et de « Dites-le en clair » : les mêmes que pilote l'IA.
Une valeur « {{clef}} » dans une étape est demandée au lancement (une seule petite fenêtre : le texte du titre, la musique…).

Rangés dans le dossier de synchronisation (suivent l'utilisateur sur ses postes), sinon en local ; ceux du catalogue en ligne
(proposés à la communauté, comme les Goodies) s'ajoutent, en lecture seule (« Garder une copie » pour les modifier).
Un enchaînement : {"nom", "description", "etapes": [action, …], "variables": [{"clef", "libelle", "defaut"}], "a_l_import": bool}
"""
import copy
import json
import os
import re

from .langue import _

VAR = re.compile(r"\{\{(\w+)\}\}")


def dossier(params):
    d = None
    try:
        from .bibliotheque import dossier_philcut_drive
        racine = dossier_philcut_drive(params)
        if racine:
            d = os.path.join(racine, "enchainements")
    except Exception:      # noqa: BLE001
        d = None
    if not d:
        from .config import dossier_donnees
        d = os.path.join(dossier_donnees(), "enchainements")
    os.makedirs(d, exist_ok=True)
    return d


def _fichier(params, nom):
    sur = re.sub(r"[^\w .-]", "", nom).strip()[:60] or "enchainement"
    return os.path.join(dossier(params), sur + ".json")


def du_catalogue():
    try:
        from . import catalogue_ligne as CL
        d = CL.charger("enchainements.json") or {}
    except Exception:      # noqa: BLE001
        d = {}
    out = []
    for e in d.get("enchainements") or []:
        e = dict(e)
        try:
            from .catalogue_ligne import localise
            e["nom"], e["description"] = localise(e.get("nom", "")), localise(e.get("description", ""))
        except Exception:      # noqa: BLE001
            pass
        e["catalogue"] = True
        out.append(e)
    return out


def liste(params):
    """Les miens puis ceux du catalogue, chacun par ordre alphabétique."""
    import unicodedata
    cle = lambda e: unicodedata.normalize("NFD", e.get("nom", "")).encode("ascii", "ignore").decode().lower()
    miens = []
    d = dossier(params)
    for f in sorted(os.listdir(d)):
        if f.endswith(".json"):
            try:
                with open(os.path.join(d, f), encoding="utf-8") as fh:
                    e = json.load(fh)
                if isinstance(e, dict) and e.get("nom"):
                    miens.append(e)
            except (OSError, ValueError):
                continue
    noms = {e["nom"] for e in miens}
    return sorted(miens, key=cle) + sorted([e for e in du_catalogue() if e["nom"] not in noms], key=cle)


def trouver(params, nom):
    n = (nom or "").strip().lower()
    return next((e for e in liste(params) if e["nom"].lower() == n), None)


def enregistrer(params, e):
    e = {k: v for k, v in e.items() if k != "catalogue"}
    e["variables"] = variables(e)
    f = _fichier(params, e["nom"])
    with open(f + ".part", "w", encoding="utf-8") as fh:
        json.dump(e, fh, ensure_ascii=False, indent=1)
    os.replace(f + ".part", f)
    return f


def supprimer(params, nom):
    f = _fichier(params, nom)
    if os.path.exists(f):
        os.remove(f)
        return True
    return False


def variables(e):
    """Les valeurs demandées au lancement, d'après les « {{clef}} » des étapes (libellés gardés s'ils existent)."""
    connues = {v["clef"]: v for v in e.get("variables") or [] if isinstance(v, dict) and v.get("clef")}
    vues = []
    for k in VAR.findall(json.dumps(e.get("etapes") or [], ensure_ascii=False)):
        if k not in [v["clef"] for v in vues]:
            vues.append(connues.get(k) or {"clef": k, "libelle": k.replace("_", " ").capitalize(), "defaut": ""})
    return vues


def etapes_a_faire(e, valeurs):
    """Les étapes, les « {{clef}} » remplacées par les valeurs données (ou leur valeur par défaut)."""
    defauts = {v["clef"]: v.get("defaut", "") for v in variables(e)}

    def rempl(x):
        if isinstance(x, str):
            m = VAR.fullmatch(x)
            if m:                                  # une valeur entière : on garde son type (nombre, liste…)
                return valeurs.get(m.group(1), defauts.get(m.group(1), ""))
            return VAR.sub(lambda mm: str(valeurs.get(mm.group(1), defauts.get(mm.group(1), ""))), x)
        if isinstance(x, list):
            return [rempl(y) for y in x]
        if isinstance(x, dict):
            return {k: rempl(v) for k, v in x.items()}
        return x
    return [rempl(copy.deepcopy(a)) for a in e.get("etapes") or [] if isinstance(a, dict) and a.get("action")]


def decrire(e):
    from . import commande_ia as C
    return [C.decrire(a) for a in e.get("etapes") or []]


# ------------------------------------------------------------------ enregistrer mes gestes
class Enregistreur:
    """« Enregistrer mes gestes » : chaque action faite par « Dites-le en clair », par un enchaînement ou par une commande
    passée au registre pendant l'enregistrement est notée, dans l'ordre."""
    actif = None

    def __init__(self):
        self.etapes = []

    @classmethod
    def demarrer(cls):
        cls.actif = Enregistreur()
        return cls.actif

    @classmethod
    def arreter(cls):
        e, cls.actif = cls.actif, None
        return e.etapes if e else []

    @classmethod
    def noter(cls, actions):
        if cls.actif is not None:
            cls.actif.etapes.extend(copy.deepcopy([a for a in actions if isinstance(a, dict) and not a.get("action", "").startswith("_")]))


CONSIGNE_COMPOSER = ("Tu composes un enchaînement d'actions de montage réutilisable pour le logiciel PhilCut, d'après la demande. "
                      "Réponds en JSON : {\"nom\": \"court\", \"description\": \"une phrase\", \"etapes\": [actions]}. Une valeur qui "
                      "doit être demandée à chaque lancement (texte d'un titre, ambiance de musique…) s'écrit \"{{clef}}\" "
                      "(clef en minuscules, sans accent).")
