"""1.4.171 — le décor réel d'après l'image grise du brouillon 3D (Philippe, 21/12 : guide RFIA « image grise → vrai décor par un
générateur d'images, sans personnes »). Blender rend d'abord le brouillon SANS personnes (gratuit) ; Nano Banana 3 en fait un vrai
décor qui garde les formes, le cadrage et les tailles ; l'utilisateur le valide ; il part ensuite en première référence du plan.
Seule l'image part chez l'IA, jamais sans clic ; le prix est affiché avant."""
import os

from .langue import _

PRIX = {"1K": 0.04, "2K": 0.06}
CONSIGNE_DECOR = (
    "The first image is a grey 3D layout of a film set seen from the film camera: simple grey volumes with their real sizes and "
    "places. Repaint it as ONE photorealistic photograph of the real place: keep EXACTLY the same camera angle, framing, "
    "perspective, positions, proportions and sizes of every volume; give each volume the real materials, textures, colours, "
    "plants, signs without readable text, and natural light of that place. There is NO person and no figure anywhere in the "
    "picture: only the set. A clean, sharp, cinematic still. ")


def gris(params, scene, sortie):
    """L'image grise de la première seconde du brouillon, sans aucune personne (rendu Blender, gratuit). Renvoie le chemin PNG."""
    import copy
    from . import brouillon3d as B3
    plie = B3.replier(scene)
    plie = copy.deepcopy(plie)
    plie["objets"] = [o for o in plie["objets"] if o.get("forme") not in ("mannequin", "oeuf")]
    if not plie["objets"]:
        plie["objets"] = [{"id": "sol_vide", "forme": "plan", "dims": [1, 1, 1], "cles": [{"t": 0, "pos": [0, 0, -50]}]}]
    plie["duree"], plie["cadence"] = 1.0, 12
    plie["principal"] = plie["objets"][0]["id"] if plie.get("principal") not in {o["id"] for o in plie["objets"]} else plie["principal"]
    dossiers = [os.path.dirname(o["fichier"]) for o in plie["objets"] if o.get("fichier")]
    neuve = B3.valider(plie, dossiers)
    for k in ("pieces_glb", "dessins_ref", "fichiers_dessins"):
        if scene.get(k):
            neuve[k] = scene[k]
    mp4 = os.path.splitext(sortie)[0] + "_decor.mp4"
    r = B3.fabriquer(neuve, mp4, params)
    import shutil
    shutil.copy2(r["premiere"], sortie)
    for x in (mp4, r["premiere"], r["derniere"]):
        try:
            os.remove(x)
        except OSError:
            pass
    return sortie


def reel(params, grise, description, sortie, resolution="1K"):
    """Le décor réel (PNG) d'après l'image grise. Nano Banana 3 sur fal.ai ; sinon Gemini."""
    from . import atelier_image as AI, generateurs_video as GV, ia
    consigne = CONSIGNE_DECOR + ("The place: " + description.strip()[:600] if (description or "").strip() else "")
    cle = GV.clef(params, "fal")
    if cle:
        corps = {"prompt": consigne, "output_format": "png", "num_images": 1, "resolution": resolution if resolution in PRIX else "1K",
                 "image_urls": [GV.televerser(cle, grise)]}
        r = GV.demande_fal(cle, AI.NANO3_FAL, corps)
        url = ((r.get("images") or [{}])[0]).get("url")
        if not url:
            raise ValueError(_("Nano Banana 3 n'a pas renvoyé d'image."))
        return GV.telecharger(url, sortie)
    with open(grise, "rb") as f:
        octets = ia.retoucher_image(params, f.read(), consigne, None, modeles=[AI.NANO3])
    with open(sortie, "wb") as f:
        f.write(octets)
    return sortie


def contexte_controle(description):
    return ("Picture 2 is a photorealistic film set made from picture 1, a grey layout, for this shot: "
            + (description or "").strip()[:400])


def controler(params, grise, decor, description):
    from . import controle_rendu as CR
    return CR.controler(params, [grise, decor], ["the grey layout (reference)", "the RESULT set to inspect"],
                        contexte_controle(description), CR.CRITERES_DECOR)
