"""1.4.231 (Philippe, 30/12 : « cette fois on ne mélange pas pour les images ») : quelles images d'une personne partent à une IA vidéo.
Une seule règle, ici, pour l'assistant, le film, le motion et le tracé Blender :

- la fiche actuelle et les gros plans faits d'après elle partent ;
- quand une fiche est redessinée, les gros plans d'avant sont mis DE COTE : rien n'est effacé, un clic les fait repartir ;
- un personnage « Inventé » n'envoie jamais ses photos ; « Inspiré de photos » non plus dès qu'il a sa fiche.

De côté : donnees["de_cote"] (les rôles) dans la bibliothèque, p["de_cote"] (les chemins) dans une création."""
import json
import os

GENS = ("personnage", "musicien")
NEUFS = ("invente", "inspire")              # sa fiche est un visage nouveau : les gros plans d'avant ne vont plus avec


def de_cote(e):
    return [r for r in (e.get("donnees") or {}).get("de_cote") or [] if r in (e.get("fichiers") or e.get("_fichiers") or {})]


def partants(e):
    """Les fichiers de la fiche, sans ceux qui sont de côté."""
    cote = set(de_cote(e))
    return {r: p for r, p in (e.get("fichiers") or {}).items() if r not in cote}


def gros_plans(e):
    """Ce qui part pour cette entrée de la bibliothèque : les trois vues pour la vidéo, sinon les gros plans."""
    from . import harmoniser as H
    return H.gros_plans(partants(e))


def tous_les_gros_plans(e):
    return [r for r in sorted(e.get("fichiers") or {}) if r.startswith("gros_plan")]


def regler(params, e, role, part):
    """Un gros plan part, ou reste de côté."""
    from . import bibliotheque_creations as B
    cote = [r for r in de_cote(e) if r != role] + ([] if part else [role])
    return B.garder(params, e["genre"], e["nom"], e.get("description", ""), None, {"de_cote": cote}, e["id"])


def d_avant(e):
    """Gros plans qui partent alors que la fiche a été dessinée après eux (fiches faites avant la 1.4.231) : à signaler, jamais écartés
    sans le dire."""
    f = partants(e)
    if e.get("genre") not in GENS or (e.get("donnees") or {}).get("mode") not in NEUFS or not f.get("planche"):
        return []
    try:
        fiche = os.path.getmtime(f["planche"])
        return [r for r, p in sorted(f.items()) if r.startswith("gros_plan") and os.path.getmtime(p) < fiche - 1
                and r not in ((e.get("donnees") or {}).get("gardes_expres") or [])]
    except OSError:
        return []


# ------------------------------------------------------------------ dans une création
def fiche_json(p):
    """La fiche de la bibliothèque d'où viennent les images de la carte, relue sur le disque (toujours à jour), ou {}."""
    for ref in [p.get("planche")] + list(p.get("images") or []) + list(p.get("gros_plans") or []):
        ch = os.path.join(os.path.dirname(ref or ""), "fiche.json") if ref else ""
        if ch and os.path.isfile(ch):
            try:
                with open(ch, encoding="utf-8") as f:
                    e = json.load(f)
                return dict(e, dossier=os.path.dirname(ch)) if isinstance(e, dict) else {}
            except (OSError, ValueError):
                return {}
    return {}


def ecartes(p, e=None):
    """Les chemins des gros plans qui restent de côté pour cette carte."""
    e = fiche_json(p) if e is None else e
    noms = e.get("_fichiers") or {}
    cote = {os.path.join(e["dossier"], noms[r]) for r in (e.get("donnees") or {}).get("de_cote") or [] if r in noms} if e else set()
    return cote | set(p.get("de_cote") or [])


def mode(p, e=None):
    """« reel », « inspire », « invente » ou "" : celui de la bibliothèque s'il y en a un (il a pu changer depuis)."""
    e = fiche_json(p) if e is None else e
    return ((e.get("donnees") or {}).get("mode") or p.get("mode") or "") if e else p.get("mode") or ""


def photos_a_part(p):
    """Vrai si les photos de cette carte ne doivent pas partir d'elles-mêmes à la vidéo."""
    if p.get("genre") == "objet":
        return False
    m = mode(p)
    return m == "invente" or (m == "inspire" and bool(p.get("planche") and os.path.exists(p["planche"])))


def photos(p):
    """Les photos qui peuvent servir de référence, ou [] pour un personnage inventé."""
    return [] if p.get("genre") != "objet" and mode(p) == "invente" else [i for i in p.get("images") or [] if i and os.path.exists(i)]


def fiche_refaite(p, avant):
    """La création vient de redessiner sa fiche avec un visage nouveau : les gros plans d'avant restent de côté."""
    p["de_cote"] = list(dict.fromkeys(list(p.get("de_cote") or []) + [g for g in avant if g]))


def signature(p):
    """La fiche et le premier gros plan de cette carte, pour savoir si une image de départ montre encore l'ancien visage."""
    from .sequence_ia import gros_plans as gp
    out = []
    for c in [p.get("planche")] + gp(p)[:1]:
        try:
            out.append([os.path.basename(c), os.path.getsize(c), int(os.path.getmtime(c))] if c else [])
        except OSError:
            out.append([])
    return out


def depart_perime(seq, i):
    """Les personnes dont la fiche a changé depuis l'image de départ du plan i : [noms]."""
    from . import sequence_ia as Q
    pl = seq["plans"][i]
    ch = pl.get("image")
    if not (ch and os.path.exists(ch)) or pl.get("image_enchainee") or Q.depart_est_photo(seq, i):
        return []
    faite, vus, out = pl.get("depart_de") or {}, {n.lower() for n in Q.visibles(seq, pl)}, []
    for p in seq.get("personnages") or []:
        if p.get("genre") == "objet" or p["nom"].lower() not in vus or not (p.get("planche") and os.path.exists(p["planche"])):
            continue
        if p["nom"] in faite:
            if faite[p["nom"]] != signature(p):
                out.append(p["nom"])
        elif os.path.getmtime(p["planche"]) > os.path.getmtime(ch) + 1:
            out.append(p["nom"])
    return out
