"""1.4.53 : le Labo Grok (Philippe, 06/12 10h51 : « crée-moi une interface rapide pour tester cela et envoyer à la console de
Grok pour générer de la vidéo… de là on améliore PhilCut »).

Un essai de vidéo Grok tout à la main, sans l'assistant : on voit exactement ce qui part.
- l'image de départ (épinglée : c'est <IMAGE_0>) ;
- jusqu'à 4 instants clés (une image à un moment précis : « mon moment », la rencontre) et une dernière image ;
- les références (14 au plus), chacune avec son rôle et son nom : <IMAGE_1>, <IMAGE_2>… dans l'ordre ;
- une consigne courte (deux ou trois phrases), écrite en français et traduite, où chaque personne est nommée par ses images.

Ce que la documentation de xAI dit (lue le 06/12/2026) : avec une image de départ, elle prend <IMAGE_0> et les références
commencent à <IMAGE_1> ; les instants clés sont {image, timestamp_s}, au plus 4, strictement dans la durée, à 1/3 s l'un de
l'autre au moins ; 720p au plus avec des références.

Le prompt proposé par Grok à Philippe (« the man from <IMAGE_0> and <IMAGE_1> » avec une image de départ) désignait donc
l'image de départ (la femme) comme étant l'homme : PhilCut numérote lui-même.
"""
import hashlib
import json
import os
import time

from .langue import _

ROLES = ("personne", "tenue", "lieu", "objet", "style")
NOMS_ROLES = {"personne": _("Personne (visage, allure)"), "tenue": _("Tenue de…"), "lieu": _("Lieu"), "objet": _("Objet"),
              "style": _("Style, lumière")}
MAX_REFS = 14
MAX_CLES = 4
DUREE_CONSEILLEE = 8                  # conseil de Grok lui-même : 6 à 8 s, moins de dérive
from . import registre_ia as REG
MODELES = (REG.modele("video_reference_grok"), "grok-15-lite")       # le second : catalogue des plans (generateurs_video)


def numeroter(depart, refs):
    """[(n, ref)] : le numéro <IMAGE_n> de chaque référence (0 est l'image de départ quand il y en a une)."""
    d = 1 if depart else 0
    return [(k + d, r) for k, r in enumerate(refs)]


def lignes_images(depart, refs):
    """Les phrases qui disent à Grok ce qu'est chaque image, regroupées par personne : « <IMAGE_1> and <IMAGE_2> show
    Philippe: this exact person… »."""
    lignes = []
    if depart:
        lignes.append("<IMAGE_0> is the exact first frame: the video starts from it, with its place, light and the people "
                      "already in it.")
    groupes = {}
    for n, r in numeroter(depart, refs):
        groupes.setdefault((r.get("role") or "personne", (r.get("nom") or "").strip()), []).append(n)
    for (role, nom), nums in groupes.items():
        tags = " and ".join(f"<IMAGE_{n}>" for n in nums)
        qui = nom or "this person"
        verbe = "shows" if len(nums) == 1 else "show"
        if role == "personne":
            lignes.append(f"{tags} {verbe} {qui}: this exact person, same face, hair, glasses, body and proportions.")
        elif role == "tenue":
            lignes.append(f"{tags} {verbe} the outfit of {qui}.")
        elif role == "lieu":
            lignes.append(f"{tags} {verbe} the place{(' (' + nom + ')') if nom else ''}.")
        elif role == "objet":
            lignes.append(f"{tags} {verbe} {qui}: this exact object, same shape and colours.")
        else:
            lignes.append(f"{tags} {verbe} the style and light to follow.")
    return lignes


def consigne(depart, refs, action_en, camera_en="", cles=None):
    """La consigne anglaise complète, courte : qui est quoi, l'action, la caméra, la fidélité."""
    lignes = lignes_images(depart, refs)
    if action_en.strip():
        lignes.append(action_en.strip())
    if cles:
        lignes.append("The clip passes exactly through the given keyframes at their moments.")
    if camera_en.strip():
        lignes.append("Camera: " + camera_en.strip().rstrip(".") + ".")
    noms = list(dict.fromkeys((r.get("nom") or "").strip() for r in refs if r.get("role") in ("personne", None)
                              and (r.get("nom") or "").strip()))
    if noms:
        lignes.append(", ".join(noms) + " keep exactly the faces of their reference images. Realistic, natural motion.")
    return "\n".join(lignes)


def corps(modele_api, prompt, duree, format_, depart_url=None, refs_urls=(), cles=(), fin_url=None, son=False,
          son_param=None):
    """La demande à POST /v1/videos/generations, telle quelle."""
    c = {"model": modele_api, "prompt": prompt, "duration": int(max(1, min(15, round(duree)))), "resolution": "720p",
         "aspect_ratio": "9:16" if format_ == "9:16" else "16:9"}
    if depart_url:
        c["image"] = {"url": depart_url}
    if refs_urls:
        c["reference_images"] = [{"url": u} for u in refs_urls]
    if cles:
        c["keyframes"] = [{"image": {"url": u}, "timestamp_s": round(float(t), 2)} for u, t in cles]
    if fin_url:
        c["last_frame"] = {"url": fin_url}
    if son_param:
        c[son_param] = bool(son)
    return c


def verifier(duree, depart, refs, cles, fin):
    """Ce qui empêche l'envoi ("" si rien) : limites de xAI."""
    if not (depart or refs or cles or fin):
        return _("Ajoutez au moins une image : départ, référence, instant clé ou dernière image.")
    if len(refs) > MAX_REFS:
        return _("{n} références : Grok en reçoit {m} au plus.", n=len(refs), m=MAX_REFS)
    if len(cles) > MAX_CLES:
        return _("{n} instants clés : Grok en reçoit {m} au plus.", n=len(cles), m=MAX_CLES)
    temps = sorted(float(t) for _i, t in cles)
    for t in temps:
        if not 0 < t < duree:
            return _("Un instant clé doit être entre 0 et {d} s (la durée), sans les toucher.", d=duree)
    for a, b in zip(temps, temps[1:]):
        if b - a < 1 / 3:
            return _("Deux instants clés doivent être à 1/3 s l'un de l'autre au moins.")
    return ""


def prix(params, ident, duree, nb_images):
    from . import generateurs_video as GV
    m = GV.modele(ident, params) or {}
    return round(float(m.get("prix_s", 0.14)) * int(duree) + float(m.get("prix_image", 0.01)) * nb_images, 2)


def generer(params, ident, prompt, sortie, duree, format_, depart=None, refs=(), cles=(), fin=None, son=False,
            progression=None, arret=lambda: False):
    """Envoie l'essai tel quel et attend la vidéo (même reprise qu'un plan : une coupure ne fait pas repayer)."""
    from . import generateurs_video as GV
    from .credit_ia import noter_depense
    m = GV.modele(ident, params)
    cle = GV.clef(params, "xai")
    if not m or not cle:
        raise GV.ErreurGenerateur(_("Il faut une clef xAI (Edition › Préférences › IA)."))
    av = GV.progression_souple(progression) or (lambda f, t=None: None)
    av(0.02, _("Préparation des images"))
    c = corps(m["modele"], prompt, duree, format_,
              GV.image_xai(depart) if depart else None,
              [GV.image_xai(r["image"]) for r in refs],
              [(GV.image_xai(i), t) for i, t in cles],
              GV.image_xai(fin) if fin else None, son, m.get("son_param"))
    empreinte = hashlib.sha1(json.dumps(c, sort_keys=True).encode("utf-8")).hexdigest()[:16]
    note = GV.demande_en_cours(sortie, empreinte)
    ident_x = note.get("id") if time.time() - float(note.get("quand") or 0) < 6 * 3600 else None
    if not ident_x:
        av(0.05, _("Envoi à xAI"))
        r = GV._http_xai(f"{GV.XAI}/v1/videos/generations", cle, c)
        ident_x = r.get("request_id")
        if not ident_x:
            raise GV.ErreurGenerateur(_("Réponse inattendue de xAI : {r}", r=str(r)[:200]))
        GV.noter_demande(sortie, empreinte, {"id": ident_x, "quand": time.time()})
        try:
            noter_depense("xai", prix(params, ident, duree, len(refs) + len(cles) + (1 if depart else 0) + (1 if fin else 0)))
        except Exception:                            # noqa: BLE001 : le compte est un plus
            pass
    return GV._attendre_xai(cle, ident_x, sortie, empreinte, av, arret, 600.0)


# ------------------------------------------------------------------ essais gardés
def dossier():
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "labo_grok")
    os.makedirs(d, exist_ok=True)
    return d


def _fichier_essais():
    return os.path.join(dossier(), "essais.json")


def essais():
    try:
        with open(_fichier_essais(), encoding="utf-8") as f:
            return json.load(f) or []
    except (OSError, ValueError):
        return []


def garder_essai(essai):
    """Le plus récent en tête, 60 au plus ; un essai = tout ce qu'il faut pour le refaire et le comparer."""
    liste = [essai] + [e for e in essais() if e.get("quand") != essai.get("quand")]
    with open(_fichier_essais(), "w", encoding="utf-8") as f:
        json.dump(liste[:60], f, ensure_ascii=False, indent=1)
