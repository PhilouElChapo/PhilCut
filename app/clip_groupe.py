"""Clip de groupe déduit d'une chanson (0.9.66). PhilCut écoute le morceau (temps, mesures, parties, énergie, voix), en
déduit un groupe inventé (qui chante, qui joue quoi) et un découpage plan par plan calé sur les mesures, que l'on corrige
avant de rien payer ; puis il fait fabriquer les plans par le cloud (prix total annoncé), cale les lèvres du chanteur sur
la voix séparée et monte le tout sous la chanson, chaque coupe sur un début de mesure.

Lieu : concert sur scène, ou clip tourné ailleurs ; rendu : réaliste ou dessin animé. Un refrain qui revient peut
reprendre les plans du premier (bien moins cher). Les doigts ne jouent pas les vraies notes : le découpage préfère les
plans où cela ne se juge pas (larges, contre-jour, ralentis, visages, public). Jamais un vrai groupe ni une personnalité :
des musiciens inventés, sans logo ni nom de marque."""
import json, math, os, time

from .langue import _

VERSION = 1
LIEUX = {"concert": _("Concert sur scène"), "ailleurs": _("Clip tourné ailleurs")}
PARTIES = {"intro": _("Intro"), "couplet": _("Couplet"), "montee": _("Montée"), "refrain": _("Refrain"), "solo": _("Solo, instrumental"),
           "fin": _("Fin")}
ROLES = {"chant": _("Chant"), "chant2": _("Chant (2e voix, duo)"), "guitare": _("Guitare"), "basse": _("Basse"), "batterie": _("Batterie"), "claviers": _("Claviers"),
         "machines": _("Machines, DJ"), "cordes": _("Cordes"), "cuivres": _("Cuivres, saxophone")}
ROLES_EN = {"chant": "lead singer at the microphone", "chant2": "second lead singer at the microphone", "guitare": "guitarist playing an electric guitar", "basse": "bass player",
            "batterie": "drummer behind a drum kit", "claviers": "keyboard player", "machines": "DJ at the decks and synthesizers",
            "cordes": "violinist", "cuivres": "saxophone player"}
# looks variés pour inventer les musiciens (modifiables ensuite)
LOOKS = [_("la trentaine, cheveux courts noirs, veste en cuir noire"), _("cheveux longs bouclés roux, chemise à fleurs ouverte"),
         _("crâne rasé, barbe courte, débardeur gris, tatouages sur les bras"), _("cheveux blonds au carré, pull rayé, lunettes rondes"),
         _("dreadlocks attachées, t-shirt blanc, chaîne argentée"), _("cheveux bruns mi-longs, veste en jean, bandana rouge"),
         _("cheveux gris courts, costume sombre sans cravate")]


def _net(t):
    import unicodedata
    return unicodedata.normalize("NFKD", (t or "").lower()).encode("ascii", "ignore").decode()


# ------------------------------------------------------------------ écoute de la chanson
def _chroma_par_temps(x, sr, bornes):
    """Pour chaque intervalle [bornes[i], bornes[i+1]] : (niveau dB, brillance, chroma 12 normalisé)."""
    import numpy as np
    n, pas = 4096, 2048
    if len(x) < n:
        x = np.pad(x, (0, n - len(x)))
    nb = 1 + (len(x) - n) // pas
    idx = np.arange(n)[None, :] + pas * np.arange(nb)[:, None]
    S = np.abs(np.fft.rfft(x[idx] * np.hanning(n).astype(np.float32), axis=1))
    f = np.fft.rfftfreq(n, 1.0 / sr)
    ok = (f > 55) & (f < 5000)
    pc = (np.round(12 * np.log2(f[ok] / 440.0)).astype(int) + 9) % 12
    M = np.zeros((ok.sum(), 12), np.float32)
    M[np.arange(ok.sum()), pc] = 1
    chroma = (S[:, ok] ** 2) @ M
    energie = (S ** 2).sum(axis=1) + 1e-12
    brill = (S ** 2) @ f / energie
    t = (np.arange(nb) * pas + n / 2) / sr
    out = []
    for a, b in zip(bornes[:-1], bornes[1:]):
        sel = (t >= a) & (t < b)
        if not sel.any():
            sel = np.argmin(abs(t - a)) == np.arange(nb)
        c = chroma[sel].mean(axis=0)
        out.append((float(10 * np.log10(energie[sel].mean())), float(brill[sel].mean()), c / (np.linalg.norm(c) + 1e-9)))
    return out


def _niveaux(x, sr, bornes):
    import numpy as np
    out = []
    for a, b in zip(bornes[:-1], bornes[1:]):
        s = x[int(a * sr):max(int(a * sr) + 1, int(b * sr))]
        out.append(float(np.sqrt((s ** 2).mean())) if len(s) else 0.0)
    return out


def mesures_du_morceau(duree, temps, forts):
    """Débuts de mesure (secondes) qui couvrent tout le morceau ; grille de 2 s si le rythme n'est pas net."""
    if len(forts) >= 4:
        mes = (forts[-1] - forts[0]) / max(1, len(forts) - 1)
        b = [0.0] + [t for t in forts if t > 0.5 * mes]
        if duree - b[-1] > 0.3:
            b.append(duree)
        else:
            b[-1] = duree
        return b
    pas = 2.0
    return [min(duree, i * pas) for i in range(int(math.ceil(duree / pas)) + 1)]


def sections(x, sr, mesures, voix=None):
    """Parties du morceau : phrases de 4 mesures comparées (harmonie, timbre, niveau) ; une phrase qui ressemble à une
    précédente en reprend l'étiquette ; les plus fortes qui reviennent sont le refrain."""
    import numpy as np
    phr = mesures[::4]
    if phr[-1] < mesures[-1]:
        if mesures[-1] - phr[-1] < 2 * (mesures[1] - mesures[0]) and len(phr) > 1:
            phr[-1] = mesures[-1]
        else:
            phr.append(mesures[-1])
    feats = _chroma_par_temps(x, sr, phr)
    db = np.array([f[0] for f in feats])
    lo, hi = np.percentile(db, 10), np.percentile(db, 95)
    en = np.clip((db - lo) / max(1e-6, hi - lo), 0, 1)
    vrat = None
    if voix is not None:
        nv, nm = _niveaux(voix, sr, phr), _niveaux(x, sr, phr)
        vrat = [v / (m + 1e-9) for v, m in zip(nv, nm)]
    etiq, protos = [], []
    for i, (d, b, c) in enumerate(feats):
        lab = None
        for k, (pc, pd, pb) in enumerate(protos):
            if float(c @ pc) > 0.92 and abs(d - pd) < 5 and abs(b - pb) / max(pb, 1) < 0.35:
                lab = k
                break
        if lab is None:
            protos.append((c, d, b))
            lab = len(protos) - 1
        etiq.append(lab)
    # regroupement des phrases voisines de même étiquette
    secs = []
    for i, lab in enumerate(etiq):
        if secs and secs[-1]["groupe"] == lab:
            secs[-1]["fin"] = phr[i + 1]
            secs[-1]["_i"].append(i)
        else:
            secs.append({"debut": phr[i], "fin": phr[i + 1], "groupe": lab, "_i": [i]})
    for s in secs:
        s["_phrase"] = (s["fin"] - s["debut"]) / max(1, len(s["_i"]))
        s["energie"] = round(float(np.mean([en[i] for i in s["_i"]])), 2)
        s["voix"] = round(float(np.mean([vrat[i] for i in s["_i"]])), 2) if vrat else None
        s["montee"] = bool(len(s["_i"]) and en[s["_i"][-1]] - en[s["_i"][0]] > 0.25)
    # noms
    compte = {}
    for s in secs:
        compte[s["groupe"]] = compte.get(s["groupe"], 0) + 1
    repetes = [g for g, n in compte.items() if n >= 2]
    refrain = max(repetes, key=lambda g: np.mean([s["energie"] for s in secs if s["groupe"] == g]), default=None)
    if refrain is None and secs:
        refrain = max(secs, key=lambda s: s["energie"])["groupe"]
    for k, s in enumerate(secs):
        if s["groupe"] == refrain and s["energie"] >= 0.45:
            s["type"] = "refrain"
        elif k == 0 and s["energie"] < 0.5:
            s["type"] = "intro"
        elif k == len(secs) - 1 and s["energie"] < 0.55:
            s["type"] = "fin"
        elif s["voix"] is not None and s["voix"] < 0.12 and s["energie"] >= 0.35:
            s["type"] = "solo"
        elif k + 1 < len(secs) and secs[k + 1]["groupe"] == refrain and secs[k + 1]["energie"] >= 0.45 and \
                (s["montee"] or (s["fin"] - s["debut"] <= s["_phrase"] * 1.05 and s["energie"] < secs[k + 1]["energie"])):
            s["type"] = "montee"
        else:
            s["type"] = "couplet"
        s.pop("_i", None)
        s.pop("_phrase", None)
        s["debut"], s["fin"] = round(s["debut"], 3), round(s["fin"], 3)
    return secs


def analyser(chemin, params=None, separer=True, progression=None, arret=lambda: False, instruments=False):
    """Ecoute la chanson sur ce poste (rien n'est envoyé) : tempo, mesures, parties, énergie, voix séparée et décrite."""
    from . import musique_ia as MI, rythme
    entier = 0.55 if instruments else 1.0                # 1.4.205 : le reste va à la séparation des instruments
    av = lambda f, t: progression and progression(f * entier, t)
    av(0.02, _("Ecoute du tempo et des mesures…"))
    ry = rythme.analyser(chemin)
    x, sr = MI._lire_audio(chemin, sr=22050, max_s=900)
    if arret():
        raise InterruptedError()
    duree = round(len(x) / sr, 3)
    me = MI.mesurer(x, sr) if hasattr(MI, "mesurer") else {}
    voix_chemin, voix_x, voix_desc = None, None, None
    from . import separation as S
    if separer and S.manquant(params) is None:
        av(0.1, _("Séparation de la voix (pour savoir quand on chante, et pour les lèvres)…"))
        r = S.separer(chemin, os.path.join(S.dossier_sorties(), "clip_groupe"), 0.0, duree, params,
                      progression=lambda f, t="": av(0.1 + 0.75 * f, _("Séparation de la voix")), arret=arret)
        voix_chemin = r["voix"]
        voix_x, _sr = MI._lire_audio(voix_chemin, sr=sr, max_s=900)
        try:
            voix_desc = MI.decrire_voix_mesures(MI.mesurer_voix(*MI._lire_audio(voix_chemin, sr=16000, max_s=120)))
        except Exception:      # noqa: BLE001 : morceau sans chant
            voix_desc = None
    av(0.9, _("Découpage en parties…"))
    mes = mesures_du_morceau(duree, ry.get("temps") or [], ry.get("forts") or [])
    secs = sections(x, sr, mes, voix_x)
    en, fr = (MI.decrire(me) if me else ("", ""))
    fr = " ; ".join(x for x in fr.split(" ; ") if not x.startswith(_("tempo {b} battements par minute", b="").split("{")[0].strip()[:5]))
    chante = bool(voix_x is not None and any((s["voix"] or 0) > 0.2 for s in secs))
    av(1.0, _("Morceau écouté."))
    ecoute = {}
    if instruments:                                       # Philippe, 25/12 : « plans pas raccord avec l'instrumentation »
        from . import instruments as INS
        ecoute = INS.ecouter(INS.separer(chemin, progression=lambda f, t="": progression and progression(0.55 + 0.45 * f, t), arret=arret))
    return {"instruments": ecoute, "duree": duree, "bpm": ry.get("bpm") or me.get("bpm") or 0, "mesures": mes, "sections": secs, "caption_en": en,
            "resume": fr, "voix": voix_chemin, "chante": chante, "voix_en": voix_desc[0] if voix_desc else "",
            "voix_fr": voix_desc[1] if voix_desc else "", "basses": me.get("basses", 0), "percussif": me.get("percussif", 0),
            "brillance": me.get("brillance", 0)}


# ------------------------------------------------------------------ le groupe
def _roles_depuis_texte(t):
    t = _net(t)
    r = []
    for mots, role in ((("guitar", "guitare"), "guitare"), (("bass", "basse", "slap"), "basse"),
                       (("drum", "batter", "kick", "percussion"), "batterie"), (("piano", "keys", "organ", "clavier", "rhodes"), "claviers"),
                       (("synth", "electro", "dj", "machine"), "machines"), (("violin", "string", "cello", "violon", "cordes"), "cordes"),
                       (("brass", "sax", "trumpet", "cuivre", "trompette"), "cuivres")):
        if any(m in t for m in mots) and role not in r:
            r.append(role)
    return r


def groupe_propose(analyse, fiche=None):
    """Musiciens inventés déduits du morceau (et de la fiche de la Fabrique musique s'il en vient). 1.4.205 : si les instruments ont
    été séparés, ce sont ceux qu'on entend."""
    from . import clip_son
    entendus = clip_son.groupe_entendu(analyse)
    roles = [r for r, _en_, _p in entendus]
    if not roles and fiche:
        from . import musique_ia as MI
        st = next((s for s in MI.STYLES if s[0] == fiche.get("style")), None)
        roles = _roles_depuis_texte(" ".join(x for x in ((st[7] if st else ""), fiche.get("instruments", ""), fiche.get("phrase", "")) if x))
    if not roles:
        roles = _roles_depuis_texte(analyse.get("caption_en", ""))
    if len(roles) < 2 and not entendus:                 # un groupe : au moins trois musiciens, d'après le son
        electro = analyse.get("brillance", 0) > 2600 and analyse.get("percussif", 0) > 1.2
        for r in (["machines", "claviers"] if electro else ["guitare", "basse", "batterie"]):
            if r not in roles:
                roles.append(r)
    chante = analyse.get("chante") or (fiche is not None and not fiche.get("instrumental", True))
    if chante:
        roles.insert(0, "chant")
    roles = roles[:5]
    vf = _net(analyse.get("voix_fr", ""))
    membres = []
    for i, r in enumerate(roles):
        qui = _("Chanteuse") if r == "chant" and "femme" in vf else ROLES[r]
        m = {"role": r, "nom": qui, "description": LOOKS[i % len(LOOKS)], "image": ""}
        en = next((e for x, e, _p in entendus if x == r), "")
        if en:
            m["joue_en"] = en                            # « guitare acoustique », pas « électrique »
        membres.append(m)
    return membres


def nouveau(chemin, analyse, fiche=None, lieu="concert", anime=False, format_="16:9"):
    clip = {"version": VERSION, "chemin": chemin, "analyse": analyse, "lieu": lieu, "anime": bool(anime),
            "lieu_texte": lieu_par_defaut(analyse), "format": format_, "groupe": groupe_propose(analyse, fiche), "reutiliser": True,
            "plans": [], "moteur": "", "paroles": (fiche or {}).get("paroles", ""), "cree": time.time()}
    clip["plans"] = decouper(clip)
    return clip


def lieu_par_defaut(analyse):
    e = max([s["energie"] for s in analyse.get("sections") or []] or [0.5])
    if analyse.get("bpm", 0) >= 120 and e > 0.6:
        return _("une rue de grande ville la nuit, néons et reflets sur le sol mouillé")
    if analyse.get("bpm", 0) < 90:
        return _("une plage au coucher du soleil, lumière dorée")
    return _("un grand entrepôt désaffecté, rayons de lumière à travers les vitres")


# ------------------------------------------------------------------ découpage plan par plan
# (partie, lieu) -> idées de plans : (action FR, action EN, qui, caméra EN, chant)
_IDEES = {
    ("intro", "concert"): [(_("La scène dans la pénombre et la fumée, les projecteurs s'allument un à un"),
                            "dark stage filled with haze, spotlights turning on one by one", [], "slow push-in, wide shot", False),
                           (_("Le public attend en contre-jour, mains levées"), "crowd waiting in silhouette, hands raised", [],
                            "wide shot from behind the crowd", False)],
    ("intro", "ailleurs"): [(_("Le lieu au calme, la lumière qui change"), "the empty location, light slowly changing", [],
                             "slow aerial establishing shot", False),
                            (_("Les musiciens arrivent et s'installent"), "the band members arrive and get ready", ["*"],
                             "wide tracking shot", False)],
    ("couplet", "*"): [(_("Le chanteur au micro, gros plan"), "close-up of the singer singing into the microphone", ["chant"],
                        "close-up, slight handheld", True),
                       (_("Le guitariste en contre-jour, silhouette dans la fumée"), "guitarist as a backlit silhouette in the haze",
                        ["guitare"], "medium wide shot, backlight", False),
                       (_("Le bassiste, plan taille, qui hoche la tête en rythme"), "bass player nodding to the beat", ["basse"],
                        "medium shot", False),
                       (_("Le batteur vu de derrière la batterie"), "drummer seen from behind the drum kit", ["batterie"],
                        "wide shot from behind the drums", False),
                       (_("Le claviériste, mains floues, visage concentré"), "keyboard player, focused face, hands out of focus",
                        ["claviers"], "medium close-up", False),
                       (_("Le groupe entier, lumière douce"), "the whole band playing, soft light", ["*"], "wide shot", False)],
    ("montee", "*"): [(_("Les lumières montent, travelling vers le groupe"), "lights building up, camera moving toward the band",
                       ["*"], "fast dolly-in", False),
                      (_("Le batteur en contre-jour, ralenti, éclats de lumière"), "drummer backlit in slow motion, light flares",
                       ["batterie"], "slow motion wide shot", False),
                      (_("Le chanteur ferme les yeux, l'émotion monte"), "singer with eyes closed, emotion rising", ["chant"],
                       "close-up", True)],
    ("refrain", "concert"): [(_("Toute la scène en pleine lumière, flashs"), "full stage lit up, strobes and flashes, energetic",
                              ["*"], "wide shot", False),
                             (_("Le chanteur face au public, bras tendu"), "singer facing the crowd, arm stretched out", ["chant"],
                              "medium shot from the side of the stage", True),
                             (_("Le public saute, mains levées"), "crowd jumping, hands in the air, confetti", [],
                              "wide shot over the crowd", False),
                             (_("Vue d'en haut au-dessus de la foule"), "overhead shot above the crowd and the stage", [],
                              "high angle crane shot", False),
                             (_("Le guitariste s'avance au bord de la scène"), "guitarist stepping to the edge of the stage", ["guitare"],
                              "low angle shot", False)],
    ("refrain", "ailleurs"): [(_("Le groupe joue à fond dans le lieu"), "the band playing at full energy on location", ["*"],
                               "wide shot, dynamic camera", False),
                              (_("Le chanteur marche vers la caméra en chantant"), "singer walking toward the camera, singing", ["chant"],
                               "tracking shot", True),
                              (_("Plan d'ambiance du lieu, mouvement rapide"), "atmospheric shot of the location, fast movement", [],
                               "fast drone shot", False)],
    ("solo", "*"): [(_("Le soliste seul sous un projecteur, fumée"), "the soloist alone under a single spotlight, haze", ["guitare"],
                     "low angle, backlight", False),
                    (_("Le groupe vu de loin pendant le solo"), "the band seen from afar during the solo", ["*"], "wide shot", False)],
    ("fin", "concert"): [(_("Le groupe salue, les lumières s'éteignent"), "the band bowing, lights fading out", ["*"],
                          "wide shot", False),
                         (_("Le public applaudit en contre-jour"), "crowd applauding in silhouette", [], "wide shot", False)],
    ("fin", "ailleurs"): [(_("Le groupe s'éloigne, le lieu redevient calme"), "the band walking away, the place becomes calm", ["*"],
                           "slow pull-back", False)],
}


def _idees(partie, lieu):
    return _IDEES.get((partie, lieu)) or _IDEES.get((partie, "*")) or _IDEES[("couplet", "*")]


def longueur_plan(partie, mesure_s):
    """Nombre de mesures par plan selon la partie. 1.3.12 (choix de Philippe, 27/11) : plans de 6 à 10 s, 15 à 20 plans pour
    une chanson (avant : 2 à 8 s, une cinquantaine de plans, incohérents et lourds à lire)."""
    cible = {"intro": 10.0, "fin": 10.0, "couplet": 10.0, "solo": 8.0, "montee": 8.0, "refrain": 8.0}.get(partie, 8.0)
    n = max(1, int(round(cible / max(0.5, mesure_s))))
    while n > 1 and n * mesure_s > 10.0:
        n -= 1
    while n * mesure_s < 5.0:
        n += 1
    return n


# 1.3.12 : le seul plan où l'on voit chanter (lèvres synchronisées) : plan moyen, de face, visage grand, bouche visible
PLAN_CHANT = (_("Le chanteur chante face caméra, plan moyen, visage bien éclairé"),
              "medium shot of the lead singer singing into the microphone, facing the camera, face large, well lit and in sharp "
              "focus, mouth clearly visible", ["chant"], "steady medium shot at eye level, locked-off camera", True)
UN_SUR = 4                                            # 1.3.12 (choix de Philippe) : environ un plan sur quatre chante


# ------------------------------------------------------------------ 1.4.140 : les duos
# Philippe, 14/12 23h18 : « on a le problème des chansons où il y a un duo, comment gérer » ; réponses : PhilCut devine qui
# chante (voix grave ou aiguë, ou les deux), on corrige d'un clic ; les deux ensemble : plan large, sans lèvres refaites ; une
# fiche de la bibliothèque par chanteur (rôles « Chant » et « Chant (2e voix, duo) »).
CHANTEURS = ("chant", "chant2")
_MOTS_AIGUS = ("femme", "chanteuse", "fille", "soprano", "alto", "female", "woman", "girl")


def est_duo(clip):
    roles = {m["role"] for m in clip.get("groupe") or []}
    return all(r in roles for r in CHANTEURS)


def voix_aigue(clip):
    """Le rôle (chant ou chant2) qui a la voix aiguë, d'après le nom et la description des deux chanteurs."""
    for m in clip.get("groupe") or []:
        if m["role"] in CHANTEURS and any(w in _net(f"{m.get('nom', '')} {m.get('description', '')}") for w in _MOTS_AIGUS):
            return m["role"]
    return "chant2"


def hauteurs(chemin, pas=0.1, sr=16000):
    """La voix isolée, tous les `pas` secondes : (temps, hauteur en Hz ou 0, netteté 0..1, niveau). La netteté baisse quand
    deux voix chantent ensemble (deux hauteurs à la fois)."""
    import numpy as np
    from . import musique_ia as MI
    x, sr = MI._lire_audio(chemin, sr=sr, max_s=900)
    n, h = 2048, int(pas * sr)
    seuil = max(1e-4, float(np.percentile(np.abs(x), 95)) * 0.08) if x.size else 1.0
    out = []
    lo, hi = sr // 800, sr // 70
    fen = np.hanning(n)
    for i in range(0, max(0, x.size - n), h):
        w = x[i:i + n] * fen
        rms = float(np.sqrt(np.mean(w * w)))
        if rms < seuil:
            out.append((i / sr, 0.0, 0.0, rms))
            continue
        f = np.fft.rfft(w, 2 * n)
        ac = np.fft.irfft(f * np.conj(f))[:n]
        ac = ac / max(ac[0], 1e-12)
        k = lo + int(np.argmax(ac[lo:hi]))
        out.append((i / sr, sr / k, float(max(0.0, ac[k])), rms))
    return out


def _seuil_grave_aigu(hs):
    """La hauteur qui sépare les deux voix : deux groupes trouvés dans les hauteurs nettes (en échelle de demi-tons)."""
    import numpy as np
    f = np.array([np.log2(h) for _t, h, c, _r in hs if h > 0 and c > 0.55])
    if f.size < 20:
        return 180.0
    a, b = np.percentile(f, 20), np.percentile(f, 80)
    for _k in range(20):
        g = np.abs(f - a) < np.abs(f - b)
        if g.all() or not g.any():
            break
        a, b = f[g].mean(), f[~g].mean()
    if abs(b - a) < 0.25:                             # moins de 3 demi-tons d'écart : une seule voix, on coupe au milieu
        return 180.0
    return float(2 ** ((a + b) / 2))


def _hauteurs_du_clip(clip):
    an = clip.get("analyse") or {}
    if an.get("_hauteurs") is None:
        ch = an.get("voix")
        hs = hauteurs(ch) if ch and os.path.exists(ch) else []
        an["_hauteurs"] = hs
        an["_seuil_voix"] = _seuil_grave_aigu(hs)
    return an["_hauteurs"]


def part_chantee(clip, debut, fin):
    """1.4.141 (Philippe, 14/12 23h42 : « positionnement du personnage alors que rien n'est chanté ») : la part du plan où
    l'on entend vraiment chanter (0 à 1), mesurée sur la voix isolée ; None si la voix n'a pas été isolée."""
    hs = _hauteurs_du_clip(clip)
    if not hs:
        return None
    zone = [x for x in hs if debut <= x[0] < fin]
    if not zone:
        return 0.0
    return round(sum(1 for x in zone if x[1] > 0) / len(zone), 2)


CHANTE_MINI = 0.6                     # un plan face caméra qui chante : on chante au moins 60 % du plan


def qui_chante(clip, debut, fin):
    """« chant », « chant2 », « les_deux » ou « » (personne) entre debut et fin, deviné d'après la voix isolée."""
    an = clip.get("analyse") or {}
    hs = _hauteurs_du_clip(clip)
    seuil = an.get("_seuil_voix") or 180.0
    zone = [x for x in hs if debut <= x[0] < fin and x[1] > 0]
    if len(zone) < 3:
        return ""
    nets = [x for x in zone if x[2] > 0.55]
    flou = 1 - len(nets) / len(zone)
    aigus = sum(1 for x in nets if x[1] >= seuil)
    graves = len(nets) - aigus
    haut = voix_aigue(clip)
    bas = "chant" if haut == "chant2" else "chant2"
    if flou > 0.45 or (nets and min(aigus, graves) / len(nets) > 0.3):
        return "les_deux"
    return haut if aigus > graves else bas


def regler_voix(clip, i, voix):
    """Le chanteur d'un plan, deviné ou choisi : un seul (lèvres refaites sur lui), les deux (plan large, sans lèvres), ou
    personne face caméra."""
    pl = clip["plans"][i]
    reste = [r for r in pl.get("qui") or [] if r not in CHANTEURS]
    pl["voix"] = voix
    if voix == "les_deux":
        pl.update(qui=sorted(reste + list(CHANTEURS)), chant=False, action=_("Les deux chanteurs ensemble, plan large"),
                  action_en="wide shot of both lead singers singing together on stage, their faces small in the frame",
                  consigne="")
    elif voix in CHANTEURS:
        pl.update(qui=sorted(reste + [voix]), chant=bool((clip.get("analyse") or {}).get("chante")), consigne="")
        if pl.get("action") == _("Les deux chanteurs ensemble, plan large"):
            pl.update(action=PLAN_CHANT[0], action_en=PLAN_CHANT[1])
    else:
        pl.update(qui=reste or pl.get("qui") or [], chant=False)
    return pl


def decouper(clip):
    """Plans calés sur les mesures, idées tirées de la partie et du groupe ; un refrain qui revient reprend les plans du
    premier (« reprend »), si « reutiliser »."""
    an = clip["analyse"]
    mes = an["mesures"]
    roles = {m["role"] for m in clip["groupe"]}
    plans, premiers = [], {}
    candidats = [0]
    for s in an["sections"]:
        bornes = [t for t in mes if s["debut"] - 1e-3 <= t <= s["fin"] + 1e-3]
        if len(bornes) < 2:
            bornes = [s["debut"], s["fin"]]
        mesure_s = (bornes[-1] - bornes[0]) / max(1, len(bornes) - 1)
        n = longueur_plan(s["type"], mesure_s)
        coupes = bornes[::n]
        if coupes[-1] < bornes[-1]:
            if bornes[-1] - coupes[-1] < n * mesure_s / 2 and len(coupes) > 1 and bornes[-1] - coupes[-2] <= 10.5:
                coupes[-1] = bornes[-1]
            else:
                coupes.append(bornes[-1])
        idees = [i for i in _idees(s["type"], clip["lieu"])
                 if not i[2] or "*" in i[2] or set(i[2]) <= roles] or _idees("couplet", "*")[-1:]
        if not an.get("chante"):
            idees = [i for i in idees if not i[4]] or idees
        deja = premiers.get(s["groupe"]) if clip.get("reutiliser", True) else None
        sans_chant = [i for i in idees if not i[4]] or [i for i in _idees("couplet", "*") if not i[4]]
        chante_ici = an.get("chante") and "chant" in roles and s["type"] not in ("intro", "fin", "solo")
        for k, (a, b) in enumerate(zip(coupes[:-1], coupes[1:])):
            # 1.3.12 : on ne voit chanter qu'un plan sur quatre environ (lèvres synchronisées) ; ailleurs, personne ne chante
            # face caméra, et les instruments restent en partie cachés (le rythme vient des coupes)
            # 1.4.141 : seulement là où l'on chante vraiment (mesuré sur la voix isolée), plus « d'après la partie »
            part = part_chantee(clip, a, b) if chante_ici else 0.0
            vrai = chante_ici and (part is None or part >= CHANTE_MINI)
            if vrai:
                candidats[0] += 1
            fr, en, qui, cam, chant = PLAN_CHANT if vrai and candidats[0] % UN_SUR == 1 else sans_chant[k % len(sans_chant)]
            pl = {"debut": round(a, 3), "fin": round(b, 3), "partie": s["type"], "groupe": s["groupe"], "energie": s["energie"],
                  "action": fr, "action_en": en, "qui": sorted(roles) if "*" in qui else list(qui), "camera": cam,
                  "chant": bool(chant and an.get("chante")), "reprend": None, "consigne": "", "image": "", "fichier": "", "levres": "",
                  "chante_part": part}
            if deja and not pl["chant"]:
                src = deja[(k + 1) % len(deja)]                 # même plans, autre ordre
                from . import clip_son                          # 1.4.205 : seulement un plan dont on entend encore le musicien
                src = next((x for x in deja[(k + 1) % len(deja):] + deja if clip_son.convient(clip, plans[x], pl, plans)), src)
                # 1.3.12 : jamais un plan qui chante : ses lèvres suivent une autre phrase de la chanson
                if plans[src]["fin"] - plans[src]["debut"] >= b - a - 0.05 and not plans[src].get("chant") \
                        and clip_son.convient(clip, plans[src], pl, plans):
                    pl.update(reprend=src, action=plans[src]["action"], action_en=plans[src]["action_en"], qui=plans[src]["qui"],
                              camera=plans[src]["camera"], chant=False)
            if pl["reprend"] is None:                 # 1.4.205 : on montre qui l'on entend
                from . import clip_son
                clip_son.accorder(clip, pl, plans)
            plans.append(pl)
        if s["groupe"] not in premiers:
            premiers[s["groupe"]] = [i for i, p in enumerate(plans) if p["groupe"] == s["groupe"] and p["reprend"] is None]
    if est_duo(clip) and an.get("chante"):           # 1.4.140 : duo : qui chante dans chaque plan où l'on chante
        tmp = dict(clip, plans=plans)
        for i, pl in enumerate(plans):
            if pl["reprend"] is None and pl.get("chant"):
                regler_voix(tmp, i, qui_chante(clip, pl["debut"], pl["fin"]) or "chant")
    return plans


# ------------------------------------------------------------------ consignes et prix
def _en(texte, traduire=True):
    from .sequence_ia import _anglais
    return _anglais(texte, traduire)


def rendu_en(clip, traduire=True):
    if clip["lieu"] == "concert":
        base = "live concert music video, professional stage lighting, haze, cinematic, shallow depth of field"
    else:
        base = f"cinematic music video shot on location: {_en(clip.get('lieu_texte', ''), traduire)}, film grain"
    if clip.get("anime"):
        base = "2D animated cartoon music video, cel-shaded, vibrant colors, " + base.replace("film grain", "").strip(", ")
    return base


def fiche_membre(m, traduire=True):
    return f"{m.get('joue_en') or ROLES_EN.get(m['role'], m['role'])}: {_en(m.get('description', ''), traduire)}"


def consigne(clip, i, traduire=True, muse=False):
    """Consigne anglaise du plan i (celle écrite à la main dans le tableau passe avant). muse (1.4.159, Philippe, 19/12 :
    « éviter la négation ») : les mêmes demandes dites par l'affirmative, et « film scene » pour que Muse n'ajoute pas sa
    musique."""
    pl = clip["plans"][i]
    if pl.get("consigne"):
        return pl["consigne"]
    if muse:
        return consigne_muse(clip, i, traduire)
    humeur = "calm, intimate" if pl["energie"] < 0.35 else "explosive, high energy" if pl["energie"] > 0.7 else "building energy"
    qui = [m for m in clip["groupe"] if m["role"] in pl["qui"]]
    morceaux = [rendu_en(clip, traduire), pl.get("action_en") or _en(pl["action"], traduire), pl.get("camera", ""), humeur]
    if qui:
        morceaux.append("Band members in this shot: " + "; ".join(fiche_membre(m, traduire) for m in qui))
    if pl.get("chant"):                              # 1.3.12 : un visage net, une bouche visible, pour caler les lèvres
        morceaux.append("one continuous take, the singer's face stays large, frontal, sharp and unobstructed by the microphone")
    else:                                            # 1.3.12 : ce que les IA ne savent pas mettre en rythme reste caché
        # 1.4.161 (Philippe : sans négation) : on décrit ce qu'on veut voir, des musiciens de profil, en contre-jour
        morceaux.append("the musicians play seen from the side, from behind or in silhouette; instruments half in backlight, "
                        "haze and silhouettes; medium and wide framing. No singing")
    morceaux.append("fictional musicians, plain unbranded instruments and clothes, clean picture")
    return ". ".join(x for x in morceaux if x)


def consigne_muse(clip, i, traduire=True):
    pl = clip["plans"][i]
    humeur = "calm, intimate" if pl["energie"] < 0.35 else "explosive, high energy" if pl["energie"] > 0.7 else "building energy"
    qui = [m for m in clip["groupe"] if m["role"] in pl["qui"]]
    lignes = ["A film scene from a music video, " + rendu_en(clip, traduire) + "."]
    if qui:
        lignes.append("Band members in this shot: " + "; ".join(fiche_membre(m, traduire) for m in qui) + ".")
    lignes.append("Action: " + (pl.get("action_en") or _en(pl["action"], traduire)).rstrip(".") + f", {humeur}.")
    if pl.get("camera"):
        lignes.append("Camera: " + pl["camera"].rstrip(".") + ".")
    if pl.get("chant"):
        lignes.append("One continuous take; the singer's face stays large, frontal and sharp, the microphone below the mouth.")
    else:
        lignes.append("The musicians play, seen from the side or in silhouette, hands and instruments in soft backlight and "
                      "haze. No singing, no speech.")
    # 1.4.165 (Philippe, 20/12 : « tu laisses ce que tu avais fait mais tu simplifies ») : la fidélité aux images est déjà
    # dite avec les images nommées ; il reste la règle des musiciens inventés
    lignes.append("Fictional musicians.")
    return "\n".join(lignes)


def moteur_plan(clip, i, params):
    """1.4.159 (Philippe, 19/12 : « Muse pour les gros plans, un autre moteur pour les plans larges chargés, par exemple la
    scène de groupe de la musique ») : avec Muse comme moteur du clip, un plan sans chant où 3 musiciens ou plus jouent part
    chez Grok Référence (si la clef xAI est là) ; le reste chez Muse."""
    from . import generateurs_video as GV, registre_ia as REG
    m = clip.get("moteur") or ""
    if not (GV.modele(m, params) or {}).get("muse"):
        return m
    pl = clip["plans"][i]
    if chant_par_muse(clip, i, params) or len(pl.get("qui") or []) < 3:
        return m
    large = clip.get("moteur_large") or REG.modele("video_reference_grok", params)
    return large if large and GV.modele(large, params) and GV.clef(params, GV.modele(large, params)["fournisseur"]) else m


def a_fabriquer(clip):
    return [i for i, p in enumerate(clip["plans"]) if p.get("reprend") is None and not (p.get("fichier") and os.path.exists(p["fichier"]))]


def prix_detail(clip, params, avec_images=True):
    """(vidéo, lèvres, images, total) en $ pour les plans encore à fabriquer."""
    from . import generateurs_video as GV, levres as LV
    from .recettes_ia import PRIX_GEMINI
    v = l = im = 0.0
    for i in a_fabriquer(clip):
        p = clip["plans"][i]
        m = GV.modele(moteur_plan(clip, i, params), params)
        d = int(math.ceil(p["fin"] - p["debut"]))
        if m and m.get("seedance26") and p["fin"] - p["debut"] <= 30.0:                 # 1.4.205 : la chanson guide aussi les lèvres
            from . import clip_son
            v += GV.prix(m, clip_son.duree_payee(p))
            continue_levres = False
        elif m and m.get("muse") and chant_par_muse(clip, i, params):    # 1.4.158 : Muse chante, pas de lèvres après
            v += prix_muse(clip, i, params)
            continue_levres = False
        else:
            v += GV.prix(m, d) if m else 0.0
            continue_levres = True
        if continue_levres and p.get("chant") and ou_levres(params, p) == "cloud":      # 1.3.12 : sur ce poste, c'est gratuit
            l += LV.prix(moteur_levres(clip), d)
        if avec_images:
            im += PRIX_GEMINI["image"]
    if avec_images:
        im += PRIX_GEMINI["image"] * sum(1 for g in clip["groupe"] if not (g.get("image") and os.path.exists(g["image"])))
    return round(v, 2), round(l, 2), round(im, 2), round(v + l + im, 2)


# ------------------------------------------------------------------ fabrication
def dossier(clip):
    from .fabrique import dossier_plans
    d = clip.get("dossier")
    if not d:
        d = os.path.join(dossier_plans(), "Clip " + time.strftime("%Y-%m-%d %Hh%M"))
        clip["dossier"] = d
    os.makedirs(d, exist_ok=True)
    return d


def enregistrer(clip):
    with open(os.path.join(dossier(clip), "clip.json"), "w", encoding="utf-8") as f:
        json.dump(clip, f, ensure_ascii=False, indent=1)


def portrait(clip, k, params):
    """Image de référence d'un musicien (Gemini) : le même visage dans tous les plans."""
    from . import ia
    m = clip["groupe"][k]
    png = ia.generer_image(params, "Reference portrait of a fictional musician for a music video, full body and clear face, "
                                   f"plain studio background. {fiche_membre(m)}. Style: {rendu_en(clip)}. Clean picture, plain unbranded clothes.")
    ch = os.path.join(dossier(clip), f"membre{k + 1}_{m['role']}.png")
    with open(ch, "wb") as f:
        f.write(png)
    m["image"] = ch
    return ch


def image_depart(clip, i, params):
    from . import ia
    pl = clip["plans"][i]
    refs = [m["image"] for m in clip["groupe"] if m["role"] in pl["qui"] and m.get("image") and os.path.exists(m["image"])][:3]
    texte = consigne(clip, i)
    png = (ia.generer_image_refs(params, "First frame of this music video shot, one still image. Keep the people's appearance from "
                                         "the reference images. " + texte, refs) if refs else
           ia.generer_image(params, "First frame of this music video shot, one still image. " + texte))
    ch = os.path.join(dossier(clip), f"plan{i + 1:02d}_depart.png")
    with open(ch, "wb") as f:
        f.write(png)
    pl["image"] = ch
    return ch


def _extrait(src, debut, duree, sortie, video=True):
    from . import moteur
    args = ["-y", "-v", "error", "-ss", f"{debut:.3f}", "-t", f"{duree:.3f}", "-i", src]
    args += (["-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p"] if video else ["-vn", "-ac", "2", "-ar", "48000"])
    moteur.lancer(args + [sortie])
    return sortie


def fabriquer_plan(clip, i, params, avec_images=True, progression=None, arret=lambda: False):
    """Plan i : image de départ (avec les visages du groupe), vidéo par le cloud, puis lèvres calées sur la voix si le plan
    chante. Renvoie le fichier final."""
    from . import generateurs_video as GV, levres as LV, moteur
    pl = clip["plans"][i]
    av = lambda f, t: progression and progression(f, t)
    d = pl["fin"] - pl["debut"]
    if avec_images and not (pl.get("image") and os.path.exists(pl["image"])):
        av(0.02, _("Image de départ du plan {n}", n=i + 1))
        image_depart(clip, i, params)
    sortie = os.path.join(dossier(clip), f"plan{i + 1:02d}_{int(time.time())}.mp4")
    from . import clip_son
    if clip_son.moteur(clip, params) and clip_son.possible(pl):
        clip_son.fabriquer(clip, i, params, sortie, None, lambda f, t="": av(0.1 + 0.85 * f, t or _("Plan {n} : vidéo", n=i + 1)), arret)
        pl.update(fichier=sortie, video_brute=sortie, moteur_utilise=clip["moteur"])
        pl.pop("levres", None)
        av(1.0, _("Plan {n} prêt", n=i + 1))
        enregistrer(clip)
        return sortie
    if (GV.modele(clip.get("moteur") or "", params) or {}).get("muse") and chant_par_muse(clip, i, params):
        # 1.4.158 (Philippe, 19/12 : « quand gros plan sur chanteur, on envoie la voix de la chanson ») : Muse fait chanter
        # le chanteur sur la voix isolée de la chanson ; pas de lèvres refaites après
        plan_muse(clip, i, params, sortie, lambda f, t="": av(0.1 + 0.85 * f, t or _("Plan {n} : vidéo", n=i + 1)), arret)
        pl.update(fichier=sortie, video_brute=sortie, muse_chant=True)
        pl.pop("levres", None)
        av(1.0, _("Plan {n} prêt", n=i + 1))
        enregistrer(clip)
        return sortie
    mv = moteur_plan(clip, i, params)
    pl["moteur_utilise"] = mv
    GV.generer(params, mv, consigne(clip, i, muse=bool((GV.modele(mv, params) or {}).get("muse"))), sortie, int(math.ceil(d)),
               clip.get("format", "16:9"),
               pl.get("image") if avec_images else None, lambda f: av(0.1 + 0.7 * f, _("Plan {n} : vidéo", n=i + 1)), arret)
    pl["fichier"] = sortie
    ou = ou_levres(params, pl)
    part = part_chantee(clip, pl["debut"], pl["fin"])
    if pl.get("chant") and ou and part is not None and part < 0.3:      # 1.4.141 : pas de lèvres sur un passage muet
        av(0.82, _("Plan {n} : on ne chante presque pas ici, lèvres non refaites", n=i + 1))
        ou = ""
    if pl.get("chant") and ou:
        av(0.82, _("Plan {n} : lèvres sur la voix ({o})", n=i + 1, o=_("sur ce poste") if ou == "local"
                                                                 else LV.moteur_ia(moteur_levres(clip))["nom"]))
        dv = float((moteur.sonder(sortie) or {}).get("duree") or d)
        video = _extrait(sortie, 0.0, min(d, dv), os.path.join(dossier(clip), f"plan{i + 1:02d}_court.mp4"))
        son = _extrait(clip["analyse"].get("voix") or clip["chemin"], pl["debut"], min(d, dv),
                       os.path.join(dossier(clip), f"plan{i + 1:02d}_voix.wav"), video=False)
        lv = os.path.join(dossier(clip), f"plan{i + 1:02d}_levres_{int(time.time())}.mp4")
        pl["video_brute"] = sortie                       # 1.3.12 : pour refaire les lèvres sans repayer la vidéo
        if ou == "local":
            LV.fabriquer_local(params, son, video, lv, progression=lambda f, t="": av(0.82 + 0.16 * f, t), arret=arret)
        else:
            LV.fabriquer(params, moteur_levres(clip), son, lv, video=video, arret=arret)
        pl["levres"] = lv
        pl["fichier"] = lv
    av(1.0, _("Plan {n} prêt", n=i + 1))
    enregistrer(clip)
    return pl["fichier"]


MUSE_MAX_S = 30.0


def chant_par_muse(clip, i, params):
    """1.4.158 : le plan i peut-il chanter par Muse Video 2 ? Un plan « Chant », où l'on chante vraiment (30 % au moins),
    30 s au plus, la voix isolée de la chanson et une clef fal.ai."""
    pl = clip["plans"][i]
    an = clip.get("analyse") or {}
    if not (pl.get("chant") and params.get("clef_fal") and an.get("voix") and os.path.exists(an["voix"])):
        return False
    if pl["fin"] - pl["debut"] > MUSE_MAX_S:
        return False
    part = part_chantee(clip, pl["debut"], pl["fin"])
    return part is None or part >= 0.3


def nom_chanteur(clip, pl):
    m = next((m for m in clip["groupe"] if m["role"] in CHANTEURS and m["role"] in (pl.get("qui") or [])
              and (pl.get("voix") in (None, "", m["role"]) or pl.get("voix") not in CHANTEURS)), None)
    return (m or {}).get("nom") or "the lead singer", m


def plan_muse(clip, i, params, sortie, progression=None, arret=lambda: False):
    """Le plan i par Muse Video 2 : la voix isolée de la chanson (ce passage) envoyée à mimer, les portraits du groupe en
    référence, l'image de départ si elle existe ; on ne garde que les images (le son du clip reste la chanson)."""
    from . import generateurs_video as GV, moteur
    pl = clip["plans"][i]
    d = pl["fin"] - pl["debut"]
    dos = dossier(clip)
    voix = _extrait(clip["analyse"]["voix"], pl["debut"], d, os.path.join(dos, f"plan{i + 1:02d}_voix_muse.wav"), video=False)
    if d < 4.0:                                       # Muse : 4 s au moins ; la fin est tenue en silence, puis coupée
        plein = os.path.join(dos, f"plan{i + 1:02d}_voix_muse_4s.wav")
        moteur.lancer(["-y", "-v", "error", "-i", voix, "-af", "apad=whole_dur=4.05", "-t", "4.05", plein])
        voix = plein
    nom, _m = nom_chanteur(clip, pl)
    refs = [(m.get("nom") or ROLES_EN.get(m["role"], m["role"]), [m["image"]]) for m in clip["groupe"]
            if m["role"] in (pl.get("qui") or []) and m.get("image") and os.path.exists(m["image"])]
    from . import registre_ia as REG
    ident = REG.modele("video_reference_muse", params)
    brut = sortie[:-4] + "_muse_brut.mp4"
    GV.generer(params, ident, consigne(clip, i, muse=True), brut, max(4, int(math.ceil(d))), clip.get("format", "16:9"),
               pl.get("image") if pl.get("image") and os.path.exists(pl["image"]) else None, progression, arret,
               references=refs, voix=[(nom, voix, "chanter")])
    moteur.lancer(["-y", "-v", "error", "-i", brut, "-t", f"{d:.3f}", "-an", "-c:v", "libx264", "-preset", "veryfast",
                   "-crf", "18", "-pix_fmt", "yuv420p", sortie])
    return sortie


def prix_muse(clip, i, params):
    from . import generateurs_video as GV, registre_ia as REG
    pl = clip["plans"][i]
    return GV.prix(GV.modele(REG.modele("video_reference_muse", params), params), max(4, int(math.ceil(pl["fin"] - pl["debut"]))))


def comparer_muse(clip, i, params, progression=None, arret=lambda: False, seedance=False):
    """1.4.158 : le plan i fait chanter par Muse (voix de la chanson mimée), à côté de la version actuelle (lèvres refaites
    après), avec la chanson : à gauche l'actuelle, à droite Muse. Le plan ne change pas : `garder_muse` le fait."""
    from . import moteur
    pl = clip["plans"][i]
    actuel = pl.get("levres") if pl.get("levres") and os.path.exists(pl["levres"]) else pl.get("fichier")
    if not (actuel and os.path.exists(actuel)):
        raise ValueError(_("La vidéo de ce plan n'est plus là : fabriquez-le d'abord."))
    from . import clip_son
    if not seedance and not chant_par_muse(clip, i, params):
        raise ValueError(_("Muse fait chanter un plan « Chant » de 30 s au plus où l'on chante, avec la voix séparée de la "
                           "chanson et une clef fal.ai."))
    av = lambda f, t="": progression and progression(f, t)
    dos = dossier(clip)
    nom = "Seedance" if seedance else "Muse"
    muse = os.path.join(dos, f"plan{i + 1:02d}_essai_{nom.lower()}_{int(time.time())}.mp4")
    av(0.02, _("Plan {n} : {m} suit la chanson…", n=i + 1, m=nom))
    if seedance:
        clip_son.fabriquer(clip, i, params, muse, clip_son.modele_essai(params)["id"], lambda f, t="": av(0.02 + 0.88 * f, t), arret)
    else:
        plan_muse(clip, i, params, muse, lambda f, t="": av(0.02 + 0.88 * f, t), arret)
    av(0.92, _("Côte à côte : l'actuel à gauche, {m} à droite", m=nom))
    d = pl["fin"] - pl["debut"]
    cote = os.path.join(dos, f"plan{i + 1:02d}_comparaison_muse_{int(time.time())}.mp4")
    chanson = clip.get("chemin") if clip.get("chemin") and os.path.exists(clip["chemin"]) else clip["analyse"]["voix"]
    moteur.lancer(["-y", "-v", "error", "-t", f"{d:.3f}", "-i", actuel, "-t", f"{d:.3f}", "-i", muse,
                   "-ss", f"{pl['debut']:.3f}", "-t", f"{d:.3f}", "-i", chanson,
                   "-filter_complex", "[0:v]fps=24,scale=-2:540,setsar=1[a];[1:v]fps=24,scale=-2:540,setsar=1[b];"
                                      "[a][b]hstack=inputs=2:shortest=1[v]",
                   "-map", "[v]", "-map", "2:a:0", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-b:a", "192k", "-shortest", cote])
    pl["essai_muse"] = {"fichier": muse, "comparaison": cote, "moteur": nom}
    enregistrer(clip)
    av(1.0, _("Comparaison prête"))
    return muse, cote


def garder_muse(clip, i):
    """La version Muse devient le plan ; l'actuelle reste dans les prises des lèvres."""
    pl = clip["plans"][i]
    f = (pl.get("essai_muse") or {}).get("fichier")
    if not (f and os.path.exists(f)):
        raise ValueError(_("Cette version n'est plus là."))
    actuel = pl.get("levres") if pl.get("levres") and os.path.exists(pl["levres"]) else pl.get("fichier")
    pl["prises_levres"] = [x for x in (pl.get("prises_levres") or []) if os.path.exists(x)] + \
        ([actuel] if actuel and os.path.exists(actuel) and actuel != f else [])
    pl.pop("levres", None)
    pl.update(fichier=f, video_brute=f, muse_chant=True)
    enregistrer(clip)
    return f


def moteur_levres(clip):
    """1.4.142 : le moteur des lèvres par le cloud choisi pour ce clip (LatentSync par défaut, le moins cher)."""
    from . import levres as LV
    m = (clip or {}).get("levres_moteur") or "latentsync"
    return m if m in LV.CLOUD_VIDEO else "latentsync"


def ou_levres(params, pl=None):
    """1.3.12 (choix de Philippe, 27/11) : les lèvres se calculent sur ce poste d'abord (gratuit, prises illimitées), dans le
    cloud si ce poste n'est pas prêt ou si on l'a demandé pour ce plan. Renvoie "local", "cloud" ou ""."""
    from . import levres as LV
    if (pl or {}).get("levres_cloud") and LV.clef(params):
        return "cloud"
    if not LV.local_manque():
        return "local"
    return "cloud" if LV.clef(params) else ""


def refaire_levres(clip, i, params, cloud=False, progression=None, arret=lambda: False):
    """1.3.12 : refait seulement les lèvres d'un plan qui chante (la vidéo payée est gardée) ; cloud=True : par fal.ai."""
    from . import levres as LV, moteur
    pl = clip["plans"][i]
    brute = pl.get("video_brute") or pl.get("fichier")
    if not brute or not os.path.exists(brute):
        raise ValueError(_("La vidéo de ce plan n'est plus là : fabriquez-le d'abord."))
    av = lambda f, t: progression and progression(f, t)
    ou = "cloud" if cloud else ou_levres(params, pl)
    if not ou:
        raise ValueError(_("Ni les lèvres sur ce poste ni une clef fal.ai : Préférences › IA locale, ou « Mes clefs IA »."))
    d = pl["fin"] - pl["debut"]
    dv = float((moteur.sonder(brute) or {}).get("duree") or d)
    video = _extrait(brute, 0.0, min(d, dv), os.path.join(dossier(clip), f"plan{i + 1:02d}_court.mp4"))
    son = _extrait(clip["analyse"].get("voix") or clip["chemin"], pl["debut"], min(d, dv),
                   os.path.join(dossier(clip), f"plan{i + 1:02d}_voix.wav"), video=False)
    lv = os.path.join(dossier(clip), f"plan{i + 1:02d}_levres_{int(time.time())}.mp4")
    av(0.05, _("Plan {n} : lèvres sur la voix ({o})", n=i + 1, o=_("sur ce poste") if ou == "local"
                                                                 else LV.moteur_ia(moteur_levres(clip))["nom"]))
    if ou == "local":
        LV.fabriquer_local(params, son, video, lv, progression=lambda f, t="": av(0.05 + 0.93 * f, t), arret=arret)
    else:
        LV.fabriquer(params, moteur_levres(clip), son, lv, video=video, arret=arret)
    pl["video_brute"] = brute
    pl["prises_levres"] = [x for x in (pl.get("prises_levres") or []) if os.path.exists(x)] + \
        ([pl["levres"]] if pl.get("levres") and os.path.exists(pl["levres"]) else [])
    pl["levres"] = pl["fichier"] = lv
    av(1.0, _("Plan {n} prêt", n=i + 1))
    enregistrer(clip)
    return lv


COMPARER_S = 20.0           # 1.4.143 (Philippe, 15/12 : « comparer 20 s oui avec le cloud »)


def comparer_levres(clip, i, params, progression=None, arret=lambda: False, duree=COMPARER_S):
    """Les lèvres du cloud (moteur choisi pour le clip) sur les 20 premières secondes du plan i, à côté de celles de ce
    poste : renvoie (lèvres du cloud, vidéo côte à côte avec la chanson : à gauche ce poste, à droite le cloud). Le plan
    n'est pas changé : `garder_levres_cloud` le fait si la version du cloud est meilleure."""
    from . import levres as LV, moteur
    pl = clip["plans"][i]
    brute = pl.get("video_brute") or pl.get("fichier")
    if not brute or not os.path.exists(brute):
        raise ValueError(_("La vidéo de ce plan n'est plus là : fabriquez-le d'abord."))
    local = pl.get("levres") if pl.get("levres") and os.path.exists(pl["levres"]) else brute
    av = lambda f, t: progression and progression(f, t)
    dv = float((moteur.sonder(brute) or {}).get("duree") or 0) or (pl["fin"] - pl["debut"])
    d = min(float(duree), pl["fin"] - pl["debut"], dv)
    dos = dossier(clip)
    video = _extrait(brute, 0.0, d, os.path.join(dos, f"plan{i + 1:02d}_essai_video.mp4"))
    son = _extrait(clip["analyse"].get("voix") or clip["chemin"], pl["debut"], d,
                   os.path.join(dos, f"plan{i + 1:02d}_essai_voix.wav"), video=False)
    m = moteur_levres(clip)
    nuage = os.path.join(dos, f"plan{i + 1:02d}_essai_{m}_{int(time.time())}.mp4")
    av(0.05, _("Plan {n} : lèvres par {m} ({s} s)", n=i + 1, m=LV.moteur_ia(m)["nom"], s=int(round(d))))
    LV.fabriquer(params, m, son, nuage, video=video, arret=arret)
    av(0.9, _("Côte à côte : ce poste à gauche, le cloud à droite"))
    cote = os.path.join(dos, f"plan{i + 1:02d}_comparaison_{int(time.time())}.mp4")
    chanson = clip.get("chemin") if clip.get("chemin") and os.path.exists(clip["chemin"]) else son
    deb = pl["debut"] if chanson == clip.get("chemin") else 0.0
    moteur.lancer(["-y", "-v", "error", "-t", f"{d:.3f}", "-i", local, "-t", f"{d:.3f}", "-i", nuage,
                   "-ss", f"{deb:.3f}", "-t", f"{d:.3f}", "-i", chanson,
                   "-filter_complex", "[0:v]scale=-2:540,setsar=1[a];[1:v]scale=-2:540,setsar=1[b];[a][b]hstack=inputs=2[v]",
                   "-map", "[v]", "-map", "2:a:0", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-b:a", "192k", "-shortest", cote])
    pl["essai_cloud"] = {"fichier": nuage, "moteur": m, "duree": round(d, 2), "comparaison": cote}
    enregistrer(clip)
    av(1.0, _("Comparaison prête"))
    return nuage, cote


def garder_levres_cloud(clip, i, params, progression=None, arret=lambda: False):
    """La version du cloud gagne : si l'essai couvrait tout le plan, il devient ses lèvres (rien à repayer) ; sinon le plan
    entier est refait avec ce moteur (payant, prix demandé avant par la fenêtre)."""
    pl = clip["plans"][i]
    e = pl.get("essai_cloud") or {}
    if e.get("fichier") and os.path.exists(e["fichier"]) and e.get("duree", 0) >= (pl["fin"] - pl["debut"]) - 0.25:
        pl["prises_levres"] = [x for x in (pl.get("prises_levres") or []) if os.path.exists(x)] + \
            ([pl["levres"]] if pl.get("levres") and os.path.exists(pl["levres"]) else [])
        pl["video_brute"] = pl.get("video_brute") or pl.get("fichier")
        pl["levres"] = pl["fichier"] = e["fichier"]
        enregistrer(clip)
        return e["fichier"]
    return refaire_levres(clip, i, params, True, progression, arret)


# ------------------------------------------------------------------ 1.4.124 : plan par plan, avec les raccords
# Philippe (01/12 : « la fabrication à partir de la musique a le même problème que l'assistant vidéo … générer les plans un
# par un en prévoyant les raccords » ; 13/12 21h34 : arrêt après chaque plan, raccords « selon le cas »). Comme la Directrice :
# on fabrique un plan, on le regarde, on le garde (ou une autre prise), puis le suivant. Le plan qui continue la même action
# part de la dernière image du plan gardé juste avant (gratuit) ; sinon une image de départ composée avec les visages du
# groupe (Gemini, environ 0,04 $), regardée avant de payer la vidéo.
def prochain(clip):
    """Le prochain plan à fabriquer dans l'ordre du clip (les plans repris d'un refrain ne se fabriquent pas), ou None."""
    for i, p in enumerate(clip["plans"]):
        if p.get("reprend") is None and not p.get("garde"):
            return i
    return None


def continue_de(clip, i):
    """L'indice du plan dont le plan i continue l'action (même partie de la chanson, mêmes musiciens, plan juste avant,
    gardé, sans chant à caler), ou None : il lui faut alors une image de départ composée."""
    pl = clip["plans"][i]
    j = i - 1
    while j >= 0 and clip["plans"][j].get("reprend") is not None:
        j -= 1
    if j < 0 or pl.get("chant"):
        return None
    av = clip["plans"][j]
    if not (av.get("garde") and av.get("fichier") and os.path.exists(av["fichier"])):
        return None
    if av["groupe"] != pl["groupe"] or sorted(av.get("qui") or []) != sorted(pl.get("qui") or []):
        return None
    return j


def preparer_depart(clip, i, params, nouvelle=False):
    """L'image de départ du plan i : la dernière image du plan qu'il continue (gratuit), ou une image composée (payante).
    Renvoie (chemin, "raccord" | "composee")."""
    from . import moteur
    pl = clip["plans"][i]
    j = None if nouvelle else continue_de(clip, i)
    if j is not None:
        src = clip["plans"][j].get("video_brute") or clip["plans"][j]["fichier"]
        ch = os.path.join(dossier(clip), f"plan{i + 1:02d}_depart_raccord.png")
        moteur.lancer(["-y", "-v", "error", "-sseof", "-0.15", "-i", src, "-frames:v", "1", "-q:v", "2", ch])
        pl["image"], pl["depart"] = ch, "raccord"
        enregistrer(clip)
        return ch, "raccord"
    image_depart(clip, i, params)
    pl["depart"] = "composee"
    enregistrer(clip)
    return pl["image"], "composee"


def garder(clip, i):
    clip["plans"][i]["garde"] = True
    enregistrer(clip)


def autre_prise(clip, i):
    """Le plan raté est mis de côté (fichier gardé dans « prises »), l'image de départ reste : on refait la vidéo."""
    pl = clip["plans"][i]
    for k in ("fichier", "levres", "video_brute"):
        if pl.get(k):
            pl.setdefault("prises", []).append(pl[k])
            pl[k] = ""
    pl["garde"] = False
    enregistrer(clip)


def prix_plan(clip, i, params):
    """Prix de la vidéo (et des lèvres par le cloud) du plan i."""
    from . import generateurs_video as GV, levres as LV
    p = clip["plans"][i]
    m = GV.modele(moteur_plan(clip, i, params), params)
    d = int(math.ceil(p["fin"] - p["debut"]))
    v = GV.prix(m, d) if m else 0.0
    if (m or {}).get("seedance26") and p["fin"] - p["debut"] <= 30.0:
        from . import clip_son
        return round(GV.prix(m, clip_son.duree_payee(p)), 2)
    if (m or {}).get("muse") and chant_par_muse(clip, i, params):       # 1.4.158 : Muse chante, pas de lèvres après
        return round(prix_muse(clip, i, params), 2)
    if p.get("chant") and ou_levres(params, p) == "cloud":
        v += LV.prix(moteur_levres(clip), d)
    return round(v, 2)


def fichier_du_plan(clip, i):
    p = clip["plans"][i]
    if p.get("reprend") is not None:
        return clip["plans"][p["reprend"]].get("fichier")
    return p.get("fichier")


def apercu_avec_chanson(clip, i):
    """1.4.139 (Philippe, 14/12 23h18 : « quand tu fais écouter le morceau de la vidéo, mettre la musique jouée en même temps
    pour bien voir les lèvres ») : la vidéo du plan (avec ses lèvres refaites s'il y en a) sur le passage de la chanson qui lui
    revient. Copie à côté du clip, refaite seulement si le plan change ; None si le plan n'a pas encore de vidéo."""
    from . import moteur
    p = clip["plans"][i]
    src = clip["plans"][p["reprend"]] if p.get("reprend") is not None else p
    v = src.get("levres") if src.get("levres") and os.path.exists(src["levres"]) else src.get("fichier")
    chanson = clip.get("chemin")
    if not v or not os.path.exists(v):
        return None
    if not chanson or not os.path.exists(chanson):
        return v
    d = max(0.1, float(p["fin"]) - float(p["debut"]))
    sortie = os.path.join(dossier(clip), f"apercu_plan{i + 1:02d}_{int(os.path.getmtime(v))}_{int(p['debut'] * 1000)}.mp4")
    if not os.path.exists(sortie):
        moteur.lancer(["-y", "-v", "error", "-i", v, "-ss", f"{float(p['debut']):.3f}", "-t", f"{d:.3f}", "-i", chanson,
                       "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", sortie])
    return sortie


# ------------------------------------------------------------------ montage
def piste_libre(projet, debut, fin):
    """Piste vidéo sans rien entre debut et fin (la Vidéo 1 si elle est vide là ; sinon une piste au-dessus)."""
    from .projet import fin_clip
    for p in projet.pistes_video():
        if not any(c["debut"] < fin and fin_clip(c) > debut for c in projet.clips_piste(p)):
            return p
    return projet.ajouter_piste("video")


def preparer_pose(clip, taille, cadence=25, progression=None, arret=lambda: False):
    """1.3.12 (Philippe, 27/11 : la lecture saccadait et la barre rouge se bloquait une fois le clip posé) : chaque plan est
    remis au format du projet (même taille, même cadence, une image clef par seconde, durée exacte de sa mesure, vitesse 1)
    avant d'être posé : le lecteur n'a plus à changer de format ni de vitesse à chaque coupe."""
    from . import moteur
    L, H = taille
    a_faire = [(i, p) for i, p in enumerate(clip["plans"]) if fichier_du_plan(clip, i) and os.path.exists(fichier_du_plan(clip, i))]
    for k, (i, p) in enumerate(a_faire):
        if arret():
            raise InterruptedError
        src = fichier_du_plan(clip, i)
        besoin = p["fin"] - p["debut"]
        sortie = os.path.join(dossier(clip), f"plan{i + 1:02d}_pose_{L}x{H}_{int(besoin * 1000)}.mp4")
        if os.path.exists(sortie) and os.path.getmtime(sortie) >= os.path.getmtime(src):
            p["pose"] = sortie
            continue
        dispo = float((moteur.sonder(src) or {}).get("duree") or besoin)
        lent = max(1.0, besoin / max(0.1, dispo))          # plan un peu court : ralenti ici, une fois, pas à la lecture
        moteur.lancer(["-y", "-v", "error", "-i", src, "-an", "-vf",
                       f"scale={L}:{H}:force_original_aspect_ratio=increase,crop={L}:{H},setsar=1,"
                       f"setpts={lent:.4f}*(PTS-STARTPTS),fps={cadence},trim=duration={besoin:.3f},setpts=PTS-STARTPTS",
                       "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-g", str(int(cadence)), "-pix_fmt", "yuv420p",
                       "-movflags", "+faststart", sortie])
        p["pose"] = sortie
        progression and progression((k + 1) / len(a_faire), _("Plan {n} prêt à poser", n=i + 1))
    enregistrer(clip)
    return len(a_faire)


def monter(projet, clip, t0, fenetre=None):
    """Pose les plans fabriqués sous la chanson (le début de la chanson tombe à t0 sur la timeline), coupes sur les mesures,
    plans muets (la musique reste celle de la piste). fenetre : (de, à) dans la chanson, le passage réellement posé (un
    morceau rogné) ; les plans hors de ce passage sont laissés. Renvoie le nombre de plans posés."""
    from . import moteur
    a, b = fenetre or (0.0, 1e9)
    plans = [(i, p) for i, p in enumerate(clip["plans"]) if fichier_du_plan(clip, i) and os.path.exists(fichier_du_plan(clip, i))
             and p["debut"] >= a - 0.05 and p["fin"] <= b + 0.05]
    if not plans:
        return 0
    piste = piste_libre(projet, t0 + plans[0][1]["debut"], t0 + plans[-1][1]["fin"])
    medias, n = {}, 0
    for i, p in plans:
        f = fichier_du_plan(clip, i)
        if p.get("pose") and os.path.exists(p["pose"]) and os.path.getmtime(p["pose"]) >= os.path.getmtime(f):
            f = p["pose"]                                # 1.3.12 : au format du projet, durée exacte
        if f not in medias:
            m = projet.ajouter_media(f, moteur.sonder(f))
            m["nom"] = _("Clip : {a}", a=p["action"][:40])
            medias[f] = m
        m = medias[f]
        besoin = p["fin"] - p["debut"]
        dispo = float(m.get("duree") or besoin)
        v = 1.0 if dispo >= besoin - 0.05 else max(0.5, dispo / besoin)       # plan un peu court : légèrement ralenti
        c = projet.ajouter_clip(m["id"], piste, t0 + p["debut"], 0.0, min(dispo, besoin * v), v)
        c["muet"] = True
        c["clip_groupe"] = i
        n += 1
    return n


def exporter(clip, chanson, sortie, progression=None):
    """1.3.11 (Philippe, 27/11) : le clip enregistré à part, en un fichier vidéo avec la chanson : chaque plan à sa place
    (coupes sur les mesures), du noir là où un plan manque. Renvoie le chemin."""
    from . import moteur
    W, H = (720, 1280) if clip.get("format") == "9:16" else (1280, 720)
    plans = sorted(((p["debut"], p["fin"], fichier_du_plan(clip, i)) for i, p in enumerate(clip["plans"])), key=lambda x: x[0])
    morceaux, t = [], 0.0
    for a, b, f in plans:
        if a > t + 0.04:
            morceaux.append((a - t, None))
        if b > max(a, t):
            morceaux.append((b - max(a, t), f if f and os.path.exists(f) else None))
        t = max(t, b)
    if not morceaux:
        raise ValueError(_("Aucun plan à enregistrer."))
    args, chaines, k = [], [], 0
    for n, (d, f) in enumerate(morceaux):
        if f:
            dispo = float((moteur.sonder(f) or {}).get("duree") or d)
            lent = max(1.0, d / max(0.1, dispo))          # plan un peu court : ralenti pour tenir sa mesure
            args += ["-i", f]
            chaines.append(f"[{k}:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,"
                           f"setsar=1,setpts={lent:.4f}*(PTS-STARTPTS),fps=25,trim=duration={d:.3f},setpts=PTS-STARTPTS[v{n}];")
            k += 1
        else:
            chaines.append(f"color=c=black:s={W}x{H}:r=25:d={d:.3f},setsar=1[v{n}];")
    args += ["-i", chanson]
    filtre = "".join(chaines) + "".join(f"[v{n}]" for n in range(len(morceaux))) + f"concat=n={len(morceaux)}:v=1:a=0[out]"
    progression and progression(0.1)
    moteur.lancer(["-y"] + args + ["-filter_complex", filtre, "-map", "[out]", "-map", f"{k}:a:0", "-c:v", "libx264",
                   "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", sortie])
    progression and progression(1.0)
    return sortie


# ------------------------------------------------------------------ idées de plans par l'IA (sur clic)
CONSIGNE_IDEES = """Tu es réalisateur de clips musicaux. On te donne une chanson analysée (parties, énergie, paroles éventuelles),
le lieu, le rendu et les musiciens INVENTÉS du groupe, puis la liste des plans déjà calés sur les mesures.
Pour chaque plan, propose une idée de plan plus inspirée, qui suit l'ambiance de la partie et, s'il y en a, le sens des paroles
à ce moment. Règles : jamais un vrai groupe, une personnalité, un logo ou une marque ; préférer des plans où l'on ne juge pas
les doigts sur les instruments (larges, contre-jour, ralentis, visages, public, ambiance) ; garder « qui » parmi les rôles donnés.
Réponds en JSON seulement : {"plans": [{"i": numéro, "action": "idée en français, une phrase", "action_en": "the same idea in
English, one sentence, for a video generator", "qui": ["rôle", …]}]} avec un objet par plan donné."""


def lire_idees(clip, texte):
    """Applique la réponse de l'IA aux plans (bornée : numéros connus, rôles du groupe) ; renvoie le nombre de plans changés."""
    from .sequence_ia import _json
    d = _json(texte) or {}
    roles = {m["role"] for m in clip["groupe"]}
    n = 0
    for e in d.get("plans") or []:
        try:
            i = int(e.get("i"))
        except (TypeError, ValueError):
            continue
        if not 0 <= i < len(clip["plans"]) or clip["plans"][i].get("reprend") is not None:
            continue
        a, ae = str(e.get("action") or "").strip(), str(e.get("action_en") or "").strip()
        if not a:
            continue
        p = clip["plans"][i]
        p.update(action=a[:200], action_en=ae[:300], consigne="")
        q = [r for r in e.get("qui") or [] if r in roles]
        if isinstance(e.get("qui"), list):
            p["qui"] = q
            p["chant"] = p["chant"] and "chant" in q
        n += 1
    for i, p in enumerate(clip["plans"]):                       # les reprises suivent leur modèle
        if p.get("reprend") is not None:
            m = clip["plans"][p["reprend"]]
            p.update(action=m["action"], action_en=m["action_en"], qui=m["qui"])
    return n


def idees_ia(clip, params, niveau="cloud"):
    from .sequence_ia import _demander
    an = clip["analyse"]
    demande = json.dumps({
        "chanson": {"tempo": an.get("bpm"), "ambiance": an.get("resume"), "voix": an.get("voix_fr"),
                    "parties": [{"de": s["debut"], "a": s["fin"], "partie": s["type"], "energie": s["energie"]} for s in an["sections"]]},
        "paroles": (clip.get("paroles") or "")[:3000],
        "lieu": LIEUX[clip["lieu"]] + (" : " + clip.get("lieu_texte", "") if clip["lieu"] == "ailleurs" else ""),
        "rendu": "dessin animé" if clip.get("anime") else "réaliste",
        "groupe": [{"role": m["role"], "description": m["description"]} for m in clip["groupe"]],
        "plans": [{"i": i, "de": p["debut"], "a": p["fin"], "partie": p["partie"], "idee": p["action"], "qui": p["qui"]}
                  for i, p in enumerate(clip["plans"]) if p.get("reprend") is None]}, ensure_ascii=False)
    return lire_idees(clip, _demander(params, CONSIGNE_IDEES, demande, niveau, json_attendu=True, max_jetons=6000))
