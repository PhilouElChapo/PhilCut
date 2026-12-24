"""1.4.194 (Philippe, 24/12 22h08 : « le style symphonie est nul, manque de profondeur d'instruments ») : la musique par Lyria (Google),
sur la clef Gemini de l'utilisateur. Le moteur de ce poste (ACE-Step, petit modèle rapide) rend mal un grand orchestre.

Jamais lancé sans un clic sur un bouton qui montre le prix. Aucun nom d'artiste n'est envoyé : la description du style seulement."""
import base64
import os
import tempfile

from .langue import _

PRIX = 0.08                    # $ par morceau : tarif publié pour Lyria 3 Pro ; celui de la 3.5 n'a pas pu être relu (24/12/2026)
DUREE_MAX = 180


def disponible(params):
    from . import ia
    return bool(ia.nettoyer_clef((params or {}).get("clef_gemini", "")))


def consigne(caption, duree, instrumental=True, paroles="", langue="fr", bpm=0, tonalite=""):
    m, s = divmod(int(round(min(DUREE_MAX, max(20, duree)))), 60)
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
            arret=lambda: False):
    """Un morceau MP3 par Lyria, coupé en fondu à la durée demandée."""
    from . import ia, moteur, registre_ia
    clef = ia.nettoyer_clef((params or {}).get("clef_gemini", ""))
    if not clef:
        raise ia.ErreurIA(_("Il faut une clef Gemini pour Lyria : Edition › Préférences › IA."))
    corps = {"contents": [{"parts": [{"text": consigne(caption, duree, instrumental, paroles, langue, bpm, tonalite)}]}]}
    if arret():
        raise InterruptedError()
    if progression:
        progression(0.1, _("Lyria compose et joue le morceau (une à trois minutes)…"))
    essais = registre_ia.modeles("musique_lyria", params)
    for k, m in enumerate(essais):
        try:
            r = ia._http(f"{ia.GEMINI_API}/models/{m}:generateContent", corps, entetes={"x-goog-api-key": clef}, delai=420)
            break
        except ia.ErreurIA as e:
            if getattr(e, "code", 0) != 404 or k == len(essais) - 1:      # seul un modèle inconnu passe au suivant : jamais deux fois payé
                raise
    brut = _son(r)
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
