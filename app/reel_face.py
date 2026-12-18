"""1.4.150 — assistant « Reel face caméra » : une vidéo où l'on parle face caméra devient un reel vertical monté.

Philippe, 15/12 19h07 (après le tutoriel « Claude motion » de kaye_creatives et ses deux skills) : « un assistant Reel face
caméra dans PhilCut, qui réutilise les briques ; mode 1 ; plans de coupe : un mélange choisi par PhilCut ; tu me fais ça
pour ce soir ». Les règles de style ci-dessous sont reformulées d'après le skill « talking-head-reels » (lu pour s'en
inspirer ; sans licence, rien de son code n'est repris) : le présentateur est le fil, quelque chose change toutes les 2 à
4 s (gros plan, grand mot, plan de coupe, écran partagé), le texte est au milieu, jamais dans le bas de l'image.

Etapes (toutes sur la ligne de temps d'un nouveau projet 9:16, donc modifiables ensuite à la main) :
1. preparer : la vidéo transcrite mot à mot (sur ce poste), les blancs resserrés (0,22 s entre deux phrases, 0,14 s dans
   une phrase), les « euh » et les faux départs (mêmes mots redits aussitôt) coupés, le son porté vers -14 LUFS.
2. planifier : les temps forts (« beats ») : ce qu'on voit, le grand mot, la phrase en accent, l'amorce, le plan de coupe ;
   par l'IA en ligne si elle est là (prix demandé avant), sinon par des règles simples.
3. sourcer : pour chaque plan de coupe, d'abord un rush du projet ou de la bibliothèque qui convient, puis Pexels (gratuit),
   et l'IA vidéo seulement pour ce que rien d'autre ne montre (prix total demandé avant).
4. construire : présentateur large ou serré (zoom), plans de coupe plein cadre (noir et blanc par défaut) ou écran
   partagé (le plan en haut, le présentateur en bas), grands mots en Anton, accents en serif, sous-titres mot à mot.
5. retoucher : une phrase (« 15 % plus serré », « textes 25 % plus grands ») modifie le plan, et le reel est reconstruit
   dans une nouvelle version (les versions vues ne sont jamais écrasées).
"""
import copy
import json
import os
import re

from .langue import _

ROUGE, BLANC = "#ED3B22", "#FFFFFF"
PAUSE_PHRASE, PAUSE_MOT = 0.22, 0.14
H_REF = 1920.0                         # hauteur du cadre 9:16 : tailles en pixels -> « taille » des titres (fs = H × 0,055 × taille)
POLICES = {"grand": "Anton", "accent": "DM Serif Display", "petit": "Poppins"}
VISUELS = ("presentateur", "plein", "partage")
SOURCES = ("rush", "pexels", "ia")
# place verticale (fraction de la hauteur) du grand mot, de l'amorce et du sous-titre selon ce qu'on voit
PLACES = {"presentateur": {"amorce": 0.555, "grand": 0.615, "accent": 0.615, "sous": 0.685},
          "plein": {"amorce": 0.43, "grand": 0.50, "accent": 0.50, "sous": 0.565},
          "partage": {"amorce": 0.40, "grand": 0.445, "accent": 0.445, "sous": 0.505}}


def _net(m):
    return re.sub(r"[^\w']", "", (m or "").lower())


# ------------------------------------------------------------------ 1. préparer
def faux_departs(mots, maxi=4):
    """Rangs des mots d'un faux départ : une suite de 2 à 4 mots redite aussitôt (« on va… on va voir ») ; on garde la
    seconde prise."""
    nets = [_net(m["mot"]) for m in mots]
    out = set()
    i = 0
    while i < len(nets):
        trouve = False
        for k in range(maxi, 1, -1):
            if i + 2 * k <= len(nets) and nets[i:i + k] == nets[i + k:i + 2 * k] and all(nets[i:i + k]):
                out.update(range(i, i + k))
                i += k
                trouve = True
                break
        if not trouve:
            i += 1
    return sorted(out)


def blancs_a_resserrer(mots, debut_plan=0.0, fin_plan=None):
    """[(a, b)] à couper pour ne garder que 0,22 s entre deux phrases et 0,14 s dans une phrase (aussi avant le premier
    mot et après le dernier)."""
    out = []
    if not mots:
        return out
    bornes = [(debut_plan, debut_plan, ".")] + [(m["t0"], m["t1"], m["mot"]) for m in mots]
    fin = fin_plan if fin_plan is not None else mots[-1]["t1"] + 0.4
    bornes.append((fin, fin, "."))
    for (_a0, a1, mot), (b0, _b1, _m) in zip(bornes, bornes[1:]):
        garde = PAUSE_PHRASE if mot.rstrip().endswith((".", "!", "?", "…")) else PAUSE_MOT
        if b0 - a1 > garde + 0.06:
            out.append((a1 + garde / 2, b0 - garde / 2))
    return out


def lufs(chemin):
    """Volume perçu intégré (LUFS) de la piste son, ou None."""
    from . import moteur
    try:
        txt = moteur.lancer(["-i", chemin, "-vn", "-af", "loudnorm=print_format=json", "-f", "null", "-"], delai=900)
    except Exception:      # noqa: BLE001
        return None
    m = re.search(r'"input_i"\s*:\s*"(-?[\d.]+)"', txt or "")
    return float(m.group(1)) if m else None


def preparer(projet, media_id, params, langue=None, progression=None, arret=lambda: False, transcrire=None):
    """Pose la vidéo sur la piste Vidéo 1 du projet (vide), la transcrit, resserre les blancs, coupe les « euh » et les
    faux départs. Renvoie {"avant", "apres", "coupes", "mots"} (mots en temps du montage)."""
    from . import montage_texte as MT
    from .projet import fin_clip
    av = progression or (lambda f, t="": None)
    m = projet.media(media_id)
    if not float((m.get("fiche") or {}).get("duree") or 0):            # vidéo choisie hors du projet : sa fiche technique
        from . import moteur
        info = moteur.sonder(m["chemin"])
        m["fiche"] = dict(m.get("fiche") or {}, duree=round(float(info.get("duree") or 0), 2), audio=True,
                          vertical=info.get("vertical"))
    c = projet.ajouter_clip(media_id, "video", 0.0)
    avant = fin_clip(c)
    av(0.02, _("Transcription mot à mot (sur ce poste)…"))
    (transcrire or MT.transcrire)(projet, params, langue, lambda f, t="": av(0.02 + 0.6 * f, _("Transcription mot à mot (sur ce poste)…")),
                                  arret, "video", [media_id])
    mots = MT.mots_du_montage(projet, "video")
    if not mots:
        raise ValueError(_("Aucune parole entendue dans cette vidéo : il faut une vidéo où l'on parle face caméra."))
    av(0.65, _("Blancs, « euh » et faux départs…"))
    plages = blancs_a_resserrer(mots, c["debut"], fin_clip(c))
    for i in sorted(set(MT.hesitations(mots)) | set(faux_departs(mots))):
        plages.append(MT.plage(mots, i, i))
    from . import finesse as F                    # 1.4.156 : chaque bord de coupe glissé dans le creux de volume voisin
    plages = F.caler_plages(plages, F.enveloppe(m["chemin"]))
    enleve = MT.couper(projet, plages)
    mots = MT.mots_du_montage(projet, "video")
    apres = max((fin_clip(x) for x in projet.clips_piste("video")), default=0.0)
    niveau = lufs(m["chemin"])
    if niveau is not None and niveau > -60:                       # le son porté vers -14 LUFS (volume des plans)
        gain = min(4.0, 10 ** ((-14.0 - niveau) / 20))
        for x in projet.clips_piste("video"):
            x["volume"] = round(gain, 3)
    av(0.7, _("Prêt"))
    return {"avant": round(avant, 2), "apres": round(apres, 2), "coupe": round(enleve, 2), "lufs": niveau,
            "mots": [{"t0": x["t0"], "t1": x["t1"], "mot": x["mot"]} for x in mots]}


# ------------------------------------------------------------------ 2. planifier
CONSIGNE_PLAN = """Tu montes un reel vertical (9:16) à partir d'une vidéo où quelqu'un parle face caméra. On te donne ses mots
datés (en secondes, après coupe des blancs) et, s'il y en a, des rushes disponibles. Découpe en temps forts (« beats ») d'une
pensée chacun, 1,5 à 4 s, qui se suivent sans trou ni chevauchement, du début à la fin, sur les instants des mots.

Règles :
- Quelque chose change toutes les 2 à 4 s ; le présentateur n'est jamais seul plus de 6 s, sauf l'accroche et la fin.
- visuel : "presentateur" (opinion, émotion, question au public, accroche, appel à l'action), "plein" (un plan de coupe plein
  cadre quand il parle d'une chose, d'un lieu, d'un événement concret), "partage" (le plan en haut, lui en bas, quand son
  expression compte pendant que l'image explique). Jamais deux fois le même traitement trois temps de suite.
- cadre (présentateur) : "large" ou "serre", en alternance ; "serre" pour l'accroche, l'insistance et la fin.
- grand : LE mot le plus chargé du temps fort, tiré des mots dits (verbe, chiffre, retournement), en MAJUSCULES, 1 à 3 mots,
  9 lettres au plus par ligne ; "" si rien ne s'impose. grand_couleur : "rouge" ou "blanc".
- accent : la moitié plus douce ou ironique de la phrase, en minuscules, 1 à 3 mots, tirée des mots dits ; souvent "".
- amorce : 1 à 3 mots juste avant le grand mot ("vous utilisez", "le même") ; souvent "".
- sous_titre : true si les mots du temps fort doivent s'écrire en bas du grand mot (liaison entre grands mots).
- plan (pour "plein" et "partage") : {"source": "rush" | "pexels" | "ia", "rush": "<id du rush>" si source rush,
  "recherche": "2 à 4 mots-clefs EN ANGLAIS pour une banque de vidéos", "consigne": "une phrase en anglais décrivant le plan
  à générer (sujet, action, ambiance), sans personne réelle connue ni marque", "couleur": false (noir et blanc) ou true (la
  couleur a un sens)}. Un rush seulement s'il montre vraiment ce qui est dit ; "ia" seulement si une banque de vidéos ne
  peut pas le montrer (scène inventée, très précise). Mieux vaut rester sur le présentateur qu'un plan générique.
- transition (plans de coupe) : "file" (glissé rapide), "zoom" ou "coupe".
- Le dernier temps fort est l'appel à l'action : visuel "presentateur", cadre "serre", grand = l'appel (2 lignes au plus).
- Textes : seulement des mots dits (sauf l'appel à l'action donné). Langue : celle des mots.

Réponds en JSON seul : {"beats": [{"t0", "t1", "visuel", "cadre", "grand", "grand_couleur", "accent", "amorce",
"sous_titre", "plan", "transition"}]}"""


def _texte_mots(mots, pas=12):
    lignes, ligne = [], []
    for m in mots:
        ligne.append(f"{m['t0']:.2f}:{m['mot']}")
        if len(ligne) >= pas:
            lignes.append(" ".join(ligne))
            ligne = []
    if ligne:
        lignes.append(" ".join(ligne))
    return "\n".join(lignes)


def demande_plan(prep, rushes=(), appel="", consignes_style=""):
    """Le texte envoyé à l'IA pour le plan (montré au besoin)."""
    r = "\n".join(f"- {x['id']} : {x['nom']}" + (f" ({', '.join(x.get('mots') or [])})" if x.get("mots") else "")
                  for x in rushes) or _("(aucun)")
    return (f"Durée : {prep['apres']:.1f} s.\nAppel à l'action à la fin : {appel or '(aucun)'}\n"
            f"Style voulu en plus : {consignes_style or '(celui par défaut)'}\nRushes disponibles :\n{r}\n\nMots datés :\n"
            + _texte_mots(prep["mots"]))


def plan_simple(prep, appel=""):
    """Sans IA : un temps fort par phrase (ou toutes les 3 s), en alternant présentateur, plein cadre et partagé ; le grand
    mot est le plus long mot de la phrase ; la recherche Pexels reprend ses mots les plus longs."""
    mots = prep["mots"]
    if not mots:
        return []
    groupes, cour = [], [mots[0]]
    for a, b in zip(mots, mots[1:]):
        fin_phrase = a["mot"].rstrip().endswith((".", "!", "?", "…"))
        if (fin_phrase and cour[-1]["t1"] - cour[0]["t0"] >= 1.5) or b["t1"] - cour[0]["t0"] > 3.6:
            groupes.append(cour)
            cour = []
        cour.append(b)
    groupes.append(cour)
    cycle = ("presentateur", "plein", "presentateur", "partage")
    beats = []
    for i, g in enumerate(groupes):
        longs = sorted({_net(m["mot"]) for m in g if len(_net(m["mot"])) >= 5}, key=len, reverse=True)
        vis = "presentateur" if i == 0 or i == len(groupes) - 1 else cycle[i % len(cycle)]
        b = {"t0": g[0]["t0"], "t1": g[-1]["t1"], "visuel": vis, "cadre": "serre" if i % 2 == 0 else "large",
             "grand": (longs[0].upper()[:12] if longs else ""), "grand_couleur": "rouge" if i % 3 == 1 else "blanc",
             "accent": "", "amorce": "", "sous_titre": True, "transition": "file"}
        if vis != "presentateur":
            b["plan"] = {"source": "pexels", "recherche": " ".join(longs[:3]), "consigne": "", "couleur": False}
        beats.append(b)
    if appel:
        beats[-1].update(visuel="presentateur", cadre="serre", grand=appel.upper(), grand_couleur="blanc", sous_titre=False)
    return normaliser(beats, prep)


def normaliser(beats, prep):
    """Les temps forts rangés, collés les uns aux autres (sans trou ni chevauchement), du début à la fin, aux bons noms."""
    fin = prep["apres"]
    out = []
    for b in sorted((dict(x) for x in beats if isinstance(x, dict)), key=lambda x: float(x.get("t0") or 0)):
        b["t0"] = max(0.0, float(b.get("t0") or 0))
        b["t1"] = min(fin, float(b.get("t1") or b["t0"] + 2))
        if b["t1"] - b["t0"] < 0.3:
            continue
        b["visuel"] = b.get("visuel") if b.get("visuel") in VISUELS else "presentateur"
        b["cadre"] = b.get("cadre") if b.get("cadre") in ("large", "serre") else "large"
        b["grand_couleur"] = b.get("grand_couleur") if b.get("grand_couleur") in ("rouge", "blanc") else "blanc"
        for k in ("grand", "accent", "amorce"):
            b[k] = str(b.get(k) or "").strip()
        b["sous_titre"] = bool(b.get("sous_titre", True))
        b["transition"] = b.get("transition") if b.get("transition") in ("file", "zoom", "coupe") else "file"
        if b["visuel"] != "presentateur":
            p = dict(b.get("plan") or {})
            p["source"] = p.get("source") if p.get("source") in SOURCES else "pexels"
            p["couleur"] = bool(p.get("couleur"))
            b["plan"] = p
        else:
            b.pop("plan", None)
        out.append(b)
    if not out:
        return []
    out[0]["t0"] = 0.0
    for a, b in zip(out, out[1:]):
        b["t0"] = a["t1"] = round((a["t1"] + b["t0"]) / 2, 3) if b["t0"] != a["t1"] else a["t1"]
    out[-1]["t1"] = fin
    return out


def planifier(prep, params, rushes=(), appel="", consignes_style="", demander=None):
    """Le plan par l'IA en ligne (si `demander` ou une clef), sinon les règles simples."""
    from . import ia
    if demander is None and not ia.disponible(params):
        return plan_simple(prep, appel), "simple"
    rep = (demander or (lambda c, t: ia.demander(params, c, t, json_attendu=True, max_jetons=8000)))(
        CONSIGNE_PLAN, demande_plan(prep, rushes, appel, consignes_style))
    d = ia.lire_json(rep) if isinstance(rep, str) else rep
    beats = normaliser((d or {}).get("beats") or [], prep)
    if not beats:
        return plan_simple(prep, appel), "simple"
    ids = {x["id"] for x in rushes}
    for b in beats:
        p = b.get("plan")
        if p and p["source"] == "rush" and p.get("rush") not in ids:
            p["source"] = "pexels"
    return beats, "ia"


CONSIGNE_RETOUCHE = """Voici le plan d'un reel (JSON) et une remarque de l'utilisateur. Rends le plan modifié selon la remarque,
même format, en ne changeant que ce qu'elle demande ; si elle énonce une règle générale (« textes plus grands »), applique-la
partout. Les réglages globaux possibles vont dans "reglages" : {"rythme": facteur sur la durée des temps forts (0,85 = 15 %
plus serré), "taille_textes": facteur (1,25 = 25 % plus grands), "ombre": true/false, "noir_blanc": true/false}.
Réponds en JSON seul : {"beats": [...], "reglages": {...}}"""


def retoucher(beats, reglages, remarque, prep, params, demander=None):
    """Le plan modifié par une phrase de l'utilisateur ; renvoie (beats, reglages)."""
    from . import ia
    rep = (demander or (lambda c, t: ia.demander(params, c, t, json_attendu=True, max_jetons=8000)))(
        CONSIGNE_RETOUCHE, json.dumps({"beats": beats, "reglages": reglages, "remarque": remarque}, ensure_ascii=False))
    d = ia.lire_json(rep) if isinstance(rep, str) else rep
    nouveaux = normaliser((d or {}).get("beats") or beats, prep)
    r = dict(reglages)
    r.update({k: v for k, v in ((d or {}).get("reglages") or {}).items() if k in ("rythme", "taille_textes", "ombre", "noir_blanc")})
    return nouveaux or beats, r


# ------------------------------------------------------------------ 3. plans de coupe
def rushes_disponibles(projet, params, source_id):
    """Les vidéos du projet (sauf la vidéo face caméra) et celles de la bibliothèque de plans : [{id, nom, chemin, mots}]."""
    out = []
    for m in projet.medias:
        if m["id"] != source_id and m.get("genre") == "video" and os.path.exists(m.get("chemin", "")):
            out.append({"id": "m:" + m["id"], "nom": m.get("nom", ""), "chemin": m["chemin"],
                        "mots": list((m.get("fiche") or {}).get("mots") or [])[:6]})
    try:
        from . import tampons
        d = tampons.dossier_tampons(params)
        for e in tampons.charger(params):
            ch = os.path.join(d, e.get("fichier", ""))
            if ch.lower().endswith((".mp4", ".mov", ".m4v", ".webm")) and os.path.exists(ch):
                out.append({"id": "t:" + str(e.get("id", ch)), "nom": e.get("nom") or "", "chemin": ch,
                            "mots": list(e.get("mots") or [])[:6]})
    except Exception:      # noqa: BLE001 : bibliothèque absente
        pass
    return out[:60]


def moteur_video(params):
    """Le moteur vidéo IA pour les plans de coupe : chez xAI d'abord (choix de Philippe), sinon le moins cher disponible."""
    from . import generateurs_video as GV
    dispo = GV.disponibles(params)
    if not dispo:
        return None
    xai = [m for m in dispo if m.get("fournisseur") == "xai"]
    return min(xai or dispo, key=lambda m: GV.prix(m, 5))


def devis(beats, params, ia_permise=True):
    """Ce que coûteront les plans générés : (nombre, prix total en $, nom du moteur)."""
    from . import generateurs_video as GV
    a_generer = [b for b in beats if (b.get("plan") or {}).get("source") == "ia"]
    m = moteur_video(params) if ia_permise else None
    if not a_generer or not m:
        return 0, 0.0, ""
    return len(a_generer), round(sum(GV.prix(m, 5) for _b in a_generer), 2), m["nom"]


def sourcer(beats, params, rushes, dossier, ia_permise=True, progression=None, arret=lambda: False, chercher=None,
            telecharger=None, generer=None, format_="9:16"):
    """Un fichier pour chaque plan de coupe : rush choisi, sinon Pexels, sinon l'IA (si permise), sinon le présentateur.
    Renvoie la liste des remarques (ce qui n'a pas pu être trouvé)."""
    from . import coffre, tampons
    av = progression or (lambda f, t="": None)
    os.makedirs(dossier, exist_ok=True)
    par_id = {x["id"]: x for x in rushes}
    cle_pexels = coffre.lire(tampons.CLEFS["pexels"]) or ""
    deja = set()
    remarques = []
    a_faire = [b for b in beats if b.get("plan")]
    for k, b in enumerate(a_faire):
        if arret():
            raise InterruptedError()
        p = b["plan"]
        av(k / max(1, len(a_faire)), _("Plan de coupe {i}/{n}", i=k + 1, n=len(a_faire)))
        fichier = None
        if p["source"] == "rush" and p.get("rush") in par_id:
            fichier = par_id[p["rush"]]["chemin"]
        if not fichier and p["source"] in ("pexels", "rush") and (cle_pexels or chercher) and p.get("recherche"):
            try:
                res = (chercher or (lambda q: tampons.chercher_pexels(q, cle_pexels, 8)))(p["recherche"])
                res = [r for r in res if r.get("url") not in deja] or res
                if res:
                    deja.add(res[0].get("url"))
                    e = (telecharger or (lambda r: tampons.telecharger(params, r, duree_max=30)))(res[0])
                    fichier = e.get("chemin") or os.path.join(tampons.dossier_tampons(params), e.get("fichier", ""))
                    p["credit"] = tampons.credit(res[0])
            except Exception as e:      # noqa: BLE001
                remarques.append(_("Pexels « {q} » : {e}", q=p.get("recherche", ""), e=str(e)[:120]))
        if not fichier and p["source"] == "ia" and ia_permise:
            m = moteur_video(params)
            if m:
                sortie = os.path.join(dossier, f"plan_{k + 1:02d}.mp4")
                try:
                    from . import generateurs_video as GV
                    (generer or GV.generer)(params, m["id"], p.get("consigne") or p.get("recherche") or b.get("grand", ""),
                                             sortie, 5, format_, None, lambda f, t="": av((k + f) / max(1, len(a_faire)), t), arret)
                    fichier = sortie
                except Exception as e:      # noqa: BLE001
                    remarques.append(_("Plan généré « {q} » : {e}", q=(p.get("consigne") or "")[:40], e=str(e)[:120]))
        if fichier and os.path.exists(fichier):
            p["fichier"] = fichier
        else:
            remarques.append(_("{t} s : pas de plan trouvé, on reste sur le présentateur.", t=f"{b['t0']:.1f}"))
            b["visuel"] = "presentateur"
            b.pop("plan", None)
    av(1.0, "")
    return remarques


# ------------------------------------------------------------------ 4. construire
def _haut_partage(chemin, sortie):
    """Le plan recadré au centre en 1080 × 960 (moitié haute de l'écran partagé)."""
    from . import moteur
    if not os.path.exists(sortie):
        moteur.lancer(["-y", "-v", "error", "-i", chemin, "-an", "-vf",
                       "scale=1080:960:force_original_aspect_ratio=increase,crop=1080:960,setsar=1", "-c:v", "libx264",
                       "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", sortie])
    return sortie


def _effet(ident, **p):
    from . import effets as E
    d = dict(E.defauts(ident))
    d.update(p)
    return {"id": ident, "params": d}


def _titre(projet, texte, debut, fin, role, place, couleur=BLANC, taille_px=None, anim=None, ombre=False, lueur=False,
           mots_t=None, facteur=1.0):
    taille = (taille_px or {"grand": 190, "accent": 150, "petit": 92}[role]) * facteur / (H_REF * 0.055)
    t = projet.ajouter_titre(texte, debut, fin, "simple", x=0.5, y=place, taille=round(taille, 3), couleur=couleur,
                             police=POLICES[role], animation=anim or {"grand": "construit", "accent": "doux", "petit": "pop"}[role])
    if lueur:
        t.update(effet_texte="lueur_douce", couleur2=ROUGE)
    elif ombre:
        t["effet_texte"] = "halo"
    if mots_t:
        t["mots_t"] = [[round(a, 3), m] for a, m in mots_t]
    t["gras"] = role == "petit"             # Anton et la serif telles quelles (pas de faux gras)
    t["reel"] = role                        # pour les retrouver (retouches)
    return t


def taille_grand(texte):
    """Le grand mot rétrécit quand il est long (une ligne doit tenir dans ≈ 960 px)."""
    plus_long = max((len(x) for x in texte.split("\n")), default=1)
    return max(130, min(270, int(2900 / max(6, plus_long))))


def construire(projet, prep, beats, source_id, reglages=None):
    """Le reel posé sur la ligne de temps de `projet` (le présentateur déjà coupé sur Vidéo 1) : framing, plans de coupe,
    écrans partagés, textes. Renvoie un résumé."""
    from .projet import fin_clip
    r = {"rythme": 1.0, "taille_textes": 1.0, "ombre": True, "noir_blanc": True}
    r.update(reglages or {})
    facteur = float(r.get("taille_textes") or 1.0)
    beats = resserrer(beats, prep, float(r.get("rythme") or 1.0))
    # les anciens éléments de reel (on reconstruit)
    projet.titres[:] = [t for t in projet.titres if not t.get("reel")]
    for c in [c for c in projet.clips if c.get("reel_plan")]:
        projet.clips.remove(c)
    while len(projet.pistes_video()) < 3:
        projet.ajouter_piste("video")
    v2, v3 = projet.pistes_video()[1], projet.pistes_video()[2]
    # présentateur : un morceau par temps fort, large ou serré, toujours un léger mouvement
    for b in beats:
        for c in list(projet.clips_piste("video")):
            if c["debut"] + 0.05 < b["t0"] < fin_clip(c) - 0.05:
                projet.couper(c["id"], b["t0"])
    for c in projet.clips_piste("video"):
        b = next((x for x in beats if x["t0"] - 0.05 <= c["debut"] < x["t1"]), None)
        c["effets"] = [e for e in c.get("effets") or [] if not e.get("reel")]
        serre = bool(b and b.get("cadre") == "serre")
        e = _effet("camera", geste="zoom_cinema", amplitude=0.28 if serre else 0.04, courbe="freinee" if serre else "lineaire")
        e["reel"] = True
        c["effets"].append(e)
    n_plans = 0
    dossier = os.path.join(os.path.dirname(projet.media(source_id)["chemin"]), "reel_plans")
    for i, b in enumerate(beats):
        d, f = b["t0"], b["t1"]
        pl = b.get("plan") or {}
        if b["visuel"] in ("plein", "partage") and pl.get("fichier"):
            chemin = pl["fichier"]
            if b["visuel"] == "partage":
                os.makedirs(dossier, exist_ok=True)
                chemin = _haut_partage(chemin, os.path.join(dossier, f"partage_{os.path.splitext(os.path.basename(chemin))[0]}.mp4"))
            m = next((x for x in projet.medias if x.get("chemin") == chemin), None) or projet.ajouter_media(chemin)
            duree_m = float((m.get("fiche") or {}).get("duree") or 0) or (f - d)
            c = projet.ajouter_clip(m["id"], v2, d, 0.0, min(duree_m, f - d) if duree_m >= f - d else duree_m)
            if duree_m < f - d:                                     # plan trop court : ralenti pour couvrir (4× au plus)
                c["vitesse"] = round(max(0.25, duree_m / (f - d)), 3)
            c["reel_plan"] = True
            c["muet"] = True
            c["effets"] = []
            if not pl.get("couleur") and r.get("noir_blanc", True):
                c["effets"].append(_effet("noir_blanc"))
            c["effets"].append(_effet("zoom_lent", force=0.08))
            if b["visuel"] == "partage":
                c["ajustement"] = "contenir_noir"
                c["incrust"] = {"recadre": {"h": 0.25, "b": 0.25, "g": 0, "d": 0}, "x": 0.5, "y": 0.0}
                # le présentateur en bas : son visage et ses épaules (le haut du cadre 9:16 rempli)
                for p in projet.clips_piste("video"):
                    a, z = max(d, p["debut"]), min(f, fin_clip(p))
                    if z - a > 0.05:
                        v = float(p.get("vitesse", 1.0) or 1.0)
                        q = projet.ajouter_clip(p["media"], v3, a, p["src_debut"] + (a - p["debut"]) * v,
                                                p["src_debut"] + (z - p["debut"]) * v)
                        q.update(reel_plan=True, muet=True, incrust={"recadre": {"h": 0.12, "b": 0.38, "g": 0, "d": 0},
                                                                    "x": 0.5, "y": 1.0})
            else:
                c["incrust"] = {}
                c["reel_plein"] = True
            c["fondu_entree"] = 0.06                               # entrée nette, sans clignement
            n_plans += 1
        # textes
        place = PLACES[b["visuel"] if (b["visuel"] != "presentateur" and pl.get("fichier")) else "presentateur"]
        ombre = bool(r.get("ombre", True))
        if b.get("amorce"):
            _titre(projet, b["amorce"], d, f, "petit", place["amorce"], ombre=ombre, facteur=facteur)
        if b.get("grand"):
            rouge = b.get("grand_couleur") == "rouge"
            _titre(projet, b["grand"], d, f, "grand", place["grand"], ROUGE if rouge else BLANC, taille_grand(b["grand"]),
                   lueur=rouge, ombre=ombre and not rouge, facteur=facteur)
        y_bas = place["grand"] if b.get("grand") else None
        if b.get("accent"):
            y = place["accent"] + (0.075 * facteur if b.get("grand") else 0.0)
            _titre(projet, b["accent"], d, f, "accent", y, ombre=ombre, facteur=facteur)
            y_bas = y
        if b.get("sous_titre"):
            mots = [m for m in prep["mots"] if d - 0.02 <= m["t0"] < f]
            y = place["grand"] if y_bas is None else y_bas + 0.065 * facteur      # sous le dernier texte de la pile
            for k in range(0, len(mots), 4):                     # 4 mots au plus par ligne, un groupe à la fois
                groupe = mots[k:k + 4]
                fin_g = mots[k + 4]["t0"] if k + 4 < len(mots) else f
                _titre(projet, " ".join(m["mot"] for m in groupe), groupe[0]["t0"], max(groupe[-1]["t1"], fin_g), "petit", y,
                       anim="mots", ombre=True, mots_t=[(m["t0"], m["mot"]) for m in groupe], facteur=facteur)
    # 1.4.156 : pas d'éclair du présentateur de moins de 0,5 s à côté d'un plan de coupe plein cadre
    from . import finesse as F
    n_flashs = sum(1 for f in F.flashs(projet, seulement=lambda c: c.get("reel_plein")) if F.corriger_flash(projet, f))
    projet.modifie = True
    return {"temps_forts": len(beats), "plans": n_plans, "flashs": n_flashs, "textes": len([t for t in projet.titres if t.get("reel")]),
            "duree": max((fin_clip(x) for x in projet.clips_piste("video")), default=0.0)}


def resserrer(beats, prep, rythme):
    """« 15 % plus serré » (rythme 0,85) : les temps forts du présentateur plus longs que 3,2 s × rythme sont coupés en deux
    sur un mot, cadre inversé (large / serré) ; le texte reste sur la première moitié."""
    if rythme >= 0.999:
        return beats
    out = []
    for b in beats:
        if b["visuel"] == "presentateur" and b["t1"] - b["t0"] > 3.2 * rythme:
            milieu = (b["t0"] + b["t1"]) / 2
            coupe = min((m["t0"] for m in prep["mots"] if b["t0"] + 0.8 < m["t0"] < b["t1"] - 0.8),
                        key=lambda t: abs(t - milieu), default=None)
            if coupe:
                a2 = dict(b, t1=coupe)
                z = dict(b, t0=coupe, grand="", accent="", amorce="",
                         cadre="large" if b.get("cadre") == "serre" else "serre")
                out += [a2, z]
                continue
        out.append(b)
    return out


def tableau(beats):
    """Le plan en lignes lisibles (pour la fenêtre et le résumé)."""
    noms = {"presentateur": _("Présentateur"), "plein": _("Plan plein cadre"), "partage": _("Ecran partagé")}
    out = []
    for b in beats:
        p = b.get("plan") or {}
        src = {"rush": _("rush"), "pexels": "Pexels", "ia": _("IA")}.get(p.get("source"), "")
        out.append({"temps": f"{b['t0']:.1f}–{b['t1']:.1f} s", "visuel": noms[b["visuel"]] + (f" ({src})" if src else ""),
                    "grand": b.get("grand", ""), "accent": b.get("accent", ""),
                    "plan": p.get("consigne") or p.get("recherche") or ""})
    return out


def copie(beats):
    return copy.deepcopy(beats)
