"""Ambiance sonore d'après l'image (1.4.65, Philippe, 08/12 : « fond par scène et bruitages ensemble »).

1. Les plans de la piste vidéo 1 sont groupés en scènes (même rush, ou mêmes mots vus par l'analyse, à la suite).
2. Chaque scène reçoit une ambiance de fond d'après ce que l'analyse a vu (mer, forêt, ville, cabine d'avion…), ou d'après
   l'IA qui pilote PhilCut quand on le lui demande (vignettes, payant, confirmé).
3. Des bruitages ponctuels sont proposés : au début d'un plan selon ce qu'on y voit (moteur, porte, vague…), et un souffle
   sur les mouvements forts mesurés par le tri des rushes.
Les fonds sont fabriqués sur ce poste (bruits filtrés et modulés par FFmpeg : libres de droits, sans réseau) ; l'IA musique
de PhilCut peut faire un fond musical d'ambiance à la place. Rien n'est posé sans clic : la fenêtre les montre, cochables,
avec l'écoute avant / après."""
import os
import unicodedata

from .langue import _

# identifiant : (nom, source lavfi, filtres) — {d} : durée en secondes
FONDS = {
    "mer": (_("Mer et vagues"), "anoisesrc=d={d}:c=brown:a=0.7",
            "highpass=f=60,lowpass=f=1100,volume='0.35+0.65*pow(abs(sin(PI*t/6.5)),3)':eval=frame,volume=2.2"),
    "foret": (_("Forêt et oiseaux"), "anoisesrc=d={d}:c=pink:a=0.25",
              "highpass=f=300,lowpass=f=3500,volume=0.5[a];aevalsrc='0.12*sin(2*PI*(3200+700*sin(2*PI*14*t))*t)*gt(sin(2*PI*0.37*t)*sin(2*PI*1.9*t),0.82)+0.08*sin(2*PI*(4100+500*sin(2*PI*22*t))*t)*gt(sin(2*PI*0.23*t+1)*sin(2*PI*2.7*t),0.85)':d={d}[b];[a][b]amix=inputs=2:normalize=0"),
    "vent": (_("Vent, altitude, montagne"), "anoisesrc=d={d}:c=pink:a=0.5",
             "highpass=f=200,lowpass=f=2500,volume='0.5+0.5*sin(2*PI*t/9)':eval=frame,volume=1.4"),
    "pluie": (_("Pluie"), "anoisesrc=d={d}:c=white:a=0.35", "highpass=f=900,lowpass=f=8000,volume=0.9"),
    "ville": (_("Ville, rue, circulation"), "anoisesrc=d={d}:c=brown:a=0.6",
              "highpass=f=40,lowpass=f=600,volume='0.6+0.4*sin(2*PI*t/11)':eval=frame,volume=1.8"),
    "cabine": (_("Cabine d'avion, moteur"), "anoisesrc=d={d}:c=brown:a=0.8",
               "highpass=f=30,lowpass=f=320,volume=2.4[a];sine=f=118:d={d}[h];[h]volume=0.06[h2];[a][h2]amix=inputs=2:normalize=0"),
    "foule": (_("Foule, marché, fête"), "anoisesrc=d={d}:c=pink:a=0.5",
              "bandpass=f=900:width_type=o:w=2.2,volume='0.55+0.45*abs(sin(2*PI*1.7*t)*sin(2*PI*0.6*t))':eval=frame,volume=1.6"),
    "interieur": (_("Intérieur calme (souffle de pièce)"), "anoisesrc=d={d}:c=pink:a=0.08", "lowpass=f=2500,highpass=f=80"),
    "campagne": (_("Campagne, champs"), "anoisesrc=d={d}:c=pink:a=0.3",
                 "highpass=f=250,lowpass=f=2200,volume='0.6+0.4*sin(2*PI*t/10)':eval=frame,volume=0.8[a];aevalsrc='0.1*sin(2*PI*(2800+600*sin(2*PI*18*t))*t)*gt(sin(2*PI*0.29*t)*sin(2*PI*2.3*t),0.86)':d={d}[b];[a][b]amix=inputs=2:normalize=0"),
}

# mots vus par l'analyse (français et anglais, sans accents) → fond
MOTS = {
    "mer": ("mer", "plage", "vague", "ocean", "port", "bateau", "voilier", "sea", "beach", "wave", "harbour", "boat", "littoral", "cote"),
    "foret": ("foret", "arbre", "bois", "sous-bois", "jardin", "parc", "forest", "tree", "wood", "garden"),
    "vent": ("montagne", "sommet", "neige", "falaise", "altitude", "ciel", "nuage", "mountain", "snow", "cliff", "sky", "cloud"),
    "pluie": ("pluie", "orage", "rain", "storm", "parapluie"),
    "ville": ("ville", "rue", "voiture", "route", "trafic", "immeuble", "city", "street", "car", "road", "traffic", "building"),
    "cabine": ("avion", "cockpit", "cabine", "aeroport", "piste", "helicoptere", "aircraft", "plane", "airport", "runway", "helicopter"),
    "foule": ("foule", "marche", "fete", "concert", "stade", "crowd", "market", "party", "festival", "public"),
    "interieur": ("maison", "salon", "cuisine", "bureau", "chambre", "interieur", "room", "kitchen", "office", "indoor", "magasin"),
    "campagne": ("champ", "campagne", "prairie", "ferme", "vigne", "field", "countryside", "farm", "meadow", "vache", "cheval"),
}

# bruitages ponctuels (identifiants de bruitages.SONS) selon les mots
PONCTUELS = {"moteur": ("moteur", "avion", "voiture", "moto", "engine", "car", "plane"), "sonnette": ("porte", "door", "entree"),
             "declic": ("photo", "appareil", "camera"), "coeur": ("course", "sport", "stress"), "sifflet": ("match", "stade", "arbitre")}


def _norm(s):
    return unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().lower()


def mots_media(m):
    """Les mots que l'analyse (IA locale ou fiche) a vus dans ce média."""
    a = m.get("ia_locale") or {}
    morceaux = [a.get("nom", ""), a.get("resume", ""), " ".join(a.get("lieux_objets") or []),
                (m.get("analyse") or {}).get("resume", ""), m.get("nom", "")]
    return set(_norm(" ".join(morceaux)).replace(",", " ").replace(".", " ").split())


def fond_pour(mots):
    """Le fond qui correspond le mieux aux mots ; None si rien ne parle."""
    meilleurs = sorted(((sum(1 for w in mots if any(w.startswith(k) for k in ks)), f) for f, ks in MOTS.items()), reverse=True)
    return meilleurs[0][1] if meilleurs and meilleurs[0][0] > 0 else None


# 1.4.114 (Philippe, 13/12 : « Sonoriser le film d'après les images » : musique, ambiance et bruitages ensemble) : l'ambiance
# musicale qui va avec ce que montrent les plans (le fond le plus présent décide)
MUSIQUE_DU_FOND = {"mer": "calme", "foret": "acoustique", "vent": "aventure", "pluie": "piano", "ville": "electro",
                   "cabine": "aventure", "foule": "joyeuse", "interieur": "piano", "campagne": "acoustique"}


def musique_pour(scenes_):
    """L'ambiance musicale (musiques.AMBIANCES) la plus juste pour ces scènes : celle du fond qui dure le plus."""
    duree = {}
    for s in scenes_ or []:
        if s.get("fond"):
            duree[s["fond"]] = duree.get(s["fond"], 0.0) + float(s["fin"]) - float(s["debut"])
    if not duree:
        return "cinema"
    return MUSIQUE_DU_FOND.get(max(duree, key=duree.get), "cinema")


def scenes(projet):
    """[{"plans": [clips], "debut", "fin", "mots", "fond"}] : plans à la suite, même rush ou mots proches."""
    from .projet import fin_clip
    out = []
    for c in sorted(projet.clips_piste("video"), key=lambda c: c["debut"]):
        m = projet.media(c["media"]) or {}
        if m.get("reglage"):
            continue
        mots = mots_media(m)
        s = out[-1] if out else None
        proches = s and (c["debut"] - s["fin"] < 0.1) and (
            c["media"] in {x["media"] for x in s["plans"]}
            or (mots and s["mots"] and len(mots & s["mots"]) / max(1, len(mots | s["mots"])) >= 0.3)
            or (fond_pour(mots) and fond_pour(mots) == s["fond"]))
        if proches:
            s["plans"].append(c)
            s["fin"] = fin_clip(c)
            s["mots"] |= mots
            s["fond"] = s["fond"] or fond_pour(mots)
        else:
            out.append({"plans": [c], "debut": c["debut"], "fin": fin_clip(c), "mots": set(mots), "fond": fond_pour(mots)})
    return out


def ponctuels(projet, scene):
    """Bruitages proposés pour une scène : [{"son", "t", "pourquoi"}]."""
    out = []
    for c in scene["plans"]:
        mots = mots_media(projet.media(c["media"]) or {})
        for son, ks in PONCTUELS.items():
            if any(any(w.startswith(k) for k in ks) for w in mots) and not any(x["son"] == son for x in out):
                out.append({"son": son, "t": c["debut"] + 0.2, "pourquoi": _("vu dans « {p} »", p=c.get("nom") or "")})
        tr = ((projet.media(c["media"]) or {}).get("tri") or {}).get("mesures") or {}
        if float(tr.get("tremblement") or 0) > 0.06:            # mouvement fort mesuré par le tri des rushes
            out.append({"son": "whoosh", "t": c["debut"] + 0.1, "pourquoi": _("mouvement fort dans « {p} »", p=c.get("nom") or "")})
    return out


# ------------------------------------------------------------------ fabriquer et poser
def dossier():
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "ambiances")
    os.makedirs(d, exist_ok=True)
    return d


def fabriquer(fond, duree, sortie=None):
    """Le fond (WAV) de la durée voulue, fabriqué sur ce poste ; gardé (même fond, même durée)."""
    from . import moteur
    nom, src, filtres = FONDS[fond]
    d = max(1.0, round(float(duree), 1))
    f = sortie or os.path.join(dossier(), f"{fond}_{d:.1f}s.wav")
    if os.path.exists(f) and os.path.getsize(f) > 1000:
        return f
    src = src.format(d=d)
    filtres = filtres.format(d=d)
    graphe = f"{src},{filtres}" if "[a]" not in filtres else f"{src},{filtres}"
    graphe += f",afade=t=in:d={min(1.5, d / 4):.2f},afade=t=out:st={max(0.0, d - min(1.5, d / 4)):.2f}:d={min(1.5, d / 4):.2f}"
    tmp = f + ".part.wav"
    moteur.lancer(["-f", "lavfi", "-i", graphe, "-t", f"{d:.2f}", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", tmp])
    os.replace(tmp, f)
    return f


def piste_ambiance(projet):
    """La piste « Ambiance » (une piste de sons, ajoutée et nommée la première fois)."""
    for p in projet.pistes_audio():
        if (projet.nom_piste(p) or "") == _("Ambiance"):
            return p
    p = projet.ajouter_piste("audio") if len(projet.pistes_audio()) < 4 or projet.clips_piste(projet.pistes_audio()[-1]) else projet.pistes_audio()[-1]
    projet.renommer_piste(p, _("Ambiance"))
    return p


def poser(projet, choix, volume=0.35):
    """choix : [{"debut", "fin", "fond" | "fichier", "volume"?, "ponctuels": [{"son", "t"}]}] ; renvoie le nombre de sons posés."""
    from . import bruitages as B, moteur
    n = 0
    piste = None
    for s in choix:
        f = s.get("fichier") or (fabriquer(s["fond"], s["fin"] - s["debut"]) if s.get("fond") else None)
        if f:
            piste = piste or piste_ambiance(projet)
            m = next((x for x in projet.medias if x.get("chemin") == f), None) or projet.ajouter_media(f, moteur.sonder(f))
            m["dossier"] = "sons"
            m.setdefault("nom", os.path.basename(f))
            d = min(s["fin"] - s["debut"], float((m.get("fiche") or {}).get("duree") or 0) or s["fin"] - s["debut"])
            c = projet.ajouter_clip(m["id"], piste, s["debut"], 0.0, d)
            c["nom"] = _("Ambiance : {n}", n=FONDS[s["fond"]][0] if s.get("fond") in FONDS else os.path.basename(f))
            c["volume"] = float(s.get("volume", volume))
            c["fondu_entree"] = c["fondu_sortie"] = min(1.0, d / 4)
            n += 1
        for p in s.get("ponctuels") or []:
            B.poser(projet, p["son"], p["t"], volume=0.6)
            n += 1
    if piste:
        projet.ranger(piste)
    return n


# ------------------------------------------------------------------ l'IA décrit les scènes (sur demande)
CONSIGNE_IA = ("Tu écoutes des yeux : pour chaque scène d'un film (une image par plan), choisis l'ambiance sonore de fond et les "
               "bruitages ponctuels. Réponds en JSON : {\"scenes\": [{\"scene\": numéro, \"fond\": un de " + ", ".join(FONDS) +
               ", \"ponctuels\": [{\"plan\": numéro du plan dans la scène (à partir de 1), \"son\": un de "
               "moteur, sonnette, declic, coeur, sifflet, whoosh, impact, pop, ding, vent_court}]}]}. Pas de bruitage s'il n'y a "
               "rien de clair à l'image.")


def decrire_par_ia(projet, params, sc, progression=None):
    """L'IA qui pilote PhilCut regarde une vignette par plan et propose fond et bruitages : met à jour sc (liste de scènes)."""
    from . import commande_ia as C, ia, moteur
    imgs, lignes = [], []
    for i, s in enumerate(sc):
        lignes.append(f"Scène {i + 1} : {len(s['plans'])} plan(s), {s['fin'] - s['debut']:.1f} s")
        for k, c in enumerate(s["plans"][:4]):
            m = projet.media(c["media"]) or {}
            try:
                b = moteur.image(m["chemin"], (c["src_debut"] + c["src_fin"]) / 2, 320, m.get("fiche")) if m.get("genre") == "video" \
                    else open(m["chemin"], "rb").read()
            except Exception:      # noqa: BLE001
                continue
            imgs.append(b)
            lignes.append(f"  image {len(imgs)} = scène {i + 1}, plan {k + 1}")
    r = ia.demander(params, CONSIGNE_IA, "\n".join(lignes), images=imgs[:C.MAX_VIGNETTES * 2], json_attendu=True, max_jetons=2000,
                    moteurs_choisis=ia.moteurs_pilote(params))
    for x in (r or {}).get("scenes") or []:
        try:
            s = sc[int(x["scene"]) - 1]
        except (KeyError, ValueError, IndexError, TypeError):
            continue
        if x.get("fond") in FONDS:
            s["fond"] = x["fond"]
        from . import bruitages as B
        s["ponctuels_ia"] = [{"son": p["son"], "t": s["plans"][min(len(s["plans"]), max(1, int(p.get("plan", 1)))) - 1]["debut"] + 0.2,
                              "pourquoi": _("proposé par l'IA")} for p in x.get("ponctuels") or [] if p.get("son") in B.SONS]
    return sc
