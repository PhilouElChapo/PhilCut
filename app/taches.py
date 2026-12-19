"""Taches de fond (QThread) : import des medias, proxys, vignettes, export, assistant, IA.

Une Tache execute `fonction(tache)` dans un fil ; la fonction appelle tache.avancer(fraction, texte) et teste
tache.arret. La fenetre affiche la progression dans un encart non bloquant (voir fenetre.Encart)."""
import traceback

from PySide6.QtCore import QThread, Signal


_EN_COURS = set()          # 0.9.51 : toute tâche lancée est gardée ici jusqu'à sa vraie fin


class FilProtege(QThread):
    """Tout fil de PhilCut en hérite (garde-fou G2) : jamais détruit en plein travail (sinon Qt arrête tout PhilCut :
    « QThread: Destroyed while thread is still running », code 0xc0000409 dans Qt6Core.dll), et jamais relâché
    pendant l'appel de son propre signal « finished »."""

    def start(self, *a):
        if self not in _EN_COURS:
            _EN_COURS.add(self)
            self.finished.connect(self._liberer)
        super().start(*a)

    def _liberer(self):
        self.wait(5000)
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, lambda t=self: _EN_COURS.discard(t))


class Tache(FilProtege):
    progression = Signal(float, str)       # 0..1, texte
    fini = Signal(object, object)          # resultat, erreur (None si tout va bien)

    def __init__(self, fonction, titre=""):
        super().__init__()
        self.fonction = fonction
        self.titre = titre
        self.arret = False
        self.resultat = None
        self.erreur = None
        self.dernier = (0.0, "")              # dernière progression : pour dire ce qui est en cours (fermeture…)

    def avancer(self, fraction, texte=""):
        f = max(0.0, min(1.0, float(fraction)))
        self.dernier = (f, texte or self.dernier[1])
        self.progression.emit(f, texte)

    def lier(self, objet):
        """La tâche appartient à cet objet (fenêtre, volet, barre du bas) : s'il disparaît, elle est arrêtée et ne prévient
        plus personne (sinon sa fin appellerait un objet détruit)."""
        try:
            objet.destroyed.connect(self._orpheline)
        except (AttributeError, RuntimeError):
            pass
        return self

    def _orpheline(self, *_a):
        self.arret = True
        for sig in (self.fini, self.progression):
            try:
                sig.disconnect()
            except (RuntimeError, TypeError):
                pass

    def stopper(self):
        self.arret = True

    def arret_demande(self):
        return self.arret

    def run(self):
        try:
            self.resultat = self.fonction(self)
        except Exception as e:          # noqa: BLE001 : l'erreur remonte a l'interface
            self.erreur = e
            self.trace = traceback.format_exc()
            discret = False
            if getattr(self, "reseau_discret", False):
                try:
                    from .reseau import erreur_reseau
                    discret = erreur_reseau(e)
                except Exception:   # noqa: BLE001
                    discret = False
            if not isinstance(e, InterruptedError) and not discret:   # 0.9.51 : le détail va au journal des plantages
                try:
                    from .journal import _ecrire_plantage
                    import time as _t
                    _ecrire_plantage(f"{_t.strftime('%Y-%m-%d %H:%M:%S')}  ERREUR dans « {self.titre} »\n{self.trace}")
                except Exception:   # noqa: BLE001
                    pass
        self.fini.emit(self.resultat, self.erreur)


class ListeTaches(list):
    """Liste des tâches d'une fenêtre : chaque tâche ajoutée lui est liée (fenêtre détruite → tâche arrêtée, débranchée)."""

    def __init__(self, proprietaire):
        super().__init__()
        self._proprio = proprietaire

    def append(self, t):
        if hasattr(t, "lier"):
            t.lier(self._proprio)
        super().append(t)


def texte_erreur(e):
    """Le message d'une erreur, jamais vide (certaines erreurs n'ont pas de texte : on dit au moins leur nature)."""
    from .langue import _
    t = str(e or "").strip()
    credit = credit_epuise(t)
    if credit:
        return credit
    return t or _("erreur {n} sans message (détail : Outils › Journal des plantages et erreurs)", n=type(e).__name__)


def credit_epuise(t):
    """0.9.94 : un service payant qui refuse faute de crédit, dit en clair avec l'endroit où recharger ; sinon ""."""
    from .langue import _
    b = (t or "").lower()
    if "prepayment credits are depleted" in b or ("402" in b and ("gemini" in b or "ai.studio" in b or "billing" in b)):
        return _("Crédit Gemini épuisé (prépaiement de Google AI Studio) : rien n'a été fait ni facturé. Rechargez-le sur "
                 "https://aistudio.google.com (Facturation, « Billing »), puis recommencez.")
    if "credit balance is too low" in b:
        return _("Crédit Claude épuisé : rien n'a été fait ni facturé. Rechargez-le sur https://console.anthropic.com "
                 "(Billing), puis recommencez.")
    if "exhausted balance" in b or ("fal" in b and ("user is locked" in b or "insufficient" in b and "balance" in b)):
        return _("Crédit fal.ai épuisé : rien n'a été fait ni facturé. Rechargez-le sur https://fal.ai/dashboard/billing, puis "
                 "recommencez.")
    if "solde higgsfield épuisé" in b or "higgsfield balance exhausted" in b:
        return _("Crédit Higgsfield épuisé : rien n'a été fait ni facturé. Rechargez-le sur https://open.higgsfield.ai, puis "
                 "recommencez.")
    if "crédit heygen épuisé" in b or "heygen credit exhausted" in b:
        return _("Crédit HeyGen épuisé : rien n'a été rendu ni facturé. Rechargez votre crédit API sur https://app.heygen.com "
                 "(Paramètres › API), puis recommencez.")
    return ""


def importer_media(tache, chemin, params, avec_proxy=True):
    """Fiche technique + proxy + bande de vignettes + forme d'onde + niveaux ; renvoie le dictionnaire du media."""
    import os
    from . import moteur
    from .config import dossier_donnees
    tache.avancer(0.02, os.path.basename(chemin))
    fiche = moteur.sonder(chemin)
    out = {"fiche": fiche, "proxy": "", "vignettes": "", "onde": [], "niveaux": None}
    genre = fiche.get("genre")
    if genre in ("video", "audio"):
        try:
            out["niveaux"] = moteur.niveaux(chemin)
        except moteur.ErreurMoteur:
            pass
    d = os.path.join(dossier_donnees(), "vignettes")
    os.makedirs(d, exist_ok=True)
    cle = os.path.basename(moteur.chemin_proxy(chemin, params))[:-4]
    if genre == "video":
        try:                                   # 1.4.78 : HDR ou Log, pour prévenir à l'import
            from .fiche import mode_couleur
            fiche["mode_couleur"] = mode_couleur(chemin, fiche)
        except Exception:      # noqa: BLE001
            pass
        try:
            png = moteur.vignettes(chemin, n=24, hauteur=60, duree=fiche.get("duree") or 1)
            vp = os.path.join(d, cle + ".png")
            with open(vp, "wb") as f:
                f.write(png)
            out["vignettes"] = vp
        except moteur.ErreurMoteur:
            pass
        tache.avancer(0.15, os.path.basename(chemin))
        if fiche.get("audio"):
            out["onde"] = moteur.forme_onde(chemin, 1200)
        if avec_proxy and params.get("proxys", True):
            def prog(f):
                tache.avancer(0.2 + 0.8 * f, os.path.basename(chemin))
            out["proxy"] = moteur.proxy(chemin, params, fiche, progression=prog, arret=lambda: tache.arret)
    elif genre == "audio":
        out["onde"] = moteur.forme_onde(chemin, 1200)
    elif genre == "image":
        try:
            png = moteur.image(chemin, 0, 240)
            vp = os.path.join(d, cle + ".png")
            with open(vp, "wb") as f:
                f.write(png)
            out["vignettes"] = vp
        except moteur.ErreurMoteur:
            pass
    tache.avancer(1.0, os.path.basename(chemin))
    return out
