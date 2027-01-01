"""Voix : voix off enregistrée au micro, voix de synthèse, doublage dans une autre langue (cahier des charges 10.9).

Toujours le local d'abord, l'IA en ligne seulement si l'utilisateur la choisit :
  - voix de synthèse : Piper, portable, dans le dossier de PhilCut (Préférences › IA locale) ; Gemini en option,
    avec le prix affiché avant ;
  - doublage : transcription locale (whisper.cpp), traduction par le modèle local s'il est là, sinon par Claude ou
    Gemini après confirmation, puis lecture par la voix choisie, chaque phrase calée sur son moment dans la vidéo.
Les retouches (voix harmonieuse, anti-souffle, radio…) sont des effets audio non destructifs posés sur le plan : on
peut les changer à tout moment, le fichier enregistré reste intact.
"""
import base64, json, os, re, tempfile, time, urllib.error, urllib.request, wave

from . import moteur
from .langue import _

TAUX = 24000                      # fréquence commune des morceaux de voix assemblés
VOIX_GEMINI = [("Kore", _("Femme, posée")), ("Aoede", _("Femme, légère")), ("Leda", _("Femme, jeune")),
               ("Charon", _("Homme, grave")), ("Puck", _("Homme, enjoué")), ("Orus", _("Homme, ferme"))]
LANGUES = [("fr", _("Français")), ("en", _("Anglais")), ("es", _("Espagnol")), ("de", _("Allemand")), ("it", _("Italien")),
           ("pt", _("Portugais")), ("nl", _("Néerlandais"))]
NOMS_LANGUES = {"fr": "French", "en": "English", "es": "Spanish", "de": "German", "it": "Italian", "pt": "Portuguese", "nl": "Dutch"}
# Gemini TTS (Flash) : 0,50 $ le million de jetons de texte, 10 $ le million de jetons audio (25 jetons par seconde)
PRIX_TTS = (0.5, 10.0)


class ErreurVoix(Exception):
    pass


def dossier(params=None):
    from .config import dossier_donnees
    d = (params or {}).get("voix_dossier") or os.path.join(dossier_donnees(), "voix")
    os.makedirs(d, exist_ok=True)
    return d


def nouveau_nom(params, prefixe="voix"):
    return os.path.join(dossier(params), f"{prefixe}_{time.strftime('%Y%m%d_%H%M%S')}.wav")


def duree_wav(chemin):
    with wave.open(chemin, "rb") as w:
        return w.getnframes() / float(w.getframerate() or 1)


def ecrire_wav(chemin, pcm, taux=TAUX):
    with wave.open(chemin, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taux)
        w.writeframes(pcm)
    return chemin


# ------------------------------------------------------------------ voix de synthèse
def voix_locales():
    """Voix Piper installées sur ce poste : [(clef, nom)]."""
    from . import packs_ia
    m = packs_ia.modeles()
    return [(c, (m.get(c) or {}).get("nom") or c) for c in packs_ia.installes("voix")]


def voix_locale_langue(langue):
    from . import packs_ia
    m = packs_ia.modeles()
    for c, _n in voix_locales():
        if (m.get(c) or {}).get("langue") == langue:
            return c
    return None


def lire(texte, sortie, params, moteur_voix="local", voix=None, vitesse=1.0, langue=None, convertir=True):
    """Lit le texte avec la voix choisie et écrit un WAV. moteur_voix : local (Piper) | gemini | ma_voix (`langue` : celle
    du texte ; `convertir` : passer par le modèle entraîné de la voix, s'il existe)."""
    texte = (texte or "").strip()
    if not texte:
        raise ErreurVoix(_("Aucun texte à lire."))
    if moteur_voix == "gemini":
        return lire_gemini(texte, sortie, params, voix or VOIX_GEMINI[0][0], vitesse)
    if moteur_voix == "ma_voix":                     # 1.3.13 : ma voix gardée (extrait), dite sur ce poste
        return lire_ma_voix(texte, sortie, params, voix, vitesse, langue=langue, convertir=convertir)
    from . import packs_ia
    try:
        return packs_ia.synthese(texte, sortie, cle=voix, params=params, vitesse=vitesse)
    except packs_ia.ErreurIA as e:
        raise ErreurVoix(str(e)) from e


# 1.4.248 (décision du 05/12, oubliée dans « Elle dit… » ; Philippe, 01/01 : « on avait pas un moteur IA pour la voix prévu ? ») : les deux
# moteurs de ce poste qui disent un texte avec une voix gardée, et le même choix partout (params["voix_suite_moteur"])
MOTEURS_CLONE = (("zonos", _("ZONOS3-Mini (plus naturel, 43 langues)")), ("chatterbox", _("Chatterbox (23 langues)")))


def manque_clone(moteur, params=None):
    """Ce qui manque pour ce moteur, "" s'il est prêt."""
    from . import voix_clone as VC, voix_zonos as VZ
    return (VZ if moteur == "zonos" else VC).manquant(params) or ""


def moteur_clone(params):
    """Le moteur choisi ; sans choix, ZONOS3 s'il est installé, sinon Chatterbox."""
    voulu = (params or {}).get("voix_suite_moteur")
    return voulu if voulu in dict(MOTEURS_CLONE) else "chatterbox" if manque_clone("zonos", params) else "zonos"


def duree_parlee(chemin):
    """Les secondes où l'on entend vraiment quelque chose (les silences de plus de 0,35 s ne comptent pas)."""
    from . import moteur
    d = float((moteur.sonder(chemin) or {}).get("duree") or 0)
    try:
        t = moteur.lancer(["-i", chemin, "-af", "silencedetect=n=-42dB:d=0.35", "-f", "null", "-"], delai=120)
    except moteur.ErreurMoteur as e:
        t = str(e)
    debuts = [float(x) for x in re.findall(r"silence_start:\s*(-?[\d.]+)", t or "")]
    fins = [float(x) for x in re.findall(r"silence_end:\s*(-?[\d.]+)", t or "")]
    return max(0.0, d - sum((fins[k] if k < len(fins) else d) - max(0.0, a) for k, a in enumerate(debuts)))


def phrase_incomplete(chemin, texte, langue=None, params=None, ecouter=True):
    """1.4.248 (Philippe, 01/01 : « seul le Bonjour s'entend ») : "" si toute la phrase est dite ; sinon ce qui cloche. Vérifié AVANT de payer la vidéo."""
    texte = " ".join((texte or "").split())
    if len(texte) > 25 and duree_parlee(chemin) < len(texte) / 26.0:          # personne ne dit plus de 26 caractères par seconde
        return _("la voix s'arrête avant la fin de la phrase")
    if ecouter and len(texte) > 25:
        from . import voix_clone as VC
        entendu = VC._ecouter(VC.lire_reference(chemin, 0.0, None), langue or VC.langue_defaut(params), params)
        k = VC.manque_a_la_fin(texte, entendu) if entendu is not None else 0
        if k:
            return _("on n'entend pas la fin : « {t} »", t=" ".join(texte.split()[-k:]))
    return ""


def lire_zonos(texte, sortie, params, reference, progression=None, arret=lambda: False):
    """Le texte dit par ZONOS3-Mini avec l'extrait d'une voix gardée."""
    import shutil
    import tempfile
    from . import voix_clone as VC, voix_zonos as VZ
    d = tempfile.mkdtemp(prefix="philcut-ref-")
    try:
        ref = os.path.join(d, "extrait.wav")
        VC.ecrire(ref, VC.lire_reference(reference, 0.0, None))
        VZ.dire(texte, ref, sortie, params, progression=progression, arret=arret)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    return sortie


def lire_ma_voix(texte, sortie, params, reference, vitesse=1.0, langue=None, progression=None, arret=lambda: False,
                 convertir=True, manques=None, moteur="chatterbox"):
    """1.3.13 : le texte dit avec une voix gardée (5 à 30 s de la personne), par « Continuer avec ma voix », sur ce poste.
    1.4.146 : si la voix a été entraînée (fiche de la bibliothèque), le texte dit passe ensuite par son modèle : c'est
    alors vraiment sa voix."""
    from . import voix_clone as VC
    manque = manque_clone(moteur, params)
    if manque:
        raise ErreurVoix(manque)
    if not reference or not os.path.exists(reference):
        raise ErreurVoix(_("L'extrait de cette voix n'est plus dans la bibliothèque."))
    brut = sortie if abs(vitesse - 1.0) < 0.03 else os.path.splitext(sortie)[0] + "_brut.wav"
    if moteur == "zonos":
        lire_zonos(texte, brut, params, reference, progression, arret)
    else:
        VC.dire(texte, VC.lire_reference(reference, 0.0, None), brut, langue or VC.langue_defaut(params), 0.5, params,
                progression=progression, arret=arret, manques=manques)
    if brut != sortie:
        from . import moteur as M
        M.lancer(["-y", "-v", "error", "-i", brut, "-filter:a", f"atempo={max(0.5, min(2.0, vitesse)):.3f}", sortie])
    if convertir:
        passer_par_voix_entrainee(sortie, params, reference, progression, arret)
    return sortie


def passer_par_voix_entrainee(chemin, params, reference, progression=None, arret=lambda: False):
    """1.4.146 : `chemin` (une voix dite ou une piste assemblée) refait avec le modèle entraîné de la voix `reference`, sur
    ce poste ; rien n'est fait si la voix n'a pas été entraînée ou si le moteur « Labo » n'est pas là. Renvoie True si fait."""
    from . import voix_entrainement as VE
    m = VE.modele_de_reference(params, reference)
    if not m:
        return False
    from . import labo_local as LL
    if LL.manque("voixchant"):
        return False
    tmp = os.path.splitext(chemin)[0] + "_entrainee.wav"
    LL.convertir_voix(chemin, reference, tmp, 0.7, 0, 25, progression, arret, modele=m)
    os.replace(tmp, chemin)
    return True


def prix_gemini(texte):
    """Prix indicatif en dollars d'une lecture par Gemini (environ 14 caractères par seconde de voix)."""
    secondes = len(texte) / 14.0
    return round((len(texte) / 4 * PRIX_TTS[0] + secondes * 25 * PRIX_TTS[1]) / 1e6, 4)


def _modele_tts(clef):
    from .ia import _http
    r = _http("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200", entetes={"x-goog-api-key": clef})
    noms = [m["name"].split("/")[-1] for m in (r.get("models") or []) if "tts" in m["name"]]

    def rang(n):
        v = [int(x) for x in re.findall(r"\d+", n)[:2]]
        return ("flash" in n, "preview" not in n, v)
    noms.sort(key=rang, reverse=True)
    if not noms:
        raise ErreurVoix(_("Aucun modèle de voix Gemini ouvert à cette clef."))
    return noms[0]


def lire_gemini(texte, sortie, params, voix="Kore", vitesse=1.0):
    clef = (params or {}).get("clef_gemini") or ""
    if not clef:
        raise ErreurVoix(_("Pas de clef Gemini : Outils › Connecter une IA."))
    from .ia import _http, ErreurIA
    modele = _modele_tts(clef)
    consigne = texte if abs(vitesse - 1.0) < 0.05 else \
        (_("Lis à un rythme un peu rapide : ") if vitesse > 1 else _("Lis lentement et calmement : ")) + texte
    corps = {"contents": [{"parts": [{"text": consigne}]}],
             "generationConfig": {"responseModalities": ["AUDIO"],
                                  "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voix}}}}}
    try:
        r = _http(f"https://generativelanguage.googleapis.com/v1beta/models/{modele}:generateContent", corps,
                  {"x-goog-api-key": clef, "Content-Type": "application/json"}, delai=180)
    except ErreurIA as e:
        raise ErreurVoix(str(e)) from e
    for p in ((r.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []:
        d = p.get("inlineData") or p.get("inline_data")
        if d and d.get("data"):
            taux = int((re.search(r"rate=(\d+)", d.get("mimeType", "")) or [0, TAUX])[1])
            return ecrire_wav(sortie, base64.b64decode(d["data"]), taux)
    raise ErreurVoix(_("Gemini n'a pas renvoyé de voix."))


# ------------------------------------------------------------------ doublage
def traduire(textes, langue, params, en_ligne=False):
    """Traduit une liste de phrases. Local (modèle de vision portable ou Ollama) d'abord ; Claude ou Gemini si
    en_ligne (la confirmation du coût a été demandée avant). Renvoie une liste de même longueur."""
    if not textes:
        return []
    cible = NOMS_LANGUES.get(langue, langue)
    consignes = (f"Translate each sentence of the JSON list into {cible}, for a video voice-over: natural spoken "
                 f"{cible}, same meaning, about the same length. Answer with a JSON object {{\"t\": [...]}} with exactly "
                 f"{len(textes)} strings, in the same order.")
    texte = json.dumps(textes, ensure_ascii=False)
    if en_ligne:
        from . import ia
        r = ia.demander(params, consignes, texte, json_attendu=True, max_jetons=min(8000, 400 + len(texte)))
    else:
        from . import ia_locale
        modele = ia_locale.modele_actif(params)
        if not modele:
            raise ErreurVoix(_("Pas de modèle local pour traduire : cochez-en un dans Préférences › IA locale, ou choisissez Claude ou Gemini."))
        brut = ia_locale.generer(modele, consignes + "\n\n" + texte, json_attendu=True, params=params)
        from .ia import lire_json
        r = lire_json(brut)
    t = (r.get("t") if isinstance(r, dict) else r) or []
    t = [str(x) for x in t]
    if len(t) != len(textes):
        raise ErreurVoix(_("La traduction n'a pas le bon nombre de phrases ({a} au lieu de {b}).", a=len(t), b=len(textes)))
    return t


def segments_parles(projet, params, progression=None, langue=None):
    """Phrases prononcées dans les plans vidéo, placées sur la timeline : [(debut, fin, texte)]."""
    from . import sous_titres as ST
    segs = ST.transcrire_projet(projet, params, progression=progression, langue=langue or "auto", decouper=False)
    return [(a, b, t) for a, b, t, *_r in segs]


def assembler(morceaux, sortie, duree_totale=None):
    """morceaux : [(debut_s, chemin_wav, place_s)] ; chaque morceau est accéléré (jusqu'à 1,6×) s'il dépasse sa place,
    ramené à 24 kHz mono, puis posé à son moment dans une seule piste WAV."""
    import numpy as np
    tmp = tempfile.mkdtemp(prefix="philcut_voix_")
    pistes = []
    for i, (debut, chemin, place) in enumerate(morceaux):
        d = duree_wav(chemin)
        facteur = min(1.6, d / place) if place and d > place * 1.02 else 1.0
        f = os.path.join(tmp, f"m{i}.raw")
        filtres = [f"atempo={facteur:.3f}"] if facteur > 1.0 else []
        moteur.lancer(["-i", chemin] + (["-af", ",".join(filtres)] if filtres else []) + ["-ac", "1", "-ar", str(TAUX), "-f", "s16le", f])
        pistes.append((debut, np.fromfile(f, dtype="<i2")))
    fin = max([d + len(a) / TAUX for d, a in pistes] + [duree_totale or 0])
    total = np.zeros(int(fin * TAUX) + 1, dtype=np.int32)
    for d, a in pistes:
        i = int(d * TAUX)
        total[i:i + len(a)] += a
    ecrire_wav(sortie, np.clip(total, -32768, 32767).astype("<i2").tobytes())
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)
    return sortie


def doubler(projet, params, langue, sortie, voix=None, moteur_voix="local", traduction_en_ligne=False,
            langue_source=None, progression=None, arret=lambda: False):
    """Doublage complet ; renvoie (chemin du WAV, [(debut, fin, texte traduit)]) pour des sous-titres éventuels."""
    p = progression or (lambda f, t="": None)
    segs = segments_parles(projet, params, lambda f, t="": p(0.4 * f, _("Ecoute de la voix")), langue_source)
    if not segs:
        raise ErreurVoix(_("Aucune parole trouvée dans les plans vidéo."))
    p(0.42, _("Traduction"))
    trad = traduire([t for _a, _b, t in segs], langue, params, traduction_en_ligne)
    if moteur_voix == "local" and not voix:
        voix = voix_locale_langue(langue)
        if not voix:
            raise ErreurVoix(_("Pas de voix de synthèse dans cette langue sur ce poste : cochez-en une dans Préférences › IA locale."))
    tmp = tempfile.mkdtemp(prefix="philcut_doublage_")
    morceaux = []
    for i, ((a, b, _t), texte) in enumerate(zip(segs, trad)):
        if arret():
            raise InterruptedError()
        p(0.45 + 0.5 * i / len(segs), _("Lecture {i}/{n}", i=i + 1, n=len(segs)))
        suivant = segs[i + 1][0] if i + 1 < len(segs) else b + 1.0
        plus = {"langue": langue, "convertir": False} if moteur_voix == "ma_voix" else {}
        w = lire(texte, os.path.join(tmp, f"p{i}.wav"), params, moteur_voix, voix, **plus)
        morceaux.append((a, w, max(0.3, suivant - a - 0.05)))
    assembler(morceaux, sortie, projet.duree())
    if moteur_voix == "ma_voix":                   # 1.4.146 : la voix entraînée, une fois sur toute la piste
        p(0.96, _("Passage par la voix entraînée…"))
        passer_par_voix_entrainee(sortie, params, voix, arret=arret)
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    os.rmdir(tmp)
    p(1.0, "")
    return sortie, [(a, b, t) for (a, b, _o), t in zip(segs, trad)]


# ------------------------------------------------------------------ 1.4.146 : narration lue d'après les sous-titres
# Philippe, 15/12 12h41 : « quand il y a un sous-titrage, réutiliser SA voix (ma compagne) : dire le texte des sous-titres
# avec sa voix » ; « la traduction, je n'y avais pas pensé, mais pourquoi pas, c'est un plus ».
def lire_sous_titres(projet, params, sortie, voix=None, moteur_voix="local", langue=None, traduction_en_ligne=False,
                     langue_source="fr", progression=None, arret=lambda: False):
    """Chaque sous-titre dit à son moment par la voix choisie (traduit d'abord si `langue` diffère de `langue_source`) ;
    renvoie (chemin du WAV, [(début, fin, texte dit)])."""
    p = progression or (lambda f, t="": None)
    segs = [(float(x[0]), float(x[1]), str(x[2]).strip()) for x in (projet.d.get("sous_titres") or []) if len(x) >= 3]
    segs = [x for x in sorted(segs) if x[2]]
    if not segs:
        raise ErreurVoix(_("Ce projet n'a pas de sous-titres : faites-les d'abord (Sous-titres automatiques, ou importez un "
                           "fichier .srt)."))
    textes = [t for _a, _b, t in segs]
    cible = langue or langue_source
    if cible != langue_source:
        p(0.05, _("Traduction"))
        textes = traduire(textes, cible, params, traduction_en_ligne)
    if moteur_voix == "local" and not voix:
        voix = voix_locale_langue(cible)
        if not voix:
            raise ErreurVoix(_("Pas de voix de synthèse dans cette langue sur ce poste : cochez-en une dans Préférences › IA locale."))
    tmp = tempfile.mkdtemp(prefix="philcut_sous_titres_lus_")
    morceaux = []
    try:
        for i, ((a, b, _t), texte) in enumerate(zip(segs, textes)):
            if arret():
                raise InterruptedError()
            p(0.1 + 0.8 * i / len(segs), _("Lecture {i}/{n}", i=i + 1, n=len(segs)))
            suivant = segs[i + 1][0] if i + 1 < len(segs) else b + 1.0
            w = lire(texte, os.path.join(tmp, f"s{i}.wav"), params, moteur_voix, voix, langue=cible, convertir=False)
            morceaux.append((a, w, max(0.3, max(b, suivant) - a - 0.05)))
        assembler(morceaux, sortie, projet.duree())
        if moteur_voix == "ma_voix":
            p(0.93, _("Passage par la voix entraînée…"))
            passer_par_voix_entrainee(sortie, params, voix, arret=arret)
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
    p(1.0, "")
    return sortie, [(a, b, t) for (a, b, _o), t in zip(segs, textes)]


def baisser_originaux(projet, niveau=0.15):
    """Garde un fond de la voix d'origine (ambiance), comme un doublage de documentaire."""
    for c in projet.clips_piste("video"):
        c["volume"] = min(c.get("volume", 1.0), niveau)


# ------------------------------------------------------------------ écouter avant de poser
def rendu_ecoute(entree, effets, sortie, debut=0.0, duree=None, volume=1.0, transfo=None, progression=None, arret=None):
    """Fichier WAV pour écouter une voix avec ses retouches (les mêmes filtres qu'à l'export), sans rien modifier."""
    from .export import filtres_voix
    chaine = filtres_voix({"effets_audio": list(effets or []), "voix_transfo": transfo or {}})
    chaine.append(f"volume={float(volume):.3f}")
    args = ["-ss", f"{max(0.0, debut):.3f}"] + (["-t", f"{duree:.3f}"] if duree else []) + ["-i", entree, "-af", ",".join(chaine),
                                                                                             "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", sortie]
    if progression is None:
        moteur.lancer(args)
        return sortie
    total = duree or float((moteur.sonder(entree) or {}).get("duree") or 0) or None      # 1.4.154 : avancement, Arrêter
    moteur.lancer(args, progression=progression, duree=total, arret=arret or (lambda: False))
    return sortie


def couper_blancs(entree, sortie, seuil_db=-45):
    """Copie sans les blancs du début et de la fin (le temps de lancer et d'arrêter l'enregistrement)."""
    f = (f"silenceremove=start_periods=1:start_threshold={seuil_db}dB:start_silence=0.15,areverse,"
         f"silenceremove=start_periods=1:start_threshold={seuil_db}dB:start_silence=0.25,areverse")
    moteur.lancer(["-i", entree, "-af", f, "-c:a", "pcm_s16le", sortie])
    if duree_wav(sortie) < 0.3:              # tout était silence : on garde l'original
        import shutil
        shutil.copyfile(entree, sortie)
    return sortie
