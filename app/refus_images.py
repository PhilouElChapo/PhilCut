"""1.4.221 (Philippe, 27/12 : « seulement s'il y a une erreur, un bouton : les photos envoyées, et on recrée celles qui peuvent poser problème ;
on teste d'abord avec la fiche de Gemini, et si vraiment ça rebloque, on fait inventé ») : après un refus du contrôle de contenu.
1. Sans les gros plans cochés : le visage vient de la fiche seule (gratuit, pour ce plan seulement).
2. Un visage inventé : fiche et gros plan refaits d'après la description et la tenue. Les photos ne partent pas : le but n'est jamais de refaire
   passer le visage d'une vraie personne.
1.4.222 (Philippe : « la bibliothèque n'est pas touchée, on laisse tel quel ») : tout reste dans le film ; un autre modèle vidéo, ou un autre
film, reçoit toujours les images de la bibliothèque."""
import os
import shutil
import tempfile
import time

from .langue import _

VISAGE_MINI = 110                     # pixels : en dessous, le visage de la fiche agrandi serait flou et abîmerait la vidéo
PRIX = 0.08                           # une fiche et un gros plan (Gemini)


def noter_refus(film, k):
    p = film["plans"][k]
    p["refus"] = int(p.get("refus") or 0) + 1


def oublier(film, k):
    film["plans"][k].pop("refus", None)


def appliquer(gens, plan):
    """Les personnes du plan telles qu'elles partent : la personne inventée pour ce film si elle existe ; sinon celle de la bibliothèque, sans
    les gros plans écartés après un refus, et avec le visage pris dans sa fiche s'il est net."""
    sans, visages, neuves = set(plan.get("sans") or []), plan.get("visages") or {}, plan.get("inventes") or {}
    if not sans and not neuves:
        return gens
    out = []
    for b in gens:
        i = str(b.get("entree"))
        n = neuves.get(i) or {}
        if n and os.path.isfile(n.get("fiche") or ""):
            out.append(dict(b, fiche=n["fiche"], gros_plans=[g for g in [n.get("gros") or ""] if os.path.isfile(g)], faite=True,
                            description=(n.get("description") or "")[:300], invente=True))
            continue
        restent = [g for g in b.get("gros_plans") or [] if g not in sans]
        v = visages.get(i)
        if len(restent) < len(b.get("gros_plans") or []) and v and v[0] == b["fiche"] and os.path.isfile(v[1]):
            restent.append(v[1])
        out.append(dict(b, gros_plans=restent))
    return out


def changees(plan):
    """Ce plan envoie-t-il autre chose que ma bibliothèque ?"""
    return bool(plan.get("sans") or plan.get("inventes"))


def revenir(film, k):
    """Les images de ma bibliothèque repartent pour ce plan."""
    for c in ("sans", "visages", "inventes"):
        film["plans"][k].pop(c, None)
    relire_consigne(film, k)


def visage_de_la_fiche(fiche, dossier):
    """Le visage cadré dans la fiche, ou "" s'il y est trop petit pour rester net."""
    try:
        import cv2
        import numpy as np
        from . import visages
        from .film_motion import portrait
        img = cv2.imdecode(np.fromfile(fiche, np.uint8), cv2.IMREAD_COLOR)
        vus = visages.trouver(img, 40)
        if not vus or vus[0][2] < VISAGE_MINI:
            return ""
        ch = portrait(fiche, dossier)
        return "" if ch == fiche else ch
    except Exception:      # noqa: BLE001 : sans visage cadré, la fiche suffit
        return ""


def sans_gros_plans(film, k, gens, coches):
    """Etape 1, gratuite : les gros plans cochés ne partent plus pour ce plan. Renvoie le nombre d'images écartées."""
    p = film["plans"][k]
    ecartes = [g for b in gens for g in b.get("gros_plans") or [] if g in coches]
    p["sans"] = sorted(set(p.get("sans") or []) | set(ecartes))
    p.setdefault("visages", {})
    for b in gens:
        if any(g in coches for g in b.get("gros_plans") or []):
            v = visage_de_la_fiche(b["fiche"], film["dossier"])
            if v:
                p["visages"][str(b["entree"])] = [b["fiche"], v]
    relire_consigne(film, k)
    return len(ecartes)


def relire_consigne(film, k):
    """La consigne gardée cite les images par numéro : elle est réécrite quand elles changent (le brouillon, lui, reste)."""
    ((film["plans"][k].get("brouillon") or {}).get("b") or {}).pop("consigne", None)


VUES = ("Character model sheet of an INVENTED person (a new, unknown face that belongs to nobody): {d}. Four views side by side on a plain light grey "
        "background: front view, three-quarter view, side profile, full body from behind. Even soft studio light, photorealistic, sharp, clean plain picture.")
HABITS = " The reference image shows only the OUTFIT: the invented person wears exactly these clothes, shoes and jewellery, and has her or his own new face."


def inventer(params, b, description, progression=None, arret=lambda: False):
    """(fiche, gros plan) d'une personne inventée, d'après la description et la tenue ; aucune photo ne part. Rien n'est encore rangé."""
    from . import ia, sequence_ia as Q, tenues as T
    from .dialogues_bibliotheque_creations import consigne_gros_plan
    av = progression or (lambda f, t="": None)
    d = Q._anglais(" ".join((description or "").split()), True)
    if not d:
        raise ValueError(_("Ecrivez d'abord une description de « {n} ».", n=b["nom"]))
    tenue = b.get("tenue") or {}
    habits = T.texte_anglais(tenue)
    if habits:
        d += "; OUTFIT (it replaces any clothes described before): " + Q._anglais(habits, True)
    image = tenue.get("image") if tenue.get("image") and os.path.isfile(tenue["image"]) else ""
    consigne = VUES.format(d=d.rstrip(". "))
    av(0.1, _("Gemini dessine une nouvelle fiche de « {n} »…", n=b["nom"]))
    png = ia.generer_image_refs(params, consigne + HABITS, [image]) if image else ia.generer_image(params, consigne)
    dossier = tempfile.mkdtemp(prefix="philcut-invente-")
    fiche, gros = os.path.join(dossier, "planche.png"), os.path.join(dossier, "gros_plan.png")
    with open(fiche, "wb") as f:
        f.write(png)
    if arret():
        raise InterruptedError()
    av(0.6, _("Gemini dessine son gros plan, d'après la nouvelle fiche…"))
    png = ia.generer_image_refs(params, consigne_gros_plan("personnage", ""), [fiche], format_="1:1")
    with open(gros, "wb") as f:
        f.write(png)
    return fiche, gros


def garder(film, k, b, description, fiche, gros, partout=True):
    """La personne inventée sert dans ce plan, et dans les autres plans filmés de ce film si `partout` (même visage d'un plan à l'autre).
    Ma bibliothèque n'est pas touchée."""
    i, d = str(b["entree"]), os.path.join(film["dossier"], "inventes")
    os.makedirs(d, exist_ok=True)
    base = os.path.join(d, f"{i}_{int(time.time() * 1000)}")
    n = {"fiche": base + "_fiche.png", "gros": base + "_gros_plan.png", "description": description}
    shutil.copyfile(fiche, n["fiche"])
    shutil.copyfile(gros, n["gros"])
    for m, p in enumerate(film["plans"]):
        if m == k or (partout and p["genre"] == "filme"):
            p.setdefault("inventes", {})[i] = dict(n)
            relire_consigne(film, m)
    return n


def deja_filmes(params, film, b):
    """Les numéros des plans déjà fabriqués où cette personne apparaît : elle y garde son ancien visage."""
    from . import film_motion as F
    return [n + 1 for n, p in enumerate(film["plans"]) if os.path.isfile(p.get("chemin") or "")
            and any(x["entree"] == b["entree"] for x in F.qui(params, p))]
