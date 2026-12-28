"""1.4.227 (Philippe, 28/12 22h35 : « ni la possibilité de modifier ou d'ajouter ») : mes colliers, bagues, collants, vêtements.
Une pièce à soi a un nom, une phrase, une photo si l'on veut. Gardée, elle est dans la bibliothèque (genre « tenue », donnée « piece_de ») et
se retrouve à chaque composition ; pour cette fois, elle vit seulement dans la tenue où on l'a mise."""
import os
import shutil
from uuid import uuid4

from . import bibliotheque_creations as B, tenue_composee as TC


def _piece(e):
    d = e.get("donnees") or {}
    return {"piece": TC.PERSO, "fam": d.get("piece_de"), "nom": e["nom"], "fr": e.get("description", ""), "en": d.get("en", ""),
            "image": (e.get("fichiers") or {}).get("image_tenue", ""), "entree": e["id"]}


def toutes(params, fam=None):
    """Mes pièces gardées, prêtes à composer."""
    out = [_piece(e) for e in B.lister(params, ["tenue"]) if (e.get("donnees") or {}).get("piece_de")]
    c = TC.nettoyer({"pour": "f", "pieces": []})
    for p in out:                                          # une par une : une composition en accepte dix au plus
        c["pieces"] += TC.nettoyer({"pour": "f", "pieces": [p]})["pieces"]
    return [p for p in c["pieces"] if not fam or p["fam"] == fam]


def faire(params, fam, nom, fr="", image="", ranger=True, avant=None):
    """La pièce, neuve ou modifiée (`avant`). Sans `ranger`, une pièce gardée n'est pas touchée : le changement reste dans cette tenue."""
    avant = avant or {}
    en = avant.get("en", "") if avant and fr == avant.get("fr") and nom == avant.get("nom") else ""
    if ranger:
        ident = avant.get("entree") or None
        ident = ident if ident and B.lire(params, "tenue", ident) else None
        neuve = image and image != avant.get("image")
        e = B.garder(params, "tenue", nom, fr, {"image_tenue": image} if image and (neuve or not ident) else None, {"piece_de": fam, "en": en, "mode": "invente"}, ident)
        if ident and not image and avant.get("image"):     # photo retirée : à la corbeille de la bibliothèque
            e = B.retirer_fichier(params, e, "image_tenue")
        p = _piece(e)
    else:
        if image and image != avant.get("image"):          # à l'abri du ménage des fichiers temporaires
            from .config import dossier_donnees
            d = os.path.join(dossier_donnees(), "tenues_du_moment")
            os.makedirs(d, exist_ok=True)
            image = shutil.copyfile(image, os.path.join(d, uuid4().hex[:10] + os.path.splitext(image)[1].lower()))
        p = {"piece": TC.PERSO, "fam": fam, "nom": nom, "fr": fr, "en": en, "image": image}
    p.update({k: avant[k] for k in ("coupe", "longueur", "matiere", "couleur", "motif", "couleur2", "details") if k in avant})
    r = TC.nettoyer({"pour": "f", "pieces": [p]})["pieces"]
    if not r:
        raise ValueError("pièce sans nom")
    return r[0]
