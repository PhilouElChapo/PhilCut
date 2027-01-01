"""1.4.194 (Philippe, 24/12 22h08 : « le style symphonie est nul, manque de profondeur d'instruments ») : la musique par Lyria (Google),
sur la clef Gemini de l'utilisateur. Le moteur de ce poste (ACE-Step, petit modèle rapide) rend mal un grand orchestre.

Jamais lancé sans un clic sur un bouton qui montre le prix. Aucun nom d'artiste n'est envoyé : la description du style seulement.

1.4.241 (Philippe, 01/01/2027 : « Lyria à intégrer », « moteur et pistes séparées ») : Lyria 4 d'abord (Lyria 3.5 en secours si la clef
n'y a pas accès). Documentation de Google relue le 01/01/2027 : 0,10 $ par demande quelle que soit la longueur, morceaux d'environ 45 s
à 5 min, MP3 48 kHz stéréo ; chaque retouche renvoie le son précédent (avec sa « thoughtSignature ») et une phrase, et coûte de nouveau
0,10 $ ; un instrument à la fois (isoler, retirer, ajouter, remplacer). Il n'y a pas de pistes séparées à télécharger : une piste
s'obtient en demandant à Lyria de n'en garder qu'une (une demande par piste). Pas encore essayé avec une vraie clef."""
import base64
import os
import tempfile

from .langue import _

PRIX = 0.08                    # $ par morceau : Lyria 3.5, le moteur par défaut (celui que Philippe a validé)
DUREE_MAX = 180
# 1.4.244 (Philippe, 01/01/2027 : « mes anciens moteurs gardés en préférentiel, pas envie de détruire l'acquis ») : Lyria 4 est une ligne à
# part, utilisée seulement quand on la choisit ; les retouches et les pistes ne marchent qu'avec elle
PRIX_4 = 0.10                  # $ par demande (tarif publié relu le 01/01/2027), retouches et pistes comprises
DUREE_MAX_4 = 300              # 5 min au plus ; 45 s au moins, coupé ensuite en fondu


def disponible(params):
    from . import ia
    return bool(ia.nettoyer_clef((params or {}).get("clef_gemini", "")))


def consigne(caption, duree, instrumental=True, paroles="", langue="fr", bpm=0, tonalite="", quatre=False):
    m, s = divmod(int(round(min(DUREE_MAX_4 if quatre else DUREE_MAX, max(20, duree)))), 60)
    lignes = [f"Create a complete piece of music lasting {m} min {s:02d} s ({m * 60 + s} seconds).", f"Style: {caption}."]
    if bpm:
        lignes.append(f"Tempo: about {int(bpm)} BPM.")
    if tonalite:
        lignes.append(f"Key: {tonalite}.")
    lignes.append("Rich, realistic, well separated instruments, natural room sound, wide dynamics, a clear beginning and a real ending.")
    if instrumental or not (paroles or "").strip():
        lignes.append("Instrumental only, no vocals." if instrumental else f"Sung in language code {langue}.")
    else:
        lignes.append(f"Sung in language code {langue}, with exactly these lyrics:\n{paroles.strip()}")
    return "\n".join(lignes)


def _son(reponse):
    """Les octets du son dans la réponse (sa place varie), ou une erreur qui dit pourquoi."""
    from .ia import ErreurIA
    cands = (reponse or {}).get("candidates") or []
    for c in cands:
        for p in (c.get("content") or {}).get("parts") or []:
            d = p.get("inlineData") or p.get("inline_data") or {}
            if d.get("data"):
                return base64.b64decode(d["data"])
    raison = ((reponse or {}).get("promptFeedback") or {}).get("blockReason") or (cands[0].get("finishReason") if cands else "") or "?"
    raise ErreurIA(_("Lyria n'a pas rendu de musique ({r}). Changez la description, sans nom d'artiste ni paroles connues.", r=raison))


def musique(caption, sortie, duree, params, instrumental=True, paroles="", langue="fr", bpm=0, tonalite="", progression=None,
            arret=lambda: False, quatre=False):
    """Un morceau MP3 par Lyria, coupé en fondu à la durée demandée. quatre (1.4.244) : Lyria 4, choisi à part (retouchable)."""
    from . import ia, moteur, registre_ia
    clef = ia.nettoyer_clef((params or {}).get("clef_gemini", ""))
    if not clef:
        raise ia.ErreurIA(_("Il faut une clef Gemini pour Lyria : Edition › Préférences › IA."))
    corps = {"contents": [{"parts": [{"text": consigne(caption, duree, instrumental, paroles, langue, bpm, tonalite, quatre)}]}]}
    if arret():
        raise InterruptedError()
    if progression:
        progression(0.1, _("Lyria compose et joue le morceau (une à trois minutes)…"))
    essais = registre_ia.modeles("musique_lyria4" if quatre else "musique_lyria", params)
    for k, m in enumerate(essais):
        try:
            r = ia._http(f"{ia.GEMINI_API}/models/{m}:generateContent", corps, entetes={"x-goog-api-key": clef}, delai=420)
            break
        except ia.ErreurIA as e:
            if getattr(e, "code", 0) != 404 or k == len(essais) - 1:      # seul un modèle inconnu passe au suivant : jamais deux fois payé
                raise
    brut = _son(r)
    garder_retouche(sortie, m, r, duree)
    d = tempfile.mkdtemp(prefix="philcut-lyria-")
    f = os.path.join(d, "son.mp3")
    with open(f, "wb") as fh:
        fh.write(brut)
    if progression:
        progression(0.95, _("Le morceau est mis à la bonne longueur…"))
    vraie = float((moteur.sonder(f) or {}).get("duree") or 0)
    args = ["-y", "-i", f, "-vn"]
    if vraie > duree + 1.5:
        fondu = min(3.0, duree / 4)
        args += ["-t", f"{duree:.2f}", "-af", f"afade=t=out:st={duree - fondu:.2f}:d={fondu:.2f}"]
    os.makedirs(os.path.dirname(sortie) or ".", exist_ok=True)
    moteur.lancer(args + ["-c:a", "libmp3lame", "-q:a", "2", sortie])
    return sortie


# ------------------------------------------------------------------ 1.4.241 : retouches et pistes de Lyria 4
INSTRUMENTS = [("voix", _("Voix"), "lead and backing vocals"), ("batterie", _("Batterie"), "drums and percussion"),
               ("basse", _("Basse"), "bass"), ("guitare", _("Guitares"), "guitars"), ("claviers", _("Piano et claviers"), "piano and keyboards"),
               ("cordes", _("Cordes"), "strings"), ("cuivres", _("Cuivres"), "brass"), ("synthes", _("Synthétiseurs"), "synthesizers")]
_EN = {k: en for k, _n, en in INSTRUMENTS}
ACTIONS = [("isoler", _("Garder seulement cet instrument (une piste)")), ("retirer", _("Retirer cet instrument")),
           ("ajouter", _("Ajouter cet instrument")), ("remplacer", _("Remplacer cet instrument par…")), ("phrase", _("Autre retouche, en une phrase"))]


def fichier_retouche(chemin):
    """Ce que Lyria a rendu (le son entier et sa signature), gardé à côté du morceau pour pouvoir le retoucher."""
    return chemin + ".lyria.json"


def garder_retouche(sortie, modele, reponse, duree):
    """Garde la partie « son » de la réponse telle quelle (avec « thoughtSignature ») : c'est elle qu'on renvoie pour retoucher."""
    import json
    part = next((p for c in (reponse or {}).get("candidates") or [] for p in (c.get("content") or {}).get("parts") or []
                 if (p.get("inlineData") or p.get("inline_data") or {}).get("data")), None)
    if not part or not modele.startswith("lyria-4"):
        return None
    try:
        os.makedirs(os.path.dirname(sortie) or ".", exist_ok=True)
        with open(fichier_retouche(sortie), "w", encoding="utf-8") as f:
            json.dump({"modele": modele, "duree": float(duree), "part": part}, f)
        return fichier_retouche(sortie)
    except OSError:
        return None


def retouchable(chemin):
    return bool(chemin) and os.path.isfile(fichier_retouche(chemin))


def phrase_retouche(action, instrument="", par="", phrase=""):
    """La phrase envoyée à Lyria, dite en positif : ce qui change et ce qui reste."""
    x = _EN.get(instrument, instrument)
    garde = "Keep the same length, tempo, key and structure."
    if action == "isoler":
        return f"Isolate the {x}: the result contains only the {x}, exactly as played in this song, same timing from start to end. {garde}"
    if action == "retirer":
        return f"Remove the {x}. Every other instrument and the vocals stay exactly as they are. {garde}"
    if action == "ajouter":
        return f"Add {x} that fit this song, following its chords and rhythm. Everything already there stays exactly as it is. {garde}"
    if action == "remplacer":
        return f"Swap the {x} for {par.strip()}, playing the same part. Everything else stays exactly as it is. {garde}"
    return f"{phrase.strip()} {garde}"


def retoucher(chemin, consigne_en, sortie, params, progression=None, arret=lambda: False):
    """Une retouche de Lyria 4 (0,10 $) : le son rendu avant, puis la phrase ; le nouveau morceau peut à son tour être retouché."""
    import json
    from . import ia, moteur
    clef = ia.nettoyer_clef((params or {}).get("clef_gemini", ""))
    if not clef:
        raise ia.ErreurIA(_("Il faut une clef Gemini pour Lyria : Edition › Préférences › IA."))
    if not retouchable(chemin):
        raise ia.ErreurIA(_("Ce morceau ne peut pas être retouché par Lyria : seuls les morceaux faits par Lyria 4 avec cette version le peuvent."))
    with open(fichier_retouche(chemin), encoding="utf-8") as f:
        avant = json.load(f)
    corps = {"contents": [{"role": "user", "parts": [avant["part"], {"text": consigne_en}]}]}
    if arret():
        raise InterruptedError()
    if progression:
        progression(0.1, _("Lyria retouche le morceau (une à trois minutes)…"))
    r = ia._http(f"{ia.GEMINI_API}/models/{avant['modele']}:generateContent", corps, entetes={"x-goog-api-key": clef}, delai=420)
    brut = _son(r)
    garder_retouche(sortie, avant["modele"], r, avant.get("duree") or 0)
    d = tempfile.mkdtemp(prefix="philcut-lyria-")
    f = os.path.join(d, "son.mp3")
    with open(f, "wb") as fh:
        fh.write(brut)
    duree = float(avant.get("duree") or 0) or float((moteur.sonder(f) or {}).get("duree") or 0)
    vraie = float((moteur.sonder(f) or {}).get("duree") or 0)
    args = ["-y", "-i", f, "-vn"]
    if duree and vraie > duree + 1.5:
        fondu = min(3.0, duree / 4)
        args += ["-t", f"{duree:.2f}", "-af", f"afade=t=out:st={duree - fondu:.2f}:d={fondu:.2f}"]
    os.makedirs(os.path.dirname(sortie) or ".", exist_ok=True)
    moteur.lancer(args + ["-c:a", "libmp3lame", "-q:a", "2", sortie])
    return sortie


def pistes(chemin, instruments, dossier, params, progression=None, arret=lambda: False):
    """Une piste par instrument choisi (une demande « isoler » chacune, 0,10 $ pièce) : {clef: fichier}. Si une demande échoue, les
    pistes déjà faites restent dans le dossier."""
    out = {}
    base = os.path.splitext(os.path.basename(chemin))[0]
    for n, k in enumerate(instruments):
        if arret():
            raise InterruptedError()
        part = (lambda f, t="", n=n: progression((n + f) / len(instruments), t)) if progression else None
        out[k] = retoucher(chemin, phrase_retouche("isoler", k), os.path.join(dossier, f"{base}_piste_{k}.mp3"), params, part, arret)
    return out
