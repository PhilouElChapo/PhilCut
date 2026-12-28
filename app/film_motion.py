"""Motion long, comme un film (1.4.192).

Philippe, 24/12 16h48 : « tu mets motion long comme un film, on se ressert de notre motion qui marche, et là un seul prompt découpé en
plans avec raccord de plan : il découpe et génère plan par plan ».

Une animation Motion design n'a qu'un moment en 3D et quatre dessins : un petit film n'y tient pas. Ici, l'IA découpe UN texte en
plans ; chaque plan garde le parcours qui a déjà réussi :
- « filmé » : personnes et caméra qui bougent. Muse Video 2 Référence avec les fiches et une image de départ, exactement comme le
  tarmac du 20/12 ; ou, au choix, un brouillon Blender d'abord (caméra et places), comme l'éclaté du 23/12.
- « motion » : titres, portraits, éclaté d'un objet : la fenêtre Motion design habituelle, remplie d'avance.
Un plan filmé qui suit repart de la dernière image du précédent. Rien n'est payé sans clic, et rien de payé n'est perdu : l'état est
écrit à chaque changement (en_cours, « Reprendre une création en cours »)."""
import os
import re
import time

from .langue import _

MOTEUR = "muse-2-ref"                      # celui du tarmac réussi ; ne pas changer sans essai réel
GUIDE = "muse-guide"                       # le même modèle, avec le brouillon Blender
DUREES = {"filme": (4, 30), "motion": (4, 60)}
MODELES = ("muse-2-ref", "kling-o3-ref", "kling-4-flash-ref", "grok-15-ref")      # sans brouillon : ceux qui reçoivent mes fiches
MAX_PLANS = 14
PRIX_DECOUPE = 0.06
PRIX_MOTION = 1.5                          # préparation, dessins, écriture et relectures, au plus

CONSIGNE_DECOUPE = """You are the first assistant director of a short film. The user wrote ONE text; cut it into the shots of the film, in
order. PhilCut then makes each shot SEPARATELY, so every shot must be complete by itself.

Answer in JSON only:
{"titre": "short title of the film",
 "plans": [{"titre": "3 to 6 words", "genre": "filme" | "motion", "texte": "...", "en": "...", "duree": seconds, "lieu": "image id" | "",
            "images": ["image ids"], "suite": true | false, "blender": true | false}],
 "absents": ["people named by the user who are neither in MY LIBRARY nor in MY IMAGES"],
 "remarques": ["a contradiction or an unclear point of the user's text and what you chose"]}

"filme" = a real shot, by a video AI: people or vehicles that move, a camera that travels. ONE place, ONE continuous action.
"motion" = made by a motion designer: titles, portraits in frames, light effects, mosaics, and the exploded view of an object (it
  opens into its parts and closes again), together with the title that follows it. Real people never walk in a "motion" shot.

Rules:
- "texte": in the user's language, 2 to 6 precise sentences: who is where at the first second, who enters and from which side, what
  each one does, what the camera does, how the shot ends. Write every person's full name as in MY LIBRARY each time (names, not
  "she" or "the two women"): PhilCut finds the sheets by the names. Texts to show on screen are copied exactly, between « ».
- "en" (only for "filme", else ""): the same shot as an English directing prompt, second by second ("0-3 s: ..."), with the camera,
  the light and "photorealistic cinema, natural movements" (or the user's style if he asks for another one). Same names.
- Everything is said in the positive ("the propeller is still", not "the propeller does not turn").
- "duree": a filmed shot lasts 5 to 12 s, a walk or a descent needs 8 s or more; a "motion" shot 6 to 30 s (4 s per portrait, 8 s for an
  exploded view plus 5 s for its title). The user's total duration is a wish: give each action the time it really needs.
- LOOK at MY IMAGES. "lieu" is the image that shows the place of the shot. When "suite" is false, the shot STARTS exactly on that
  picture: whoever is not in the picture enters the frame from a side or a door, and the directions follow the picture (where the
  aircraft, the doors and the free space really are). When the camera goes from one place to another, the first shot ends as it
  leaves the first place, and the next shot starts on the picture of the second place.
- "suite": true only when the shot goes on in the same place just after the previous FILMED shot (it starts on its last image); then say
  where each person already is. The first shot, and a shot in another place, have "suite": false. Always false for "motion".
- "blender": true when the camera path or the trajectories must be precise (a camera that rises or pulls far back, a parachute descent, an
  aircraft that moves), false for people who walk and stop.
- "images": the ids of MY IMAGES that the shot really shows (an object to explode, a backdrop). An exploded view needs the cut-out picture
  of the object and the picture of its place; if that place picture already shows the same object, say it in "remarques" (it must be
  erased from the picture first, or it will be seen twice).
- Keep every element of the user's text, in his order, each in one single shot. Count the people who are really present. If two portraits
  would end at the same place on screen, spread them out. Correct a caption or a frame that was obviously copied for the wrong person.
- At most 14 shots."""


def _plan(d, k, ids):
    genre = "motion" if d.get("genre") == "motion" else "filme"
    a, b = DUREES[genre]
    b = min(b, 15) if genre == "filme" else b                  # découpé court ; l'utilisateur peut allonger (30 s avec Muse)
    try:
        duree = max(a, min(b, int(round(float(d.get("duree") or (8 if genre == "filme" else 12))))))
    except (TypeError, ValueError):
        duree = 8 if genre == "filme" else 12
    return {"titre": str(d.get("titre") or _("Plan {n}", n=k + 1)).strip()[:80], "genre": genre, "texte": str(d.get("texte") or "").strip(),
            "en": str(d.get("en") or "").strip() if genre == "filme" else "", "duree": duree,
            "lieu": d.get("lieu") if d.get("lieu") in ids else "", "images": [i for i in d.get("images") or [] if i in ids],
            "suite": bool(d.get("suite")) and genre == "filme" and k > 0, "blender": bool(d.get("blender")) and genre == "filme", "chemin": ""}


def lire_decoupe(r, mes_images):
    """Les plans, bornés et vérifiés : une suite n'a de sens qu'après un plan filmé."""
    r = r if isinstance(r, dict) else {}
    ids = {m["id"] for m in mes_images or []}
    plans = [_plan(x, k, ids) for k, x in enumerate([x for x in r.get("plans") or [] if isinstance(x, dict) and str(x.get("texte") or "").strip()]
                                                    [:MAX_PLANS])]
    for k, p in enumerate(plans):
        if p["suite"] and plans[k - 1]["genre"] != "filme":
            p["suite"] = False
    return {"titre": str(r.get("titre") or "").strip()[:80], "plans": plans, "absents": [str(x) for x in r.get("absents") or []][:12],
            "remarques": [str(x) for x in r.get("remarques") or []][:8]}


def decouper(params, texte, mes_images, duree=0, taille=(1920, 1080)):
    """Un seul texte → les plans du film. L'IA voit mes images et connaît les fiches de ma bibliothèque."""
    from . import motion_pro as MP
    biblio = MP.bibliotheque_citee(params, texte)
    demande = "THE USER'S TEXT:\n" + texte.strip()
    if duree:
        demande += f"\n\nTotal duration wished: {duree:g} s."
    demande += f"\nFrame: {'vertical' if taille[1] > taille[0] else 'horizontal'}."
    demande += "\n\nMY LIBRARY (people and objects that have a sheet):\n" + ("\n".join(
        f"- {b['nom']} ({b['genre']})" + (f", also called: {', '.join(b['alias'])}" if b.get("alias") else "") for b in biblio) or "- none")
    vues = [m for m in mes_images or [] if os.path.isfile(m["chemin"])][:8]
    demande += "\n\nMY IMAGES (attached, in this order):\n" + ("\n".join(
        f"- {m['id']}: " + ("the picture of a PLACE" if m.get("decor") else "an object, a person or a logo")
        + (f"; in the text it is also called: {', '.join(m['alias'])}" if m.get("alias") else "") for m in vues) or "- none")
    from . import brouillon3d as B3
    r = MP.demander_entier(B3.params_3d(params), CONSIGNE_DECOUPE, demande, 9000, images=[m["chemin"] for m in vues] or None)
    film = lire_decoupe(r, vues)
    if not film["plans"]:
        raise ValueError(_("L'IA n'a trouvé aucun plan dans ce texte : décrivez ce que l'on voit, dans l'ordre."))
    film.update(texte=texte, mes_images=[dict(m) for m in mes_images or []], taille=list(taille), dossier=dossier_film())
    return film


def dossier_film():
    from . import motion as M
    d = os.path.join(M.dossier(), "films", time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(d, exist_ok=True)
    return d


def format_de(film):
    L, H = film.get("taille") or (1920, 1080)
    return "9:16" if H > L else ("1:1" if H == L else "16:9")


def qui(params, plan):
    """Les fiches de ma bibliothèque nommées dans le texte du plan (le texte modifié compte aussitôt)."""
    from . import motion_pro as MP, refus_images
    return refus_images.appliquer(MP.bibliotheque_citee(params, plan.get("texte", "")), plan)


def habit(b):
    """La tenue choisie pour cette personne dans ma bibliothèque, en anglais ; "" si aucune."""
    from . import tenues as T
    return T.texte_anglais(b.get("tenue"))


def tenues_en(gens):
    """1.4.196 (Philippe, 25/12) : la tenue choisie est dite, elle n'était écrite nulle part."""
    lignes = [f"{b['nom']} wears {habit(b)}." for b in gens if habit(b)]
    return "\n" + " ".join(lignes) if lignes else ""


def arrivee(film, k):
    """L'image sur laquelle le plan doit finir : la photo du lieu du plan suivant, si la case est cochée."""
    ch = photo_suivante(film, k)
    return ch if film["plans"][k].get("vers_suivant") else ""


def photo_suivante(film, k):
    s = film["plans"][k + 1] if k + 1 < len(film["plans"]) else None
    return image(film, s.get("lieu")) if s and not s.get("suite") else ""


def envois(params, film, k):
    """[(ce que c'est, image)] : exactement ce qui part à l'IA vidéo pour ce plan, montré avant de payer."""
    p, out = film["plans"][k], []
    if p["genre"] != "filme":
        return [(b["nom"], b["fiche"]) for b in qui(params, p)] + [(i, image(film, i)) for i in p.get("images") or [] if image(film, i)]
    if p.get("suite") and k > 0:
        ch = film["plans"][k - 1].get("chemin") or ""
        fin = os.path.splitext(ch)[0] + "_fin.jpg"
        if os.path.isfile(fin):
            out.append((_("départ : fin du plan {n}", n=k), fin))
    lieu = image(film, p.get("lieu"))
    if lieu:
        out.append((_("lieu") if p.get("suite") else _("départ"), lieu))
    for b in qui(params, p):
        out.append((b["nom"], b["fiche"]))
        if b.get("tenue_image"):
            out.append((_("{n}, sa tenue", n=b["nom"]), b["tenue_image"]))
        out += [(_("{n}, de près", n=b["nom"]), g) for g in b.get("gros_plans") or []]
    out += [(i, image(film, i)) for i in p.get("images") or [] if i != p.get("lieu") and image(film, i) and not _est_lieu(film, i)]
    if arrivee(film, k):
        out.append((_("arrivée"), arrivee(film, k)))
    return out


def modele_de(params, plan):
    """L'IA vidéo d'un plan sans brouillon : celle choisie, sinon Muse (la méthode du tarmac)."""
    from . import generateurs_video as GV
    m = GV.modele(plan.get("modele") or MOTEUR, params)
    return m if m and GV.clef(params, m["fournisseur"]) else GV.modele(MOTEUR, params)


def duree_max(params, plan):
    if plan["genre"] == "motion":
        return DUREES["motion"][1]
    return 15 if plan.get("blender") else max((modele_de(params, plan) or {}).get("durees") or [15])


def image(film, ident):
    return next((m["chemin"] for m in film.get("mes_images") or [] if m["id"] == ident and os.path.isfile(m["chemin"])), "")


def depart(film, k):
    """L'image dont part un plan filmé : la dernière du plan d'avant (suite), sinon la photo du lieu."""
    p = film["plans"][k]
    if p.get("suite") and k > 0:
        avant = film["plans"][k - 1]
        if not os.path.isfile(avant.get("chemin") or ""):
            raise ValueError(_("Le plan {n} part de la dernière image du plan {m} : fabriquez d'abord le plan {m}.", n=k + 1, m=k))
        from .sequence_ia import derniere_image
        ch = derniere_image(avant["chemin"], os.path.splitext(avant["chemin"])[0] + "_fin.jpg")
        if ch:
            return ch
    return image(film, p.get("lieu"))


def manque(params, film, k):
    """Ce qui empêche de fabriquer ce plan ; "" si tout est là."""
    from . import generateurs_video as GV
    p = film["plans"][k]
    if not p["texte"].strip():
        return _("Ecrivez ce qui se passe dans ce plan.")
    if p["genre"] == "filme":
        if not GV.clef(params, (modele_de(params, p) or {}).get("fournisseur") or "fal") or (p.get("blender") and not GV.clef(params, "fal")):
            return _("Il faut une clef fal.ai (Muse) : Edition › Préférences › IA.")
        if p.get("suite") and k > 0 and not os.path.isfile(film["plans"][k - 1].get("chemin") or ""):
            return _("Fabriquez d'abord le plan {m} : celui-ci part de sa dernière image.", m=k)
    return ""


def prix(params, plan):
    """Le prix annoncé d'un plan, en dollars."""
    from . import generateurs_video as GV, motion_pro as MP
    if plan["genre"] == "motion":
        eclate = eclate_du_plan(plan)
        g = MP.modele_guide(params) if eclate else None
        return round(PRIX_MOTION + (GV.prix_guide(g, 7) + 0.45 if g else 0.0), 2)
    if plan.get("blender"):
        return round(GV.prix_guide(GV.guide(GUIDE), plan["duree"]) + MP.prix_scene(params), 2)
    return round(GV.prix(modele_de(params, plan), plan["duree"]), 2)


def eclate_du_plan(plan):
    from .brouillon3d import est_eclate
    t = plan.get("texte", "")
    return est_eclate(t) or bool(re.search(r"\b[ée]clat[ée]", t, re.I))


def consigne_en(params, plan):
    """La consigne anglaise d'un plan filmé ; réécrite quand son texte a été changé."""
    if plan.get("en"):
        return plan["en"]
    from . import ia
    r = ia.demander(params, "Rewrite this film shot as an English directing prompt for a video AI, second by second (\"0-3 s: ...\"), with "
                    "the camera, the light and the style. Keep every person's name exactly as written, keep every action and direction, "
                    "say everything in the positive. Photorealistic cinema with natural movements unless another style is asked. Answer in "
                    "JSON only: {\"en\": \"...\"}", f"Duration: {plan['duree']} s.\n{plan['texte']}", json_attendu=True, max_jetons=1500)
    plan["en"] = str((r or {}).get("en") or "").strip() or plan["texte"]
    return plan["en"]


def _sortie(film, k):
    return os.path.join(film["dossier"], f"plan{k + 1:02d}_{int(time.time() * 10) % 10 ** 8}.mp4")


def _noter(film, k, texte):
    from .journal import noter_motion
    noter_motion(f"   Film, plan {k + 1} « {film['plans'][k]['titre']} » : {texte}")


def filmer(params, film, k, progression=None, arret=lambda: False):
    """Un plan filmé sans brouillon : le parcours du tarmac (Muse Référence, image de départ, fiches de chacun)."""
    from . import generateurs_video as GV
    p = film["plans"][k]
    dep = depart(film, k)
    gens = qui(params, p)
    refs = [(b["nom"], [b["fiche"]] + list(b.get("gros_plans") or [])) for b in gens]
    refs += [(f"{TENUE_EXACTE} {b['nom']}", [b["tenue_image"]]) for b in gens if b.get("tenue_image")]
    lieu = image(film, p.get("lieu"))
    if lieu and lieu != dep:                       # plan qui suit : la photo du lieu garde le lieu juste
        refs.append(("The place", [lieu]))
    refs += [(i, [image(film, i)]) for i in p.get("images") or [] if i != p.get("lieu") and image(film, i) and not _est_lieu(film, i)]
    texte, sortie, m = consigne_en(params, p) + tenues_en(gens), _sortie(film, k), modele_de(params, p)
    _noter(film, k, f"{m['id']}, {p['duree']} s, départ : {os.path.basename(dep) or 'libre'}, fiches : {', '.join(n for n, _i in refs) or '-'}\n"
                    f"   Consigne envoyée : {texte}")
    plus = {"image_fin": arrivee(film, k)} if arrivee(film, k) else {}
    return GV.generer(params, m["id"], texte, sortie, p["duree"], format_de(film), dep or None, progression, arret, references=refs, **plus)


def duree_recue(film, k, chemin):
    """1.4.220 : (secondes reçues, secondes demandées) quand la vidéo est plus courte que demandé, sinon None ; noté au journal."""
    from . import moteur
    p = film["plans"][k]
    b = (p.get("brouillon") or {}).get("b") or {}
    voulue = float((b.get("scene") or {}).get("duree") or p["duree"]) if p.get("blender") else float(p["duree"])
    try:
        recue = float(moteur.sonder(chemin).get("duree") or 0)
    except Exception:      # noqa: BLE001
        return None
    _noter(film, k, f"vidéo reçue : {recue:.1f} s ({voulue:g} s demandées)")
    return (recue, voulue) if 0 < recue < voulue - 0.5 else None


def _est_lieu(film, ident):
    return any(m["id"] == ident and m.get("decor") for m in film.get("mes_images") or [])


TENUE_EXACTE = "the EXACT CLOTHES, shoes and jewellery worn in this shot, in place of the clothes seen on the sheet, by"


def preparer_guide(params, film, k):
    """(plan 3D, images) d'un plan filmé avec brouillon : les fiches sans redessin, le lieu (ou la dernière image) comme décor."""
    p = film["plans"][k]
    dep = depart(film, k)
    images = {}
    if dep:
        images["set"] = {"chemin": dep, "decor": True, "en": "the set of the shot"}
        if p.get("suite"):
            images["set"]["legende"] = ("the EXACT FIRST FRAME of the shot, last image of the previous shot: same place, same people at the same "
                                        "places, same light")
    for b in qui(params, p):
        images[b["id"]] = {"chemin": b["fiche"], "fiche": b["fiche"], "nom_biblio": b["nom"], "genre_biblio": b["genre"],
                           "en": f"{b['nom']}" + (f", wearing {habit(b)}" if habit(b) else "") + f": {b['description']}"}
    for b in qui(params, p):
        if b.get("tenue_image"):
            images[f"{b['id']}_tenue"] = {"chemin": b["tenue_image"], "telle": True, "en": f"{TENUE_EXACTE} {b['nom']}"}
    for i in p.get("images") or []:
        if i != p.get("lieu") and image(film, i) and not _est_lieu(film, i) and i not in images:
            images[i] = {"chemin": image(film, i), "telle": True, "en": f"the object {i}"}
    if arrivee(film, k):
        images["end"] = {"chemin": arrivee(film, k), "telle": True, "en": "how the shot ENDS: the last second reaches this frame"}
    # 1.4.224 : les fiches de tous d'abord, puis un gros plan de chacun à tour de rôle : un modèle qui prend peu d'images n'oublie personne
    gens = qui(params, p)
    for n in range(max([len(b.get("gros_plans") or []) for b in gens], default=0)):
        for b in gens:
            if n < len(b.get("gros_plans") or []):
                quoi = "the face of" if b["genre"] in ("personnage", "musicien") else "a detail of"
                images[f"{b['id']}_face{n + 1}"] = {"chemin": b["gros_plans"][n], "telle": True, "en": f"{quoi} {b['nom']}, close-up"}
    plan = {"id": f"plan{k + 1:02d}", "en": consigne_en(params, p), "duree": p["duree"], "refs": [i for i in images if i != "set"]}
    if p.get("suite"):
        plan["en"] += "\nThe set picture is the exact first frame: place the people and the camera as they are in it."
    return plan, images


def brouillon(params, film, k, progression=None, arret=lambda: False):
    """Le brouillon Blender d'un plan filmé : (plan 3D, images, brouillon). Quelques centimes pour l'IA qui place, rendu gratuit."""
    from . import blender, motion_pro as MP
    av = progression or (lambda f, t="": None)
    if not blender.trouver(params):
        blender.installer(lambda f, t="": av(0.3 * f, t), arret)
    av(0.32, _("L'IA place la caméra et les personnes…"))
    plan, images = preparer_guide(params, film, k)
    scene = MP.scene_plan3d(params, plan, film["taille"], film["dossier"], images, habiller=False)
    from . import brouillon3d as B3
    if abs(float(scene.get("duree") or 0) - plan["duree"]) > 0.05 and not B3.est_eclate(plan.get("en", "")):
        _noter(film, k, f"scène de {scene.get('duree')} s ramenée aux {plan['duree']} s choisies")
        scene = B3.etirer(scene, plan["duree"])             # 1.4.220 (Philippe, 27/12 : « n'oublie pas le problème de durée ») : la mienne commande
    b = MP.brouillon_plan3d(params, plan, scene, film["dossier"], lambda f, t="": av(0.5 + 0.5 * f, t), arret)
    if film["plans"][k].get("suite"):
        b["depart"] = images["set"]["chemin"]
    garder_brouillon(film, k, plan, b, images)
    b["modele_guide"] = GUIDE                      # des personnes réelles : le modèle qui a tenu les visages du tarmac
    return plan, images, b


def _empreinte(film, k):
    p = film["plans"][k]
    avant = film["plans"][k - 1].get("chemin") if p.get("suite") and k > 0 else ""
    return [p["texte"], p["duree"], p.get("lieu") or "", bool(p.get("suite")), avant or "", bool(p.get("vers_suivant"))]


def garder_brouillon(film, k, plan, b, images=None):
    """1.4.196 (Philippe, 25/12 : « je ne peux pas revenir sur la fenêtre précédente ») : le brouillon reste avec son plan ; un refus de
    l'IA vidéo y ramène, sans rien recalculer ni repayer."""
    film["plans"][k]["brouillon"] = {"cle": _empreinte(film, k), "images": [images[i]["chemin"] for i in plan.get("refs") or [] if i in (images or {})], "en": plan["en"], "b": {c: b[c] for c in ("video", "scene", "positions", "depart",
                                     "modele_guide", "decor_reel", "consigne", "oublies") if b.get(c) is not None}}


def brouillon_garde(params, film, k):
    """(plan 3D, images relues dans la bibliothèque, brouillon) si le plan n'a pas changé depuis, sinon None."""
    g = film["plans"][k].get("brouillon") or {}
    b = dict(g.get("b") or {})
    if g.get("cle") != _empreinte(film, k) or not os.path.isfile(b.get("video") or ""):
        return None
    from . import brouillon3d as B3
    if qui(params, film["plans"][k]) and not B3.personnes(b.get("scene") or {}):
        return None                                          # 1.4.216 : brouillon d'avant, coupé en route : personne dedans, il est refait
    b0 = g.get("images")
    plan, images = preparer_guide(params, film, k)          # les fiches d'aujourd'hui : un personnage refait est pris en compte
    plan["en"] = g.get("en") or plan["en"]
    b.setdefault("positions", {})
    if b0 != [images[i]["chemin"] for i in plan["refs"]]:      # 1.4.224 : la consigne cite les images par numéro ; elles ont changé
        b.pop("consigne", None)
    return plan, images, b


def filmer_guide(params, film, k, plan, images, b, progression=None, arret=lambda: False):
    from . import motion_pro as MP
    plan["duree"] = float((b.get("scene") or {}).get("duree") or plan["duree"])
    r = MP.filmer_plan3d(params, plan, b, images, film["dossier"], format_de(film), progression, arret)
    sortie = _sortie(film, k)
    os.replace(r["chemin"], sortie)
    return sortie


# ------------------------------------------------------------------ plans « motion » : la fenêtre habituelle, remplie d'avance
def portrait(fiche, dossier):
    """Le visage et les épaules découpés dans une fiche (gros plan + corps), pour un cadre ; la fiche entière si aucun visage."""
    try:
        import cv2
        import numpy as np
        from . import visages
        img = cv2.imdecode(np.fromfile(fiche, np.uint8), cv2.IMREAD_COLOR)      # imread rate les chemins accentués sous Windows
        H, L = img.shape[:2]
        vus = visages.trouver(img, max(40, H // 25))
        if not vus:
            return fiche
        x, y, w, h = vus[0]
        l = min(L, int(w * 2.1))
        ht = min(H, int(l * 1.25))
        x0, y0 = max(0, min(L - l, int(x + w / 2 - l / 2))), max(0, min(H - ht, int(y - h * 0.6)))
        sortie = os.path.join(dossier, "portrait_" + os.path.splitext(os.path.basename(fiche))[0] + ".png")
        bout = img[y0:y0 + ht, x0:x0 + l]
        k = max(1.0, 900 / ht)
        cv2.imencode(".png", cv2.resize(bout, None, fx=k, fy=k, interpolation=cv2.INTER_CUBIC) if k > 1 else bout)[1].tofile(sortie)
        return sortie
    except Exception:      # noqa: BLE001 : sans découpe, la fiche sert
        return fiche


def anim_du_plan(params, film, k):
    """La fiche Motion design d'un plan « motion » : son texte, ses images, et les portraits des personnes nommées, tels quels (les
    visages restent exacts, et la limite de quatre dessins ne joue pas)."""
    from . import motion_libre as ML
    p = film["plans"][k]
    voulues = set(p.get("images") or []) | {p.get("lieu")}
    images = [dict(m) for m in film.get("mes_images") or [] if m["id"] in voulues and os.path.isfile(m["chemin"])]
    for m in images:
        if m["id"] == p.get("lieu"):                   # le lieu reste entier, derrière tout
            m.update(role="telle", decor=True)
    pris = {m["id"] for m in images}
    for b in qui(params, p):
        if b["id"] not in pris and b["genre"] not in ("objet", "vehicule"):
            images.append({"id": b["id"], "chemin": portrait(b["fiche"], film["dossier"]), "role": "telle", "fond_garde": True})
    a = ML.fiche(p["texte"])
    a.update(description=p["texte"], taille=list(film["taille"]), duree=float(p["duree"]), duree_imposee=True, mes_images=images[:8])
    a.pop("libre", None)
    return a


# ------------------------------------------------------------------ l'ensemble
def suivant(film):
    """Le premier plan qui reste à fabriquer, ou None."""
    return next((k for k, p in enumerate(film["plans"]) if not os.path.isfile(p.get("chemin") or "")), None)


def fait(film, k, chemin):
    """Le plan est fabriqué. Un plan refait change le départ des suivants : ils sont signalés, jamais effacés."""
    p = film["plans"][k]
    refait = bool(p.get("chemin")) and p["chemin"] != chemin
    p["chemin"] = chemin
    p.pop("perime", None)
    if refait:
        for x in film["plans"][k + 1:]:
            if not x.get("suite"):
                break
            if x.get("chemin"):
                x["perime"] = True
    return p


def poser(projet, film, t0):
    """Les plans fabriqués, l'un après l'autre à la ligne rouge ; chacun reste un plan de la timeline (transition, coupe, retrait)."""
    from . import bruitages, prolonger
    clips, sons = [], []
    for k, p in enumerate(film["plans"]):
        if not os.path.isfile(p.get("chemin") or ""):
            continue
        nom = f"{k + 1}. {p['titre']}"
        image = bruitages.film_seul(p.get("anim")) if p["genre"] == "motion" else ""      # 1.4.193 : ses bruitages à part, réglables
        # après le premier, on suit le plan du film lui-même : « à l'instant t » tomberait dans le clip d'origine qu'on vient de décaler
        c = prolonger.poser(projet, clips[-1], image or p["chemin"], "fin", nom) if clips else \
            prolonger.inserer(projet, image or p["chemin"], t0, nom=nom)
        if c:
            clips.append(c)
            if image:
                sons.append((p["anim"], c))
    for anim, c in sons:                                      # après tous les plans : ils ne sont plus décalés
        bruitages.poser_de_l_animation(projet, anim, c["debut"])
    return clips
