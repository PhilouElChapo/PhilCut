"""Assistant IA : appels a Claude (Anthropic) ou Gemini (Google) avec la clef API de l'utilisateur.

Rien ne part sans un clic. Avant chaque envoi, les donnees sensibles reperees dans le texte (IBAN, carte
bancaire, numero de securite sociale, numero fiscal, mot de passe...) sont signalees : l'utilisateur confirme ou
renonce. Le modele est choisi automatiquement si celui des reglages n'existe plus chez le fournisseur.
"""
import base64, json, re, threading, time, urllib.error, urllib.request

from .langue import _
from .taches import texte_erreur

CLAUDE_API = "https://api.anthropic.com/v1"
GEMINI_API = "https://generativelanguage.googleapis.com/v1beta"
from . import registre_ia as REG
MODELE_CLAUDE = REG.modele("texte_claude")          # 1.4.109 : le registre des modèles décide (registre_ia)
MODELE_GEMINI = REG.modele("texte_gemini")
_modeles_trouves = {}
DELAI = 180                 # secondes d'attente d'une reponse (le test des clefs met moins)
_entete_claude = {}         # clef -> en-tetes qui marchent (x-api-key ou Authorization: Bearer)


class ErreurIA(Exception):
    pass


# ------------------------------------------------------------------ suivi en direct de l'envoi
_suivi = threading.local()


def suivre(fonction):
    """fonction(texte) recevra, pour ce fil d'execution, chaque etape de l'envoi (connexion, envoi, reponse, refus)."""
    _suivi.fn = fonction


def rapporter(texte):
    fn = getattr(_suivi, "fn", None)
    if fn:
        try:
            fn(texte)
        except Exception:
            pass


def _taille(n):
    return f"{n / 1048576:.1f} Mo".replace(".", ",") if n >= 1048576 else f"{max(1, n // 1024)} Ko"


def expliquer_refus(code, msg):
    """Phrase claire pour les refus courants (quota, surcharge) ; '' sinon."""
    if code == 429:
        m = re.search(r"retry in (?:(\d+)h)?(?:(\d+)m)?([\d.]+)s", msg)
        quand = ""
        if m:
            h, mi, s = int(m.group(1) or 0), int(m.group(2) or 0), float(m.group(3))
            quand = _(" Réessayer dans {d}.", d=(f"{h} h {mi:02d} min" if h else f"{mi} min {int(s):02d} s" if mi else f"{int(s)} s"))
        if "limit: 0" in msg:
            return _("Quota à 0 : la clef gratuite n'a pas droit à ce modèle. Il faut activer la facturation du projet "
                     "Google (aistudio.google.com › Facturation).") + quand
        if "per day" in msg or "PerDay" in msg:
            return _("Quota du jour épuisé.") + quand
        return _("Trop de demandes, quota de la minute atteint.") + quand
    if code in (500, 502, 503, 504):
        return _("Service surchargé ou en panne passagère ({code}).", code=code)
    return ""


# ------------------------------------------------------------------ donnees sensibles
def _luhn(chiffres):
    s, double = 0, False
    for c in reversed(chiffres):
        n = int(c) * (2 if double else 1)
        s += n - 9 if n > 9 else n
        double = not double
    return s % 10 == 0


def _iban_valide(iban):
    i = iban[4:] + iban[:4]
    n = "".join(str(int(c, 36)) for c in i)
    return int(n) % 97 == 1


def _nir_valide(nir):
    corps, cle = nir[:13], nir[13:]
    corps = corps.upper().replace("2A", "19").replace("2B", "18")
    try:
        return 97 - int(corps) % 97 == int(cle)
    except ValueError:
        return False


def donnees_sensibles(texte):
    """Liste de (genre, extrait masque) reperes dans le texte."""
    out = []
    t = texte or ""
    for m in re.finditer(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]){11,30}\b", t):
        brut = m.group().replace(" ", "")
        if 15 <= len(brut) <= 34 and _iban_valide(brut):
            out.append((_("IBAN (coordonnées bancaires)"), brut[:4] + " ... " + brut[-4:]))
    for m in re.finditer(r"\b(?:\d[ -]?){13,19}\b", t):
        ch = re.sub(r"\D", "", m.group())
        if 13 <= len(ch) <= 19 and ch[0] in "3456" and _luhn(ch):
            out.append((_("Numéro de carte bancaire"), "**** " + ch[-4:]))
    for m in re.finditer(r"\b([12])[ ]?(\d{2})[ ]?(\d{2})[ ]?(\d{2}|2A|2B)[ ]?(\d{3})[ ]?(\d{3})[ ]?(\d{2})\b", t):
        nir = "".join(m.groups())
        if _nir_valide(nir):
            out.append((_("Numéro de sécurité sociale"), nir[:1] + " ** ** ** *** *** " + nir[-2:]))
    for m in re.finditer(r"(?i)(?:num[ée]ro fiscal|n° fiscal|SPI)\D{0,12}([0-3]\d(?:[ ]?\d){11})\b", t):
        out.append((_("Numéro fiscal"), m.group(1)[:2] + " ... "))
    for m in re.finditer(r"(?i)\b(mot de passe|password|code confidentiel|code secret)\b\s*[:=]\s*\S+", t):
        out.append((_("Mot de passe ou code"), m.group(1) + " : ****"))
    vus, uniques = set(), []
    for g, x in out:
        if (g, x) not in vus:
            vus.add((g, x))
            uniques.append((g, x))
    return uniques


def confirmer_envoi(parent, texte, moteur_nom):
    """Rappel avant l'envoi a l'IA si des donnees sensibles sont reperees. True = on envoie."""
    trouves = donnees_sensibles(texte)
    if not trouves:
        return True
    from PySide6.QtWidgets import QMessageBox
    liste = "\n".join(f"  • {g} : {x}" for g, x in trouves[:8])
    if len(trouves) > 8:
        liste += "\n  • ..."
    r = QMessageBox.warning(parent, _("Données sensibles détectées"),
                            _("Ce document semble contenir des données sensibles :\n\n{liste}\n\nEtes-vous sûr de vouloir "
                              "l'envoyer à l'IA ({moteur}) ?", liste=liste, moteur=moteur_nom),
                            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
    return r == QMessageBox.Yes


# ------------------------------------------------------------------ coût estimé avant l'envoi (13.2.4)
# Tarifs publics indicatifs en $ par million de jetons (entrée, sortie), à revoir avec la veille ; la console de chaque
# fournisseur fait foi. Le but : un ordre de grandeur honnête avant de cliquer, pas une facture.
TARIFS = {"claude": (3.0, 15.0), "gemini": (0.5, 3.0), "grok": (3.0, 15.0)}
JETONS_IMAGE = {"claude": 250, "gemini": 260, "grok": 260}        # petites vignettes (320 px) envoyées par l'assistant


def estimer_cout(params, texte_jetons=4000, images=0, sortie_jetons=2500, moteurs_choisis=None):
    """(moteur, jetons d'entrée, coût estimé en $) pour une demande à l'IA cloud."""
    m = moteurs_choisis if moteurs_choisis is not None else moteurs(params)
    moteur = m[0][0] if m else "claude"
    entree = int(texte_jetons + images * JETONS_IMAGE.get(moteur, 250))
    pe, ps = TARIFS.get(moteur, (3.0, 15.0))
    if moteur == "claude" and "opus" in (params or {}).get("ia_modele_claude", ""):
        pe, ps = 4.0, 20.0                             # Opus 5.6 (1.4.181 : il écrit les scènes Blender)
    return moteur, entree, round((entree * pe + sortie_jetons * ps) / 1e6, 4)


def confirmer_cout(parent, params, texte_jetons, images, objet="", moteurs_choisis=None):
    """Fenêtre avant chaque envoi payant : jetons, images, coût estimé. True = on envoie."""
    if params.get("ia_confirmer_cout", True) is False:
        return True
    from PySide6.QtWidgets import QMessageBox
    moteur, entree, cout = estimer_cout(params, texte_jetons, images, moteurs_choisis=moteurs_choisis)
    nom = NOMS_MOTEURS.get(moteur, "?") if moteurs_choisis is not None else None
    cout_txt = (_("moins d'un centime") if cout < 0.01 else _("environ {c} $", c=f"{cout:.2f}".replace(".", ",")))
    r = QMessageBox.question(parent, _("Envoi à l'IA cloud"),
                             _("{o}Envoi à {m} : la fiche technique et {n} petite(s) image(s), environ {j} jetons.\n"
                               "Coût estimé : {c} (indicatif, facturé sur votre clef ; la console du fournisseur fait foi).\n\nEnvoyer ?",
                               o=(objet + "\n\n") if objet else "", m=nom or nom_moteur(params), n=images, j=f"{entree:,}".replace(",", " "), c=cout_txt),
                             QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes)
    return r == QMessageBox.Yes


# ------------------------------------------------------------------ appels
def nettoyer_clef(c):
    """Retire espaces, retours a la ligne et guillemets venus du copier-coller."""
    return re.sub(r"[\s\"'«»]+", "", c or "")


MOTEUR_FORCE = None        # IA choisie pour une demande (fenetre de consigne) ; sinon celle des Preferences


def moteurs(params):
    """Moteurs utilisables dans l'ordre de preference : [("claude", clef), ("gemini", clef)]."""
    choix = MOTEUR_FORCE or params.get("ia_moteur", "claude")
    ordre = ["gemini", "claude"] if choix == "gemini" else ["claude", "gemini"]
    return [(m, nettoyer_clef(params.get("clef_" + m, ""))) for m in ordre if nettoyer_clef(params.get("clef_" + m, ""))]


NOMS_MOTEURS = {"claude": "Claude", "gemini": "Gemini", "grok": "Grok"}
CLEF_DE = {"claude": "clef_claude", "gemini": "clef_gemini", "grok": "clef_xai"}


def moteurs_pilote(params):
    """1.4.64 (Philippe, 08/12) : pour piloter PhilCut, l'IA préférée (Préférences › IA, Claude par défaut) puis les autres
    qui ont une clef, en secours : [(moteur, clef)]."""
    pref = params.get("ia_pilote") or "claude"
    ordre = [pref] + [m for m in ("claude", "gemini", "grok") if m != pref]
    return [(m, nettoyer_clef(params.get(CLEF_DE[m], ""))) for m in ordre if m in CLEF_DE and nettoyer_clef(params.get(CLEF_DE[m], ""))]


def nom_moteur(params):
    m = moteurs(params)
    return {"claude": "Claude", "gemini": "Gemini"}.get(m[0][0], "?") if m else "?"


def disponible(params):
    return bool(moteurs(params))


def _http(url, corps=None, entetes=None, methode=None, delai=None):
    delai = delai or DELAI
    r = urllib.request.Request(url, data=json.dumps(corps).encode() if corps is not None else None,
                               method=methode or ("POST" if corps is not None else "GET"))
    r.add_header("Content-Type", "application/json")
    for k, v in (entetes or {}).items():
        r.add_header(k, v)
    t0 = time.monotonic()
    try:
        try:
            ouvert = urllib.request.urlopen(r, timeout=delai)
        except urllib.error.URLError as e1:
            # 1.1.7 : coupure pendant la poignée de main TLS (rien n'a été envoyé) : un second essai, une seule fois
            if isinstance(e1, urllib.error.HTTPError) or not re.search(r"UNEXPECTED_EOF|EOF occurred|ConnectionReset|reset by peer",
                                                                       str(getattr(e1, "reason", e1)), re.I):
                raise
            rapporter(_("Connexion coupée avant l'envoi : nouvel essai dans 2 s"))
            time.sleep(2)
            ouvert = urllib.request.urlopen(r, timeout=delai)
        with ouvert as f:
            brut = f.read()
            if corps is not None:
                rapporter(_("← Réponse acceptée (code {c}) en {s} s, {t} reçus", c=f.status,
                            s=f"{time.monotonic() - t0:.1f}".replace(".", ","), t=_taille(len(brut))))
            return json.loads(brut.decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            d = json.loads(e.read().decode("utf-8", "replace"))
            msg = (d.get("error") or {}).get("message") or str(d)
        except ValueError:
            msg = str(e)
        clair = expliquer_refus(e.code, msg)
        rapporter(_("✕ Refusé (code {c}) après {s} s : {m}", c=e.code, s=f"{time.monotonic() - t0:.1f}".replace(".", ","),
                    m=clair or msg[:200]))
        err = ErreurIA(f"{e.code} : {msg}")
        err.code, err.clair = e.code, clair
        raise err
    except OSError as e:
        rapporter(_("✕ Pas de réponse après {s:.0f} s : {r}", s=time.monotonic() - t0, r=e))
        err = ErreurIA(_("Service injoignable : {raison}", raison=e))
        err.delai = "timed out" in str(e).lower() or isinstance(e, TimeoutError)
        raise err


def _entetes_claude(clef, autre=False):
    base = {"anthropic-version": "2023-06-01"}
    bearer = _entete_claude.get(clef) == "bearer"
    if autre:
        bearer = not bearer
    return dict(base, **({"Authorization": f"Bearer {clef}"} if bearer else {"x-api-key": clef}))


def _modele_claude(clef, params, forcer=False):
    if not forcer:
        return params.get("ia_modele_claude") or _modeles_trouves.get("claude") or MODELE_CLAUDE
    d = _http(f"{CLAUDE_API}/models?limit=100", entetes=_entetes_claude(clef))
    ids = [m["id"] for m in d.get("data", [])]
    for famille in ("sonnet", "opus", "haiku"):
        for i in ids:                                  # la liste est triee du plus recent au plus ancien
            if famille in i:
                _modeles_trouves["claude"] = i
                return i
    raise ErreurIA(_("Aucun modèle Claude disponible avec cette clef."))


def _modele_gemini(clef, params, forcer=False):
    if not forcer:
        choix = params.get("ia_modele_gemini") or _modeles_trouves.get("gemini")
        if choix:
            return choix
        try:                    # premier appel de la session : le plus récent des modèles ouverts à cette clef
            return _modele_gemini(clef, params, forcer=True)
        except ErreurIA:
            return MODELE_GEMINI
    d = _http(f"{GEMINI_API}/models?pageSize=200&key={clef}")
    ids = [m["name"].split("/")[-1] for m in d.get("models", [])
           if "generateContent" in m.get("supportedGenerationMethods", [])]
    ids = [i for i in ids if not any(x in i for x in ("omni", "image", "tts", "audio", "live", "embedding", "robotics"))]
    candidats = [i for i in ids if "flash" in i and "lite" not in i and "exp" not in i and "preview" not in i] or \
                [i for i in ids if i.startswith("gemini")]
    if not candidats:
        raise ErreurIA(_("Aucun modèle Gemini disponible avec cette clef."))

    def version(i):
        m = re.search(r"gemini-(\d+(?:\.\d+)?)", i)
        return float(m.group(1)) if m else 0
    _modeles_trouves["gemini"] = max(candidats, key=version)
    return _modeles_trouves["gemini"]


TRANSITOIRES = (429, 500, 502, 503, 504)
dernier = {}                                   # qui a vraiment repondu a la derniere demande (moteur, modele)       # surcharge ou panne passagere chez le fournisseur


def _modeles_gemini_secours(clef):
    """Autres modeles Gemini a essayer quand le premier est surcharge : flash recents, puis flash-lite, puis pro."""
    if "gemini_secours" in _modeles_trouves:
        return _modeles_trouves["gemini_secours"]
    try:
        d = _http(f"{GEMINI_API}/models?pageSize=200&key={clef}", delai=20)
        ids = [m["name"].split("/")[-1] for m in d.get("models", [])
               if "generateContent" in m.get("supportedGenerationMethods", [])]
    except ErreurIA:
        ids = []

    def version(i):
        m = re.search(r"gemini-(\d+(?:\.\d+)?)", i)
        return float(m.group(1)) if m else 0
    stables = [i for i in ids if i.startswith("gemini") and "exp" not in i and "preview" not in i
               and not any(x in i for x in ("embedding", "tts", "image", "audio", "live", "omni", "robotics"))]
    flash = sorted([i for i in stables if "flash" in i and "lite" not in i], key=version, reverse=True)
    lite = sorted([i for i in stables if "flash-lite" in i], key=version, reverse=True)
    pro = sorted([i for i in stables if "pro" in i], key=version, reverse=True)
    _modeles_trouves["gemini_secours"] = (flash + lite + pro)[:5] or REG.modeles("texte_gemini_secours")
    return _modeles_trouves["gemini_secours"]


def type_image(octets):
    """Type réel d'une image d'après ses premiers octets (0.9.86 : une photo JPEG annoncée PNG est refusée par Claude)."""
    o = bytes(octets[:12])
    if o.startswith(b"\xff\xd8"):
        return "image/jpeg"
    if o.startswith(b"RIFF") and o[8:12] == b"WEBP":
        return "image/webp"
    if o.startswith(b"GIF8"):
        return "image/gif"
    return "image/png"


def _reflechit(modele):
    """Claude 5.6 et plus : réflexion toujours active (elle ne peut plus être coupée)."""
    m = re.match(r"claude-[a-z]+-(\d{1,2})(?:-(\d{1,2}))?(?:-|$)", modele or "")
    return bool(m) and (int(m.group(1)), int(m.group(2) or 0)) >= (5, 6)


def _claude(clef, params, consignes, texte, images, max_jetons):
    contenu = [{"type": "image", "source": {"type": "base64", "media_type": type_image(i),
                                             "data": base64.b64encode(i).decode()}} for i in images or []]
    contenu.append({"type": "text", "text": texte})
    # 1.1.12 : une longue consigne (le manuel de l'aide) est gardée en cache chez Anthropic : les questions suivantes coûtent moins
    systeme = [{"type": "text", "text": consignes, "cache_control": {"type": "ephemeral"}}] if len(consignes) > 8000 else consignes
    # 1.4.181 : depuis la 5.6, Claude réfléchit toujours avant d'écrire, et cette réflexion compte dans max_tokens : sans
    # marge, la réponse serait coupée (seuls les jetons utilisés sont payés)
    corps = lambda m: {"model": m, "max_tokens": max_jetons + (8000 if _reflechit(m) else 0), "system": systeme,
                       "messages": [{"role": "user", "content": contenu}]}
    forcer, autre_entete = False, False
    for _essai in range(3):
        modele = _modele_claude(clef, params, forcer=forcer)
        rapporter(_("→ Envoi à Claude, modèle {m}, attente de la réponse...", m=modele))
        try:
            d = _http(f"{CLAUDE_API}/messages", corps(modele), _entetes_claude(clef, autre_entete),
                      delai=max(DELAI, 400) if _reflechit(modele) else None)
            if autre_entete:                           # cette clef veut l'autre en-tete : on s'en souvient
                _entete_claude[clef] = "bearer" if _entete_claude.get(clef) != "bearer" else "x-api-key"
            dernier["coupe"] = d.get("stop_reason") == "max_tokens"       # 1.4.16 : réponse coupée, à continuer
            return "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text")
        except ErreurIA as e:
            code = getattr(e, "code", 0)
            if code == 404 and not forcer:
                forcer = True                          # modele retire : on prend le plus recent
                continue
            if code in (401, 403) and not autre_entete:
                autre_entete = True                    # autre facon de presenter la clef
                continue
            if code in (401, 403):
                raise ErreurIA(_("Clef Claude refusée ({detail}). Vérifiez-la dans Edition › Préférences › IA : "
                                 "elle commence par « sk-ant- » et doit être copiée en entier depuis console.anthropic.com "
                                 "(Clés API), avec du crédit sur le compte.", detail=str(e)[:160]))
            raise


def _gemini(clef, params, consignes, texte, images, max_jetons, json_attendu):
    parts = [{"inline_data": {"mime_type": type_image(i), "data": base64.b64encode(i).decode()}} for i in images or []]
    parts.append({"text": texte})
    corps = {"system_instruction": {"parts": [{"text": consignes}]}, "contents": [{"role": "user", "parts": parts}],
             # 0.9.96 : les Gemini récents « réfléchissent » avant de répondre et cette réflexion compte dans maxOutputTokens :
             # avec 700 jetons, la réponse était coupée au milieu (« Réponse de l'IA illisible ») ; on laisse la place
             "generationConfig": {"maxOutputTokens": max_jetons + 8192}}
    if json_attendu:
        corps["generationConfig"]["responseMimeType"] = "application/json"
    from .journal import ecrire
    essais = [_modele_gemini(clef, params)]
    deja_liste = False
    while essais:
        modele = essais.pop(0)
        rapporter(_("→ Envoi à Gemini, modèle {m}{i}, attente de la réponse...", m=modele,
                    i=_(" ({n} image(s))", n=len(images)) if images else ""))
        try:
            d = _http(f"{GEMINI_API}/models/{modele}:generateContent?key={clef}", corps)
            cands = d.get("candidates") or []
            if not cands:
                raise ErreurIA(_("Gemini n'a pas répondu ({raison}).", raison=(d.get("promptFeedback") or {}).get("blockReason", "?")))
            _modeles_trouves["gemini"] = modele
            dernier["coupe"] = cands[0].get("finishReason") == "MAX_TOKENS"
            if dernier["coupe"]:
                ecrire("IA gemini", f"modèle {modele} : réponse coupée (MAX_TOKENS)")
            return "".join(p.get("text", "") for p in (cands[0].get("content") or {}).get("parts", [])
                           if not p.get("thought"))
        except ErreurIA as e:
            code = getattr(e, "code", 0)
            if code in (400, 403) and "API key" in str(e):
                raise ErreurIA(_("Clef Gemini refusée : vérifiez-la dans Edition › Préférences › IA."))
            # modele inconnu, surcharge ou delai depasse : on essaie un autre modele Gemini
            if code == 404 or code in TRANSITOIRES or getattr(e, "delai", False):
                ecrire("IA gemini", f"modèle {modele} : {e} → essai d'un autre modèle")
                if not deja_liste:
                    deja_liste = True
                    essais += [m for m in _modeles_gemini_secours(clef) if m != modele and m not in essais][:3]
                if essais:
                    continue
            raise


def modeles_image_gemini(clef):
    """Modeles Gemini qui savent rendre une image modifiee (les plus recents d'abord, stables avant les apercus)."""
    if "gemini_image" in _modeles_trouves:
        return _modeles_trouves["gemini_image"]
    try:
        d = _http(f"{GEMINI_API}/models?pageSize=200&key={clef}", delai=20)
        ids = [m["name"].split("/")[-1] for m in d.get("models", [])
               if "generateContent" in m.get("supportedGenerationMethods", [])]
    except ErreurIA:
        ids = []

    def rang(i):
        nb = re.search(r"nano-banana-(\d+(?:\.\d+)?)", i)       # 1.4.95 : « gemini-nano-banana-3 » (8 déc. 2026) passe devant
        if nb:
            return (True, 10.0 + float(nb.group(1)), True)
        m = re.search(r"gemini-(\d+(?:\.\d+)?)", i)
        return ("preview" not in i and "exp" not in i, float(m.group(1)) if m else 0, "pro" not in i)
    img = sorted([i for i in ids if i.startswith("gemini") and ("image" in i or "nano-banana" in i) and "imagen" not in i],
                 key=rang, reverse=True)
    impose = REG.modeles("image_gemini") if (REG._en_ligne().get("image_gemini")) else []
    _modeles_trouves["gemini_image"] = impose + [i for i in img if i not in impose] or REG.modeles("image_gemini")
    return _modeles_trouves["gemini_image"]


def _config_image(format_):
    """1.3.9 (Philippe, 26/11 23h49 : images de départ en portrait dans un projet paysage) : le format est imposé à Gemini,
    pas seulement écrit dans la consigne (il suivait le format des fiches)."""
    c = {"responseModalities": ["TEXT", "IMAGE"]}
    if format_ in ("16:9", "9:16", "1:1", "4:3", "3:4"):
        c["imageConfig"] = {"aspectRatio": format_}
    return c


_FORMATS = {"16:9": (1280, 720), "9:16": (720, 1280), "1:1": (1024, 1024), "4:3": (1024, 768), "3:4": (768, 1024)}


def _toile(format_):
    """1.4.5 : une image vide au format voulu, envoyée en dernier : Gemini rend une image de la même forme que la dernière
    image reçue, même quand le modèle ignore le réglage de format (Philippe, 29/11 : images encore en portrait)."""
    from PIL import Image
    import io
    b = io.BytesIO()
    Image.new("RGB", _FORMATS[format_], (255, 255, 255)).save(b, "PNG")
    return b.getvalue()


def _taille(octets):
    from PIL import Image
    import io
    try:
        return Image.open(io.BytesIO(octets)).size
    except Exception:                                    # noqa: BLE001
        return None


def _bon_format(octets, format_):
    """Vrai si l'image a la forme demandée (à 15 % près)."""
    t = _taille(octets)
    if not t or format_ not in _FORMATS:
        return True
    L, H = _FORMATS[format_]
    return abs((t[0] / t[1]) / (L / H) - 1) < 0.15


def _au_format(octets, format_):
    """Dernier recours, gratuit : l'image posée au centre du format voulu, sur un fond flou fait d'elle-même."""
    from PIL import Image, ImageFilter
    import io
    im = Image.open(io.BytesIO(octets)).convert("RGB")
    L, H = _FORMATS[format_]
    fond = im.resize((L, H)).filter(ImageFilter.GaussianBlur(40))
    r = min(L / im.width, H / im.height)
    pt = im.resize((max(1, int(im.width * r)), max(1, int(im.height * r))))
    fond.paste(pt, ((L - pt.width) // 2, (H - pt.height) // 2))
    b = io.BytesIO()
    fond.save(b, "PNG")
    return b.getvalue()


def _forme(format_):
    return {"16:9": "a landscape 16:9 frame (wider than tall)", "9:16": "a portrait 9:16 frame (taller than wide)",
            "1:1": "a square frame", "4:3": "a landscape 4:3 frame", "3:4": "a portrait 3:4 frame"}.get(format_, "")


def _verifier_format(params, octets, format_, modele, delai):
    """1.4.5 : l'image a-t-elle le format du projet ? Sinon une reprise (Gemini prolonge l'image au bon format), puis en
    dernier recours le fond flou. Chaque cas est écrit au journal."""
    from .journal import ecrire
    t = _taille(octets)
    if not format_ or format_ not in _FORMATS or _bon_format(octets, format_):
        ecrire("IA gemini", f"image {t}, modèle {modele}, format {format_ or '-'} : ✓")
        return octets
    ecrire("IA gemini", f"image {t} au lieu de {format_} (modèle {modele}) : reprise au bon format")
    try:
        clef = nettoyer_clef(params.get("clef_gemini", ""))
        parts = [{"inline_data": {"mime_type": type_image(octets), "data": base64.b64encode(octets).decode()}},
                 {"inline_data": {"mime_type": "image/png", "data": base64.b64encode(_toile(format_)).decode()}},
                 {"text": "Recompose the first image as " + _forme(format_) + ", exactly the shape of the second (blank) image: "
                          "same people, same clothes, same place, same light, same moment; extend the scenery on the sides, "
                          "the people whole, uncropped. Photorealistic, clean picture."}]
        d = _http(f"{GEMINI_API}/models/{modele}:generateContent?key={clef}",
                  {"contents": [{"role": "user", "parts": parts}], "generationConfig": _config_image(format_)}, delai=delai)
        for c in d.get("candidates") or []:
            for p in (c.get("content") or {}).get("parts", []):
                data = p.get("inline_data") or p.get("inlineData")
                if data and data.get("data"):
                    nv = base64.b64decode(data["data"])
                    if _bon_format(nv, format_):
                        ecrire("IA gemini", f"reprise au format {format_} : ✓ {_taille(nv)}")
                        return nv
    except ErreurIA as e:
        ecrire("IA gemini", f"reprise au format {format_} : {e}")
    ecrire("IA gemini", f"image posée au format {format_} sur fond flou (dernier recours)")
    return _au_format(octets, format_)


def generer_image(params, consigne, delai=240, format_=None):
    """Image créée par Gemini à partir d'une consigne seule (octets PNG ou JPEG)."""
    clef = nettoyer_clef(params.get("clef_gemini", ""))
    if not clef:
        raise ErreurIA(_("Il faut une clef Gemini (Assistant › Connecter une IA) : Claude ne dessine pas d'image."))
    from . import generateurs_video as GV
    consigne = GV.positiver(consigne)                # 1.4.161 : sans négation (Philippe, 19/12)
    parts = [{"text": consigne}]
    if format_ in _FORMATS:                          # 1.4.5 : la forme voulue, montrée par une toile vide
        parts = [{"inline_data": {"mime_type": "image/png", "data": base64.b64encode(_toile(format_)).decode()}},
                 {"text": consigne + " Output " + _forme(format_) + ", exactly the shape of the blank image; draw nothing of the "
                                     "blank image itself: the picture fills the whole frame."}]
    corps = {"contents": [{"role": "user", "parts": parts}], "generationConfig": _config_image(format_)}
    derniere = None
    for modele in modeles_image_gemini(clef)[:4]:
        try:
            d = _http(f"{GEMINI_API}/models/{modele}:generateContent?key={clef}", corps, delai=delai)
        except ErreurIA as e:
            derniere = e
            if getattr(e, "code", 0) == 400 and corps["generationConfig"].pop("imageConfig", None):
                try:                                  # ancien modèle sans choix de format : on redemande sans
                    d = _http(f"{GEMINI_API}/models/{modele}:generateContent?key={clef}", corps, delai=delai)
                except ErreurIA as e2:
                    derniere = e2
                    continue
            elif getattr(e, "code", 0) == 404 or getattr(e, "code", 0) in TRANSITOIRES:
                continue
            else:
                raise
        for c in d.get("candidates") or []:
            for p in (c.get("content") or {}).get("parts", []):
                data = p.get("inline_data") or p.get("inlineData")
                if data and data.get("data"):
                    dernier.update(moteur="gemini", modele=modele)
                    return _verifier_format(params, base64.b64decode(data["data"]), format_, modele, delai)
        derniere = ErreurIA(_("Gemini n'a pas renvoyé d'image."))
    raise derniere or ErreurIA(_("Aucun modèle Gemini d'image disponible avec cette clef."))



REFUS_IMAGE = {   # 1.1.7 : la raison donnée par Gemini, dite en clair (Philippe, 21/11 22h36 : « Gemini n'a pas renvoyé d'image (?) »)
    "IMAGE_SAFETY": _("Gemini refuse de dessiner cette image : elle ressemblerait à une personne réelle reconnaissable, ou touche "
                      "à un contenu qu'il ne produit pas"),
    "PROHIBITED_CONTENT": _("Gemini juge le contenu interdit (personne réelle, célébrité, contenu protégé…)"),
    "IMAGE_PROHIBITED_CONTENT": _("Gemini juge l'image interdite (personne réelle, célébrité, contenu protégé…)"),
    "SAFETY": _("Gemini a bloqué la demande par prudence"),
    "BLOCKLIST": _("un mot de la demande est sur la liste bloquée de Gemini"),
    "RECITATION": _("l'image copierait une œuvre existante"),
    "IMAGE_RECITATION": _("l'image copierait une œuvre existante"),
    "NO_IMAGE": _("Gemini a répondu sans image"),
    "IMAGE_OTHER": _("Gemini n'a pas pu dessiner cette image"),
    "OTHER": _("Gemini n'a pas pu répondre (raison non donnée)"),
}


def pas_d_image(d):
    """Pourquoi Gemini n'a pas rendu d'image : raison du blocage, fin de réponse, et ce qu'il a écrit à la place."""
    pf = (d or {}).get("promptFeedback") or {}
    raisons, textes = [], []
    if pf.get("blockReason"):
        raisons.append(pf["blockReason"])
    for c in (d or {}).get("candidates") or []:
        if c.get("finishReason") and c["finishReason"] not in ("STOP",):
            raisons.append(c["finishReason"])
        textes += [p.get("text", "") for p in (c.get("content") or {}).get("parts", []) if p.get("text")]
    clair = next((REFUS_IMAGE[r] for r in raisons if r in REFUS_IMAGE), "")
    code = ", ".join(dict.fromkeys(raisons)) or "?"
    dit = " ".join(textes).strip()[:300]
    msg = _("Gemini n'a pas renvoyé d'image ({raison}).", raison=code)
    if clair:
        msg += " " + clair + "."
    if dit:
        msg += " " + _("Sa réponse : « {t} »", t=dit)
    if (not clair and not dit) or set(raisons) & {"IMAGE_OTHER", "NO_IMAGE", "OTHER", "IMAGE_SAFETY"}:
        msg += " " + _("Réessayez ; si cela recommence avec des photos, c'est souvent la ressemblance avec une personne réelle qui "
                       "bloque : essayez « Inventé » avec une description.")
    return msg


COMPOSITEURS = ("gemini", "grok")
PRIX_IMAGE_GROK = 0.04                               # Grok Imagine Image 2.0, prix publié par xAI


def _gemini_recent(modele):
    """1.4.52 : les modèles d'image Gemini 3 et suivants prennent jusqu'à 14 images de référence (2.5 : 3 conseillées)."""
    m = re.search(r"gemini-(\d+)", modele or "")
    return bool(m and int(m.group(1)) >= 3)


def max_refs_image(params, moteur="gemini"):
    """1.4.52 (Philippe, 05/12 : « passer à 8 images de référence pour composer les images de départ ») : combien d'images de
    référence partent pour composer une image : Grok Imagine Image 5 ; Gemini 8 avec un modèle récent, 4 sinon."""
    if moteur == "grok":
        return 5
    clef = nettoyer_clef(params.get("clef_gemini", ""))
    try:
        premier = modeles_image_gemini(clef)[0] if clef else ""
    except Exception:                                # noqa: BLE001
        premier = ""
    return 8 if _gemini_recent(premier) else 4


def generer_image_refs(params, consigne, images, delai=240, format_=None, legendes=None, moteur="gemini"):
    """Image créée par Gemini à partir d'une consigne et d'images de référence (personnes, lieu) : octets PNG ou JPEG.
    legendes (1.4.28) : ce qu'est chaque image (« fiche de Character A », « LE lieu ») ; avant, les images partaient sans un
    mot et Gemini devinait laquelle était le lieu. moteur (1.4.52) : "grok" pour Grok Imagine Image (clef xAI)."""
    if moteur == "grok":
        return generer_image_refs_grok(params, consigne, images, delai, format_, legendes)
    clef = nettoyer_clef(params.get("clef_gemini", ""))
    if not clef:
        raise ErreurIA(_("Il faut une clef Gemini (Assistant › Connecter une IA) : Claude ne dessine pas d'image."))
    fichiers = []
    for chemin in images:
        with open(chemin, "rb") as f:
            fichiers.append(f.read())
    from . import generateurs_video as GV
    consigne = GV.positiver(consigne)                # 1.4.161 : sans négation (Philippe, 19/12)
    if format_ in _FORMATS:                          # 1.4.5 : la forme voulue, montrée par une toile vide en dernier
        consigne = consigne + " Output " + _forme(format_) + ", exactly the shape of the LAST image (blank): it only gives " \
                              "the frame shape; the picture fills the whole frame."

    def corps_pour(combien):
        """1.4.52 : 8 images de référence pour un modèle récent, 4 pour un ancien (essayé en repli)."""
        parts = []
        for rang, donnees in enumerate(fichiers[:combien]):
            if legendes and rang < len(legendes) and legendes[rang]:
                parts.append({"text": f"Reference image {rang + 1}: {legendes[rang]}"})
            parts.append({"inline_data": {"mime_type": type_image(donnees), "data": base64.b64encode(donnees).decode()}})
        if format_ in _FORMATS:
            parts.append({"inline_data": {"mime_type": "image/png", "data": base64.b64encode(_toile(format_)).decode()}})
        parts.append({"text": consigne})
        return {"contents": [{"role": "user", "parts": parts}], "generationConfig": _config_image(format_)}
    derniere = None
    for modele in modeles_image_gemini(clef)[:4]:
        corps = corps_pour(8 if _gemini_recent(modele) else 4)
        try:
            d = _http(f"{GEMINI_API}/models/{modele}:generateContent?key={clef}", corps, delai=delai)
        except ErreurIA as e:
            derniere = e
            if getattr(e, "code", 0) == 400 and corps["generationConfig"].pop("imageConfig", None):
                try:                                  # ancien modèle sans choix de format : on redemande sans
                    d = _http(f"{GEMINI_API}/models/{modele}:generateContent?key={clef}", corps, delai=delai)
                except ErreurIA as e2:
                    derniere = e2
                    continue
            elif getattr(e, "code", 0) == 404 or getattr(e, "code", 0) in TRANSITOIRES:
                continue
            else:
                raise
        for c in d.get("candidates") or []:
            for p in (c.get("content") or {}).get("parts", []):
                data = p.get("inline_data") or p.get("inlineData")
                if data and data.get("data"):
                    dernier.update(moteur="gemini", modele=modele)
                    return _verifier_format(params, base64.b64decode(data["data"]), format_, modele, delai)
        derniere = ErreurIA(pas_d_image(d))
    raise derniere or ErreurIA(_("Aucun modèle Gemini d'image disponible avec cette clef."))

def generer_image_refs_grok(params, consigne, images, delai=240, format_=None, legendes=None):
    """1.4.52 (Philippe, 05/12 : « Gemini ou Grok pour composer les images de départ ? ») : la même composition par Grok
    Imagine Image 2.0 (API officielle de xAI, /v1/images/edits, 5 images au plus, environ 0,04 $). Même famille que la vidéo
    Grok, même clef. Consigne dite par l'affirmative (Grok retient les mots des négations)."""
    import os
    from . import generateurs_video as GV
    cle = GV.clef(params, "xai")
    if not cle:
        raise ErreurIA(_("Il faut une clef xAI (Préférences › IA) pour composer l'image avec Grok."))
    images = [x for x in images if x and os.path.exists(x)][:5]
    lignes = [f"<IMAGE_{k}> is {legendes[k]}" for k in range(len(images)) if legendes and k < len(legendes) and legendes[k]]
    texte = GV.positiver(consigne)
    if lignes:
        texte = "\n".join(lignes) + "\n" + texte
    modele = REG.modele("image_grok", params, cle) or MODELE_IMAGE_GROK      # 1.4.144 : le plus récent ouvert à la clef
    corps = {"model": modele, "prompt": texte[:8000], "response_format": "b64_json"}
    if len(images) == 1:
        corps["image"] = {"type": "image_url", "url": GV.image_xai(images[0])}
    elif images:
        corps["images"] = [{"type": "image_url", "url": GV.image_xai(x)} for x in images]
    if format_ in ("16:9", "9:16", "1:1", "4:3", "3:4"):
        corps["aspect_ratio"] = format_
    try:
        d = GV._http_xai(f"{GV.XAI}/v1/images/edits" if images else f"{GV.XAI}/v1/images/generations", cle, corps, delai=delai)
    except Exception as e:                           # noqa: BLE001
        raise ErreurIA(str(e)) from e
    for x in d.get("data") or []:
        if x.get("b64_json"):
            octets = base64.b64decode(x["b64_json"])
        elif x.get("url"):
            with urllib.request.urlopen(urllib.request.Request(x["url"], headers={"User-Agent": "PhilCut"}), timeout=120) as r:
                octets = r.read()
        else:
            continue
        dernier.update(moteur="grok", modele=modele)
        return _verifier_format(params, octets, format_, modele, delai) if format_ else octets
    raise ErreurIA(_("Grok n'a renvoyé aucune image : {r}", r=str(d)[:200]))


MODELE_IMAGE_GROK = REG.modele("image_grok")


def retoucher_image(params, png, consigne, zones_png=None, delai=240, modeles=None):
    """Envoie l'image (PNG) et la consigne a Gemini, qui renvoie l'image modifiee (octets PNG ou JPEG).
    zones_png : la meme image avec les zones entourees et numerotees (la consigne dit quoi faire de chacune).
    Claude ne sait pas produire d'image : seul Gemini est utilise ici."""
    clef = nettoyer_clef(params.get("clef_gemini", ""))
    if not clef:
        raise ErreurIA(_("Il faut une clef Gemini (Edition › Préférences › IA) : Claude ne sait pas modifier une image."))
    from . import generateurs_video as GV
    consigne = GV.positiver(consigne)                # 1.4.161 : sans négation (Philippe, 19/12)
    parts = [{"inline_data": {"mime_type": type_image(png), "data": base64.b64encode(png).decode()}}]
    if zones_png:
        parts.append({"inline_data": {"mime_type": type_image(zones_png), "data": base64.b64encode(zones_png).decode()}})
    parts.append({"text": consigne})
    corps = {"contents": [{"role": "user", "parts": parts}],
             "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}}
    from .journal import ecrire
    derniere = None
    rapporter(_("Recherche des modèles d'image proposés par votre clef Gemini..."))
    liste = list(modeles or []) + [m for m in modeles_image_gemini(clef)[:4] if m not in (modeles or [])]
    rapporter(_("Modèles à essayer, dans l'ordre : {l}", l=", ".join(liste)))
    poids = len(png) + len(zones_png or b"")
    refus = []
    for modele in liste:
        rapporter(_("→ Envoi à {m} : image {t}{z}, consigne de {n} caractères. Gemini travaille "
                    "(souvent 10 à 60 s)...", m=modele, t=_taille(poids),
                    z=_(" + plan des zones") if zones_png else "", n=len(consigne)))
        try:
            t0 = time.monotonic()
            d = _http(f"{GEMINI_API}/models/{modele}:generateContent?key={clef}", corps, delai=delai)
            for c in d.get("candidates") or []:
                for p in (c.get("content") or {}).get("parts", []):
                    data = p.get("inline_data") or p.get("inlineData")
                    if data and data.get("data"):
                        ecrire("IA gemini", f"image modifiée en {time.monotonic() - t0:.1f} s, modèle {modele}")
                        rapporter(_("✓ Image modifiée reçue de {m}.", m=modele))
                        dernier.update(moteur="gemini", modele=modele)
                        return base64.b64decode(data["data"])
            texte = " ".join(p.get("text", "") for c in d.get("candidates") or [] for p in (c.get("content") or {}).get("parts", []))
            raison = (d.get("promptFeedback") or {}).get("blockReason") or texte.strip()[:200] or "?"
            raise ErreurIA(_("Gemini n'a pas renvoyé d'image ({raison}).", raison=raison))
        except ErreurIA as e:
            code = getattr(e, "code", 0)
            if code in (400, 403) and "API key" in str(e):
                raise ErreurIA(_("Clef Gemini refusée : vérifiez-la dans Edition › Préférences › IA."))
            ecrire("IA gemini", f"image, modèle {modele} : {e}")
            derniere = e
            refus.append((modele, getattr(e, "clair", "") or str(e)[:160]))
            if code == 404 or code in TRANSITOIRES or getattr(e, "delai", False):
                if modele != liste[-1]:
                    rapporter(_("→ On essaie le modèle suivant."))
                continue
            rapporter(_("✕ {e}", e=texte_erreur(e)[:300]))
            raise
    if refus:
        raise ErreurIA(_("Gemini a refusé la demande sur les modèles d'image essayés :") + "\n" +
                       "\n".join(f"• {m} : {r}" for m, r in refus))
    raise derniere or ErreurIA(_("Aucun modèle Gemini d'image disponible avec cette clef."))


def _octets_image(i):
    if isinstance(i, (bytes, bytearray)):
        return bytes(i)
    from .assistant_creation import _jpeg
    return _jpeg(str(i))


def _appel(m, clef, params, consignes, texte, images, max_jetons, json_attendu):
    if m == "claude":
        return _claude(clef, params, consignes, texte, images, max_jetons)
    if m == "grok":
        return _grok(clef, params, consignes, texte, images, max_jetons, json_attendu)
    return _gemini(clef, params, consignes, texte, images, max_jetons, json_attendu)


XAI_API = "https://api.x.ai/v1"


def _modele_grok(clef):
    """Le modèle de texte Grok le plus récent (liste des modèles de la clef), gardé ; « grok-4 » à défaut."""
    if "grok" in _modeles_trouves:
        return _modeles_trouves["grok"]
    choix = REG.modele("texte_grok")
    try:
        d = _http(f"{XAI_API}/models", None, {"Authorization": f"Bearer {clef}"}, methode="GET")
        ids = [x.get("id", "") for x in d.get("data") or [] if isinstance(x, dict)]
        ids = [i for i in ids if i.startswith("grok") and not any(k in i for k in ("image", "video", "imagine"))]

        def cle(i):
            nums = [int(n) for n in re.findall(r"\d+", i)[:2]]
            return (nums, "mini" not in i, "fast" not in i)
        if ids:
            choix = max(ids, key=cle)
    except Exception:      # noqa: BLE001 : la liste n'est pas lisible : le modèle par défaut
        pass
    _modeles_trouves["grok"] = choix
    return choix


def _grok(clef, params, consignes, texte, images, max_jetons, json_attendu=False):
    """1.4.64 : Grok (xAI) pour le texte, format de discussion compatible OpenAI ; images en data:URL."""
    contenu = [{"type": "image_url", "image_url": {"url": f"data:{type_image(i)};base64,{base64.b64encode(i).decode()}"}}
               for i in images or []]
    contenu.append({"type": "text", "text": texte})
    corps = {"model": _modele_grok(clef), "max_tokens": max_jetons,
             "messages": [{"role": "system", "content": consignes}, {"role": "user", "content": contenu}]}
    if json_attendu:
        corps["response_format"] = {"type": "json_object"}
    rapporter(_("→ Envoi à Grok, modèle {m}, attente de la réponse...", m=corps["model"]))
    try:
        d = _http(f"{XAI_API}/chat/completions", corps, {"Authorization": f"Bearer {clef}"})
    except ErreurIA as e:
        if getattr(e, "code", 0) in (401, 403):
            raise ErreurIA(_("Clef xAI refusée ({detail}). Vérifiez-la dans Edition › Préférences › IA (console.x.ai, avec du crédit).",
                             detail=str(e)[:160]))
        raise
    ch = (d.get("choices") or [{}])[0]
    dernier["coupe"] = ch.get("finish_reason") == "length"
    return (ch.get("message") or {}).get("content") or ""


def demander(params, consignes, texte, images=None, json_attendu=False, max_jetons=4000, moteurs_choisis=None):
    """Texte (ou objet JSON si json_attendu) renvoye par le premier moteur qui repond. Images : octets, ou chemins de
    fichiers (1.1.11 : lus et réduits en JPEG ici ; un chemin passé tel quel faisait « string argument without an encoding »)."""
    if images:
        images = [_octets_image(i) for i in images if i]
    ms = moteurs_choisis if moteurs_choisis is not None else moteurs(params)
    if not ms:
        raise ErreurIA(_("Aucune clef d'IA : renseignez votre clef Claude ou Gemini dans Edition › Préférences › IA."))
    if json_attendu:
        consignes += "\n\nRéponds uniquement par un objet JSON valide, sans texte autour ni balises de code."
    derniere = None
    from .journal import ecrire
    for m, clef in ms:
        import time as _t
        debut = _t.time()
        try:
            r = _appel(m, clef, params, consignes, texte, images, max_jetons, json_attendu)
            dernier.update(moteur=m, modele=_modeles_trouves.get(m, "?"), secours=m != ms[0][0], premier=ms[0][0])
            ecrire("IA " + m, f"réponse en {_t.time() - debut:.1f} s, modèle {_modeles_trouves.get(m, '?')}, "
                              f"{len(texte)} car. envoyés{', ' + str(len(images)) + ' image(s)' if images else ''}")
            if json_attendu:
                try:
                    return lire_json(r)
                except ErreurIA:
                    # 0.9.96 : une réponse mal formée : noté au journal (début et fin), puis une seconde demande, plus large
                    ecrire("IA " + m, f"JSON illisible ({len(r or '')} car.) : {str(r)[:200]!r} … {str(r)[-120:]!r}")
                    r = _appel(m, clef, params, consignes + "\n\nATTENTION : ta réponse précédente n'était pas un JSON valide et "
                               "complet. Réponds par un JSON court, valide, complet.", texte, images, max_jetons * 2, json_attendu)
                    return lire_json(r)
            return r.strip()
        except ErreurIA as e:
            ecrire("IA " + m, f"✕ après {_t.time() - debut:.1f} s : {e}")
            derniere = e
            passager = getattr(e, "code", 0) in TRANSITOIRES or getattr(e, "delai", False)
            if params.get("ia_moteur") != "deux" and not passager and moteurs_choisis is None:
                break                                    # surcharge passagere : on passe a l'autre IA si elle a une clef
    raise derniere


def lire_json(texte):
    if isinstance(texte, (dict, list)):        # demander(..., json_attendu=True) renvoie déjà l'objet
        return texte
    t = (texte or "").strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        return json.loads(t)
    except ValueError:
        m = re.search(r"[\[{].*[\]}]", t, re.S)
        if m:
            try:
                return json.loads(m.group())
            except ValueError:
                pass
    reparee = reparer_json(t)                   # 0.9.96 : virgules en trop, guillemets typographiques, fin coupée
    if reparee is not None:
        return reparee
    raise ErreurIA(_("Réponse de l'IA illisible."))


def reparer_json(t):
    """Essaie de remettre d'aplomb un JSON presque juste : virgule avant } ou ], guillemets “ ”, réponse coupée en route
    (chaîne et accolades refermées). Renvoie l'objet, ou None."""
    debut = min([i for i in (t.find("{"), t.find("[")) if i >= 0] or [-1])
    if debut < 0:
        return None
    t = t[debut:].replace("“", '"').replace("”", '"')
    t = re.sub(r",\s*([}\]])", r"\1", t)
    try:
        return json.loads(t)
    except ValueError:
        pass
    pile, chaine, echap = [], False, False
    for c in t:
        if chaine:
            if echap:
                echap = False
            elif c == "\\":
                echap = True
            elif c == '"':
                chaine = False
        elif c == '"':
            chaine = True
        elif c in "{[":
            pile.append("}" if c == "{" else "]")
        elif c in "}]" and pile:
            pile.pop()
    fin = t + ('"' if chaine else "")
    fin = re.sub(r",\s*$", "", fin.rstrip())
    fin = re.sub(r',\s*"[^"]*"\s*:?\s*$', "", fin)       # une clef commencée sans valeur
    try:
        return json.loads(fin + "".join(reversed(pile)))
    except ValueError:
        return None


def texte_document(doc, max_car=120000):
    """Texte d'un document pour l'IA, tronque si tres long (conserve pour les sous-titres et transcriptions)."""
    morceaux, n = [], 0
    for i, p in enumerate(doc):
        t = p.get_text("text").strip()
        if t:
            morceaux.append(f"--- Page {i + 1} ---\n{t}")
            n += len(t)
            if n > max_car:
                morceaux.append(_("[... document tronqué ...]"))
                break
    return "\n\n".join(morceaux)


# 0.9.96 : chaque image Gemini réussie est notée (environ 0,04 $) dans « dépensé ce mois par PhilCut »
def _compter_image(f):
    def g(*a, **k):
        r = f(*a, **k)
        try:
            from .credit_ia import noter_depense
            noter_depense("google", 0.04)
        except Exception:      # noqa: BLE001
            pass
        return r
    g.__wrapped__ = f
    return g


generer_image = _compter_image(generer_image)
generer_image_refs = _compter_image(generer_image_refs)
retoucher_image = _compter_image(retoucher_image)
