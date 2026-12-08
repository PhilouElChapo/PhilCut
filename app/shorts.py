"""Shorts et résumé (1.4.66, Philippe, 08/12 : passages choisis par les paroles, l'action et l'IA).

- Les plans nets sont préférés (netteté mesurée sur quelques images des meilleurs passages).
- Les paroles : ce qui est dit (transcription sur ce poste, gardée dans le projet) ; un passage commence et finit sur une phrase
  entière ; une phrase qui s'exclame ou interroge compte plus.
- L'action : le niveau du son des plans, les coupes rapprochées et les mouvements forts mesurés par le tri des rushes.
- L'IA (celle qui pilote PhilCut, avec la transcription datée) : choisit les meilleurs passages et leur donne un titre.
Le résultat est un nouveau projet, modifiable : Shorts en 9:16 (recadré sur la personne, sous-titres, titre d'accroche) ;
résumé en 16:9 dans l'ordre de l'histoire, avec des chapitres pour YouTube."""
import copy
import math

from .langue import _
from .projet import Projet, fin_clip

PAS = 0.5                 # secondes par case du profil d'action


# ------------------------------------------------------------------ ce qui est dit, ce qui bouge
def phrases(projet, params=None, progression=None):
    """[(début, fin, texte)] sur la timeline : les sous-titres du projet s'il y en a, sinon une transcription (gardée)."""
    st = [(float(a), float(b), t) for a, b, t, *_r in (projet.d.get("sous_titres") or []) if t]
    if st:
        return _fusionner(st)
    if projet.d.get("_phrases_shorts"):
        return [tuple(x) for x in projet.d["_phrases_shorts"]]
    from . import sous_titres as ST
    if not ST.disponible():
        return []
    out = ST.transcrire_projet(projet, params=params, progression=progression, decouper=False)
    projet.d["_phrases_shorts"] = [list(x) for x in out]
    return out


def _fusionner(st):
    """Sous-titres découpés en lignes courtes → phrases entières (jusqu'au point, point d'exclamation ou d'interrogation)."""
    out, cour = [], None
    for a, b, t in sorted(st):
        if cour and a - cour[1] < 0.6 and not cour[2].rstrip().endswith((".", "!", "?", "…")):
            cour = (cour[0], b, cour[2] + " " + t)
        else:
            if cour:
                out.append(cour)
            cour = (a, b, t)
    if cour:
        out.append(cour)
    return out


def action(projet):
    """Profil d'action (0 à 1 par case de PAS secondes) : niveau du son, coupes rapprochées, mouvements forts."""
    from . import mixage as MX
    n = max(1, int(math.ceil(projet.duree() / PAS)))
    son, coupes, mouv = [0.0] * n, [0.0] * n, [0.0] * n
    for c in projet.clips_piste("video"):
        m = projet.media(c["media"]) or {}
        k0 = int(c["debut"] / PAS)
        if 0 <= k0 < n:
            for k in range(max(0, k0 - 4), min(n, k0 + 4)):
                coupes[k] += 0.25
        tr = float(((m.get("tri") or {}).get("mesures") or {}).get("tremblement") or 0)
        niv = MX.niveaux_media(m["chemin"]) if m.get("genre") == "video" and (m.get("fiche") or {}).get("audio") else []
        for k in range(k0, min(n, int(fin_clip(c) / PAS) + 1)):
            t = k * PAS
            mouv[k] = max(mouv[k], min(1.0, tr * 8))
            if niv:
                ts = c["src_debut"] + (t - c["debut"]) * float(c.get("vitesse", 1.0))
                j = int(ts / 0.05)
                if 0 <= j < len(niv):
                    son[k] = max(son[k], (max(-60.0, niv[j]) + 60) / 60)
    return [min(1.0, 0.55 * s + 0.25 * min(1.0, cp) + 0.2 * mv) for s, cp, mv in zip(son, coupes, mouv)]


def _score_action(prof, a, b):
    ks = prof[int(a / PAS):max(int(a / PAS) + 1, int(b / PAS))]
    return sum(ks) / max(1, len(ks))


def _score_paroles(ph):
    texte = " ".join(t for _a, _b, t in ph)
    duree = max(1.0, ph[-1][1] - ph[0][0])
    mots = len(texte.split())
    return min(1.0, mots / duree / 3.0) * 0.7 + min(0.3, 0.1 * (texte.count("!") + texte.count("?")))


# ------------------------------------------------------------------ les passages
def candidats(projet, ph, prof, mini=20.0, maxi=60.0, cible=35.0, paroles=True, act=True):
    """Passages possibles [{"debut", "fin", "score", "titre", "raison"}] : bornés sur des phrases entières s'il y en a."""
    duree = projet.duree()
    out = []
    if ph and paroles:
        for i in range(len(ph)):
            j = i
            while j + 1 < len(ph) and ph[j + 1][1] - ph[i][0] <= maxi and (ph[j][1] - ph[i][0] < cible):
                j += 1
            a, b = ph[i][0], ph[j][1]
            if b - a < mini * 0.6:
                continue
            s = _score_paroles(ph[i:j + 1]) + (0.5 * _score_action(prof, a, b) if act else 0)
            out.append({"debut": round(a, 2), "fin": round(b, 2), "score": round(s, 3), "titre": _titre(ph[i][2]),
                        "raison": _("paroles") + (" + " + _("action") if act else "")})
    elif act:
        lg = min(cible, max(mini, duree))
        t = 0.0
        while t + lg <= duree + 0.01:
            out.append({"debut": round(t, 2), "fin": round(t + lg, 2), "score": round(_score_action(prof, t, t + lg), 3), "titre": "",
                        "raison": _("action")})
            t += 5.0
    return out


def _titre(texte, n=6):
    mots = str(texte).replace("\n", " ").split()
    return " ".join(mots[:n]) + ("…" if len(mots) > n else "")


def choisir(cands, n):
    """Les n meilleurs passages, sans chevauchement, dans l'ordre du film."""
    pris = []
    for c in sorted(cands, key=lambda x: -x["score"]):
        if all(c["fin"] <= p["debut"] or c["debut"] >= p["fin"] for p in pris):
            pris.append(c)
        if len(pris) >= n:
            break
    return sorted(pris, key=lambda x: x["debut"])


def pour_resume(projet, ph, prof, duree_cible):
    """Passages courts (6 à 20 s) des meilleurs moments, jusqu'à la durée voulue, dans l'ordre de l'histoire."""
    cands = candidats(projet, ph, prof, mini=6.0, maxi=20.0, cible=12.0)
    pris, total = [], 0.0
    for c in sorted(cands, key=lambda x: -x["score"]):
        if total >= duree_cible:
            break
        if all(c["fin"] <= p["debut"] - 1 or c["debut"] >= p["fin"] + 1 for p in pris):
            pris.append(c)
            total += c["fin"] - c["debut"]
    return sorted(pris, key=lambda x: x["debut"])


def _image_timeline(projet, t, largeur=320):
    """Image (gris, petite) du plan vidéo visible à l'instant t de la timeline, ou None."""
    from . import suivi
    for piste in reversed(projet.pistes_video()):
        for c in projet.clips_piste(piste):
            if c["debut"] <= t < fin_clip(c):
                m = projet.media(c["media"]) or {}
                if m.get("genre") != "video":
                    continue
                try:
                    img = suivi.image_a(suivi._source(projet, m), c["src_debut"] + (t - c["debut"]) * float(c.get("vitesse", 1.0)))
                except Exception:      # noqa: BLE001
                    return None
                if img is None:
                    return None
                import cv2
                h, w = img.shape[:2]
                return cv2.cvtColor(cv2.resize(img, (largeur, max(2, int(largeur * h / max(1, w))))), cv2.COLOR_BGR2GRAY)
    return None


def nettete(projet, a, b, n=3):
    """Netteté d'un passage (variance du laplacien, moyenne de n images) ; None si aucune image lisible."""
    import cv2
    vals = []
    for k in range(n):
        img = _image_timeline(projet, a + (b - a) * (k + 0.5) / n)
        if img is not None and float(img.std()) >= 6:
            vals.append(float(cv2.Laplacian(img, cv2.CV_64F).var()))
    return sum(vals) / len(vals) if vals else None


def avec_nettete(projet, cands, garder=12, arret=lambda: False):
    """Les meilleurs candidats reçoivent un bonus de netteté (plans nets préférés aux plans flous ou bougés) ; les autres
    gardent leur score. Mesure sur `garder` passages au plus (quelques images chacun)."""
    tete = sorted(cands, key=lambda x: -x["score"])[:garder]
    mes = {}
    for c in tete:
        if arret():
            break
        v = nettete(projet, c["debut"], c["fin"])
        if v is not None:
            mes[id(c)] = v
    if not mes:
        return cands
    ma = max(mes.values()) or 1.0
    for c in tete:
        if id(c) in mes:
            r = mes[id(c)] / ma
            c["score"] = round(c["score"] + 0.35 * r, 3)
            if r > 0.6:
                c["raison"] = c.get("raison", "") + " + " + _("net")
    return cands


# ------------------------------------------------------------------ l'IA choisit
CONSIGNE_IA = ("Tu es monteur. D'après ce qui est dit dans un film (phrases datées en secondes) et son profil d'action, choisis "
               "les meilleurs passages. Un passage commence et finit sur une phrase entière. Réponds en JSON : "
               "{\"passages\": [{\"debut\": s, \"fin\": s, \"titre\": \"accroche de 3 à 6 mots\", \"raison\": \"courte\"}]}.")


def par_ia(projet, params, ph, prof, mode="shorts", n=3, duree_cible=120.0):
    from . import ia
    lignes = [f"{a:.1f}-{b:.1f} : {t}" for a, b, t in ph[:400]]
    forts = [f"{k * PAS:.0f} s" for k, v in enumerate(prof) if v > 0.7][:40]
    if mode == "shorts":
        demande = f"Choisis {n} passages de 20 à 60 secondes pour des Shorts verticaux, chacun compréhensible seul."
    else:
        demande = (f"Choisis les passages d'un résumé d'environ {duree_cible:.0f} secondes au total (6 à 20 s chacun), dans l'ordre de "
                   "l'histoire ; le titre de chaque passage sert de chapitre YouTube.")
    texte = f"{demande}\nDurée du film : {projet.duree():.0f} s\nPhrases :\n" + "\n".join(lignes) + \
            ("\nMoments d'action forte : " + ", ".join(forts) if forts else "")
    r = ia.demander(params, CONSIGNE_IA, texte, json_attendu=True, max_jetons=2500, moteurs_choisis=ia.moteurs_pilote(params))
    out = []
    for p in (r or {}).get("passages") or []:
        try:
            a, b = float(p["debut"]), float(p["fin"])
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= a < b <= projet.duree() + 0.5:
            out.append({"debut": round(a, 2), "fin": round(min(b, projet.duree()), 2), "score": 1.0,
                        "titre": str(p.get("titre") or "")[:60], "raison": _("IA") + (" : " + str(p["raison"])[:80] if p.get("raison") else "")})
    return sorted(out, key=lambda x: x["debut"])


# ------------------------------------------------------------------ les nouveaux projets
def _sous_titres(ph, a, b, animes=False):
    """Sous-titres du passage (temps du nouveau projet). Animés : chaque mot se colore quand il est dit (karaoké) ; sans les
    temps exacts des mots, ils sont répartis d'après leur longueur."""
    from . import sous_titres as ST
    out = []
    for x, y, t in ph:
        if y > a and x < b:
            for d, f, txt, *_r in ST._decouper(max(0.0, x - a), min(b, y) - a, t, 22 if animes else 32):
                out.append((d, f, txt, mots_estimes(d, f, txt)) if animes else (d, f, txt))
    return out


def mots_estimes(d, f, texte):
    """[(début, fin, mot)] : la durée de la ligne répartie selon la longueur des mots."""
    mots = str(texte).split()
    if not mots:
        return []
    poids = [len(m) + 2 for m in mots]
    tot, t, out = float(sum(poids)), d, []
    for m, p in zip(mots, poids):
        u = (f - d) * p / tot
        out.append((round(t, 3), round(t + u, 3), m))
        t += u
    return out


def projet_short(projet, passage, ph, nom, recadrer=True, progression=None, arret=lambda: False):
    """Un Short (9:16) : le passage, recadré sur la personne si on la trouve, sous-titres, titre d'accroche (2 premières s)."""
    from .export import extrait
    from . import modeles_titres as MT
    a, b = passage["debut"], passage["fin"]
    p = extrait(projet, a, b)
    p.d["nom"] = nom
    p.d["format"] = "9:16"
    p.chemin = None
    p.d["sous_titres"] = _sous_titres(ph, a, b, animes=True)
    p.d.pop("_phrases_shorts", None)
    for c in p.clips:
        c.pop("_avance", None)
    vids = [c for c in p.clips_piste("video") if (p.media(c["media"]) or {}).get("genre") == "video"]
    for i, c in enumerate(vids):
        c["ajustement"] = "remplir"
        if recadrer and not arret():
            try:
                _recadrer_personne(p, c, progression=lambda f, i=i: progression and progression((i + f) / max(1, len(vids))), arret=arret)
            except Exception:      # noqa: BLE001 : pas de personne nette : cadrage au centre
                pass
    if passage.get("titre"):
        t = MT.nouveau("grand_titre", passage["titre"])
        t.update(y=0.22, taille=0.8, debord="ligne")
        texte = t.pop("texte")
        p.ajouter_titre(texte, 0.0, min(2.0, b - a), **t)
    return p


def _recadrer_personne(p, c, progression=None, arret=lambda: False):
    """La plus grande personne (ou visage) au début du plan : le cadre la suit (suivi.py, sur ce poste)."""
    from . import suivi
    m = p.media(c["media"])
    img = suivi.image_a(suivi._source(p, m), c["src_debut"] + 0.1)
    boites = suivi.detecter(img) if img is not None else []
    if not boites:
        return False
    suivi.recadrer(p, c, boites[0][:4], zoom=1.0, progression=progression, arret=arret)
    return True


def projet_resume(projet, passages, ph, nom, fondu=0.5):
    """Le résumé (format du film) : les passages bout à bout dans l'ordre, fondu enchaîné, sous-titres, chapitres."""
    from .export import extrait
    r = Projet(nom, projet.format)
    r.d["cadence"] = projet.d.get("cadence", 30)
    ids = set()
    t = 0.0
    chap, st = [], []
    for k, pa in enumerate(passages):
        e = extrait(projet, pa["debut"], pa["fin"])
        for m in e.medias:
            if m["id"] not in ids:
                r.d["medias"].append(copy.deepcopy(m))
                ids.add(m["id"])
        for piste in ("nb_video", "nb_audio"):
            r.d[piste] = max(int(r.d.get(piste) or 1), int(e.d.get(piste) or 1))
        for c in e.clips:
            c = copy.deepcopy(c)
            c.pop("_avance", None)
            c["debut"] += t
            if k and c["piste"] == "video" and abs(c["debut"] - t) < 0.01:
                c["transition"] = {"id": "t_fondu_enchaine", "params": {"duree": fondu}}
            r.d["clips"].append(c)
        for x in e.titres:
            x = copy.deepcopy(x)
            x["debut"] += t
            x["fin"] += t
            r.d["titres"].append(x)
        st.extend((x + t, y + t, s) for x, y, s in _sous_titres(ph, pa["debut"], pa["fin"]))
        chap.append((round(t, 1), pa.get("titre") or _("Partie {n}", n=k + 1)))
        t += pa["fin"] - pa["debut"]
    if chap:
        chap[0] = (0.0, chap[0][1])
    r.d["sous_titres"] = st
    r.d["chapitres"] = chap
    return r


def texte_chapitres(chap):
    """Les chapitres pour la description YouTube (« 0:00 Titre », le premier à 0:00)."""
    out = []
    for t, titre in chap:
        m, s = divmod(int(t), 60)
        out.append(f"{m}:{s:02d} {titre}")
    return "\n".join(out)
