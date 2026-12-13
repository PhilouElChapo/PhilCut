"""1.4.121 (Philippe, 13/12 20h55 : « il faut améliorer [l'éclaté] … souviens-toi nos débuts on était sur une montre
éclatée », choix : « modèle 3D créé par l'IA depuis le dessin ») : le dessin d'un sujet (le Piper jaune) devient un objet 3D
déjà découpé en ses vraies pièces (OmniPart sur fal.ai, 0,20 $, votre clef, prix annoncé avant). Le brouillon Blender
l'importe à la place des formes simples et l'éclate pièce par pièce (blender_scene : « eclatement »).

Ce que renvoie OmniPart (vu par la sonde du 13/12, outils_dev/sonde_glb.py) : un GLB de pièces séparées (17 pour un robot),
chacune avec sa texture, en place, taille d'environ une unité. Un même dessin n'est jamais payé deux fois : le GLB est gardé
sous l'empreinte du dessin (dossier des données › pieces3d)."""
import hashlib
import os

from .langue import _
from . import registre_ia as REG

PRIX = 0.20


def dossier():
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "pieces3d")
    os.makedirs(d, exist_ok=True)
    return d


def empreinte(image):
    with open(image, "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()[:16]


def deja(image):
    """Le GLB déjà fabriqué pour ce dessin (gratuit), ou None."""
    try:
        ch = os.path.join(dossier(), empreinte(image) + ".glb")
    except OSError:
        return None
    return ch if os.path.isfile(ch) and os.path.getsize(ch) > 1000 else None


def disponible(params):
    from . import generateurs_video as V
    return bool(V.clef(params or {}, "fal"))


def creer(params, image, progression=None, arret=lambda: False):
    """Le GLB de pièces du dessin `image` ; repris gratuitement s'il existe déjà. Renvoie son chemin."""
    import base64
    import cv2
    from . import generateurs_video as V, objet3d as O3
    ch = deja(image)
    if ch:
        progression and progression(1.0, _("Pièces 3D déjà fabriquées pour ce dessin : reprises, gratuit."))
        return ch
    cle = V.clef(params, "fal")
    if not cle:
        raise RuntimeError(_("Il faut une clef fal.ai : Préférences › IA › Connecter une IA."))
    bgra = cv2.imread(image, cv2.IMREAD_UNCHANGED)
    if bgra is None:
        raise RuntimeError(_("Dessin illisible : {f}", f=os.path.basename(image)))
    if bgra.ndim == 2:
        bgra = cv2.cvtColor(bgra, cv2.COLOR_GRAY2BGR)
    ok, png = cv2.imencode(".png", O3.preparer_image(bgra))
    corps = {"input_image_url": "data:image/png;base64," + base64.b64encode(png.tobytes()).decode()}
    progression and progression(0.05, _("Le dessin part chez OmniPart (fal.ai) : objet 3D en pièces…"))
    r = V.demande_fal(cle, REG.modele("pieces3d"), corps, progression, arret, attente=900.0)
    url = ((r or {}).get("model_mesh") or {}).get("url") or O3._url_glb(r)
    if not url:
        raise RuntimeError(_("OmniPart n'a renvoyé aucun objet : {r}", r=str(r)[:200]))
    sortie = os.path.join(dossier(), empreinte(image) + ".glb")
    V.telecharger(url, sortie + ".part")
    os.replace(sortie + ".part", sortie)
    progression and progression(1.0, _("Objet 3D en pièces reçu."))
    return sortie


def compter(glb):
    """Nombre de pièces (maillages) du GLB, sans Blender ; 0 si illisible."""
    try:
        from . import objet3d as O3
        js, _b = O3._lire_glb(glb)
        return sum(1 for n in js.get("nodes") or [] if "mesh" in n) or len(js.get("meshes") or [])
    except Exception:      # noqa: BLE001
        return 0
