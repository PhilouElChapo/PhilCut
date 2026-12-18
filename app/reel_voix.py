"""1.4.151 — assistant « Reel d'après ma voix » (mode 2 des reels, Philippe 15/12 22h18 : « le mode 2 doit être fait »).

Une voix off (un son, ou une vidéo où l'on parle) devient un reel de style documentaire : les plans flottent dans un cadre
de verre au bord lumineux, une grille en perspective défile pendant les énumérations (les mots-clefs changent de couleur
quand ils sont dits), des pages (machine à écrire, grand mot avec étiquette rouge, cartes photo) ponctuent, un
présentateur parle dans une vieille télévision, des éclairs et des coups marquent les coupes, des bruitages
accompagnent le tout. Le style est reformulé d'après le skill « voiceover-glass-reel » qu'il a envoyé (lu pour s'en
inspirer ; sans licence, rien de son code n'est repris).

Etapes (dans un nouveau projet 9:16 ou 16:9, modifiable ensuite à la main) :
1. preparer : la voix transcrite mot à mot (sur ce poste), blancs, respirations, « euh » et faux départs retirés ; la voix
   coupée est mise à plat dans un fichier (et la vidéo coupée, si la voix vient d'une vidéo) : la voix est l'horloge.
2. planifier : les plans (présentateur, plan dans le verre, machine à écrire, grand mot, cartes), par l'IA en ligne (prix
   demandé avant) ou par des règles simples ; chaque coupe tombe une image avant un mot.
3. sourcer : les plans viennent des rushes, de Pexels (gratuit), puis de l'IA vidéo (prix demandé) ; le présentateur est
   la vidéo d'origine (gratuit) ou une photo qui parle (lèvres par l'IA, payant, consentement coché).
4. rendre et construire : chaque plan devient un petit fichier (reel_rendu.py) posé sur Vidéo 1 ; les textes sont des
   titres PhilCut ; la voix, la musique et les bruitages sur les pistes son.
"""
import copy
import hashlib
import json
import os
import re

from . import reel_face as RF
from .langue import _

FORMATS = ("9:16", "16:9")
GENRES = ("hote", "plan", "machine", "grand", "cartes")
COUPS = ("", "negatif", "stroboscope", "brule")
HOTES = ("aucun", "video", "photo")
ACCENT, ROUGE_ETIQUETTE, GRIS_TEXTE = "#FFD23F", "#E8322B", "#E6E6E6"
POLICE_MACHINE, POLICE_GRAND, POLICE_SERIF, POLICE_PETIT = "Courier Prime", "Anton", "DM Serif Display", "Poppins"
MOTEUR_LEVRES = "omnihuman"            # photo + son → vidéo qui parle (fal.ai)


def _net(m):
    return re.sub(r"[^\w']", "", (m or "").lower())


def _fin_phrase(mot):
    return mot.rstrip().endswith((".", "!", "?", "…"))


# ------------------------------------------------------------------ 1. préparer
def preparer(chemin, params, dossier, langue=None, progression=None, arret=lambda: False, transcrire=None):
    """Transcrit la voix, retire blancs, respirations, « euh » et faux départs, met la voix coupée à plat (et la vidéo).
    Renvoie {"avant", "apres", "coupe", "mots", "voix", "video", "lufs"} (mots en temps de la voix coupée)."""
    from . import montage_texte as MT, moteur
    from .projet import Projet, fin_clip
    av = progression or (lambda f, t="": None)
    os.makedirs(dossier, exist_ok=True)
    p = Projet("voix", "16:9")
    m = p.ajouter_media(chemin)
    if not float((m.get("fiche") or {}).get("duree") or 0):
        info = moteur.sonder(chemin) or {}
        m["fiche"] = dict(m.get("fiche") or {}, duree=round(float(info.get("duree") or 0), 2), audio=True)
    if m.get("genre") not in ("video", "audio"):
        raise ValueError(_("Il faut un son ou une vidéo où l'on parle."))
    piste = "video" if m["genre"] == "video" else "audio"
    c = p.ajouter_clip(m["id"], piste, 0.0)
    avant = fin_clip(c)
    av(0.02, _("Transcription mot à mot (sur ce poste)…"))
    (transcrire or MT.transcrire)(p, params, langue, lambda f, t="": av(0.02 + 0.6 * f, _("Transcription mot à mot (sur ce poste)…")),
                                  arret, piste, [m["id"]])
    mots = MT.mots_du_montage(p, piste)
    if not mots:
        raise ValueError(_("Aucune parole entendue : il faut une voix off, un mémo vocal ou une vidéo où l'on parle."))
    av(0.65, _("Blancs, respirations, « euh » et faux départs…"))
    plages = RF.blancs_a_resserrer(mots, c["debut"], fin_clip(c))
    for i in sorted(set(MT.hesitations(mots)) | set(RF.faux_departs(mots))):
        plages.append(MT.plage(mots, i, i))
    from . import finesse as F                    # 1.4.156 : bords de coupe dans les creux de volume
    plages = F.caler_plages(plages, F.enveloppe(chemin))
    enleve = MT.couper(p, plages)
    mots = MT.mots_du_montage(p, piste)
    morceaux = [(float(x["src_debut"]), float(x["src_fin"])) for x in sorted(p.clips_piste(piste), key=lambda x: x["debut"])]
    apres = max((fin_clip(x) for x in p.clips_piste(piste)), default=0.0)
    av(0.7, _("Voix mise à plat…"))
    voix = os.path.join(dossier, "voix_coupee.wav")
    video = os.path.join(dossier, "video_coupee.mp4") if piste == "video" else ""
    aplatir(chemin, morceaux, voix, video)
    niveau = RF.lufs(voix)
    av(0.75, _("Prêt"))
    return {"avant": round(avant, 2), "apres": round(apres, 2), "coupe": round(enleve, 2), "lufs": niveau, "voix": voix,
            "video": video, "source": chemin,
            "mots": [{"t0": round(x["t0"], 3), "t1": round(x["t1"], 3), "mot": x["mot"]} for x in mots]}


def aplatir(chemin, morceaux, voix, video="", lancer=None):
    """Les morceaux gardés mis bout à bout : la voix en WAV (petits fondus de 8 ms aux raccords), la vidéo en MP4 30 i/s
    si demandée. Le graphe est écrit dans un fichier (longues listes de coupes)."""
    from . import moteur
    lignes, ea, ev = [], [], []
    for i, (a, b) in enumerate(morceaux):
        d = max(0.02, b - a)
        lignes.append(f"[0:a]atrim={a:.4f}:{b:.4f},asetpts=PTS-STARTPTS,afade=t=in:d=0.008,"
                      f"afade=t=out:st={max(0.0, d - 0.008):.4f}:d=0.008[a{i}]")
        ea.append(f"[a{i}]")
        if video:
            lignes.append(f"[0:v]trim={a:.4f}:{b:.4f},setpts=PTS-STARTPTS,fps=30,"
                          f"scale=-2:'min(1080,ih)',setsar=1[v{i}]")
            ev.append(f"[v{i}]")
    lignes.append("".join(ea) + f"concat=n={len(ea)}:v=0:a=1[ao]")
    if video:
        lignes.append("".join(ev) + f"concat=n={len(ev)}:v=1:a=0[vo]")
    script = voix + ".graphe.txt"
    with open(script, "w", encoding="utf-8") as f:
        f.write(";\n".join(lignes))
    args = ["-y", "-v", "error", "-i", chemin, "-filter_complex_script", script, "-map", "[ao]", "-ac", "1", "-ar", "48000",
            voix]
    if video:
        args += ["-map", "[vo]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", video]
    (lancer or (lambda a: moteur.lancer(a, delai=3600)))(args)
    return voix, video


# ------------------------------------------------------------------ 2. planifier
CONSIGNE_PLAN = """Tu montes un reel documentaire à partir d'une voix off (pas de vidéo du narrateur, sauf mention). On te donne
ses mots datés (secondes, après coupe des blancs). Découpe en plans qui se suivent sans trou, du début à la fin ; chaque
plan commence sur l'instant d'un mot (on coupe sur le sens, pas au chronomètre ; durées variées, 1,2 à 3,5 s).

Genres :
- "plan" : une image dans un cadre de verre (la plupart des plans, 1,5 à 3 s). "plan": {"source": "rush" | "pexels" | "ia",
  "rush": "<id>" si rush, "recherche": "2 à 4 mots-clefs EN ANGLAIS pour une banque de vidéos", "consigne": "une phrase en
  anglais décrivant le plan à générer, sans personne réelle connue ni marque", "couleur": false (noir et blanc, par défaut)
  ou true}. Montre ce qui est dit. Plusieurs phrases de suite peuvent reprendre la même recherche (on prendra un autre
  moment du même plan).
- "hote" : le présentateur qui parle (seulement si présentateur disponible) : accroche, tournants, appel à l'action ;
  2 à 6 s ; 15 à 20 % de la durée au total ; jamais deux de suite.
- "machine" : page noire, texte tapé à la machine : "texte" (6 mots au plus, MAJUSCULES) : la question d'ouverture, un
  titre de partie.
- "grand" : page d'un seul mot énorme : "mot" (un mot dit, MAJUSCULES), "etiquette" (2 ou 3 mots dits avant ou autour, dans
  une boîte rouge, facultatif), "sous" (1 à 3 mots en serif italique, facultatif) : un concept nommé.
- "cartes" : quand la voix énumère des personnes, produits, lieux : "ligne" (petits mots au milieu) et "items" (2 à 4
  {"t": instant du mot où la carte tombe, "nom": le nom dit, "recherche": mots-clefs EN ANGLAIS pour sa photo}).
Champs communs facultatifs :
- "liste": true si le plan est dans une énumération de 2 à 4 points ; "bascules": les mots-clefs dits (tels quels) qui
  changent de couleur à l'instant où ils sont dits.
- "cles": 1 mot dit à grossir (au plus un par phrase).
- "coup": "negatif" (3 à 6 coupes dramatiques), "stroboscope" (2 au plus, « ça devient fou »), "brule" (2 au plus, les
  sommets), sinon "".
Le texte affiché reprend des mots dits (sauf les recherches). Langue des textes : celle des mots.
Réponds en JSON seul : {"plans": [{"t0", "t1", "genre", ...}]}"""


def demande_plan(prep, rushes=(), hote_ok=False, consignes_style=""):
    r = "\n".join(f"- {x['id']} : {x['nom']}" + (f" ({', '.join(x.get('mots') or [])})" if x.get("mots") else "")
                  for x in rushes) or _("(aucun)")
    return (f"Durée : {prep['apres']:.1f} s.\nPrésentateur disponible : {'oui' if hote_ok else 'non'}\n"
            f"Style voulu en plus : {consignes_style or '(celui par défaut)'}\nRushes disponibles :\n{r}\n\nMots datés :\n"
            + RF._texte_mots(prep["mots"]))


def _groupes(mots, mini=1.5, maxi=3.0):
    """Les mots en groupes de 1,5 à 3 s, coupés de préférence en fin de phrase."""
    groupes, cour = [], [mots[0]]
    for a, b in zip(mots, mots[1:]):
        duree = a["t1"] - cour[0]["t0"]
        if (_fin_phrase(a["mot"]) and duree >= mini) or b["t1"] - cour[0]["t0"] > maxi:
            groupes.append(cour)
            cour = []
        cour.append(b)
    groupes.append(cour)
    return groupes


def plan_simple(prep, hote_ok=False):
    """Sans IA : un plan par groupe de 1,5 à 3 s ; ouverture à la machine à écrire, un grand mot de temps en temps, le
    présentateur au début, régulièrement et à la fin s'il est là ; les recherches reprennent les mots les plus longs."""
    mots = prep["mots"]
    if not mots:
        return []
    gs = _groupes(mots)
    plans = []
    for i, g in enumerate(gs):
        longs = sorted({_net(m["mot"]) for m in g if len(_net(m["mot"])) >= 5}, key=len, reverse=True)
        p = {"t0": g[0]["t0"], "t1": g[-1]["t1"]}
        if i == 0 and len(gs) > 2:
            p.update(genre="machine", texte=" ".join(m["mot"] for m in g[:6]).upper())
        elif hote_ok and (i == 1 or i == len(gs) - 1 or (i % 7 == 0)):
            p.update(genre="hote")
        elif i % 5 == 3 and longs:
            p.update(genre="grand", mot=longs[0].upper())
        else:
            p.update(genre="plan", plan={"source": "pexels", "recherche": " ".join(longs[:3]), "consigne": "", "couleur": False})
            if _fin_phrase(g[-1]["mot"]) and longs:
                p["cles"] = [longs[0]]
            if i % 6 == 2:
                p["coup"] = "negatif"
        plans.append(p)
    return normaliser(plans, prep, hote_ok)


def _texte_entre(mots, a, b, maxi=6):
    return " ".join(m["mot"] for m in mots if a - 0.02 <= m["t0"] < b)[:200].split()[:maxi]


def normaliser(plans, prep, hote_ok=False):
    """Les plans rangés, collés (sans trou), du début à la fin, aux bons noms ; chaque coupe une image avant un mot ;
    pas de présentateur s'il n'y en a pas, jamais deux de suite."""
    fin = prep["apres"]
    mots = prep["mots"]
    out = []
    for p in sorted((dict(x) for x in plans if isinstance(x, dict)), key=lambda x: float(x.get("t0") or 0)):
        p["t0"] = max(0.0, float(p.get("t0") or 0))
        p["t1"] = min(fin, float(p.get("t1") or p["t0"] + 2))
        if p["t1"] - p["t0"] < 0.35:
            continue
        g = p.get("genre") if p.get("genre") in GENRES else "plan"
        if g == "hote" and (not hote_ok or (out and out[-1]["genre"] == "hote")):
            g = "plan"
        p["genre"] = g
        p["coup"] = p.get("coup") if p.get("coup") in COUPS else ""
        p["liste"] = bool(p.get("liste"))
        p["bascules"] = [str(x) for x in (p.get("bascules") or []) if str(x).strip()][:6]
        p["cles"] = [str(x) for x in (p.get("cles") or []) if str(x).strip()][:2]
        if g == "machine":
            p["texte"] = str(p.get("texte") or " ".join(_texte_entre(mots, p["t0"], p["t1"]))).strip().upper()
        if g == "grand":
            mot = str(p.get("mot") or "").strip().upper()
            if not mot:
                ws = sorted(_texte_entre(mots, p["t0"], p["t1"], 30), key=len, reverse=True)
                mot = re.sub(r"[^\w'-]", "", ws[0]).upper() if ws else "?"
            p["mot"] = mot.split()[0] if mot else "?"
            for k in ("etiquette", "sous"):
                p[k] = str(p.get(k) or "").strip()
        if g == "cartes":
            items = []
            for it in (p.get("items") or [])[:4]:
                if isinstance(it, dict) and str(it.get("nom") or "").strip():
                    items.append({"t": float(it.get("t") or p["t0"]), "nom": str(it["nom"]).strip(),
                                  "recherche": str(it.get("recherche") or it["nom"]).strip()})
            if not items:
                p["genre"] = "plan"
                g = "plan"
            else:
                p["items"] = items
                p["ligne"] = str(p.get("ligne") or "").strip()
        if g == "plan":
            q = dict(p.get("plan") or {})
            q["source"] = q.get("source") if q.get("source") in RF.SOURCES else "pexels"
            q["couleur"] = bool(q.get("couleur"))
            if not (q.get("recherche") or q.get("consigne") or q.get("rush")):
                ws = sorted({_net(w) for w in _texte_entre(mots, p["t0"], p["t1"], 30) if len(_net(w)) >= 5}, key=len, reverse=True)
                q["recherche"] = " ".join(ws[:3])
            p["plan"] = q
        else:
            p.pop("plan", None)
        out.append(p)
    if not out:
        return []
    out[0]["t0"] = 0.0
    for a, b in zip(out, out[1:]):
        t = (a["t1"] + b["t0"]) / 2
        mot = min((m["t0"] for m in mots), key=lambda x: abs(x - t), default=t)      # une image avant le mot
        if abs(mot - t) < 0.3 and mot - 1 / 30 > a["t0"] + 0.3:
            t = mot - 1 / 30
        a["t1"] = b["t0"] = round(t, 3)
    out[-1]["t1"] = fin
    for p in out:
        if p["genre"] == "cartes":
            for it in p["items"]:
                it["t"] = round(min(p["t1"] - 0.2, max(p["t0"], it["t"])), 3)
            p["items"].sort(key=lambda x: x["t"])
            p["items"][0]["t"] = p["t0"]
    return out


def planifier(prep, params, rushes=(), hote_ok=False, consignes_style="", demander=None):
    """Les plans par l'IA en ligne (si `demander` ou une clef), sinon les règles simples ; renvoie (plans, "ia"|"simple")."""
    from . import ia
    if demander is None and not ia.disponible(params):
        return plan_simple(prep, hote_ok), "simple"
    rep = (demander or (lambda c, t: ia.demander(params, c, t, json_attendu=True, max_jetons=12000)))(
        CONSIGNE_PLAN, demande_plan(prep, rushes, hote_ok, consignes_style))
    d = ia.lire_json(rep) if isinstance(rep, str) else rep
    plans = normaliser((d or {}).get("plans") or [], prep, hote_ok)
    if not plans:
        return plan_simple(prep, hote_ok), "simple"
    ids = {x["id"] for x in rushes}
    for p in plans:
        q = p.get("plan")
        if q and q["source"] == "rush" and q.get("rush") not in ids:
            q["source"] = "pexels"
    return plans, "ia"


CONSIGNE_RETOUCHE = """Voici les plans d'un reel (JSON) et une remarque de l'utilisateur. Rends les plans modifiés selon la
remarque, même format, en ne changeant que ce qu'elle demande ; une règle générale (« moins de pages », « plus de
négatifs ») s'applique partout. Réglages globaux possibles dans "reglages" : {"taille_textes": facteur (1,25 = 25 % plus
grands), "accent": couleur "#RRGGBB" des mots qui changent de couleur, "musique_db": niveau de la musique en dB (absent : 15 dB sous la voix),
"bruitages": facteur du volume des bruitages (0 = sans)}. Réponds en JSON seul : {"plans": [...], "reglages": {...}}"""


def retoucher(plans, reglages, remarque, prep, params, hote_ok=False, demander=None):
    from . import ia
    rep = (demander or (lambda c, t: ia.demander(params, c, t, json_attendu=True, max_jetons=12000)))(
        CONSIGNE_RETOUCHE, json.dumps({"plans": _sans_fichiers(plans), "reglages": reglages, "remarque": remarque},
                                      ensure_ascii=False))
    d = ia.lire_json(rep) if isinstance(rep, str) else rep
    nouveaux = normaliser((d or {}).get("plans") or plans, prep, hote_ok)
    anciens = {(p["genre"], json.dumps(p.get("plan", {}).get("recherche", ""))): p for p in plans}
    for p in nouveaux:                                   # les plans déjà trouvés restent (pas de nouvelle recherche)
        a = anciens.get((p["genre"], json.dumps(p.get("plan", {}).get("recherche", ""))))
        if a and a.get("plan", {}).get("fichier") and p.get("plan"):
            p["plan"]["fichier"] = a["plan"]["fichier"]
    r = dict(reglages)
    r.update({k: v for k, v in ((d or {}).get("reglages") or {}).items() if k in ("taille_textes", "accent", "musique_db", "bruitages")})
    return nouveaux or plans, r


def _sans_fichiers(plans):
    out = copy.deepcopy(plans)
    for p in out:
        (p.get("plan") or {}).pop("fichier", None)
        for it in p.get("items") or []:
            it.pop("fichier", None)
    return out


# ------------------------------------------------------------------ 3. sources
def devis(plans, params, ia_permise=True, hote="aucun"):
    """(nombre de plans IA, prix en $, moteur, secondes de présentateur, prix du présentateur)."""
    from . import levres
    beats = [{"plan": p["plan"]} for p in plans if p.get("plan") and not p["plan"].get("fichier")]
    n, prix, nom = RF.devis(beats, params, ia_permise)
    s_hote = sum(p["t1"] - p["t0"] for p in plans if p["genre"] == "hote" and not p.get("hote_fichier"))
    prix_hote = round(levres.prix(MOTEUR_LEVRES, s_hote), 2) if hote == "photo" and s_hote > 0 else 0.0
    return n, prix, nom, round(s_hote, 1) if hote == "photo" else 0.0, prix_hote


def sourcer(plans, params, rushes, dossier, ia_permise=True, format_="9:16", progression=None, arret=lambda: False, **outils):
    """Un fichier pour chaque plan dans le verre et chaque carte : rush, Pexels, IA ; un plan sans image devient une page
    machine à écrire de ses mots. Renvoie les remarques."""
    beats = []
    for p in plans:
        if p["genre"] == "plan" and not p["plan"].get("fichier"):
            beats.append({"t0": p["t0"], "t1": p["t1"], "visuel": "plein", "plan": p["plan"], "grand": ""})
        for it in p.get("items") or []:
            if not it.get("fichier"):
                it.setdefault("plan", {"source": "pexels", "recherche": it.get("recherche", ""), "consigne": "",
                                       "couleur": False})
                beats.append({"t0": it["t"], "t1": it["t"] + 1, "visuel": "plein", "plan": it["plan"], "grand": ""})
    remarques = RF.sourcer(beats, params, rushes, dossier, ia_permise, progression, arret, format_=format_, **outils) if beats else []
    remarques = [r for r in remarques if "présentateur" not in r]
    for p in plans:
        for it in p.get("items") or []:
            it["fichier"] = (it.get("plan") or {}).get("fichier", "")
        if p["genre"] == "plan" and not p["plan"].get("fichier"):
            remarques.append(_("{t} s : pas d'image trouvée, page « machine à écrire » à la place.", t=f"{p['t0']:.1f}"))
            p["genre"] = "machine"
            p["texte"] = p.get("texte", "")
    # le même fichier repris plus loin : un autre moment du plan (jamais deux fois la même seconde)
    deja = {}
    for p in plans:
        f = (p.get("plan") or {}).get("fichier")
        if f:
            p["plan"]["debut"] = round(deja.get(f, 0.0), 2)
            deja[f] = deja.get(f, 0.0) + (p["t1"] - p["t0"])
    return remarques


def completer_machines(plans, prep):
    for p in plans:
        if p["genre"] == "machine" and not p.get("texte"):
            p["texte"] = " ".join(_texte_entre(prep["mots"], p["t0"], p["t1"])).upper()


def hotes(plans, prep, mode, params, dossier, photo="", progression=None, arret=lambda: False, fabriquer=None):
    """Le fichier et le début de chaque plan du présentateur : la vidéo d'origine coupée (gratuit) ou une photo qui parle
    (lèvres par l'IA, un morceau de voix par plan)."""
    from . import levres, moteur
    av = progression or (lambda f, t="": None)
    a_faire = [p for p in plans if p["genre"] == "hote"]
    for k, p in enumerate(a_faire):
        if arret():
            raise InterruptedError()
        if mode == "video" and prep.get("video"):
            p["hote_fichier"], p["hote_debut"] = prep["video"], p["t0"]
        elif mode == "photo" and photo:
            sortie = os.path.join(dossier, f"hote_{p['t0']:.2f}_{p['t1']:.2f}.mp4")
            if not os.path.exists(sortie):
                son = sortie[:-4] + ".wav"
                moteur.lancer(["-y", "-v", "error", "-ss", f"{p['t0']:.3f}", "-t", f"{p['t1'] - p['t0']:.3f}", "-i",
                               prep["voix"], son])
                av(k / max(1, len(a_faire)), _("Présentateur {i}/{n} (lèvres par l'IA)…", i=k + 1, n=len(a_faire)))
                (fabriquer or levres.fabriquer)(params, MOTEUR_LEVRES, son, sortie, image=photo,
                                                progression=lambda f, t="": av((k + f) / max(1, len(a_faire)), t), arret=arret)
            p["hote_fichier"], p["hote_debut"] = sortie, 0.0
        else:
            p["genre"] = "plan"
            p["plan"] = {"source": "pexels", "recherche": "", "consigne": "", "couleur": False}
    av(1.0, "")


# ------------------------------------------------------------------ 4. rendre
def _clef(p, format_, echelle, atterrit):
    d = {k: p.get(k) for k in ("t0", "t1", "genre", "coup", "liste", "hote_fichier", "hote_debut")}
    d["plan"] = {k: (p.get("plan") or {}).get(k) for k in ("fichier", "debut", "couleur")}
    d["items"] = [(round(it["t"] - p["t0"], 3), it.get("fichier")) for it in p.get("items") or []]
    d.update(format=format_, echelle=echelle, atterrit=atterrit, v=2)
    return hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()[:16]


def rendre(plans, dossier, format_="9:16", echelle=1.0, progression=None, arret=lambda: False):
    """Chaque plan rendu en petit fichier vidéo (réutilisé s'il n'a pas changé) : p["rendu"]."""
    from . import reel_rendu as R
    av = progression or (lambda f, t="": None)
    L, H = R.tailles(format_, echelle)
    d_seg = os.path.join(dossier, "plans_rendus")
    os.makedirs(d_seg, exist_ok=True)
    total = sum(p["t1"] - p["t0"] for p in plans) or 1.0
    fait = 0.0
    prec = None
    for i, p in enumerate(plans):
        if arret():
            raise InterruptedError()
        av(fait / total, _("Rendu du plan {i}/{n}", i=i + 1, n=len(plans)))
        duree = p["t1"] - p["t0"]
        atterrit = not (prec and prec["genre"] == "plan" and prec.get("liste") == p.get("liste"))
        sortie = os.path.join(d_seg, _clef(p, format_, echelle, atterrit) + ".mp4")
        if not os.path.exists(sortie):
            g = p["genre"]
            if g == "plan":
                q = p["plan"]
                R.plan_verre(sortie, q["fichier"], float(q.get("debut") or 0), duree, L, H, couleur=bool(q.get("couleur")),
                             atterrit=atterrit, eclair_on=atterrit, coup_genre=p.get("coup", ""), liste=p.get("liste"),
                             t_liste=p["t0"], arret=arret)
            elif g == "hote":
                R.plan_tele(sortie, p["hote_fichier"], float(p.get("hote_debut") or 0), duree, L, H, arret=arret)
            elif g == "machine":
                R.page_machine(sortie, duree, L, H, arret=arret)
            elif g == "grand":
                R.page_grand(sortie, duree, L, H, coup_genre=p.get("coup", ""), arret=arret)
            elif g == "cartes":
                R.page_cartes(sortie, duree, L, H, [(it["t"] - p["t0"], it.get("fichier"), 0.5) for it in p["items"]],
                              arret=arret)
        p["rendu"] = sortie
        fait += duree
        prec = p
    av(1.0, "")


# ------------------------------------------------------------------ 5. construire
def _taille(px, H):
    return round(px / (H * 0.055), 3)


def _largeur_anton(mot, fs):
    try:
        from PIL import ImageFont
        from .titres import dossier_polices
        f = ImageFont.truetype(os.path.join(dossier_polices(), "Anton-Regular.ttf"), 200)
        return f.getlength(mot) * fs / 200
    except Exception:      # noqa: BLE001
        return len(mot) * fs * 0.46


def _couper_lignes(texte, n):
    lignes, cour = [], ""
    for w in texte.split():
        if cour and len(cour) + 1 + len(w) > n:
            lignes.append(cour)
            cour = w
        else:
            cour = (cour + " " + w).strip()
    if cour:
        lignes.append(cour)
    return "\n".join(lignes)


def _titre(projet, texte, debut, fin, police, y, px, H, anim, couleur="#FFFFFF", **extra):
    t = projet.ajouter_titre(texte, debut, fin, "simple", x=0.5, y=y, taille=_taille(px, H), couleur=couleur, police=police,
                             animation=anim)
    t.update(extra)
    t["reel_voix"] = True
    return t


def sous_titres(prep, plans, vertical):
    """Les phrases des sous-titres (3 mots au plus en vertical, 4 sinon), hors des pages qui ont leur texte :
    [(debut, fin, [(instant, mot, genre)], plan)]."""
    n = 3 if vertical else 4
    out = []
    for p in plans:
        if p["genre"] in ("machine", "grand", "cartes"):
            continue
        cles = {_net(x) for x in p.get("cles") or []}
        bascules = {_net(x) for x in p.get("bascules") or []} if p.get("liste") else set()
        mots = [m for m in prep["mots"] if p["t0"] - 0.02 <= m["t0"] < p["t1"]]
        groupe = []
        for i, m in enumerate(mots):
            nm = _net(m["mot"])
            groupe.append((m["t0"], m["mot"], "cle" if nm in cles else "bascule" if nm in bascules else ""))
            if len(groupe) >= n or _fin_phrase(m["mot"]) or i == len(mots) - 1:
                suivant = mots[i + 1]["t0"] if i + 1 < len(mots) else min(p["t1"], m["t1"] + 0.5)
                out.append((groupe[0][0], max(m["t1"], suivant), groupe, p))
                groupe = []
    return out


def construire(projet, prep, plans, reglages=None):
    """Le reel posé sur la ligne de temps : voix (A1), plans rendus (V1), titres, bruitages, musique. Renvoie un résumé."""
    from . import bruitages as B, moteur
    from .projet import fin_clip
    r = {"taille_textes": 1.0, "accent": ACCENT, "musique": "", "musique_db": None, "bruitages": 1.0}
    r.update(reglages or {})
    L, H = projet.taille
    vertical = H > L
    k = float(r.get("taille_textes") or 1.0)
    vol_b = max(0.0, float(r.get("bruitages") if r.get("bruitages") is not None else 1.0))
    accent = r.get("accent") or ACCENT
    completer_machines(plans, prep)
    projet.titres[:] = [t for t in projet.titres if not t.get("reel_voix")]
    for c in [c for c in projet.clips if c.get("reel_voix")]:
        projet.clips.remove(c)
    # la voix
    mv = next((x for x in projet.medias if x.get("chemin") == prep["voix"]), None) or projet.ajouter_media(prep["voix"])
    cv = projet.ajouter_clip(mv["id"], "audio", 0.0)
    cv.update(reel_voix=True, nom=_("Voix"))
    niveau = prep.get("lufs")
    if niveau is not None and niveau > -60:
        cv["volume"] = round(min(4.0, 10 ** ((-14.0 - niveau) / 20)), 3)
    # les plans rendus
    for p in plans:
        m = next((x for x in projet.medias if x.get("chemin") == p["rendu"]), None) or projet.ajouter_media(p["rendu"])
        c = projet.ajouter_clip(m["id"], "video", p["t0"], 0.0, round(p["t1"] - p["t0"], 3))
        c.update(reel_voix=True, muet=True, fondus=False, nom={"hote": _("Présentateur"), "plan": _("Plan (verre)"),
                                                               "machine": _("Page machine à écrire"), "grand": _("Page grand mot"),
                                                               "cartes": _("Page cartes")}[p["genre"]])
    # textes des pages
    for p in plans:
        d, f = p["t0"], p["t1"]
        if p["genre"] == "machine" and p.get("texte"):
            px = (84 if vertical else 76) * k
            _titre(projet, _couper_lignes(p["texte"], 14 if vertical else 24), d + 0.05, f, POLICE_MACHINE, 0.5, px, H,
                   "machine", "#EDEDED", effet_texte="halo", gras=False)
        elif p["genre"] == "grand":
            fs = min(H * (0.2 if vertical else 0.3), 200 * (L * 0.86) / max(1.0, _largeur_anton(p["mot"], 200)))
            _titre(projet, p["mot"], d, f, POLICE_GRAND, 0.5, fs * k, H, "pop", gras=False, effet_texte="halo")
            if p.get("etiquette"):
                pe = (58 if vertical else 46) * k
                _titre(projet, p["etiquette"], min(f - 0.3, d + 0.25), f, POLICE_PETIT, 0.5 - (fs * k * 0.66 + pe) / H,
                       pe, H, "pop", effet_texte="boite", couleur2=ROUGE_ETIQUETTE)
                projet.titres[-1]["style"] = "etiquette"
            if p.get("sous"):
                ps = (70 if vertical else 60) * k
                _titre(projet, p["sous"], min(f - 0.3, d + 0.5), f, POLICE_SERIF, 0.5 + (fs * k * 0.62 + ps * 0.7) / H,
                       ps, H, "doux", italique=True, gras=False, effet_texte="halo")
        elif p["genre"] == "cartes":
            if p.get("ligne"):
                _titre(projet, p["ligne"], d, f, POLICE_PETIT, 0.5 - (0.045 if vertical else 0.08),
                       (52 if vertical else 46) * k, H, "doux", gras=False, couleur=GRIS_TEXTE)
            for i, it in enumerate(p["items"]):
                fin_it = p["items"][i + 1]["t"] if i + 1 < len(p["items"]) else f
                _titre(projet, it["nom"], it["t"], fin_it, POLICE_SERIF, 0.5 + (0.01 if vertical else 0.02),
                       (104 if vertical else 96) * k, H, "pop", gras=False, effet_texte="halo")
    # sous-titres parlés
    for a, b, groupe, p in sous_titres(prep, plans, vertical):
        y = (0.8 if p["genre"] == "hote" else 0.79) if vertical else 0.84
        _titre(projet, " ".join(m for _t, m, _g in groupe), a, b, POLICE_PETIT, y, (84 if vertical else 64) * k, H, "voix",
               GRIS_TEXTE, mots_t=[[round(t, 3), m, g] for t, m, g in groupe], couleur2=accent, effet_texte="halo",
               gras=False)
    # musique
    fin = plans[-1]["t1"] if plans else prep["apres"]
    if r.get("musique") and os.path.exists(r["musique"]):
        mm = next((x for x in projet.medias if x.get("chemin") == r["musique"]), None) or projet.ajouter_media(r["musique"])
        dm = float((mm.get("fiche") or {}).get("duree") or 0) or float((moteur.sonder(r["musique"]) or {}).get("duree") or fin)
        piste = B.piste_libre(projet, 0.0, min(dm, fin))
        c = projet.ajouter_clip(mm["id"], piste, 0.0, 0.0, min(dm, fin))
        c.update(reel_voix=True, volume=_volume_musique(r), fondu_entree=0.4,
                 fondu_sortie=1.5, nom=_("Musique"))
    # bruitages
    n_sons = 0
    if vol_b > 0:
        def son(ident, t, vol):
            nonlocal n_sons
            if t >= 0:
                c = B.poser(projet, ident, t, volume=round(vol * vol_b, 3))
                c["reel_voix"] = True
                n_sons += 1
        prec = None
        for p in plans:
            nouveau = not (prec and prec["genre"] == p["genre"] == "plan")
            if prec is not None and nouveau:
                son("whoosh", p["t0"] - 0.12, 0.18)
            if p["genre"] in ("machine", "grand"):
                son("impact", p["t0"], 0.35)
            if p["genre"] == "machine":
                son("machine", p["t0"] + 0.05, 0.2)
            if p["genre"] == "plan" and nouveau:
                son("declic", p["t0"], 0.14)
            if p.get("coup"):
                son("glitch", max(0.0, p["t0"] - 0.03), 0.25)
            for it in p.get("items") or []:
                son("pop", it["t"], 0.22)
            if p["genre"] == "grand" and p.get("etiquette"):
                son("pop", min(p["t1"] - 0.3, p["t0"] + 0.25), 0.2)
            prec = p
        for a, b, groupe, p in sous_titres(prep, plans, vertical):
            for t, _m, g in groupe:
                if g == "bascule":
                    son("pop", t, 0.12)
    projet.modifie = True
    return {"plans": len(plans), "textes": len([t for t in projet.titres if t.get("reel_voix")]), "sons": n_sons,
            "duree": max((fin_clip(x) for x in projet.clips_piste("video")), default=0.0)}


def _volume_musique(r):
    """1.4.156 : la musique 15 dB sous la voix, d'après son volume mesuré ; « musique_db » (retouche) l'emporte."""
    from . import finesse as F
    if r.get("musique_db") is not None:
        return round(10 ** (float(r["musique_db"]) / 20), 3)
    return F.gain_musique(RF.lufs(r["musique"]))


# ------------------------------------------------------------------ tableau
NOMS = {"hote": _("Présentateur"), "plan": _("Plan (verre)"), "machine": _("Machine à écrire"), "grand": _("Grand mot"),
        "cartes": _("Cartes")}


def tableau(plans):
    out = []
    for p in plans:
        g = p["genre"]
        if g == "machine":
            texte = p.get("texte", "")
        elif g == "grand":
            texte = p.get("mot", "") + (f" · {p['etiquette']}" if p.get("etiquette") else "")
        elif g == "cartes":
            texte = " / ".join(it["nom"] for it in p["items"])
        else:
            texte = ", ".join(p.get("cles") or [])
        if g == "plan":
            q = p["plan"]
            src = {"rush": _("rush"), "pexels": "Pexels", "ia": _("IA")}.get(q.get("source"), "")
            plan = (q.get("consigne") if q.get("source") == "ia" else q.get("recherche")) or ""
            nom = NOMS[g] + (f" ({src})" if src else "") + (" · " + _("liste") if p.get("liste") else "")
        elif g == "cartes":
            plan, nom = " / ".join(it.get("recherche", "") for it in p["items"]), NOMS[g]
        else:
            plan, nom = "", NOMS[g]
        if p.get("coup"):
            nom += " · " + {"negatif": _("négatif"), "stroboscope": _("stroboscope"), "brule": _("brûlé")}[p["coup"]]
        out.append({"temps": f"{p['t0']:.1f}–{p['t1']:.1f} s", "genre": nom, "texte": texte, "plan": plan})
    return out


def modifier(p, colonne, texte):
    """Une case du tableau modifiée par l'utilisateur."""
    t = texte.strip()
    g = p["genre"]
    if colonne == "texte":
        if g == "machine":
            p["texte"] = t.upper()
        elif g == "grand":
            mot, _s, etiq = t.partition("·")
            p["mot"] = (mot.strip().split() or ["?"])[0].upper()
            p["etiquette"] = etiq.strip()
        elif g == "cartes":
            for it, nom in zip(p["items"], [x.strip() for x in t.split("/")]):
                if nom:
                    it["nom"] = nom
        else:
            p["cles"] = [x.strip() for x in t.split(",") if x.strip()][:2]
    elif colonne == "plan":
        if g == "plan":
            p["plan"]["consigne" if p["plan"].get("source") == "ia" else "recherche"] = t
            p["plan"].pop("fichier", None)
        elif g == "cartes":
            for it, rq in zip(p["items"], [x.strip() for x in t.split("/")]):
                if rq and rq != it.get("recherche"):
                    it["recherche"] = rq
                    it.pop("fichier", None)
                    it.pop("plan", None)


def copie(plans):
    return copy.deepcopy(plans)
