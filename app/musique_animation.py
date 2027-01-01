"""1.4.115 (Philippe, 13/12 10h07) : la musique d'une animation « créée sur mesure … en fonction de ce que tu as vu pour faire
quelque chose de raccord », avec un style au choix (« jouée à la manière d'AC/DC par exemple »).

D'après l'animation : son ambiance (sa description, lue par l'IA de ce poste si elle est là), sa durée exacte, et un tempo
choisi pour que les changements de plan tombent sur des temps. Le style vient de « à la manière de » (vos styles de la
bibliothèque ou la liste livrée) : le moteur ne reçoit que la description du style, jamais un nom. Tout se fait sur ce poste,
gratuitement (IA musique installée dans Préférences › IA locale)."""
import os
import re
import time

from .langue import _

# ambiance d'après les mots de la description (repli sans IA locale)
_AMBIANCES = (
    (r"avion|pilote|vol\b|ciel|fus[ée]e|espace|aventure|explor", "adventurous cinematic orchestral, soaring brass and strings, "
                                                                 "driving percussion, uplifting"),
    (r"course|vitesse|action|combat|poursuite|explos", "energetic action score, pounding drums, tense strings, fast"),
    (r"cartoon|dr[ôo]le|rigolo|gag|enfant|jouet|mignon", "playful cartoon music, pizzicato strings, woodwinds, bouncy, quirky"),
    (r"nuit|myst|peur|sombre|fant[ôo]me|enqu[êe]te", "mysterious dark ambient score, low drones, sparse piano, suspense"),
    (r"amour|douce|tendre|souvenir|famille|mariage", "warm emotional piano and strings, gentle, heartfelt"),
    (r"mer|plage|vacances|soleil|[ée]t[ée]", "sunny relaxed acoustic pop, ukulele and light percussion, breezy"),
    (r"logo|marque|produit|pub|tech|appli", "modern corporate electronic pop, clean synths, steady beat, optimistic"),
)
_DEFAUT = "cinematic modern score, light percussion, warm pads, positive"

CONSIGNE_AMBIANCE = """Here is the description of a short animated video. Write the background music it needs, in English, for an
AI music generator: mood, energy, instrumentation, genre. Instrumental, no vocals. 15 to 30 words, comma-separated, no names.
Answer only with the description.
Video: {description}"""


def ambiance_de(description, params=None, ia=True):
    """Description de l'animation → ambiance musicale (anglais)."""
    texte = (description or "").strip()
    if ia and texte and params is not None:
        try:
            from . import ia_locale
            modele = ia_locale.modele_actif(params)
            if modele:
                r = ia_locale.generer(modele, CONSIGNE_AMBIANCE.format(description=texte[:1200]), [],
                                      systeme="You write music briefs for video soundtracks.", params=params)
                r = re.sub(r"\s+", " ", str(r or "")).strip(" \"'")
                if len(r.split()) >= 5:
                    return r[:400]
        except Exception:      # noqa: BLE001 : sans IA locale, les mots de la description suffisent
            pass
    net = texte.lower()
    for motif, amb in _AMBIANCES:
        if re.search(motif, net):
            return amb
    return _DEFAUT


def style_de(texte, params=None):
    """« à la manière d'AC/DC », « Valse de Vienne » ou un style écrit → (description pour le moteur, noms inconnus)."""
    from . import styles_ia as S
    texte = (texte or "").strip()
    if not texte:
        return "", []
    # « musique » devant : l'instrumental du style, pas la voix du chanteur (la musique d'animation est instrumentale)
    tr = S.transposer("musique " + texte, "musique", params)
    if tr["styles"]:
        return tr["ajout"], tr["inconnus"]
    tr2 = S.transposer("musique à la manière de " + texte, "musique", params)      # un nom seul : « AC/DC », « Debussy »
    if tr2["styles"]:
        return tr2["ajout"], []
    tr["texte"] = re.sub(r"^musique\s*", "", tr["texte"])
    inconnus = tr["inconnus"] or ([texte] if re.match(r"^[A-ZÉÈ0-9][\w/'\- ]{0,40}$", texte) else [])
    return ("" if inconnus else tr["texte"]), inconnus


def caler_tempo(coupures, duree, autour=0, bas=72, haut=150):
    """Le tempo (BPM entier) où les changements de plan tombent le mieux sur un temps ; sans coupure : `autour`."""
    cs = [float(c) for c in coupures if 0.3 < float(c) < float(duree or 0) - 0.3]
    if not cs:
        return int(autour or 0)
    meilleur, score_min = int(autour or 110), None
    for bpm in range(bas, haut + 1):
        temps = 60.0 / bpm
        ecart = sum(min(c % temps, temps - c % temps) / temps for c in cs) / len(cs)
        penal = abs(bpm - (autour or 110)) / (400.0 if autour else 2000.0)      # près du tempo du style, à précision égale
        s = ecart + penal
        if score_min is None or s < score_min - 1e-9:
            meilleur, score_min = bpm, s
    return meilleur


def coupures_de(video, anim=None):
    """Changements de plan : ceux des étapes de l'animation s'ils sont connus, sinon ceux qui se voient à l'image."""
    out = []
    try:
        from . import raccord3d
        out = [float(t) for t, _i, _s in raccord3d.instants(anim or {})]
    except Exception:      # noqa: BLE001
        out = []
    if not out:
        try:
            from . import moteur
            out = moteur.coupes(video, 0.3)
        except Exception:      # noqa: BLE001
            out = []
    return sorted(set(round(t, 2) for t in out))


def consigne(anim, video, style="", params=None, ia=True):
    """{"caption", "bpm", "duree", "coupures", "inconnus", "ambiance", "style"} : ce qui sera demandé au moteur."""
    from . import moteur
    duree = float((moteur.sonder(video) or {}).get("duree") or (anim or {}).get("duree") or 10.0)
    desc = (anim or {}).get("description") or (anim or {}).get("titre") or ""
    st, inconnus = style_de(style, params)
    # 1.4.194 : un style demandé passe seul ; l'ambiance de l'animation (« grelots, orchestre de Noël »…) le noyait
    amb = "" if st else ambiance_de(desc, params, ia)
    bpm_style = 0
    m = re.search(r"(\d{2,3})\s*(?:-\s*\d{2,3}\s*)?bpm", st or "")
    if m:
        bpm_style = int(m.group(1))
    cps = coupures_de(video, anim)
    bpm = caler_tempo(cps, duree, bpm_style, int(bpm_style * 0.95), int(bpm_style * 1.05)) if bpm_style else caler_tempo(cps, duree)
    # le style donne le genre et les instruments ; l'animation donne l'ambiance et l'énergie
    caption = ", ".join(x for x in (st, amb, "instrumental") if x)
    return {"caption": caption, "bpm": bpm, "duree": duree, "coupures": cps, "inconnus": inconnus, "ambiance": amb, "style": st}


def creer(anim, video, style="", params=None, progression=None, arret=lambda: False, sortie=None, moteur=""):
    """La musique sur mesure (MP3), un peu plus longue que l'animation (elle est coupée en fondu au mélange)."""
    from . import creatif as C
    if progression:
        progression(0.02, _("L'animation est regardée : ambiance, durée, changements de plan…"))
    c = consigne(anim, video, style, params)
    if c["inconnus"]:
        from . import styles_ia as S
        if progression:
            progression(0.05, _("L'IA de ce poste décrit le style de {n}", n=", ".join(c["inconnus"])))
        r = S.transposer_ia(c["inconnus"], "musique", "", params, "locale")
        if r:
            S.retenir(params, r, "musique")                   # gardé dans « Mes styles » pour la prochaine fois
            st = ", ".join(r.values())
            c["caption"] = ", ".join(x for x in (st, c["ambiance"], "instrumental") if x)
            c["style"] = st
        else:                                                  # 1.4.193 : dit, au lieu d'une musique faite sans le style demandé
            raise RuntimeError(_("L'IA de ce poste ne sait pas décrire « {n} ». Ouvrez « Mes styles… » › « + Mon style… » pour écrire sa "
                                 "description, ou laissez le style vide.", n=", ".join(c["inconnus"])))
    if not sortie:
        from .config import dossier_donnees
        sortie = os.path.join(dossier_donnees(), "ia_creations", f"musique_animation_{int(time.time())}.mp3")
    os.makedirs(os.path.dirname(sortie), exist_ok=True)
    if moteur in ("lyria", "lyria4"):
        from . import musique_cloud as MC
        MC.musique(c["caption"], sortie, max(20.0, c["duree"] + 2.0), params, True, bpm=c["bpm"], progression=progression, arret=arret,
                   quatre=moteur == "lyria4")
        return dict(c, chemin=sortie)
    C.musique(c["caption"], sortie, max(10.0, c["duree"] + 2.0), params, instrumental=True, bpm=c["bpm"],
              progression=(lambda f, t="": progression(0.08 + 0.92 * f, t)) if progression else None, arret=arret)
    return {"chemin": sortie, **c}
