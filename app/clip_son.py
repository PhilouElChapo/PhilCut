"""1.4.205 — le clip suit vraiment la chanson.

Philippe, 25/12 22h02 : « tu crées des plans mais ces plans ne sont pas raccord avec l'instrumentation ; lorsque ça chante, on voit
les visages mais la chanson et le mouvement de lèvres, bof ».

1. Les instruments du morceau (DeFormer, app/instruments.py) disent qui joue à chaque instant : le découpage montre ce musicien.
2. Seedance 2.6 reçoit le passage exact de la chanson : la voix seule quand le plan chante (lèvres), la chanson sinon (gestes).
3. Le moteur rend aussi une bande son : comparée à la nôtre, elle dit de combien l'image est en avance ou en retard, et PhilCut la
   recale. La bande son du clip reste toujours la chanson d'origine."""
import math
import os

from . import instruments as INS
from .langue import _

MAX_S = 30.0
# un musicien seul, montré quand c'est lui qu'on entend le plus : (action, action en anglais, caméra)
JOUE = {
    "guitare": (_("Le guitariste joue, les mains bien visibles sur la guitare"), "the guitarist playing, both hands clearly visible on the "
                "strings and the neck", "medium shot from the front, slow push-in"),
    "basse": (_("Le bassiste joue, plan taille"), "the bass player playing, fingers visible on the strings", "medium shot, slight low angle"),
    "batterie": (_("Le batteur frappe, vu de trois quarts"), "the drummer playing, sticks hitting the drums and cymbals",
                 "three-quarter medium shot of the drum kit"),
    "claviers": (_("Le claviériste joue, les mains sur les touches"), "the keyboard player playing, hands moving on the keys",
                 "medium shot from the side, hands and face in frame"),
    "machines": (_("Le DJ aux machines"), "the DJ working the decks and the synthesizers", "medium shot, coloured backlight"),
    "cordes": (_("Le violoniste joue, l'archet bien visible"), "the violinist playing, the bow moving across the strings",
               "medium shot from the front, bow and face in frame"),
    "cuivres": (_("Le musicien à vent joue"), "the wind player playing, fingers moving on the instrument", "medium shot, warm side light"),
}


# ------------------------------------------------------------------ qui montrer
def ecoute(clip):
    e = (clip.get("analyse") or {}).get("instruments") or {}
    return e if e.get("niveaux") else None


def groupe_entendu(analyse):
    """[(rôle, ce qu'on voit jouer)] d'après les instruments entendus, sans la voix ; [] si le morceau n'a pas été séparé."""
    e = analyse.get("instruments") or {}
    return [(r, en, p) for r, en, p in INS.roles_entendus(e) if r != "chant"] if e.get("niveaux") else []


def accorder(clip, pl, faits=()):
    """Le plan montre qui joue : un musicien seul devient celui qu'on entend le plus à ce moment (celui
    qu'on n'a pas encore vu passe devant, et jamais deux fois de suite le même si un autre joue aussi) ; un plan du groupe garde les musiciens qui jouent. Un plan chanté, le public et le lieu ne changent pas."""
    e = ecoute(clip)
    if not e or pl.get("chant") or not pl.get("qui"):
        return pl
    du_groupe = {m["role"] for m in clip["groupe"]}
    jouent = [(r, p) for r, p in INS.roles_dans(e, pl["debut"], pl["fin"]) if r in du_groupe]
    pl["entendu"] = [p for _r, p in jouent]
    if not jouent:
        return pl
    qui = [r for r in pl["qui"] if r not in ("chant", "chant2")]
    if len(pl["qui"]) == 1 and qui:
        vus, avant = montres(faits), (faits[-1].get("qui") if faits else None)
        choix = next((r for r, _p in jouent if r not in vus), None) or \
            next((r for r, _p in jouent if avant != [r]), jouent[0][0])
        if choix != qui[0] and choix in JOUE:
            fr, en, cam = JOUE[choix]
            pl.update(action=fr, action_en=en, camera=cam, qui=[choix])
    elif len(qui) > 1:
        chanteurs = [r for r in pl["qui"] if r in ("chant", "chant2")]
        pl["qui"] = sorted(chanteurs + [r for r, _p in jouent])
    return pl


def montres(faits):
    return {r for p in faits for r in p.get("qui") or []}


def convient(clip, fait, pl, faits=()):
    """Un plan déjà fait peut-il resservir ici ? Oui s'il ne montre aucun musicien ; sinon il faut que tous ceux qu'il montre jouent
    aussi à ce moment, qu'on y voie celui qu'on entend le plus, et que personne ne joue ici sans avoir été vu une fois."""
    e = ecoute(clip)
    qui = {r for r in fait.get("qui") or [] if r not in ("chant", "chant2")}
    if not e or not qui:
        return True
    jouent = [r for r, _p in INS.roles_dans(e, pl["debut"], pl["fin"]) if r in {m["role"] for m in clip["groupe"]}]
    return not jouent or (jouent[0] in qui and qui <= set(jouent) and (not faits or set(jouent) <= montres(faits)))


def entendu(pl):
    """« Guitare acoustique, Basse » : ce qu'on entend pendant le plan, pour le tableau."""
    return ", ".join(INS.NOMS[p] for p in (pl.get("entendu") or [])[:3])


# ------------------------------------------------------------------ Seedance 2.6
def moteur(clip, params):
    """Le moteur Seedance 2.6 choisi pour ce clip, sinon None."""
    from . import generateurs_video as GV
    m = GV.modele(clip.get("moteur") or "", params) or {}
    return m if m.get("seedance26") and GV.clef(params, m["fournisseur"]) else None


def modele_essai(params):
    from . import generateurs_video as GV, registre_ia as REG
    return GV.modele(REG.modele("video_reference_seedance", params), params)


def duree_payee(pl):
    return max(4, int(math.ceil(pl["fin"] - pl["debut"] - 1e-3)))


def possible(pl):
    return pl["fin"] - pl["debut"] <= MAX_S


def son_du_plan(clip, i):
    """Le passage exact envoyé, à la longueur de la vidéo demandée : (fichier, « chanter » ou « jouer »)."""
    from . import clip_groupe as CG, moteur as FF
    pl = clip["plans"][i]
    voix = (clip.get("analyse") or {}).get("voix")
    chante = bool(pl.get("chant") and voix and os.path.exists(voix))
    if chante:
        part = CG.part_chantee(clip, pl["debut"], pl["fin"])
        chante = part is None or part >= 0.3
    d = duree_payee(pl)
    sortie = os.path.join(CG.dossier(clip), f"plan{i + 1:02d}_{'voix' if chante else 'chanson'}_envoyee.wav")
    FF.lancer(["-y", "-v", "error", "-ss", f"{pl['debut']:.3f}", "-i", voix if chante else clip["chemin"], "-vn", "-ac", "2", "-ar", "48000",
               "-af", f"apad=whole_dur={d}", "-t", str(d), sortie])
    return sortie, "chanter" if chante else "jouer"


def consigne(clip, i, traduire=True):
    """Le plan dit à Seedance : la scène, qui est là, ce que chacun joue. Les mains se voient, puisque la chanson les guide."""
    from . import clip_groupe as CG
    pl = clip["plans"][i]
    if pl.get("consigne"):
        return pl["consigne"]
    humeur = "calm, intimate" if pl["energie"] < 0.35 else "explosive, high energy" if pl["energie"] > 0.7 else "building energy"
    lignes = ["A shot from a music video, " + CG.rendu_en(clip, traduire) + ", one continuous take."]
    qui = [m for m in clip["groupe"] if m["role"] in pl["qui"]]
    if qui:
        lignes.append("In this shot: " + "; ".join(CG.fiche_membre(m, traduire) for m in qui) + ".")
    lignes.append("Action: " + (pl.get("action_en") or CG._en(pl["action"], traduire)).rstrip(".") + f", {humeur}.")
    if pl.get("camera"):
        lignes.append("Camera: " + pl["camera"].rstrip(".") + ".")
    if pl.get("chant"):
        lignes.append("The singer's face stays large, frontal and sharp, the microphone below the mouth.")
    elif qui:
        lignes.append("Mouths closed: this is an instrumental moment.")
    lignes.append("Fictional musicians, plain unbranded instruments and clothes.")
    return "\n".join(lignes)


def fabriquer(clip, i, params, sortie, ident=None, progression=None, arret=lambda: False):
    """Le plan i par Seedance 2.6, guidé par la chanson, puis recalé sur elle. Seules les images sont gardées."""
    from . import clip_groupe as CG, generateurs_video as GV, moteur as FF
    pl = clip["plans"][i]
    d = pl["fin"] - pl["debut"]
    son, mode = son_du_plan(clip, i)
    nom = CG.nom_chanteur(clip, pl)[0] if mode == "chanter" else "the band"
    refs = [(m.get("nom") or CG.ROLES_EN.get(m["role"], m["role"]), [m["image"]]) for m in clip["groupe"]
            if m["role"] in (pl.get("qui") or []) and m.get("image") and os.path.exists(m["image"])]
    brut = sortie[:-4] + "_seedance_brut.mp4"
    GV.generer(params, ident or clip["moteur"], consigne(clip, i), brut, duree_payee(pl), clip.get("format", "16:9"),
               pl.get("image") if pl.get("image") and os.path.exists(pl["image"]) else None, progression, arret,
               references=refs, voix=[(nom, son, mode)])
    ecart, surete = decalage(brut, son)
    pl["recalage"] = {"ecart": ecart, "surete": surete, "mode": mode}
    filtre = []
    if ecart > 0:                                     # l'image arrive en retard : on enlève le début, la dernière image est tenue
        filtre = ["-ss", f"{ecart:.3f}"]
    tenue = f"tpad=start_duration={max(0.0, -ecart):.3f}:start_mode=clone:stop_duration={max(0.0, ecart) + 0.2:.3f}:stop_mode=clone"
    FF.lancer(["-y", "-v", "error"] + filtre + ["-i", brut, "-vf", tenue, "-t", f"{d:.3f}", "-an", "-c:v", "libx264", "-preset",
              "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", sortie])
    return sortie


# ------------------------------------------------------------------ recalage
CADENCE = 100                     # mesures par seconde
SURETE_MINI = 0.35


def _attaques(chemin):
    """La courbe des attaques d'un son (montées de niveau, sur trois bandes de fréquences), 100 par seconde."""
    import numpy as np
    from . import moteur as FF
    brut = FF.sortie(["-i", chemin, "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], delai=300)
    x = np.frombuffer(brut[: len(brut) - len(brut) % 4], dtype=np.float32)
    n, pas = 512, 16000 // CADENCE
    if len(x) < n + 50 * pas:
        return np.zeros(0)
    idx = np.arange(n)[None, :] + pas * np.arange((len(x) - n) // pas)[:, None]
    S = np.abs(np.fft.rfft(x[idx] * np.hanning(n), axis=1))
    out = np.zeros(len(S))
    for a, b in ((2, 12), (12, 64), (64, 256)):
        e = np.log10(S[:, a:b].sum(axis=1) + 1e-3)
        out += np.maximum(0, np.diff(e, prepend=e[:1]))
    return out - out.mean()


def decalage(video, son, maxi=1.0):
    """(secondes, sûreté) : de combien la bande son rendue avec la vidéo est en retard (positif) ou en avance sur le son envoyé.
    0 quand on ne les reconnaît pas assez l'une dans l'autre : on ne recale jamais au hasard."""
    import numpy as np
    try:
        a, b = _attaques(son), _attaques(video)
    except Exception:      # noqa: BLE001 : vidéo rendue sans son
        return 0.0, 0.0
    n = min(len(a), len(b))
    if n < 100 or not a[:n].any() or not b[:n].any():
        return 0.0, 0.0
    k = int(maxi * CADENCE)
    notes = []
    for d in range(-k, k + 1):
        u, v = (a[:n - d], b[d:n]) if d >= 0 else (a[-d:n], b[:n + d])
        notes.append(float(np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-9)))
    j = int(np.argmax(notes))
    surete = round(notes[j], 2)
    if surete < SURETE_MINI:
        return 0.0, surete
    ecart = (j - k) / CADENCE
    return (round(ecart, 3) if abs(ecart) >= 0.04 else 0.0), surete          # moins d'une image : rien à faire


def verdict(pl):
    """Ce qu'on peut dire du calage d'un plan, en clair ; "" si le plan n'est pas passé par ici."""
    r = pl.get("recalage")
    if not r:
        return ""
    if r["surete"] < SURETE_MINI:
        return _("⚠ Seedance n'a pas gardé la chanson dans ce plan : regardez bien les lèvres et les gestes avant de le garder.")
    if r["ecart"]:
        return _("✓ Image recalée de {s} s sur la chanson.", s=f"{abs(r['ecart']):.2f}".replace(".", ","))
    return _("✓ Image et chanson calées.")
