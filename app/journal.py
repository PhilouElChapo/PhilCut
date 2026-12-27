"""Journal des echanges (Drives, NAS, FTP, IA, autorisations) garde dans un fichier, pour retrouver ce qui
s'est passe apres coup. Mots de passe, codes et jetons masques. Taille limitee : le plus ancien est jete."""
import os, threading, time

TAILLE_MAX = 2 * 1024 * 1024
_verrou = threading.Lock()


def chemin():
    from .config import dossier_donnees
    d = os.path.join(dossier_donnees(), "journaux")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "echanges.log")


def chemin_motion():
    """1.4.190 (Philippe, 23/12 : « tu peux me dire où on a les logs ») : les constructions d'animations, à part."""
    return os.path.join(os.path.dirname(chemin()), "motion_design.log")


def noter_motion(texte):
    try:
        from .distant import masquer
        p = chemin_motion()
        with _verrou:
            if os.path.exists(p) and os.path.getsize(p) > TAILLE_MAX:
                os.replace(p, p + ".1")
            with open(p, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {masquer(str(texte))}\n")
    except Exception:
        pass                                       # le journal ne doit jamais faire échouer une construction


def ecrire(source, texte):
    """Ajoute une ligne : date, origine (Google Drive, NAS..., IA), texte masque."""
    try:
        from .distant import masquer
        ligne = f"{time.strftime('%Y-%m-%d %H:%M:%S')}  [{source}]  {masquer(str(texte))}\n"
        with _verrou:
            p = chemin()
            if os.path.exists(p) and os.path.getsize(p) > TAILLE_MAX:
                ancien = p + ".1"
                if os.path.exists(ancien):
                    os.remove(ancien)
                os.replace(p, ancien)
            with open(p, "a", encoding="utf-8") as f:
                f.write(ligne)
    except Exception:
        pass                                       # le journal ne doit jamais faire echouer une operation


def noter_version(version):
    """Au demarrage : note la version lancee et, si elle a change depuis la fois precedente, la mise a jour faite."""
    try:
        f = os.path.join(os.path.dirname(chemin()), "derniere_version.txt")
        avant = open(f, encoding="utf-8").read().strip() if os.path.exists(f) else ""
        if avant and avant != version:
            ecrire("mise a jour", f"PhilCut {avant} -> {version} : mise a jour faite, nouvelle version lancee")
        elif not avant:
            ecrire("mise a jour", f"PhilCut {version} lance (premiere fois sur ce poste)")
        with open(f, "w", encoding="utf-8") as g:
            g.write(version)
    except Exception:
        pass



# ------------------------------------------------------------------ 1.4.104 : appels IA dans le journal
_IA = {"fal.run": "fal.ai", "fal.ai": "fal.ai", "fal.media": "fal.ai", "x.ai": "xAI", "googleapis.com": "Google",
       "higgsfield.ai": "Higgsfield", "heygen.com": "HeyGen", "anthropic.com": "Claude", "modal.run": "Modal",
       "openai.com": "OpenAI", "elevenlabs.io": "ElevenLabs", "replicate.com": "Replicate"}
_derniers = {}


def source_ia(url):
    """Le fournisseur d'IA d'une adresse (None si ce n'est pas une IA : pCloud, Drive… ont leur propre journal)."""
    from urllib.parse import urlsplit
    hote = (urlsplit(url).hostname or "").lower()
    return next((nom for dom, nom in _IA.items() if hote == dom or hote.endswith("." + dom)), None)


def installer_suivi_http():
    """1.4.104 (Philippe, 11/12 23h03 : un plan 3D « à 10 minutes et rien », et le journal ne montrait que pCloud) : chaque
    appel à une IA est noté (méthode, adresse sans paramètres, réponse, durée). Les attentes répétées (état d'une file) ne
    sont notées qu'une fois par minute. Aucun contenu, aucune clef : seulement l'adresse sans « ? »."""
    import urllib.request
    if getattr(urllib.request.urlopen, "_suivi", False):
        return
    origine = urllib.request.urlopen

    def suivi(url, *a, **k):
        adresse = url.full_url if hasattr(url, "full_url") else str(url)
        src = source_ia(adresse)
        if not src:
            return origine(url, *a, **k)
        methode = url.get_method() if hasattr(url, "get_method") else "GET"
        court = adresse.split("?", 1)[0]
        attente = court.endswith("/status")
        maintenant = time.time()
        noter = not attente or maintenant - _derniers.get(court, 0) > 60
        debut = maintenant
        try:
            r = origine(url, *a, **k)
        except Exception as e:
            code = getattr(e, "code", None)
            ecrire(src, f"→ {methode} {court}  ← 308 (morceau reçu, la suite est attendue)" if code == 308 and methode == "PUT" else
                   f"→ {methode} {court}  ✗ {code or type(e).__name__} {str(e)[:160]}")
            raise
        if noter:
            _derniers[court] = maintenant
            ecrire(src, f"→ {methode} {court}  ← {getattr(r, 'status', '?')} ({time.time() - debut:.1f} s)")
        return r
    suivi._suivi = True
    urllib.request.urlopen = suivi

# ------------------------------------------------------------------ plantages et erreurs (0.9.50)
_fichier_plantage = None


def chemin_plantages():
    return os.path.join(os.path.dirname(chemin()), "plantages.log")


def _ecrire_plantage(texte):
    try:
        p = chemin_plantages()
        with _verrou:
            if os.path.exists(p) and os.path.getsize(p) > TAILLE_MAX:
                os.replace(p, p + ".1")
            with open(p, "a", encoding="utf-8") as f:
                f.write(texte)
    except Exception:       # noqa: BLE001
        pass


def surveiller_plantages(version):
    """Note dans journaux/plantages.log : les erreurs Python (avec la pile d'appels, même dans les tâches), les messages
    graves de Qt, et — grâce à faulthandler — la pile au moment d'un plantage brutal (fenêtre qui disparaît, « a cessé de
    fonctionner »). Rien n'est envoyé : c'est un fichier à me transmettre (Outils › Journal des plantages)."""
    global _fichier_plantage
    import faulthandler, platform, sys, traceback
    entete = f"\n===== {time.strftime('%Y-%m-%d %H:%M:%S')}  PhilCut {version}  {platform.platform()}  Python {platform.python_version()}\n"
    try:
        _fichier_plantage = open(chemin_plantages(), "a", encoding="utf-8")
        _fichier_plantage.write(entete + "démarrage\n")
        _fichier_plantage.flush()
        faulthandler.enable(file=_fichier_plantage, all_threads=True)
    except Exception:       # noqa: BLE001
        _fichier_plantage = None

    ancien = sys.excepthook

    def crochet(t, v, tb):
        _ecrire_plantage(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  ERREUR\n" + "".join(traceback.format_exception(t, v, tb)))
        try:
            ancien(t, v, tb)
        except Exception:   # noqa: BLE001
            pass
    sys.excepthook = crochet
    import threading

    def crochet_fil(a):
        _ecrire_plantage(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  ERREUR (tâche {getattr(a.thread, 'name', '?')})\n" +
                         "".join(traceback.format_exception(a.exc_type, a.exc_value, a.exc_traceback)))
    threading.excepthook = crochet_fil
    _calmer_dialogues_windows()
    try:
        from PySide6.QtCore import QtMsgType, qInstallMessageHandler

        def qt(mode, contexte, message):
            if mode in (QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
                _ecrire_plantage(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  Qt : {message}\n")
        qInstallMessageHandler(qt)
    except Exception:       # noqa: BLE001
        pass


def fin_normale():
    """Fermeture normale : notée, pour distinguer un plantage d'une sortie voulue en lisant le journal. Le surveillant de
    plantages est ensuite coupé : une tâche réseau interrompue par la sortie voulue (os._exit) n'est pas un plantage
    (0.9.71 : « access violation » noté à tort à « Installer et redémarrer »)."""
    if _fichier_plantage:
        try:
            _fichier_plantage.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  fermeture normale\n")
            _fichier_plantage.flush()
        except Exception:   # noqa: BLE001
            pass
    try:
        import faulthandler
        faulthandler.disable()
    except Exception:       # noqa: BLE001
        pass


class _SansSurveillance:
    """Le temps d'une fenêtre de fichiers de Windows : ses composants (COM, extensions de l'Explorateur) lèvent et
    rattrapent eux-mêmes des exceptions (ex. 0x80040155) que faulthandler écrit comme des « Windows fatal exception »
    alors que rien ne plante. On ne surveille pas pendant ces quelques secondes."""

    def __enter__(self):
        import faulthandler
        self.actif = faulthandler.is_enabled()
        if self.actif:
            faulthandler.disable()

    def __exit__(self, *a):
        if self.actif and _fichier_plantage:
            import faulthandler
            try:
                faulthandler.enable(file=_fichier_plantage, all_threads=True)
            except Exception:   # noqa: BLE001
                pass
        return False


def _calmer_dialogues_windows():
    import sys
    if not sys.platform.startswith("win"):
        return
    try:
        from PySide6.QtWidgets import QFileDialog
    except Exception:       # noqa: BLE001
        return
    for nom in ("getOpenFileName", "getOpenFileNames", "getSaveFileName", "getExistingDirectory", "getOpenFileUrl",
                "getSaveFileUrl", "getExistingDirectoryUrl"):
        f = getattr(QFileDialog, nom, None)
        if f is None or getattr(f, "_philcut", False):
            continue

        def enveloppe(*a, _f=f, **k):
            with _SansSurveillance():
                return _f(*a, **k)
        enveloppe._philcut = True
        setattr(QFileDialog, nom, staticmethod(enveloppe))
