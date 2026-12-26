"""1.4.207 : changer la tenue d'une personne dans un plan (Philippe, 26/12 : « WearAct dans la proposition des modèles tout
faits ; on sait qu'on sera en 480, puis après on passe en 720 voire plus par notre outil »).

Deux moteurs, au choix, sur clic et prix annoncé :
- WearAct (Taobao), chez Modal avec le jeton de l'utilisateur : 480p, mouvements suivis de près ; usage non commercial. Le modèle
  n'a pas de filtre : il ne reçoit que des tenues livrées avec PhilCut, toutes habillées, jamais une image apportée.
- Muse Video 2 (Meta), par fal.ai : 720p, toutes les tenues, celles de la bibliothèque comprises ; les règles du service
  s'appliquent.
Puis, si l'on veut, le plan passe en 720p ou plus par « Agrandir en haute définition » (SeedVR2, Modal) ou ×2 sur ce poste.
"""
import os
import shutil
import tempfile

from .langue import _

MOTEURS = {"wearact": _("WearAct, chez Modal : 480p, usage non commercial"), "muse": _("Muse Video 2, par fal.ai : 720p, toutes les tenues")}
MAX_DUREE = 20.0
CADENCE = 24
ECARTEES = ("cat:t_plage", "cat:t_robe_soiree")          # tenues légères : pas sur la vidéo d'une vraie personne


def tenues(params, moteur):
    """Les tenues que ce moteur accepte, par ordre alphabétique. WearAct : celles du catalogue livré, avec leur image."""
    from . import tenues as T
    if moteur == "wearact":
        from . import catalogue_prompts as CP
        out = [{"id": "cat:" + e["id"], "nom": e["nom_affiche"], "description": e["description_affichee"], "en": e["en"],
                "image": CP.image(e), "vue": CP.image(e)} for e in CP.entrees("tenue")]
        out = [t for t in out if t["id"] not in ECARTEES and t["image"] and os.path.exists(t["image"])]
    else:
        out = T.toutes(params)
    return sorted(out, key=lambda t: T._net(t["nom"]))


def manque(params, moteur):
    if moteur == "wearact":
        return "" if (params.get("clef_modal") or "").strip() else _("Mettez votre jeton Modal dans Préférences › IA (identifiant:secret).")
    from . import generateurs_video as V
    return "" if V.clef(params, "fal") else _("Il faut une clef fal.ai : Edition › Préférences › IA.")


def prix(moteur, duree):
    if moteur == "wearact":
        from . import calcul_modal as CM
        return CM.prix_wearact(duree)
    from . import generateurs_video as V
    return V.prix_muse_retouche(duree)


def consigne(tenue, moteur):
    from . import tenues as T
    d = T.texte_anglais(tenue)
    if moteur == "wearact":
        return (f"Replace the person's whole outfit with the outfit in [image1]: {d}. Keep the person's face, hairstyle, body, "
                "movements and the background.")
    return f"the main person now wears this outfit, for the whole shot: {d}. Same face, same hair, same body, same movements"


def extraire(chemin, debut, duree, dossier):
    """Le passage (24 images par seconde, 832 points de côté au plus pour l'envoi) et son son à part."""
    from . import moteur as M
    video, son = os.path.join(dossier, "passage.mp4"), os.path.join(dossier, "son.m4a")
    M.lancer(["-y", "-v", "error", "-ss", f"{debut:.3f}", "-i", chemin, "-t", f"{duree:.3f}", "-an", "-vf",
              f"fps={CADENCE},scale='if(gt(iw,ih),-2,min(720,iw))':'if(gt(iw,ih),min(720,ih),-2)'", "-c:v", "libx264",
              "-preset", "veryfast", "-crf", "14", "-pix_fmt", "yuv420p", video])
    try:
        M.lancer(["-y", "-v", "error", "-ss", f"{debut:.3f}", "-i", chemin, "-t", f"{duree:.3f}", "-vn", "-c:a", "aac",
                  "-b:a", "192k", son])
    except Exception:       # noqa: BLE001 : un plan sans son
        son = None
    return video, (son if son and os.path.exists(son) and os.path.getsize(son) > 1000 else None)


def _avec_son(video, son, sortie, duree):
    from . import moteur as M
    M.lancer(["-y", "-v", "error", "-i", video] + (["-i", son, "-map", "0:v", "-map", "1:a"] if son else ["-map", "0:v"])
             + ["-c", "copy", "-t", f"{duree:.3f}", "-movflags", "+faststart", sortie])
    return sortie


def fabriquer(params, moteur, chemin, debut, duree, tenue, sortie, progression=None, arret=lambda: False):
    """Le passage avec la nouvelle tenue, et son son d'origine."""
    prog = progression or (lambda f, t="": None)
    duree = min(float(duree), MAX_DUREE)
    if moteur == "wearact" and tenue["id"] not in {t["id"] for t in tenues(params, moteur)}:
        raise ValueError(_("WearAct ne prend que les tenues livrées avec PhilCut ; pour celle-ci, choisissez Muse Video 2."))
    d = tempfile.mkdtemp(prefix="philcut_tenue_")
    try:
        prog(0.02, _("Préparation du passage…"))
        video, son = extraire(chemin, debut, duree, d)
        if arret():
            raise InterruptedError()
        brut = os.path.join(d, "brut.mp4")
        if moteur == "wearact":
            from . import calcul_modal as CM
            octets, _s = CM.wearact_video(params, video, tenue["image"], consigne(tenue, moteur), lambda f, t="": prog(0.05 + 0.85 * f, t))
            with open(brut, "wb") as f:
                f.write(octets)
        else:
            from . import generateurs_video as V
            refs = [(tenue["nom"], [tenue["image"]])] if tenue.get("image") and os.path.exists(tenue["image"]) else None
            V.retoucher_muse(params, video, consigne(tenue, moteur) + ("; the outfit is the one shown in @Image1" if refs else ""), brut,
                             lambda f, t="": prog(0.05 + 0.85 * f, t), arret, references=refs)
        prog(0.95, _("Remise du son…"))
        return _avec_son(brut, son, sortie, duree)
    finally:
        shutil.rmtree(d, ignore_errors=True)


def agrandissements(params, video):
    """Ce qui peut agrandir le résultat : [(clef, libellé, prix)] ; le gratuit d'abord."""
    from . import agrandir_hd as AH, calcul_modal as CM, moteur as M, packs_ia as P
    info = M.sonder(video) or {}
    v, d = info.get("video") or {}, float(info.get("duree") or 1)
    out = []
    if P.moteur_installe("upscale") and P.modele_actif("upscale", params):
        out.append(("local", _("×2 sur ce poste (gratuit)"), 0.0))
    if (params.get("clef_modal") or "").strip():
        out += [(str(h), lib, CM.prix_agrandir(d, h)) for _k, h, lib in AH.cibles_utiles(v.get("largeur"), v.get("hauteur"))]
    return out


def agrandir(params, video, quoi, sortie, progression=None, arret=lambda: False):
    from . import moteur as M
    info = M.sonder(video) or {}
    d = float(info.get("duree") or 1)
    if quoi != "local":
        from . import agrandir_hd as AH
        return AH.agrandir(params, video, 0.0, d, int(quoi), sortie, progression, arret)
    from . import creatif as C
    muet = sortie + ".muet.mp4"
    C.agrandir(video, muet, 2, 0.0, d, CADENCE, params, progression, arret)
    try:
        return _avec_son(muet, video if info.get("audio") else None, sortie, d)
    finally:
        if os.path.exists(muet):
            os.remove(muet)
