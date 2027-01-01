"""Fenêtre de l'assistant de création : de l'idée au résultat (0.9.79, méthode commune en 0.9.80).

On dit en quelques mots ce que l'on veut ; l'assistant en déduit le genre (suite d'un plan, scène, musique ou chanson),
les éléments nécessaires et le déroulé, tout pré-rempli. Chaque élément est une carte où l'on choisit d'où il vient (dans
l'image, une photo, un morceau à moi, en ligne, le décrire, la liste, l'inventer…), chaque possibilité expliquée ; tout
texte peut être amélioré par l'IA (les deux versions sont montrées). Voir assistant_idee.py (la méthode, la musique) et
assistant_creation.py (la vidéo). Le mode manuel (Séquence IA, Fabrique musique) reste à un clic, pré-rempli."""
import copy
import html
import os
import time

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QIcon, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QGridLayout, QHBoxLayout,
                               QHeaderView, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox,
                               QPlainTextEdit, QPushButton, QRadioButton, QScrollArea, QStackedWidget, QTableWidget, QTableWidgetItem, QSpinBox, QVBoxLayout, QWidget)

from . import assistant_creation as A
from . import assistant_idee as I
from . import sequence_ia as Q
from . import pas_a_pas as PAP
from .cartes_assistant import COULEURS, CarteElement, ChampAmeliorable, ImageCadres, aide, choisir_proposition, vider
from .grand_apercu import avec_image
from .langue import _
from .surbrillance import plat as SB_plat
from .widgets import choisir_element
from .taches import Tache, texte_erreur
from .widgets import garder_calcul, reafficher, suivre_en_fond

P_IDEE, P_QUI, P_PLANS, P_IMAGES, P_VIDEO, P_M_ELEM, P_M_DEROULE, P_M_PAROLES, P_M_CREER, P_I_ELEM, P_I_TEXTE, P_I_CREER = range(12)
ETAPES = {"video": ((P_IDEE, _("1. Votre idée")), (P_QUI, _("2. Qui et quoi")), (P_PLANS, _("3. Les plans")), (P_IMAGES, _("4. Les images")),
                    (P_VIDEO, _("5. La vidéo"))),
          "musique": ((P_IDEE, _("1. Votre idée")), (P_M_ELEM, _("2. Ce qu'il faut")), (P_M_DEROULE, _("3. Le déroulé")),
                      (P_M_PAROLES, _("4. Les paroles")), (P_M_CREER, _("5. La musique"))),
          "intro": ((P_IDEE, _("1. Votre idée")), (P_I_ELEM, _("2. Ce qu'il faut")), (P_I_TEXTE, _("3. Le texte et le rendu")),
                    (P_I_CREER, _("4. L'intro")))}
BOUTONS = {P_IDEE: _("Voir ce qu'il faut ›"), P_QUI: _("C'est bien eux ›"), P_PLANS: _("Préparer les images ›"),
           P_IMAGES: _("Tout me convient : fabriquer la vidéo ›"), P_VIDEO: _("Poser dans le film"), P_M_ELEM: _("Tout est prêt ›"),
           P_M_DEROULE: _("Les paroles ›"), P_M_PAROLES: _("Vers la création ›"), P_M_CREER: _("Poser sous la vidéo"),
           P_I_ELEM: _("Le texte et le rendu ›"), P_I_TEXTE: _("Fabriquer l'intro ›"), P_I_CREER: _("Poser l'intro")}
PLACEMENTS = (("debut", _("Au début du film (la suite est décalée)")), ("fin", _("A la fin du film")),
              ("ligne", _("A la ligne rouge")), ("medias", _("Seulement dans les médias")))
SONS = _("Sons") + " (*.mp3 *.wav *.flac *.ogg *.m4a *.aac *.opus *.mp4 *.mkv *.webm *.mov)"
ENERGIES = (("calme", _("Calme")), ("moyenne", _("Moyenne")), ("forte", _("Forte")))


def _alpha(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


class Vignette(QLabel):
    """Image réduite ; un clic l'agrandit (pour juger un visage)."""
    clic = Signal(str)

    def __init__(self, chemin="", largeur=230, vide=""):
        super().__init__()
        self.chemin = chemin
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(largeur, int(largeur * 0.56))
        self.setStyleSheet("border:1px solid #555;border-radius:6px")
        self.setWordWrap(True)
        avec_image(self, chemin)
        if chemin and os.path.exists(chemin):
            self.setPixmap(QPixmap(chemin).scaled(largeur, int(largeur * 0.8), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip(_("Cliquez pour agrandir"))
        else:
            self.setText(vide)

    def montrer(self, chemin, largeur=150, vide=""):
        """1.4.26 : change l'image montrée (ou le texte s'il n'y en a pas)."""
        if chemin == self.chemin and (self.pixmap() is not None or not chemin):
            if not chemin:
                self.setText(vide)
            return
        self.chemin = chemin
        avec_image(self, chemin)
        if chemin and os.path.exists(chemin):
            self.setPixmap(QPixmap(chemin).scaled(largeur, int(largeur * 0.8), Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip(_("Cliquez pour agrandir"))
        else:
            self.setPixmap(QPixmap())
            self.setText(vide)
            self.unsetCursor()

    def mouseReleaseEvent(self, e):
        if self.chemin and os.path.exists(self.chemin):
            self.clic.emit(self.chemin)


def agrandir(parent, chemin):
    d = QDialog(parent)
    d.setWindowTitle(_("Image"))
    v = QVBoxLayout(d)
    lb = QLabel()
    lb.setPixmap(QPixmap(chemin).scaled(960, 620, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    v.addWidget(lb)
    b = QPushButton(_("Fermer"))
    b.clicked.connect(d.accept)
    v.addWidget(b, 0, Qt.AlignRight)
    d.exec()


_VOIX_ARRETEES = []


class DialogueParole(QDialog):
    """1.4.37 (Philippe, 01/12 : « la personne IA fait semblant de narrer le texte » ; 02/12 : « reprendre les voix de la
    bibliothèque ») : qui parle dans ce plan, ce qu'il dit, avec quelle voix ; on écoute avant ; puis, le plan gardé, PhilCut
    cale ses lèvres sur la voix (sur ce poste, gratuit, ou par fal.ai, avec le prix)."""

    def __init__(self, parent, seq, i, params):
        super().__init__(parent)
        from . import voix_familles as VF, levres as LV
        from .credit_ia import LigneCredit
        self.seq, self.i, self.params = seq, i, params
        self.pl = pl = seq["plans"][i]
        self.geste, self.essai, self.tache = "", "", None
        dit = pl.get("dit") or {}
        self.dite = copy.deepcopy(dit.get("dite"))
        self.setWindowTitle(_("Plan {n} : ce que dit la personne", n=i + 1))
        self.resize(760, 540)
        v = QVBoxLayout(self)
        v.addWidget(aide(_("Ecrivez la phrase que dit la personne dans ce plan et choisissez sa voix (les voix gardées dans votre "
                           "bibliothèque, une voix IA, ou la voix de synthèse du poste). Ecoutez-la avant de fabriquer le plan : PhilCut vérifie "
                           "que toute la phrase est dite.")))
        g = QGridLayout()
        g.addWidget(QLabel(_("Qui parle")), 0, 0)
        self.qui = QComboBox()
        persos = sorted((p["nom"] for p in seq.get("personnages") or [] if p.get("genre") != "objet"), key=str.lower)
        for n in persos:
            self.qui.addItem(n, n)
        self.qui.setCurrentIndex(max(0, self.qui.findData(dit.get("qui") or "")))
        g.addWidget(self.qui, 0, 1)
        g.addWidget(QLabel(_("Sa voix")), 1, 0)
        self.voix = QComboBox()
        self.voix.addItem(_("Voix de synthèse du poste"), None)
        self._voix = VF.voix_parlees(params)
        for x in self._voix:
            self.voix.addItem(x["nom"], x["chemin"])
        from . import voix as VX
        if params.get("clef_gemini"):                 # 1.4.248 : une voix toute faite, jouée par l'IA
            for k_, n_ in VX.VOIX_GEMINI:
                self._voix.append({"nom": f"Gemini : {n_}", "chemin": "", "gemini": k_})
                self.voix.addItem(_("Voix IA Gemini : {n}", n=n_), "gemini:" + k_)
        if not self._voix:
            self.voix.setToolTip(_("Aucune voix gardée : « Mes voix… » ou Ma bibliothèque (timbre gardé comme voix de narration)"))
        choisie = (dit.get("voix") or {}).get("chemin") or ("gemini:" + dit["voix"]["gemini"] if (dit.get("voix") or {}).get("gemini") else "")
        k = self.voix.findData(choisie) if choisie else -1
        if k < 0:                                     # une voix qui porte le nom de la personne
            k = next((n + 1 for n, x in enumerate(self._voix) if x["nom"].lower().startswith(self.qui.currentText().lower())), 0) \
                if self.qui.currentText() else 0
        self.voix.setCurrentIndex(max(0, k))
        g.addWidget(self.voix, 1, 1)
        # 1.4.248 (Philippe, 01/01 : « on avait pas un moteur IA pour la voix prévu ? je ne trouve pas ») : ZONOS3 n'était que dans « Continuer avec ma voix »
        self.l_moteur = QLabel(_("Dite par"))
        g.addWidget(self.l_moteur, 2, 0)
        hm = QHBoxLayout()
        self.moteur_voix = QComboBox()
        for k_, n_ in VX.MOTEURS_CLONE:
            self.moteur_voix.addItem(n_ + (" · " + _("à installer") if VX.manque_clone(k_, params) else ""), k_)
        self.moteur_voix.setCurrentIndex(max(0, self.moteur_voix.findData(VX.moteur_clone(params))))
        self.moteur_voix.currentIndexChanged.connect(self._moteur_voix)
        hm.addWidget(self.moteur_voix, 1)
        self.b_installer = QPushButton(_("Installer le modèle…"))
        self.b_installer.clicked.connect(self._installer)
        hm.addWidget(self.b_installer)
        g.addLayout(hm, 2, 1)
        g.addWidget(QLabel(_("Durée du plan")), 3, 0)
        hd = QHBoxLayout()
        self.duree = QSpinBox()
        self.duree.setAccessibleName(_("Durée du plan"))
        self.duree.setRange(2, max(15, Q.duree_max(seq, params)))
        self.duree.setSuffix(" s")
        self.duree.setValue(int(round(float(pl.get("duree") or Q.DUREE_PLAN))))
        self.duree.setToolTip(_("Les moteurs vidéo ne font que des secondes entières ; après, « Fin ici ] » coupe où vous voulez, au dixième"))
        self._fait = bool((pl.get("video_brute") or pl.get("fichier")) and os.path.exists(pl.get("video_brute") or pl.get("fichier")))
        self.duree.setEnabled(not self._fait)
        self.duree.valueChanged.connect(lambda _x: self._duree())
        hd.addWidget(self.duree)
        self.b_duree = QPushButton("")
        self.b_duree.clicked.connect(lambda: self.duree.setValue(PAP.duree_pour(self._parole())))
        hd.addWidget(self.b_duree)
        hd.addStretch(1)
        g.addLayout(hd, 3, 1)
        self.voix.currentIndexChanged.connect(lambda _k: self._duree())
        v.addLayout(g)
        v.addWidget(QLabel(_("Ce qu'elle dit")))
        self.texte = QPlainTextEdit(dit.get("texte") or "")
        self.texte.setMaximumHeight(110)
        self.texte.textChanged.connect(self._duree)
        v.addWidget(self.texte)
        self.l_duree = QLabel("")
        self.l_duree.setWordWrap(True)
        v.addWidget(self.l_duree)
        h = QHBoxLayout()
        self.b_ecouter = QPushButton(_("▶ Ecouter la phrase"))
        self.b_ecouter.setToolTip(_("La voix dit la phrase sur ce poste (gratuit) ; rien n'est posé"))
        self.b_ecouter.clicked.connect(self.ecouter)
        h.addWidget(self.b_ecouter)
        h.addStretch(1)
        v.addLayout(h)
        self.accord = QCheckBox(_("Ce visage est inventé, c'est le mien, ou la personne a donné son accord pour que ses lèvres "
                                  "soient animées"))
        self.accord.setVisible(not PAP.visage_permis(seq, self.qui.currentText()))
        self.qui.currentIndexChanged.connect(lambda _k: (self.accord.setVisible(not PAP.visage_permis(seq, self.qui.currentText())),
                                                         self._maj()))
        self.accord.toggled.connect(lambda _b: self._maj())
        v.addWidget(self.accord)
        # 1.4.248 (Philippe, 01/01 : « les lèvres avec Muse, normalement c'est au top ») : qui fait les lèvres, dit clairement
        from . import generateurs_video as GV
        combo = getattr(parent, "moteur", None)
        m = GV.modele(Q.moteur_du_plan(seq, pl, params, combo.currentData() if combo is not None else seq.get("moteur")), params)
        self.r_moteur = QRadioButton(_("{m} fait les lèvres sur cette voix, en fabriquant le plan (conseillé, compris dans son prix)",
                                       m=((m or {}).get("nom") or "").split(" : ")[0].split(" (")[0]))
        self.r_moteur.setVisible(Q.fait_les_levres(m))
        v.addWidget(self.r_moteur)
        self.manque = LV.local_manque()
        self.r_local = QRadioButton(_("Lèvres calculées sur ce poste (gratuit)"))
        self.r_local.setEnabled(not self.manque)
        if self.manque:
            self.r_local.setToolTip(self.manque)
        self.r_cloud = QRadioButton("")
        self.r_cloud.setEnabled(bool(LV.clef(params)))
        if not LV.clef(params):
            self.r_cloud.setToolTip(_("Il faut une clef fal.ai (Préférences › IA › Connecter une IA)."))
        (self.r_moteur if Q.fait_les_levres(m) and not self._fait else self.r_local if not self.manque else self.r_cloud).setChecked(True)
        self.r_local.toggled.connect(lambda _b: self._maj())
        v.addWidget(self.r_local)
        if self.manque:
            v.addWidget(aide(self.manque))
        v.addWidget(self.r_cloud)
        # 1.4.45 (Philippe, 03/12 : « Grok fait parler » oui, « Elle dit… » oui) : Grok fait la voix et les lèvres en même temps
        self.r_grok = QRadioButton(_("Grok fait la voix et les lèvres en fabriquant le plan (sa voix à lui, pas la vôtre ; le "
                                     "plan déjà fait est refait par « Une autre prise… »)"))
        grok = bool(getattr(parent, "_moteur_xai", lambda: False)())
        self.r_grok.setVisible(grok)
        if grok and (pl.get("dit") or {}).get("par_grok"):
            self.r_grok.setChecked(True)
        self.r_grok.toggled.connect(lambda _b: self._maj())
        v.addWidget(self.r_grok)
        # 1.4.46 (Philippe, 04/12 : « laisser faire Grok pour les lèvres, le mettre en muet et mettre notre voix ») : essai
        self.r_grok_voix = QRadioButton(_("Expérimental : Grok fait les lèvres, votre voix par-dessus (son de Grok coupé, votre "
                                          "voix calée à l'endroit où il parle ; les syllabes peuvent ne pas tomber juste)"))
        self.r_grok_voix.setVisible(grok)
        if grok and (pl.get("dit") or {}).get("voix_dessus"):
            self.r_grok_voix.setChecked(True)
        self.r_grok_voix.toggled.connect(lambda _b: self._maj())
        v.addWidget(self.r_grok_voix)
        self.credit = LigneCredit(params, "fal")
        v.addWidget(self.credit)
        self.l_garde = aide("")
        v.addWidget(self.l_garde)
        v.addStretch(1)
        h = QHBoxLayout()
        self.b_retirer = QPushButton(_("Retirer la parole"))
        self.b_retirer.setToolTip(_("Le plan redevient muet (sa vidéo gardée sans la parole) ; le texte reste noté"))
        self.b_retirer.setVisible(bool(pl.get("levres")))
        self.b_retirer.clicked.connect(lambda: self._fermer("retirer"))
        h.addWidget(self.b_retirer)
        h.addStretch(1)
        ba = QPushButton(_("Annuler"))
        ba.clicked.connect(self.reject)
        h.addWidget(ba)
        self.b_noter = QPushButton(_("Noter seulement"))
        self.b_noter.setToolTip(_("Le texte et la voix sont gardés sur le plan ; rien n'est calculé"))
        self.b_noter.clicked.connect(lambda: self._fermer("noter"))
        h.addWidget(self.b_noter)
        self.b_parler = QPushButton(_("Faire parler"))
        self.b_parler.setDefault(True)
        self.b_parler.clicked.connect(lambda: self._fermer("parler"))
        h.addWidget(self.b_parler)
        v.addLayout(h)
        self.r_moteur.toggled.connect(lambda _b: self._maj())
        self._duree()

    def valeurs(self):
        k = self.voix.currentIndex()
        x = self._voix[k - 1] if k > 0 else None
        voix = None if x is None else {"nom": x["nom"], "chemin": x["chemin"], **({"gemini": x["gemini"]} if x.get("gemini") else {})}
        return {"qui": self.qui.currentText(), "texte": self.texte.toPlainText().strip(), "voix": voix,
                "accord": self.accord.isVisible() and self.accord.isChecked(),
                "dite": self.dite, "duree": None if self._fait else self.duree.value(),
                "ou": "moteur" if self.r_moteur.isChecked() else "grok" if self.r_grok.isChecked() else "grok_voix" if self.r_grok_voix.isChecked()
                else "local" if self.r_local.isChecked() else "cloud"}

    def _dite_bonne(self):
        """La phrase écoutée est-elle encore celle qui est écrite, avec la même voix et le même moteur ?"""
        k = self.voix.currentIndex()
        x = self._voix[k - 1] if k > 0 else None
        return bool(self.dite) and os.path.exists(self.dite.get("wav") or "") and self.dite.get("cle") == PAP.clef_dite(
            {"texte": self.texte.toPlainText().strip(), "voix": x}, self.params)

    def _parole(self):
        """Secondes de parole : mesurées si l'on a écouté, sinon estimées."""
        return float(self.dite["duree"]) if self._dite_bonne() else PAP.duree_estimee(self.texte.toPlainText().strip())

    def _moteur_voix(self, *_a):
        self.params["voix_suite_moteur"] = self.moteur_voix.currentData()
        self._duree()

    def _installer(self):
        from .telechargements import installer_modele
        from . import voix_clone as VC, voix_zonos as VZ
        ed = getattr(self.parent(), "ed", None)
        if ed is not None and installer_modele(self, ed, VZ.CLE if self.moteur_voix.currentData() == "zonos" else VC.CLE, self._maj, self.l_duree):
            self.b_installer.setEnabled(False)

    def _prix(self):
        from . import levres as LV
        return LV.prix("latentsync", PAP.duree_plan(self.pl) or 5)

    def _duree(self):
        t = self.texte.toPlainText().strip()
        dp, vraie = self._parole(), self._dite_bonne()
        alerte = PAP.trop_long(dict(self.pl, duree=self.duree.value()), t, dp)
        souci = (self.dite or {}).get("souci") if vraie else ""
        dit = "⚠ " + _("La voix n'a pas tout dit : {s}. Essayez l'autre moteur, une autre voix, ou des points à la place des virgules.", s=souci) if souci else \
            alerte or ((_("La phrase dure {p} s.", p=f"{dp:.1f}".replace(".", ",")) if vraie else
                        _("Environ {p} s de parole, dans un plan de {d} s.", p=f"{dp:.1f}".replace(".", ","),
                          d=f"{PAP.duree_plan(dict(self.pl, duree=self.duree.value())):.1f}".replace(".", ","))) if t else "")
        self.l_duree.setText(dit)
        self.l_duree.setStyleSheet("color:#e0a030" if alerte or souci else "")
        n = PAP.duree_pour(dp) if t else 0
        self.b_duree.setText(_("Mettre le plan à {n} s", n=n))
        self.b_duree.setVisible(bool(t) and not self._fait and n != self.duree.value() and n <= self.duree.maximum())
        self._maj()

    def _maj(self):
        from . import levres as LV
        self.r_cloud.setText(_("Lèvres calculées par fal.ai (environ {p})", p=A.argent(self._prix())))
        t = self.texte.toPlainText().strip()
        permis = PAP.visage_permis(self.seq, self.qui.currentText()) or self.accord.isChecked()
        garde = bool(self.pl.get("garde") and (self.pl.get("video_brute") or self.pl.get("fichier")))
        ou_ok = self.r_local.isChecked() or (self.r_cloud.isChecked() and bool(LV.clef(self.params)))
        grok = self.r_grok.isChecked() or self.r_grok_voix.isChecked()
        self.b_parler.setEnabled(bool(t) and permis and (garde or grok) and (ou_ok or grok) and bool(self.qui.currentText()))
        from . import voix as VX
        self.voix.setEnabled(not self.r_grok.isChecked())
        gemini = str(self.voix.currentData() or "").startswith("gemini:")
        gardee = bool(self.voix.currentData()) and not gemini
        manque = VX.manque_clone(self.moteur_voix.currentData(), self.params) if gardee else ""
        for w in (self.l_moteur, self.moteur_voix):
            w.setVisible(gardee)
        self.b_installer.setVisible(bool(manque))
        calcul = self.tache is not None
        self.b_ecouter.setEnabled(calcul or bool(t) and not self.r_grok.isChecked() and not manque)
        if not calcul:
            self.b_ecouter.setText(_("▶ Ecouter la phrase ({p})", p=A.argent(max(0.01, VX.prix_gemini(t)))) if gemini and not self._dite_bonne() else
                                   _("▶ Ecouter la phrase"))
        self.b_parler.setText(_("Faire parler ({p})", p=A.argent(self._prix())) if self.r_cloud.isChecked() else _("Faire parler"))
        avec_moteur = self.r_moteur.isChecked()
        if avec_moteur:
            self.b_parler.setText(_("Garder cette phrase"))
            self.b_parler.setEnabled(bool(t) and permis and bool(self.qui.currentText()))
        self.b_noter.setEnabled(bool(self.qui.currentText()))
        self.l_garde.setText("" if garde else _("Le plan n'est pas encore gardé : notez la phrase maintenant (le plan sera "
                                                "fabriqué face à nous, la bouche visible), « Faire parler » viendra une fois "
                                                "le plan gardé."))
        if avec_moteur:
            self.l_garde.setText(_("Ecoutez d'abord : c'est exactement ce son qui part à la vidéo. ") +
                                 (_("Ce plan est déjà fabriqué : « Une autre prise… » le refait avec cette phrase.") if self._fait else
                                  _("Puis « Fabriquer le plan » : la voix et les lèvres sortent avec l'image.")))
        if not permis:
            self.l_garde.setText(_("Cochez la case d'accord : les lèvres ne s'animent que sur un visage inventé, le vôtre, ou "
                                   "celui d'une personne d'accord."))

    def ecouter(self):
        """1.4.248 (Philippe, 01/01 : « ça fait planter ; en fait ça calcule mais ne le signale pas ») : en tâche de fond, avec ce qui se passe."""
        if self.tache is not None:
            self.tache.stopper()
            self.b_ecouter.setEnabled(False)
            return
        if self._dite_bonne():                       # déjà dite : on la réécoute, rien n'est recalculé ni repayé
            return self._jouer()
        essai, val, params, i = copy.deepcopy(self.seq), self.valeurs(), self.params, self.i
        PAP.noter_parole(essai, i, val["qui"], val["texte"], val["voix"])
        t = self.tache = Tache(lambda t: (PAP.dire_texte(essai, i, params, None, t.avancer, t.arret_demande), essai["plans"][i]["dit"]["dite"])[1],
                               _("La voix dit la phrase"))
        self.b_ecouter.setText(_("Arrêter"))
        self.b_ecouter.setEnabled(True)
        self.l_duree.setStyleSheet("")
        self.l_duree.setText(_("La voix se prépare sur ce poste (souvent 10 à 60 s, plus la première fois)…"))
        t.progression.connect(lambda f, x="": self.l_duree.setText(f"{x or _('La voix dit la phrase…')} {int(f * 100)} %"), Qt.QueuedConnection)

        def fini(r, e):
            try:
                self.tache = None
                if r and val["voix"] and val["voix"].get("gemini"):
                    from . import voix as VX
                    A.depenser(self.seq, _("Plan {n} : voix Gemini", n=i + 1), VX.prix_gemini(val["texte"]))
                self.dite = dict(r, ecoutee=True) if r else self.dite
                self._duree()
                if e:
                    self.l_duree.setText(_("Arrêté.") if isinstance(e, InterruptedError) else "✕ " + texte_erreur(e)[:300])
                elif r:
                    self._jouer()
            except RuntimeError:
                pass
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()

    def _jouer(self):
        from PySide6.QtCore import QUrl
        self.essai = self.dite["wav"]
        if hasattr(self.parent(), "_test_parole") or os.environ.get("PHILCUT_TESTS"):
            return
        from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        if getattr(self, "_lecteur", None) is None:
            self._lecteur = QMediaPlayer(self)
            self._sortie_son = QAudioOutput(self)
            self._lecteur.setAudioOutput(self._sortie_son)
        self._lecteur.stop()
        self._lecteur.setSource(QUrl.fromLocalFile(self.essai))
        self._lecteur.play()

    def _fermer(self, geste):
        self.geste = "noter" if geste == "parler" and self.r_moteur.isChecked() else geste
        self.accept()

    def done(self, r):
        if self.tache is not None:
            self.tache.stopper()                     # la fenêtre se ferme : la voix qui se calcule n'a plus personne à prévenir
            try:
                self.tache.fini.disconnect()
                self.tache.progression.disconnect()
            except (RuntimeError, TypeError):
                pass
            _VOIX_ARRETEES[:] = [x for x in _VOIX_ARRETEES if x.isRunning()] + [self.tache]      # gardée jusqu'à son arrêt
            self.tache = None
        if getattr(self, "_lecteur", None) is not None:
            self._lecteur.stop()
        super().done(r)


class DialogueConsigne(QDialog):
    """1.4.33 (Philippe, 02/12 : lire la consigne avant de payer) : ce qui sera envoyé au moteur vidéo pour ce plan, dans la
    langue de l'utilisateur et en anglais ; il peut la corriger, ou revenir à celle de PhilCut."""

    def __init__(self, parent, seq, i, params, propose=None, auto=None):
        super().__init__(parent)
        from .consigne_bilingue import ConsigneBilingue
        self.detailler = False
        self.setWindowTitle(_("Consigne du plan {n} : ce qui sera envoyé au moteur", n=i + 1))
        self.resize(820, 420)
        pl = seq["plans"][i]
        self.auto = auto or Q.consigne(seq, pl, params)
        v = QVBoxLayout(self)
        v.addWidget(aide(_("PhilCut rédige cette consigne d'après le texte du plan, les fiches et le lieu, au moment de fabriquer. "
                           "Lisez-la avant de payer. Si vous la corrigez, votre correction est gardée pour ce plan ; elle est "
                           "oubliée si vous changez ensuite le texte du plan.")))
        self.c = ConsigneBilingue(120, maxi=230)
        self.c.setPlainText(propose or pl.get("consigne") or self.auto)
        v.addWidget(self.c)
        if propose:
            v.addWidget(aide(_("Consigne détaillée par l'IA : relisez le déroulé seconde par seconde et corrigez ce qui ne va "
                               "pas. Elle n'est gardée que si vous cliquez « Garder cette consigne ».")))
        h = QHBoxLayout()
        b = QPushButton(_("Revenir à la consigne de PhilCut"))
        b.clicked.connect(lambda: self.c.setPlainText(self.auto))
        h.addWidget(b)
        # 1.4.165 (Philippe, 20/12 : « Claude doit reprendre et améliorer les prompts, même hyper longs ; ne pas laisser l'IA
        # trop inventer ») : l'IA écrit la consigne en détail, seconde par seconde ; vous la relisez avant de la garder
        bd = QPushButton(_("✨ Détailler par l'IA, seconde par seconde (environ 0,01 $)"))
        bd.setToolTip(_("L'IA qui vous assiste réécrit la consigne en détail d'après le plan, les fiches et l'image de départ, "
                        "pour que le moteur vidéo n'invente rien. Vous la relisez avant de la garder."))
        bd.clicked.connect(self._detailler)
        h.addWidget(bd)
        h.addStretch(1)
        ba = QPushButton(_("Annuler"))
        ba.clicked.connect(self.reject)
        h.addWidget(ba)
        bo = QPushButton(_("Garder cette consigne"))
        bo.setDefault(True)
        bo.clicked.connect(self.accept)
        h.addWidget(bo)
        v.addLayout(h)

    def _detailler(self):
        self.detailler = True
        self.reject()

    def texte(self):
        """La consigne corrigée, ou "" si c'est celle de PhilCut (elle sera alors toujours rédigée d'après le plan)."""
        t = self.c.toPlainText().strip()
        return "" if t == self.auto.strip() else t


class DialogueContinuite(QDialog):
    """1.4.34 : la feuille de continuité (ce qui ne doit pas changer). `geste` : "garder", "depart" ou "derniere"."""

    def __init__(self, parent, texte, avec_depart, avec_derniere, niveau="claude", defauts=None, plan=0):
        super().__init__(parent)
        self.geste, self.defauts, self.choisis = "garder", list(defauts or []), []
        self.setWindowTitle(_("Feuille de continuité : ce qui ne doit pas changer"))
        self.resize(760, 520)
        v = QVBoxLayout(self)
        v.addWidget(aide(_("Un moteur vidéo oublie ce qu'il ne voit plus : un fauteuil caché puis redécouvert change de couleur, "
                           "un collier disparaît. Cette feuille le lui rappelle à chaque plan. Une chose par ligne : « chaise de "
                           "bureau : cuir marron », « ordinateur portable : ouvert, au centre du bureau, écran vers le fauteuil ». L'IA peut l'écrire en regardant l'image "
                           "validée ; relisez et corrigez : ce qui est écrit ici part tel quel avec chaque consigne. Quand "
                           "quelque chose change pour de bon (l'ordinateur est ouvert), corrigez la ligne.")))
        self.c_plan = QCheckBox(_("Valable à partir du plan {n} (les plans d'avant gardent leur feuille)", n=plan + 1))
        self.c_plan.setToolTip(_("Pour un objet qui change en cours de route : elle ferme l'ordinateur au plan 2, il reste fermé au plan 3"))
        self.c_plan.setChecked(plan > 0 and bool(texte.strip()))
        self.c_plan.setVisible(plan > 0)
        self.t = QPlainTextEdit(texte)
        self.t.setPlaceholderText(_("• chaise de bureau : cuir marron\n• ordinateur portable : fermé\n• collier : or, petit diamant"))
        v.addWidget(self.t, 1)
        v.addWidget(self.c_plan)
        gratuit = niveau == "locale"
        prix = _("gratuit, sur ce poste") if gratuit else _("IA, environ 0,01 $")
        h = QHBoxLayout()
        b = QPushButton(_("Ecrire d'après l'image de départ ({p})", p=prix))
        b.setEnabled(avec_depart)
        b.clicked.connect(lambda: self._faire("depart"))
        h.addWidget(b)
        b = QPushButton(_("Compléter d'après la dernière image gardée ({p})", p=prix))
        b.setEnabled(avec_derniere)
        b.clicked.connect(lambda: self._faire("derniere"))
        h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        # 1.4.42 : les défauts relevés deviennent des lignes qui décrivent l'état juste (les moteurs suivent mal les négations)
        h = QHBoxLayout()
        self.b_defauts = QPushButton(_("Ajouter les défauts relevés ({n}) ({p})…", n=len(self.defauts), p=prix))
        self.b_defauts.setToolTip(_("Vous cochez les défauts ; l'IA écrit pour chacun l'état juste, sans négation (« fauteuil : cuir "
                                    "brun » plutôt que « ne pas le rendre noir ») ; les gestes ratés n'y vont pas"))
        self.b_defauts.setEnabled(bool(self.defauts))
        self.b_defauts.clicked.connect(self._choisir_defauts)
        h.addWidget(self.b_defauts)
        h.addStretch(1)
        v.addLayout(h)
        h = QHBoxLayout()
        h.addStretch(1)
        ba = QPushButton(_("Annuler"))
        ba.clicked.connect(self.reject)
        h.addWidget(ba)
        bo = QPushButton(_("Garder cette feuille"))
        bo.setDefault(True)
        bo.clicked.connect(self.accept)
        h.addWidget(bo)
        v.addLayout(h)

    def _faire(self, geste):
        self.geste = geste
        self.accept()

    def _choisir_defauts(self):
        d = QDialog(self)
        d.setWindowTitle(_("Défauts relevés : lesquels passent dans la continuité ?"))
        d.resize(700, 420)
        v = QVBoxLayout(d)
        v.addWidget(aide(_("Cochez ce qui a changé alors que ça devait rester pareil (couleur, matière, état d'un objet, tenue, "
                           "décor). Les gestes ratés (une main mal posée) se corrigent par une autre prise.")))
        liste = QListWidget()
        liste.setWordWrap(True)
        for k, df in enumerate(self.defauts):
            it = QListWidgetItem(_("Plan {n} : {t}", n=int(df.get("plan", 0)) + 1, t=df["texte"]))
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            geste = df.get("quoi") in ("geste", "action")
            it.setCheckState(Qt.Unchecked if geste else Qt.Checked)
            it.setData(Qt.UserRole, k)
            liste.addItem(it)
        v.addWidget(liste, 1)
        h = QHBoxLayout()
        h.addStretch(1)
        ba = QPushButton(_("Annuler"))
        ba.clicked.connect(d.reject)
        h.addWidget(ba)
        bo = QPushButton(_("Ecrire ces lignes"))
        bo.setDefault(True)
        bo.clicked.connect(d.accept)
        h.addWidget(bo)
        v.addLayout(h)
        if d.exec() != QDialog.Accepted:
            return
        self.choisis = [self.defauts[liste.item(k).data(Qt.UserRole)] for k in range(liste.count())
                        if liste.item(k).checkState() == Qt.Checked]
        if self.choisis:
            self._faire("defauts")

    def texte(self):
        return self.t.toPlainText()


class DialogueReferences(QDialog):
    """1.4.34 (« Ce que le moteur reçoit ») : les images à joindre au plan, proposées par PhilCut et cochées par
    l'utilisateur ; la limite du moteur est affichée et tenue."""

    ROLES = {"gros_plan": _("gros plan"), "fiche": _("fiche"), "photo": _("photo"), "lieu": _("lieu"),
             "avant": _("gros plan d'avant"), "film": _("image du film")}

    def __init__(self, parent, seq, i, modele, limite, avec_image=True):
        super().__init__(parent)
        self.seq, self.i, self.limite, self.avec_image = seq, i, limite, avec_image
        self.setWindowTitle(_("Images jointes au plan {n} : ce que le moteur reçoit", n=i + 1))
        self.resize(720, 560)
        pl = seq["plans"][i]
        v = QVBoxLayout(self)
        nom = (modele or {}).get("nom", "")
        if not limite:
            regle = _("« {m} » ne reçoit que l'image de départ et la consigne : aucune image ne peut être jointe. Pour garder un "
                      "visage ou un objet, choisissez un moteur « Référence » à l'étape « 3. Les plans ».", m=nom)
        elif limite["genre"] == "images":
            regle = _("« {m} » reçoit au plus {n} images jointes, en plus de l'image de départ.", m=nom, n=limite["max"])
        else:
            regle = _("« {m} » reçoit au plus {n} personnes, objets ou lieux à la fois, avec {k} images au plus pour chacun"
                      "{d}. La première image cochée de chacun est celle qu'il regarde le plus : le gros plan.",
                      m=nom, n=limite["max"], k=limite["par"], d=_(" (l'image de départ compte déjà)") if avec_image else "")
        lb = QLabel(regle)
        lb.setWordWrap(True)
        lb.setStyleSheet("color:#ffcc4d")
        v.addWidget(lb)
        v.addWidget(aide(_("Cochez ce qui est visible dans ce plan et ne doit pas changer. Un objet ou le lieu sont déjà dans "
                           "l'image de départ : ne les joignez que s'ils changent malgré tout.")))
        self.liste = QListWidget()
        self.liste.setIconSize(QSize(96, 72))
        choix = pl.get("refs") if isinstance(pl.get("refs"), list) else None
        self._remplir(choix)
        self.liste.setEnabled(bool(limite))
        self.liste.itemChanged.connect(self._maj)
        v.addWidget(self.liste, 1)
        self.l_etat = QLabel("")
        self.l_etat.setWordWrap(True)
        v.addWidget(self.l_etat)
        h = QHBoxLayout()
        b = QPushButton(_("Revenir à la proposition de PhilCut"))
        b.clicked.connect(self._proposition)
        h.addWidget(b)
        # 1.4.43 (Philippe, 03/12 : les deux amies du tarmac ne vont pas dans la bibliothèque, leurs visages sont entourés sur
        # la photo) : le gros plan d'un visage se fait ici, sur l'image de départ ou la photo d'origine, pour cette création
        self.b_gros = QPushButton(_("Encadrer un gros plan…"))
        self.b_gros.setToolTip(_("Tracez le visage (ou un détail) d'une personne de ce plan sur l'image de départ ou sa photo "
                                 "d'origine (gratuit) : ce gros plan est gardé pour toute la création, sans passer par la "
                                 "bibliothèque"))
        self.b_gros.clicked.connect(self.encadrer_gros_plan)
        self.b_gros.setEnabled(bool(limite))
        h.addWidget(self.b_gros)
        self.b_film = QPushButton(_("Images du film…"))           # 1.4.245
        self.b_film.setToolTip(_("En ajouter : un lieu, un véhicule, un chemin… pris sur ce poste ou créés par l'IA pour cette vidéo"))
        self.b_film.clicked.connect(lambda: self._images_film())
        self.b_film.setVisible(hasattr(parent, "images_film"))
        h.addWidget(self.b_film)
        h.addStretch(1)
        ba = QPushButton(_("Annuler"))
        ba.clicked.connect(self.reject)
        h.addWidget(ba)
        self.b_ok = QPushButton(_("Joindre ces images"))
        self.b_ok.setDefault(True)
        self.b_ok.clicked.connect(self.accept)
        h.addWidget(self.b_ok)
        v.addLayout(h)
        self._auto = choix is None
        self._maj()

    def _remplir(self, choix, ajoute=None):
        self.liste.blockSignals(True)
        self.liste.clear()
        self.prop = Q.references_proposees(self.seq, self.seq["plans"][self.i], self.avec_image)
        for x in self.prop:
            it = QListWidgetItem(QIcon(x["image"]), f"{x['carte']} — {self.ROLES.get(x['role'], x['role'])}")
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            coche = x["image"] in choix if choix is not None else x["propose"]
            it.setCheckState(Qt.Checked if (coche or x["image"] == ajoute) else Qt.Unchecked)
            it.setData(Qt.UserRole, x["image"])
            it.setToolTip(x["image"])
            self.liste.addItem(it)
        self.liste.blockSignals(False)

    def _images_film(self):
        avant, deja = self._coches(), {x["image"] for x in self.prop}
        self.parent().images_film()
        self._remplir(None if self._auto else avant + [x["image"] for x in Q.references_proposees(self.seq, self.seq["plans"][self.i], self.avec_image)
                                                       if x["role"] == "film" and x["image"] not in deja])
        self._maj(None)

    def _sources(self, p):
        """Les images où l'on peut encadrer le gros plan de p : le départ du plan, la photo d'origine, ses photos."""
        out = []
        dep = Q.depart_prevu(self.seq, self.i)
        if dep and os.path.exists(dep):
            out.append((_("l'image de départ du plan {n}", n=self.i + 1), dep))
        for libelle, ch in [(_("la photo d'origine"), p.get("image_source")), (_("sa découpe"), p.get("decoupe"))] + \
                [(_("sa photo {k}", k=k + 1), x) for k, x in enumerate(p.get("images") or [])]:
            if ch and os.path.exists(ch) and ch not in [c for _l, c in out]:
                out.append((libelle, ch))
        return out

    def encadrer_gros_plan(self):
        from .cartes_assistant import encadrer
        persos = [p for p in self.seq["personnages"]
                  if p["nom"].lower() in {n.lower() for n in Q.visibles(self.seq, self.seq["plans"][self.i])}]
        if not persos:
            return
        essai = getattr(self, "_test_gros", None)
        if essai is not None:
            nom, k_source, boite = essai
            p = next(x for x in persos if x["nom"] == nom)
            sources = self._sources(p)
            image = sources[k_source][1]
        else:
            if len(persos) > 1:
                nom, ok = choisir_element(self, _("Gros plan"), _("De qui ?"), [x["nom"] for x in persos], 0, False)
                if not ok:
                    return
                p = next(x for x in persos if x["nom"] == nom)
            else:
                p = persos[0]
            sources = self._sources(p)
            if not sources:
                return
            if len(sources) > 1:
                lib, ok = choisir_element(self, _("Gros plan"), _("Sur quelle image ?"), [s_[0] for s_ in sources], 0, False)
                if not ok:
                    return
                image = dict(sources)[lib]
            else:
                image = sources[0][1]
            boite = encadrer(self, image, _("Encadrez le visage de « {n} »", n=p["nom"]))
        if not boite:
            return
        import time as _t
        rang = self.seq["personnages"].index(p) + 1
        sortie = os.path.join(Q.dossier(self.seq), f"gros_plan_carte{rang}_{int(_t.time() * 1000) % 10 ** 9}.png")
        f = A.decouper(image, boite, sortie, marge=0.04, detourer=False)
        if not (f and os.path.exists(f)):
            return
        p["gros_plans"] = [x for x in p.get("gros_plans") or [] if os.path.exists(x)] + [f]
        Q.enregistrer(self.seq)
        avant = self._coches()
        self._remplir(avant if not self._auto else None, ajoute=f)
        self._auto = False
        self._maj(None)

    def _coches(self):
        return [self.liste.item(k).data(Qt.UserRole) for k in range(self.liste.count())
                if self.liste.item(k).checkState() == Qt.Checked]

    def _proposition(self):
        self.liste.blockSignals(True)
        for k, x in enumerate(self.prop):
            self.liste.item(k).setCheckState(Qt.Checked if x["propose"] else Qt.Unchecked)
        self.liste.blockSignals(False)
        self._auto = True
        self._maj(None)

    def _maj(self, it=None):
        if it is not None:
            self._auto = False
        ok, pourquoi = Q.references_dans_la_limite(self.seq, self.seq["plans"][self.i], self.limite, self._coches(), self.avec_image)
        if not ok and self.limite and self.limite["genre"] == "images":
            # 1.4.51 (Philippe, 05/12 21h03 : « trop d'images cochées par rapport à la limite, donc à mon idée image pas
            # jointe ») : PhilCut dit lesquelles partent vraiment ; chacun garde d'abord sa première image (le gros plan)
            from . import generateurs_video as GV
            groupes = {}
            for x in self.prop:
                if x["image"] in self._coches():
                    groupes.setdefault(x["carte"], []).append(x["image"])
            parties = GV.images_xai(list(groupes.items()), self.limite["max"])
            gardees = {c for _n, c, _r in parties}
            laissees = [f"{x['carte']} — {self.ROLES.get(x['role'], x['role'])}" for x in self.prop
                        if x["image"] in self._coches() and x["image"] not in gardees]
            self.b_ok.setEnabled(True)
            self.l_etat.setStyleSheet("color:#ffcc4d")
            self.l_etat.setText(_("{n} cochées pour {m} places : chacun garde d'abord sa première image (le gros plan), puis une "
                                  "de plus à tour de rôle. Ne partiront pas : {l}.", n=len(self._coches()), m=self.limite["max"],
                                  l=", ".join(laissees)))
            return
        self.b_ok.setEnabled(ok)
        self.l_etat.setStyleSheet("color:#ff6b6b" if not ok else "")
        self.l_etat.setText(pourquoi if not ok else _("{n} image(s) cochée(s).", n=len(self._coches())) if self.limite else "")

    def choix(self):
        """Les images cochées, ou None si c'est la proposition de PhilCut (elle suivra alors les cartes)."""
        return None if self._auto or not self.limite else self._coches()


class DialogueFinDePlan(QDialog):
    """1.4.26 (Philippe, 01/12 : « proposer 3 ou 4 images, mais dire ce que l'on cherche pour que ce soit juste ») : les
    dernières images d'un plan ; celle qu'on choisit le termine et commence le plan suivant."""

    def __init__(self, parent, seq, i, candidates, gemini=True):
        super().__init__(parent)
        self.setWindowTitle(_("Garder le plan {n} : sur quelle image finit-il ?", n=i + 1))
        v = QVBoxLayout(self)
        lb = QLabel(PAP.ce_qu_on_cherche(seq, i))
        lb.setWordWrap(True)
        v.addWidget(lb)
        g = QGridLayout()
        self.groupe = QButtonGroup(self)
        conseil = PAP.conseillee(candidates)
        for k, c in enumerate(candidates):
            vg = Vignette(c["image"], 225)
            vg.clic.connect(lambda ch: agrandir(self, ch))
            g.addWidget(vg, 0, k)
            nom = _("Image {k}", k=k + 1) + (" : " + _("la toute dernière") if c.get("derniere") else "") \
                + ("  ★ " + _("conseillée") if k == conseil else "") + ("  ⚠ " + _("ça bouge encore") if PAP.bouge(c) else "")
            r = QRadioButton(nom)
            r.setChecked(k == conseil)
            self.groupe.addButton(r, k)
            g.addWidget(r, 1, k)
        v.addLayout(g)
        v.addWidget(aide(_("Cliquez une image pour l'agrandir. La vidéo du plan {n} s'arrêtera exactement sur l'image choisie.",
                           n=i + 1)))
        if candidates and all(PAP.bouge(c) for c in candidates):
            # 1.4.57 (tarmac : la main restait tendue) : aucune image calme à la fin ; on le dit et on dit quoi faire
            lw = QLabel("⚠ " + _("Ça bouge encore à la fin du plan {n} : un geste n'est pas fini. Coupez plus tôt (curseur de "
                                 "l'aperçu, « Fin ici ] », puis « Garder ce plan… »), ou commencez le texte du plan {s} par la "
                                 "fin de ce geste.", n=i + 1, s=i + 2))
            lw.setWordWrap(True)
            lw.setStyleSheet("color:#ffcc4d")
            v.addWidget(lw)
        prevu = (seq["plans"][i + 1].get("camera") or "").strip()
        t = _("Le plan {s} est filmé autrement (de face, de plus près, d'un autre angle) ? Ecrivez son cadrage : son image de "
              "départ sera recomposée à partir de l'image choisie, même décor et même tenue (Gemini, environ 0,04 $). "
              "Vide : il repart de l'image telle quelle (gratuit, le plus sûr).", s=i + 2)
        if prevu:
            t += " " + _("Cadrage prévu du plan {s} : « {c} ».", s=i + 2, c=prevu)
        lc = QLabel(t)
        lc.setWordWrap(True)
        v.addWidget(lc)
        self.cadrage = QLineEdit()
        self.cadrage.setPlaceholderText(_("Vide = même image ; sinon par exemple : plan rapproché de face"))
        self.cadrage.setEnabled(bool(gemini))
        if not gemini:
            self.cadrage.setPlaceholderText(_("Il faut une clef Gemini (Préférences › IA › Connecter une IA)"))
        v.addWidget(self.cadrage)
        # 1.4.51 (Philippe, 05/12 21h16 : « la case cadrage, en toute logique je n'y aurais pas pensé ») : quand le plan suivant
        # fait entrer des personnes absentes de cette image, PhilCut le dit et propose le cadrage, déjà écrit (à corriger)
        entrent = PAP.revenants(seq, i + 1)
        if entrent and gemini:
            noms = ", ".join(entrent)
            le = QLabel("<b>" + _("Au plan {s}, {n} entre(nt) dans l'image : sans cadrage, le moteur vidéo les inventerait en "
                                  "cours de route. Le cadrage ci-dessous les place dès la première image, d'après leur fiche "
                                  "et leur gros plan ; corrigez-le à votre idée.", s=i + 2, n=noms) + "</b>")
            le.setWordWrap(True)
            v.insertWidget(v.indexOf(self.cadrage), le)
            tous = Q.visibles(seq, seq["plans"][i + 1])
            self.cadrage.setText(_("{c} : {t}, tous visibles, de face ou de trois quarts", c=prevu.rstrip(" ,.") or _("Plan moyen"),
                                   t=", ".join(tous)))
        h = QHBoxLayout()
        h.addStretch(1)
        ba = QPushButton(_("Annuler"))
        ba.clicked.connect(self.reject)
        h.addWidget(ba)
        bo = QPushButton(_("Garder le plan {n} et préparer le plan {s}", n=i + 1, s=i + 2))
        bo.setDefault(True)
        bo.clicked.connect(self.accept)
        h.addWidget(bo)
        v.addLayout(h)

    def showEvent(self, e):
        super().showEvent(e)
        from .ecran import rentrer
        QTimer.singleShot(0, lambda: rentrer(self))

    def choix(self):
        return max(0, self.groupe.checkedId()), self.cadrage.text().strip()


def _defile(widget):
    z = QScrollArea()
    z.setWidgetResizable(True)
    z.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    z.setWidget(widget)
    return z


class DialogueAssistant(QDialog):
    def __init__(self, ed, clip=None):
        super().__init__(ed)
        self.ed, self.params, self.clip = ed, ed.params, clip
        self.seq = Q.nouvelle(ed.projet.format)
        self.musique = None                          # état de la musique (assistant_idee) quand c'en est une
        self.genre = "video"
        self._genre_choisi = False
        self.image, self.tache, self.taches, self.file = "", None, [], []
        from . import en_cours as EC                 # 1.2.1 : la musique de l'assistant gardée à chaque changement
        EC.suivre(self, "assistant_musique", self._etat_musique_en_cours,
                  lambda: ((self.musique or {}).get("idee") or _("Musique"))[:60])
        self.cartes = []
        self.setWindowTitle(_("Assistant de création : de l'idée au résultat"))
        self.resize(1000, 720)
        v = QVBoxLayout(self)
        self.fil = QLabel("")
        self.fil.setWordWrap(True)
        self.fil.setTextFormat(Qt.RichText)
        self.fil.setToolTip(_("Cliquez une étape déjà vue pour y revenir : rien n'est perdu ni refait"))
        self.fil.linkActivated.connect(lambda lien: self.revenir_a(int(lien)))
        v.addWidget(self.fil)
        self.pages = QStackedWidget()
        for fabrique in (self._page_idee, self._page_qui, self._page_plans, self._page_images, self._page_video,
                         self._page_m_elements, self._page_m_deroule, self._page_m_paroles, self._page_m_creer,
                         self._page_i_elements, self._page_i_texte, self._page_i_creer):
            page = fabrique()
            if fabrique == self._page_video:             # 1.4.26 : avec l'aperçu, cette page dépassait 768 de haut : elle défile
                from PySide6.QtWidgets import QFrame
                page = _defile(page)
                page.setFrameShape(QFrame.NoFrame)
                # 1.4.30 (Philippe, 01/12 : « on génère la suite comment ») : les boutons d'étape restent toujours visibles
                boite = QWidget()
                vb = QVBoxLayout(boite)
                vb.setContentsMargins(0, 0, 0, 0)
                vb.addWidget(self.cadre_pas)
                vb.addWidget(page, 1)
                page = boite
            self.pages.addWidget(page)
        v.addWidget(self.pages, 1)
        # --- toujours là : écrire librement, budget, état, navigation
        hl = QHBoxLayout()
        self.libre = QLineEdit()
        self.libre.setAccessibleName(_("Dites-le en clair"))
        self.libre.setPlaceholderText(_("Ou dites-le en clair : « le plan 3 plus court », « ajoute un plan où il salue », « une voix plus grave »…"))
        self.libre.returnPressed.connect(self.dire)
        self.libre.setToolTip(_("Pour changer quelque chose sans chercher où : écrivez ce que vous voulez, l'assistant modifie lui-même "
                                "les cartes, les plans ou la musique, puis vous montre le résultat. A la page 1, la phrase "
                                "s'ajoute à votre idée."))
        aide_libre = QLabel("ⓘ")
        aide_libre.setToolTip(self.libre.toolTip())
        hl.addWidget(aide_libre)
        hl.addWidget(self.libre, 1)
        self.b_dire = QPushButton(_("Envoyer"))
        self.b_dire.clicked.connect(self.dire)
        hl.addWidget(self.b_dire)
        hl.addWidget(QLabel(_("Assistant :")))
        self.niveau_bas = QComboBox()                   # 0.9.86 : le cerveau se voit et se change à chaque étape
        self.niveau_bas.setModel(self.niveau.model())
        self.niveau_bas.setCurrentIndex(self.niveau.currentIndex())
        self.niveau_bas.setToolTip(_("Qui lit l'idée, découpe en plans, vérifie la continuité, relit et améliore les textes. Les "
                                     "images sont faites par Gemini, la vidéo par le moteur choisi."))
        self.niveau_bas.currentIndexChanged.connect(lambda i: self.niveau.setCurrentIndex(i))
        self.niveau.currentIndexChanged.connect(lambda i: (self.niveau_bas.setCurrentIndex(i), self._maj_credits()))
        hl.addWidget(self.niveau_bas)
        v.addLayout(hl)
        from .credit_ia import LigneCredit
        hc = QHBoxLayout()                              # 0.9.86 : crédit et « Recharger » de chaque IA utilisée
        self.credits = [LigneCredit(self.params, None, compact=True) for _i in range(3)]
        for c in self.credits:
            hc.addWidget(c, 1)
        v.addLayout(hc)
        self.l_budget = QLabel("")
        self.l_budget.setTextFormat(Qt.RichText)
        self.l_budget.setWordWrap(True)
        v.addWidget(self.l_budget)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        hn = QHBoxLayout()
        self.b_prec = QPushButton(_("‹ Précédent"))
        self.b_prec.clicked.connect(self.precedent)
        hn.addWidget(self.b_prec)
        self.b_suiv = QPushButton(_("Suivant ›"))
        self.b_suiv.setProperty("primaire", True)
        self.b_suiv.setStyleSheet("font-weight:600")
        self.b_suiv.clicked.connect(self.suivant)
        hn.addWidget(self.b_suiv)
        hn.addStretch(1)
        self.b_manuel = QPushButton(_("Régler moi-même…"))
        self.b_manuel.setToolTip(_("Ouvre ce qui est préparé dans la fenêtre habituelle (Séquence IA, Fabrique musique) : tout y est "
                                   "réglable, rien n'est perdu"))
        self.b_manuel.clicked.connect(self.mode_manuel)
        hn.addWidget(self.b_manuel)
        self.b_relancer = QPushButton(_("Relancer le Réalisateur"))
        self.b_relancer.setToolTip(_("Il reprend là où vous êtes et enchaîne jusqu'au prochain arrêt (brouillon, prix)"))
        self.b_relancer.clicked.connect(self.relancer_realisateur)
        self.b_relancer.hide()
        hn.addWidget(self.b_relancer)
        self.b_reduire = QPushButton(_("Réduire"))
        self.b_reduire.setToolTip(_("Le calcul continue ; « Afficher la fenêtre » dans la barre du bas la rouvre"))
        self.b_reduire.clicked.connect(self.hide)
        hn.addWidget(self.b_reduire)                   # 1.4.51 : toujours là dès l'ouverture (il apparaissait puis disparaissait)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        hn.addWidget(b)
        v.addLayout(hn)
        self._preparer_depart()
        self.aller(P_IDEE)

    def _maj_credits(self):
        """Les comptes réellement utilisés : le cerveau, Gemini pour les images (vidéo), le moteur vidéo."""
        if not hasattr(self, "credits"):
            return
        from .credit_ia import fournisseur_du_moteur
        f = {"claude": "anthropic", "gemini": "google"}.get(self._niveau())
        voulus = [f]
        if self.genre == "video":
            voulus.append("google" if A.images_par(self.seq, self.params) == "gemini" else None)
            if A.compositeur(self.seq, self.params) == "grok":       # 1.4.52 : Grok compose les images de départ
                voulus.append("xai")
            m = self.moteur.currentData() if hasattr(self, "moteur") else None
            voulus.append(fournisseur_du_moteur(m, self.params))
        vus = []
        for x in voulus:
            if x and x not in vus:
                vus.append(x)
        for i, c in enumerate(self.credits):
            nouveau = vus[i] if i < len(vus) else None
            if nouveau != c.fournisseur or nouveau and c.perime():
                c.montrer(nouveau)

    # ------------------------------------------------------------------ outils de page
    def _titre(self, texte):
        lb = QLabel(texte)
        lb.setWordWrap(True)
        lb.setStyleSheet("font-size:15px;font-weight:600")
        return lb

    def _aide(self, texte):
        return aide(texte)

    def _table(self, t, etroites, large):
        t.verticalHeader().setVisible(False)
        t.setWordWrap(True)
        t.setTextElideMode(Qt.ElideNone)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        for c in etroites:
            t.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeToContents)
        t.horizontalHeader().setSectionResizeMode(large, QHeaderView.Stretch)
        t.itemChanged.connect(lambda _i: t.resizeRowsToContents())

    def _niveau(self):
        return self.niveau.currentData()

    def _cloud(self):
        return self._niveau() != "locale"

    # ------------------------------------------------------------------ 1. l'idée
    def _page_idee(self):
        w = QWidget()
        h = QHBoxLayout(w)
        self.v_depart = QVBoxLayout()
        h.addLayout(self.v_depart)
        v = QVBoxLayout()
        v.addWidget(self._titre(_("Que voulez-vous faire ?")))
        v.addWidget(self._aide(_("Dites-le en quelques mots, comme vous le raconteriez. L'assistant en déduit ce qu'il faut (personnes, "
                                 "objets, style, voix, paroles…) et le déroulé ; vous n'aurez plus qu'à valider ou corriger, carte par "
                                 "carte.")))
        self.c_histoire = ChampAmeliorable("", "idee", 0, self.ameliorer,
                                           _("Exemples :\n· la suite de ce plan : il pose sa tasse, se lève et sort par la porte du "
                                             "jardin\n· une scène : un enfant lâche un ballon rouge qui s'envole au-dessus des toits, sa mère "
                                             "le console\n· une chanson pop joyeuse de 2 minutes, voix d'homme, refrain qui monte\n· une "
                                             "intro de 4 s pour ma chaîne de cuisine, avec mon logo et un petit son"))
        self.histoire = self.c_histoire.t
        self.histoire.setAccessibleName(_("Que voulez-vous faire ?"))      # 1.4.101 : nom pour l'aide qui pilote
        self.c_histoire.change.connect(self._deviner)
        v.addWidget(self.c_histoire, 1)
        # 1.4.197 (Philippe, 25/12 : « surbrillance ok ») : les noms du récit qui ont leur fiche dans la bibliothèque, et ceux qui n'en ont pas
        from .surbrillance import Suivi
        self.l_noms = QLabel("")
        v.addWidget(self.l_noms)
        self.w_choix_noms = QWidget()                         # 1.4.231 : « Directrice » et plusieurs fiches possibles : laquelle ?
        self.g_choix_noms = QGridLayout(self.w_choix_noms)
        self.g_choix_noms.setContentsMargins(0, 0, 0, 0)
        self.w_choix_noms.hide()
        v.addWidget(self.w_choix_noms)
        self.suivi_noms = Suivi(self.histoire, self.l_noms, self._noms_du_recit, self._phrase_sans_image)
        self.c_histoire.change.connect(self.suivi_noms.minuterie.start)            # un texte repris ou amélioré est relu aussi
        v.addWidget(QLabel(_("L'assistant comprend :")))
        self.g_genre = QButtonGroup(self)
        self.r_suite = QRadioButton(_("La suite de ce plan (elle part de sa dernière image, avec les mêmes personnes)"))
        self.r_raccord = QRadioButton(_("Ce qui n'a pas été filmé entre ce plan et le suivant (relier deux rushes)"))
        self.r_raccord.setToolTip(_("La vidéo part de la dernière image de ce plan et arrive exactement sur la première image du "
                                    "plan suivant ; les images clefs entre les deux sont créées avec vos personnes, objets et "
                                    "lieux réels."))
        self.r_scene = QRadioButton(_("Une nouvelle scène vidéo, en plusieurs plans"))
        self.r_musique = QRadioButton(_("Une musique ou une chanson"))
        self.r_logo = QRadioButton(_("Une intro ou un logo animé"))
        for r in (self.r_suite, self.r_raccord, self.r_scene, self.r_musique, self.r_logo):
            self.g_genre.addButton(r)
            r.clicked.connect(lambda _c=False: setattr(self, "_genre_choisi", True))
            r.toggled.connect(lambda _on: self._page_selon_genre())
            v.addWidget(r)
        # 1.4.68 (Philippe, 08/12 : « sur l'assistant musique c'est mélangé avec vidéo plan etc. ») : pour une musique, la page
        # ne montre plus rien de la vidéo et annonce où sont le morceau dont s'inspirer et la voix de référence
        self.l_musique = self._aide(_("Pour cette musique, à l'étape « 2. Ce qu'il faut » : <b>s'inspirer d'un morceau</b> (un fichier "
                                      "de ce poste, les musiques libres et en ligne, votre bibliothèque) et <b>une voix de référence</b> "
                                      "(c'est ma voix, ou une personne d'accord). Les morceaux déjà trouvés sont dans « Récents »."))
        self.l_musique.setTextFormat(Qt.RichText)
        self.l_musique.hide()
        v.addWidget(self.l_musique)
        self.l_rush = self._aide("")
        v.addWidget(self.l_rush)
        h2 = QHBoxLayout()
        h2.addWidget(QLabel(_("Qui vous assiste ?")))
        self.niveau = QComboBox()
        for k, lib in A.niveaux(self.params):
            self.niveau.addItem(lib, k)
        voulu = self.params.get("musique_ia_ecrire")
        self.niveau.setCurrentIndex(max(0, self.niveau.findData(voulu)) if voulu else 0)
        h2.addWidget(self.niveau, 1)
        v.addLayout(h2)
        # 1.4.245 (Philippe, 01/01/2027) : des plans à leur vraie durée, ou toute l'histoire dans une vidéo longue
        self.w_longueur = QWidget()
        hl = QHBoxLayout(self.w_longueur)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.addWidget(QLabel(_("Découpage :")))
        self.longueur = QComboBox()
        self.longueur.setAccessibleName(_("Découpage"))
        self.longueur.addItem(_("En plans, chacun à sa vraie durée (conseillé)"), "")
        long_ = A.moteur_long(self.params)
        self.longueur.addItem(_("Vidéo longue automatique : jusqu'à {d} s en une fois", d=Q.duree_max(None, self.params, long_)) if long_ else
                              _("Vidéo longue automatique (il faut la clef fal.ai)"), "longue")
        self.longueur.setToolTip(_("En plans : l'IA compte le temps des gestes et ne coupe qu'au changement de lieu ou de moment. Vidéo longue : tout part en "
                                   "un seul calcul, avec vos fiches et vos images ; plusieurs vidéos si l'histoire le demande."))
        hl.addWidget(self.longueur, 1)
        v.addWidget(self.w_longueur)
        self.l_longueur = self._aide(_("Plus rapide et sans raccord, mais l'IA peut oublier un détail, et un seul défaut oblige à tout refaire. Un essai en "
                                       "480p, à moitié prix, est proposé avant."))
        self.l_longueur.hide()
        v.addWidget(self.l_longueur)
        self.longueur.currentIndexChanged.connect(lambda _i: self.l_longueur.setVisible(bool(self.longueur.currentData())))
        self.w_style_visuel = QWidget()
        h3 = QHBoxLayout(self.w_style_visuel)            # 1.4.12 : le style visuel gardé dans la bibliothèque sert enfin
        h3.setContentsMargins(0, 0, 0, 0)
        h3.addWidget(QLabel(_("Style visuel :")))
        self.b_style_visuel = QPushButton()
        self.b_style_visuel.setToolTip(_("Un style visuel de votre bibliothèque (lumière, couleurs, grain, cadrages) donné à "
                                         "toutes les images et à toutes les vidéos de la création"))
        m = QMenu(self.b_style_visuel)
        m.addAction(_("Dans ma bibliothèque…"), self.choisir_style_visuel)
        m.addAction(_("Aucun (rendu réaliste)"), lambda: self.choisir_style_visuel(aucun=True))
        self.b_style_visuel.setMenu(m)
        h3.addWidget(self.b_style_visuel, 1)
        v.addWidget(self.w_style_visuel)
        self._maj_style_visuel()
        self.c_realisateur = QCheckBox(_("Le Réalisateur enchaîne tout : il s'arrête seulement sur le brouillon et avant de payer"))
        self.c_realisateur.setToolTip(_("Il prend dans votre bibliothèque ce qui porte le même nom, prépare les plans et les images "
                                        "clefs, montre le brouillon gratuit, puis fabrique quand vous dites « Tout me va ». "
                                        "« ‹ Précédent » le met en pause ; « Relancer le Réalisateur » le reprend."))
        self.c_realisateur.setChecked(bool(self.params.get("assistant_realisateur", A.REALISATEUR_DEFAUT)))
        self.c_realisateur.toggled.connect(lambda x: self.params.__setitem__("assistant_realisateur", bool(x)))
        v.addWidget(self.c_realisateur)
        self.b_libre = QPushButton(_("Laisser faire l'IA : une vidéo en une fois…"))      # 1.4.233 (Philippe, 30/12)
        self.b_libre.setToolTip(_("Sans plans ni réglages : votre phrase part telle quelle, l'IA choisit tout. Ultra rapide, un peu au hasard."))
        self.b_libre.clicked.connect(lambda: self.ed.video_libre(self.c_histoire.texte()))
        v.addWidget(self.b_libre)
        b = QPushButton(_("Reprendre une création en cours…"))          # 1.1.13 : après une erreur ou une fermeture
        b.setToolTip(_("Les vidéos préparées sur ce poste : fiches, images clefs et plans déjà faits sont repris, rien n'est "
                       "refait ni payé deux fois"))
        b.clicked.connect(self.reprendre_en_cours)
        v.addWidget(b)
        self.l_manques = QLabel("")
        self.l_manques.setWordWrap(True)
        self.l_manques.setStyleSheet("color:#c98a00")
        v.addWidget(self.l_manques)
        h.addLayout(v, 1)
        return w

    def _preparer_depart(self):
        """L'image d'où part la suite : la dernière image du plan choisi (ou la photo)."""
        p, c = self.ed.projet, self.clip
        m = p.media(c["media"]) if c else None
        ok = bool(c and m and m.get("genre") in ("video", "image") and os.path.exists(m.get("chemin") or ""))
        if ok:
            if m.get("genre") == "image":
                self.image = m["chemin"]
            else:
                from . import prolonger
                self.image = prolonger._image(m["chemin"], float(c["src_fin"]) - 1.5 / max(1.0, float(p.cadence)),
                                              os.path.join(Q.dossier(self.seq), "depart.png"))
                ok = os.path.exists(self.image)
        self.r_suite.setEnabled(ok)
        (self.r_suite if ok else self.r_scene).setChecked(True)
        self.image_b, self.image_ab, self.clip_b = "", "", None
        self.l_rush.setText(_("Plan choisi : « {n} ».", n=c.get("nom") or m.get("nom", "")) if ok else
                            _("Pour continuer un plan : clic droit sur le plan dans la timeline › « Continuer ce plan avec "
                              "l'assistant IA… »."))
        self.l_manques.setText(" ".join(A.manques(self.params)))
        if ok:
            self.v_depart.addWidget(QLabel(_("La suite part de cette image :")))
            vg = Vignette(self.image, 260)
            vg.clic.connect(lambda ch: agrandir(self, ch))
            self.v_depart.addWidget(vg)
            if m.get("genre") == "video":
                self._preparer_suivant(c)
            self.v_depart.addStretch(1)
        self.r_raccord.setEnabled(bool(self.image_b))

    def _preparer_suivant(self, c):
        """0.9.87 : le plan qui suit sur la même piste ; sa première image est l'arrivée d'un raccord."""
        from .projet import fin_clip
        p = self.ed.projet
        fin = fin_clip(c)
        suivants = sorted((x for x in p.clips_piste(c.get("piste", "video")) if x["id"] != c["id"] and x["debut"] >= fin - 0.05),
                          key=lambda x: x["debut"])
        if not suivants:
            return
        cb = suivants[0]
        mb = p.media(cb["media"])
        if not (mb and os.path.exists(mb.get("chemin") or "")):
            return
        if mb.get("genre") == "image":
            self.image_b = mb["chemin"]
        elif mb.get("genre") == "video":
            from . import prolonger
            self.image_b = prolonger._image(mb["chemin"], float(cb.get("src_debut") or 0.0) + 1.0 / max(1.0, float(p.cadence)),
                                            os.path.join(Q.dossier(self.seq), "arrivee_raccord.png"))
        if not (self.image_b and os.path.exists(self.image_b)):
            self.image_b = ""
            return
        self.clip_b = cb
        self.image_ab = A.image_raccord(self.image, self.image_b, os.path.join(Q.dossier(self.seq), "raccord_avant_apres.png"))
        self.v_depart.addWidget(QLabel(_("Début du plan suivant (pour relier) :")))
        vb = Vignette(self.image_b, 260)
        vb.clic.connect(lambda ch: agrandir(self, ch))
        self.v_depart.addWidget(vb)

    def _raccord(self):
        return self.genre == "video" and self.r_raccord.isChecked() and bool(getattr(self, "image_b", ""))

    def _image_cartes(self):
        """L'image où l'on encadre les personnes : avant | après pour un raccord, sinon la dernière image du plan."""
        return self.image_ab if self._raccord() and self.image_ab else self.image

    def _deviner(self):
        """Le genre se déduit des mots au fil de la frappe, tant que l'utilisateur n'a pas choisi lui-même."""
        if self._genre_choisi:
            return
        g = I.deviner_genre(self.c_histoire.texte(), bool(self.image))
        if g == "suite" and self.r_raccord.isChecked():
            return                                  # relier deux rushes reste choisi
        {"suite": self.r_suite, "scene": self.r_scene, "musique": self.r_musique, "logo": self.r_logo}[g].setChecked(True)

    EXEMPLES_MUSIQUE = _("Exemples :\n· une chanson pop joyeuse de 2 minutes, voix d'homme, refrain qui monte\n· une musique calme au "
                         "piano pour une vidéo de voyage, 1 minute 30\n· dans le style de mon morceau, avec ma voix, paroles sur "
                         "l'été")

    def _page_selon_genre(self):
        """1.4.68 : la page 1 suit le genre coché : étapes, exemples et réglages de la musique ou de la vidéo."""
        if not hasattr(self, "l_musique"):
            return
        mus = self.r_musique.isChecked()
        logo = self.r_logo.isChecked()
        self.l_musique.setVisible(mus)
        self.w_style_visuel.setVisible(not mus)
        self.w_longueur.setVisible(not mus and not logo)
        self.l_longueur.setVisible(not mus and not logo and bool(self.longueur.currentData()))
        self.c_realisateur.setVisible(not mus and not logo)
        if hasattr(self, "b_libre"):
            self.b_libre.setVisible(not mus and not logo)
        self.l_rush.setVisible(not mus and not logo)
        self.l_manques.setVisible(not mus)
        if hasattr(self, "suivi_noms"):
            self.suivi_noms.maj()
        if not hasattr(self, "_exemples_video"):
            self._exemples_video = self.c_histoire.t.placeholderText()
        self.c_histoire.t.setPlaceholderText(self.EXEMPLES_MUSIQUE if mus else self._exemples_video)
        if self.pages.currentIndex() == P_IDEE:
            g = "musique" if mus else "intro" if logo else "video"
            self.fil.setText("   ›   ".join(f"<b>{e}</b>" if p == P_IDEE else e for p, e in ETAPES[g]))

    def choisir_genre(self, genre):
        """Ouvert depuis le menu Musique : la musique est choisie d'office (on peut encore changer), si l'on est au début."""
        if self.pages.currentIndex() == P_IDEE:
            {"musique": self.r_musique, "scene": self.r_scene, "suite": self.r_suite, "intro": self.r_logo}[genre].setChecked(True)
            self._genre_choisi = True

    def _suite(self):
        """La vidéo part de la dernière image du plan choisi (continuer, ou relier au plan suivant)."""
        return self.genre == "video" and (self.r_suite.isChecked() or self._raccord()) and bool(self.image)

    # ------------------------------------------------------------------ améliorer un texte (tout champ)
    def ameliorer(self, champ, contexte=""):
        if self._en_calcul():
            return
        texte, quoi, niveau = champ.texte(), champ.quoi, self._niveau()
        ctx = contexte or (self.c_histoire.texte() if champ is not self.c_histoire else "")

        def fin(r, e):
            if e or not r:
                return
            if self._cloud():
                A.depenser(self._etat_budget(), _("Texte amélioré"), A.PRIX_LECTURE)
            neuf, pourquoi = r
            choisi = choisir_proposition(self, texte, neuf, pourquoi)
            if choisi is not None:
                champ.mettre(choisi)
                self.etat.setText("✓ " + _("Texte amélioré."))
            else:
                self.etat.setText(_("Votre texte est gardé."))
        self._lancer(lambda _t: I.ameliorer_texte(self.params, texte, quoi, ctx, niveau), _("L'IA améliore le texte"), fin)

    def _etat_budget(self):
        if self.genre == "musique" and self.musique is not None:
            return self.musique
        if self.genre == "intro" and getattr(self, "intro", None) is not None:
            return self.intro
        return self.seq

    # ------------------------------------------------------------------ 2. qui et quoi (vidéo) : les cartes
    def _page_qui(self):
        w = QWidget()
        h = QHBoxLayout(w)
        self.v_image = QVBoxLayout()
        h.addLayout(self.v_image)
        v = QVBoxLayout()
        v.addWidget(self._titre(_("Qui et quoi voit-on ? Une carte par personne et par objet important")))
        v.addWidget(self._aide(_("L'assistant a déduit une fiche par personne (jamais deux personnes sur une fiche) et par objet qui revient. "
                                 "Pour chacune, dites d'où elle vient : dans l'image (le cadre de même couleur ; cliquez ou tracez pour le "
                                 "corriger), une photo à vous, ou inventée d'après sa description. « ✨ Améliorer » reformule la "
                                 "description.")))
        self.w_cartes = QWidget()
        self.v_cartes = QVBoxLayout(self.w_cartes)
        v.addWidget(_defile(self.w_cartes), 1)
        hb = QHBoxLayout()
        for lib, genre in ((_("+ Une personne"), "personne"), (_("+ Un objet"), "objet"), (_("+ Un lieu"), "lieu")):
            b = QPushButton(lib)
            b.clicked.connect(lambda _c=False, g=genre: self._ajouter_carte(g))
            hb.addWidget(b)
        hb.addStretch(1)
        self.b_film = QPushButton(_("Images du film…"))           # 1.4.245
        self.b_film.setToolTip(_("Un lieu, un véhicule, un chemin… pris sur ce poste ou créés par l'IA pour cette vidéo, et rangés d'après votre texte"))
        self.b_film.clicked.connect(lambda: self.images_film())
        hb.addWidget(self.b_film)
        v.addLayout(hb)
        self.accord = QCheckBox(_("Les personnes réelles (de l'image ou des photos) sont d'accord pour être animées par l'IA (ou c'est moi)"))
        v.addWidget(self.accord)
        h.addLayout(v, 1)
        return w

    def images_film(self):
        """1.4.245 : la fenêtre « Images du film » ; une image qui montre une carte (Laura, la Porsche) devient la photo de cette carte."""
        from . import images_film as IF
        from .dialogues_images_film import DialogueImagesFilm
        if self._en_calcul():
            return
        self._lire()
        d = DialogueImagesFilm(self, self.seq, self.params, self._niveau(), self.ed)
        self._test_film(d) if hasattr(self, "_test_film") else d.exec()
        poses = []
        for e in IF.liste(self.seq):
            c = next((c for c in self.cartes if e.get("carte") and (c.e.get("nom") or "").lower() == e["carte"].lower()), None)
            if c is not None and c.e.get("source") == "inventer" and not c.e.get("photo"):
                c.e.update(source="photo", photo=e["image"])
                c.rafraichir()
                poses.append(c.e["nom"])
            elif e.get("carte") and (c is None or c.e.get("photo") != e["image"]):
                e["carte"] = ""                             # la carte a déjà son image : celle-ci part à part
        if poses and self.seq.get("accord_images_film"):
            self.accord.setChecked(True)
        Q.enregistrer(self.seq)
        n = len(IF.liste(self.seq))
        if n:
            self.etat.setText(_("{n} image(s) du film partiront avec la vidéo.", n=n) + (" " + _("Photo posée sur la carte : {l}.", l=", ".join(poses)) if poses else ""))

    def _element_de(self, p, lieu=False):
        if lieu:
            return I.element("lieu", p["nom"], p.get("description", ""), p.get("source") or "inventer", genre="lieu",
                             photo=p.get("photo", ""), images=list(p.get("images") or []), biblio=p.get("biblio", ""))
        return I.element(p.get("genre", "personne"), p["nom"], p.get("brut") or p.get("description", ""),
                         p.get("source") or ("image" if p.get("sur_image") else "inventer"), genre=p.get("genre", "personne"),
                         boite=p.get("boite"), photo=p.get("photo", ""), decoupe=p.get("decoupe", ""), style=p.get("style", ""),
                         position=p.get("position", ""), biblio=p.get("biblio", ""), planche=p.get("planche", ""),
                         images=list(p.get("images") or []) if p.get("source") == "bibliotheque" else [],
                         tenue=p.get("tenue") or None, mode=p.get("mode", ""))

    def _remplir_cartes(self):
        vider(self.v_cartes)
        self.cartes = []
        for p in self.seq["personnages"]:
            self._carte(self._element_de(p))
        for li in self.seq.get("lieux") or []:
            self._carte(self._element_de(li, lieu=True))
        self.v_cartes.addStretch(1)
        vider(self.v_image)
        self.image_cadres = None
        if self._suite():
            self.image_cadres = ImageCadres(self._image_cartes(), 320)
            self.image_cadres.trace.connect(self._cadre_trace)
            self.v_image.addWidget(QLabel(_("Avant | après (les deux rushes) :") if self._raccord() else _("Dernière image du plan :")))
            self.v_image.addWidget(self.image_cadres)
            self.v_image.addWidget(self._aide(_("Cliquez une carte, puis cliquez ou tracez ici la personne ou l'objet.")))
            self.v_image.addStretch(1)
        self.accord.setChecked(any(p.get("accord") for p in self.seq["personnages"]))
        self._maj_cadres()

    def _carte(self, e):
        k = len(self.cartes)
        sources = I.sources(e["type"])
        if not self._suite():
            sources = [s for s in sources if s[0] != "image"]
            if e.get("source") == "image":
                e["source"] = "inventer"
        c = CarteElement(e, sources, self._options_personne, I.manque, self.ameliorer, COULEURS[k % len(COULEURS)], self._retirer_carte,
                         {"personne": _("Personne"), "objet": _("Objet"), "lieu": _("Lieu")}[e["type"]], self.garder_carte)
        c.change.connect(self._maj_cadres)
        c.active.connect(self._activer)
        self.cartes.append(c)
        self.v_cartes.insertWidget(len(self.cartes) - 1, c)
        return c

    def _ajouter_carte(self, genre):
        n = sum(1 for c in self.cartes if c.e["type"] == genre) + 1
        nom = {"personne": _("Personne {n}", n=n), "objet": _("Objet {n}", n=n), "lieu": _("Lieu {n}", n=n)}[genre]
        e = I.element(genre, nom, "", "image" if self._suite() else "inventer", genre=genre)
        if self._suite() and genre != "lieu":
            e["boite"] = A.boite_par_defaut({})
        c = self._carte(e)
        self._activer(c)
        self._maj_cadres()

    def _retirer_carte(self, c):
        if c in self.cartes:
            self.cartes.remove(c)
            c.hide()
            c.setParent(None)
            c.deleteLater()
            self._maj_cadres()

    def _activer(self, c):
        self._active = c
        for x in self.cartes:
            x.setStyleSheet(f"CarteElement{{border:{3 if x is c else 2}px solid {x._couleur};border-radius:8px}}")
        self._maj_cadres()

    def _maj_cadres(self):
        if hasattr(self, "suivi_noms"):
            self.suivi_noms.minuterie.start()                 # une carte change : le récit de l'étape 1 suit
        if getattr(self, "image_cadres", None) is None:
            return
        actif = getattr(self, "_active", None)
        self.image_cadres.cadres = [(k + 1, c._couleur, c.e.get("boite") if c.e.get("source") == "image" and c.e["type"] != "lieu" else None)
                                    for k, c in enumerate(self.cartes)]
        self.image_cadres.actif = self.cartes.index(actif) if actif in self.cartes else -1
        self.image_cadres.update()

    def _cadre_trace(self, boite):
        c = getattr(self, "_active", None)
        if c not in self.cartes:
            self.etat.setText(_("Cliquez d'abord la carte de la personne ou de l'objet."))
            return
        if c.e["type"] == "lieu":
            self.etat.setText(_("Un lieu pris dans l'image garde toute l'image : rien à encadrer."))
            return
        c.e["boite"] = [round(x, 4) for x in boite]
        c.e["decoupe"] = ""
        if c.e.get("source") != "image":
            c.radios["image"].setChecked(True)
        try:
            c.e["decoupe"] = A.decouper(self._image_cartes(), c.e["boite"], os.path.join(Q.dossier(self.seq), f"decoupe_carte_{id(c) % 10 ** 6}.png"),
                                         personne=c.e.get("type") != "objet" and c.e.get("genre") != "objet")
        except Exception:      # noqa: BLE001
            c.e["decoupe"] = ""
        c.rafraichir()
        self._maj_cadres()

    def _options_personne(self, carte, source):
        e = carte.e
        if source == "bibliotheque":
            return self._options_bibliotheque(carte)
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(24, 0, 0, 0)
        if source == "image" and e["type"] == "lieu":
            v.addWidget(self._aide(_("Le décor de la dernière image sert de référence au lieu.")))
        elif source == "image":
            if e.get("decoupe") and os.path.exists(e["decoupe"]):
                h = QHBoxLayout()
                h.addWidget(Vignette(e["decoupe"], 110))
                h.addWidget(self._aide(_("Ce qui servira à faire sa fiche. Pas la bonne personne ? Cliquez-la ou tracez son cadre sur "
                                         "l'image.")), 1)
                v.addLayout(h)
            else:
                v.addWidget(self._aide(_("Cadre {n} sur l'image : cliquez cette carte, puis la personne ou l'objet sur l'image.",
                                         n=self.cartes.index(carte) + 1 if carte in self.cartes else len(self.cartes) + 1)))
        elif source == "photo":
            h = QHBoxLayout()
            b = QPushButton(_("Choisir la photo…"))
            b.clicked.connect(lambda: self._choisir_photo(carte))
            h.addWidget(b)
            br = QPushButton(_("Image d'un rush…"))
            br.setToolTip(_("Placez la ligne rouge sur un rush (ou une photo du montage) où on le voit, puis encadrez-le"))
            br.clicked.connect(lambda: self._photo_ligne_rouge(carte))
            h.addWidget(br)
            h.addWidget(QLabel(os.path.basename(e.get("photo") or "") or _("aucune")), 1)
            v.addLayout(h)
        if e["type"] == "lieu":
            return w
        h = QHBoxLayout()
        b = QPushButton(_("✨ Compléter la description"))
        b.setToolTip(_("L'IA écrit une description complète (âge, allure, vêtements ; couleur, forme) en gardant la vôtre"))
        b.clicked.connect(lambda: self._aider_description(carte))
        h.addWidget(b)
        b2 = QPushButton(_("Style « à la manière de »…"))
        b2.setToolTip(_("Une allure, jamais un visage copié"))
        b2.clicked.connect(lambda: self._style_carte(carte))
        h.addWidget(b2)
        if e.get("style"):
            h.addWidget(QLabel(_("Style : {s}", s=e["style"])), 1)
        h.addStretch(1)
        v.addLayout(h)
        if e.get("type") == "personne":
            self._ligne_tenue(carte, v)
        self._ligne_gros_plan(carte, v)
        return w

    def _ligne_gros_plan(self, carte, v, biblio=False):
        """1.4.34 : le gros plan (visage d'une personne, détail d'un objet) que les IA reçoivent en premier. Pour une carte
        de la bibliothèque il se fait dans « Ma bibliothèque… » ; ici, on l'encadre sur la photo ou la découpe du rush."""
        e = carte.e
        if e.get("type") not in ("personne", "objet"):
            return
        h = QHBoxLayout()
        if biblio:
            n = len(Q.gros_plans({"planche": e.get("planche"), "images": e.get("images") or [], "gros_plans": e.get("gros_plans")}))
            h.addWidget(self._aide(_("Gros plans : {n}. Ils se font dans « Ma bibliothèque… » (visage ou détail, de près) : les "
                                     "IA les reçoivent en premier pour ne rien changer.", n=n)), 1)
            v.addLayout(h)
            return
        source = next((x for x in (e.get("decoupe"), e.get("photo")) if x and os.path.exists(x)), "")
        b = QPushButton(_("Gros plan du visage…") if e.get("type") == "personne" else _("Gros plan de l'objet…"))
        b.setToolTip(_("Gratuit : vous encadrez le visage (ou le détail) sur sa photo ; les IA reçoivent ce gros plan en premier "
                       "pour le garder identique d'un plan à l'autre"))
        b.setEnabled(bool(source))
        b.clicked.connect(lambda: self._gros_plan_carte(carte, source))
        h.addWidget(b)
        for x in [g for g in e.get("gros_plans") or [] if os.path.exists(g)][:3]:
            h.addWidget(Vignette(x, 56))
        h.addStretch(1)
        v.addLayout(h)

    def _gros_plan_carte(self, carte, source):
        import tempfile
        from .cartes_assistant import encadrer
        e = carte.e
        boite = getattr(self, "_test_boite", None) or encadrer(self, source, _("Encadrez le gros plan de « {n} »", n=e.get("nom", "")))
        if not boite:
            return
        f = A.decouper(source, boite, os.path.join(tempfile.mkdtemp(), "gros_plan.png"), marge=0.04, detourer=False)
        if f:
            e["gros_plans"] = [x for x in e.get("gros_plans") or [] if os.path.exists(x)] + [f]
            carte.rafraichir()
            self.etat.setText(_("✓ Gros plan gardé : les IA le recevront en premier."))

    def _ligne_tenue(self, carte, v, biblio=False):
        """« Tenue dans cette scène » ; 1.4.23 (Philippe, 01/12 : absente pour un personnage pris dans la bibliothèque) :
        aussi pour lui — sa fiche est alors refaite avec cette tenue pour cette création (environ 0,04 $), sa fiche de
        bibliothèque ne change pas."""
        from . import tenues as T
        e = carte.e
        ht = QHBoxLayout()
        ht.addWidget(QLabel(_("Tenue dans cette scène")))
        def tenue(ident, carte=carte):
            carte.e["tenue"] = T.portee(T.trouver(self.params, ident))
        from .dialogues_tenues import ChoixTenue               # 1.4.195 : la tenue se voit, et se crée ici
        ct = ChoixTenue(self.params, T.connaitre(e.get("tenue")), _("Celle de sa fiche") if biblio else
                        _("Celle de l'image ou de la description"),
                        _("★ = votre bibliothèque. Sa fiche est dessinée avec cette tenue, et chaque plan la rappelle.") +
                        ("\n" + _("Une autre tenue que celle de sa fiche : la fiche est refaite pour cette création (environ 0,04 $) ; "
                                  "sa fiche de bibliothèque ne change pas.") if biblio else ""), tenue)
        ht.addWidget(ct, 1)
        v.addLayout(ht)

    def _choisir_photo(self, carte):
        from .widgets import ouvrir_fichier
        ch = ouvrir_fichier(self, _("Photo de « {n} »", n=carte.e.get("nom", "")), _("Images") + " (*.png *.jpg *.jpeg *.webp)", "image",
                            self.params)
        if ch:
            carte.e["photo"] = ch
            carte.rafraichir()

    def _photo_ligne_rouge(self, carte):
        """0.9.88 : la personne, l'objet ou le lieu pris dans n'importe quel rush (ligne rouge), puis encadré."""
        from .cartes_assistant import encadrer, image_ligne_rouge
        t = self.ed.timeline.position
        image = image_ligne_rouge(self.ed)
        if not image:
            self.etat.setText(_("Placez la ligne rouge sur une image d'un rush ou d'une photo, puis recommencez."))
            return
        if carte.e.get("type") == "lieu":
            carte.e["photo"] = image
            carte.rafraichir()
            return
        boite = getattr(self, "_test_boite", None)
        if boite is None:
            boite = encadrer(self, image, _("Encadrez « {n} »", n=carte.e.get("nom", "")))
            if not boite:
                return
        dec = A.decouper(image, boite, os.path.join(Q.dossier(self.seq), f"rush_{id(carte) % 10 ** 6}_{int(t * 1000)}.png"),
                         personne=carte.e.get("type") != "objet" and carte.e.get("genre") != "objet")
        if dec:
            carte.e["photo"] = dec
            carte.rafraichir()
            self.etat.setText(_("✓ Pris dans le rush : sa fiche sera faite d'après cette image."))

    def _style_carte(self, carte):
        from .dialogues_creatif import choisir_style
        nom = choisir_style(self, self.params, "video")
        if nom:
            carte.e["style"] = nom
            carte.rafraichir()

    def _aider_description(self, carte):
        if self._en_calcul():
            return
        e = dict(carte.e)
        image = e.get("decoupe") if e.get("source") == "image" and e.get("decoupe") else (e.get("photo") if e.get("source") == "photo" else None)
        histoire, niveau = self.seq.get("histoire", ""), self._niveau()

        def fin(r, err):
            if err or not r:
                return
            if self._cloud():
                A.depenser(self.seq, _("Description complétée"), A.PRIX_LECTURE)
            choisi = choisir_proposition(self, e.get("description", ""), r)
            if choisi is not None:
                carte.mettre_description(choisi)
        self._lancer(lambda _t: A.aider_a_decrire(self.params, e, histoire, niveau, image), _("L'IA complète la description"), fin)

    def _lire_lieux(self):
        return [{"nom": c.e["nom"].strip(), "description": (c.e.get("description") or "").strip(), "source": c.e.get("source") or "inventer",
                 "sur_image": c.e.get("source") == "image", "photo": c.e.get("photo", ""), "images": c.e.get("images") or [],
                 "biblio": c.e.get("biblio", "")} for c in self.cartes if c.e["type"] == "lieu" and (c.e.get("nom") or "").strip()]

    def _lire_cartes(self):
        persos = []
        for c in self.cartes:
            e = c.e
            if not (e.get("nom") or "").strip() or e["type"] == "lieu":
                continue
            persos.append({"nom": e["nom"].strip(), "genre": e.get("genre") or e["type"], "sur_image": e.get("source") == "image",
                           "position": e.get("position", ""), "description": (e.get("description") or "").strip(),
                           "style": e.get("style", ""), "source": e.get("source") or "inventer", "boite": e.get("boite"),
                           "photo": e.get("photo", ""), "decoupe": e.get("decoupe") or None, "biblio": e.get("biblio", ""),
                           "planche": e.get("planche", "") if e.get("source") == "bibliotheque" else None,
                           "images": e.get("images") if e.get("source") == "bibliotheque" else None,
                           "accord": (bool(self.accord.isChecked()) and e.get("source") in ("image", "photo")) or
                                     (e.get("source") == "bibliotheque" and bool(e.get("accord"))),
                           "tenue": e.get("tenue") or None, "mode": e.get("mode", ""),
                           "gros_plans": [x for x in e.get("gros_plans") or [] if x and os.path.exists(x)] or None})
        return persos

    def _avec_personnes_reelles(self):
        return any(c.e.get("type") == "personne" and c.e.get("source") in ("image", "photo") for c in self.cartes)

    # ------------------------------------------------------------------ bibliothèque (0.9.81)
    def _depuis_catalogue(self, carte):
        """0.9.89 : la bibliothèque toute faite, filtrée pour cette carte ; l'entrée prise remplit la carte."""
        from . import bibliotheque_creations as B
        from .dialogues_catalogue_prompts import DialogueCatalogue
        genres = {"personne": ("personnage",), "objet": ("objet",), "lieu": ("lieu",)}.get(carte.e.get("type"), None)
        d = getattr(self, "_test_catalogue", None) or DialogueCatalogue(self, self.params, genres)
        if not getattr(self, "_test_catalogue", None):
            d.exec()
        if d.ajoutees:
            x = d.ajoutees[-1]
            B.vers_carte(x, carte.e)
            carte.e["source"] = "bibliotheque"
            carte.nom.blockSignals(True)
            carte.nom.setText(carte.e["nom"])
            carte.nom.blockSignals(False)
            carte.mettre_description(carte.e.get("description", ""))
            carte.rafraichir()

    def _mes_voix_carte(self, carte):
        """1.2.0 : la voix de la carte prise dans « Mes voix… » (voix gardées, variantes, catalogue « à la manière de »)."""
        from .dialogues_mes_voix import choisir_voix
        mus = (getattr(self, "musique", None) or {}).get("elements") or []
        paroles = next((x.get("texte", "") for x in mus if x.get("type") == "paroles"), "")
        c = choisir_voix(self, self.params, paroles)
        if not c:
            return None
        e = carte.e
        e.update(source="bibliotheque", nom=c["nom"], description=c["voix_decrite"].get("fr", ""),
                 voix_decrite={"en": c["voix_decrite"].get("en", ""), "fr": c["voix_decrite"].get("fr", "")}, biblio=c.get("entree", ""),
                 voix_choisie={k: c.get(k) for k in ("nom", "entree", "variante", "catalogue") if c.get(k)})
        if c.get("reference"):
            e.update(voix_seule=c["reference"], accord=True)
        else:
            e.pop("voix_seule", None)
        carte.nom.blockSignals(True)
        carte.nom.setText(e["nom"])
        carte.nom.blockSignals(False)
        carte.mettre_description(e.get("description", ""))
        carte.rafraichir()
        return c

    def _options_bibliotheque(self, carte):
        from . import bibliotheque_creations as B
        e = carte.e
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(24, 0, 0, 0)
        if e.get("type") == "voix":                        # 1.2.0 : voix par familles, variantes et catalogue
            h = QHBoxLayout()
            b = QPushButton(_("Mes voix…"))
            b.clicked.connect(lambda: self._mes_voix_carte(carte))
            h.addWidget(b)
            h.addWidget(self._aide((e.get("voix_choisie") or {}).get("nom") or _("Aucune voix choisie")), 1)
            v.addLayout(h)
            return w
        entrees = B.lister(self.params, B.CARTES_POUR.get(e["type"], ()))
        h = QHBoxLayout()
        cb = QComboBox()
        cb.addItem(_("Choisir…") if entrees else _("Rien encore de ce genre dans votre bibliothèque"), "")
        for x in entrees:
            cb.addItem(x["nom"], x["id"])
        cb.setCurrentIndex(max(0, cb.findData(e.get("biblio") or "")))
        h.addWidget(cb, 1)
        b = QPushButton(_("Ma bibliothèque…"))
        b.setToolTip(_("Voir, créer, renommer ce qui est gardé"))
        b.clicked.connect(lambda: self.ed.bibliotheque_creations())
        h.addWidget(b)
        bt = QPushButton(_("Toute faite…"))
        bt.setToolTip(_("Prendre une description toute prête (lieu, véhicule, avion, personnage type) : elle rejoint votre "
                        "bibliothèque et cette carte"))
        bt.clicked.connect(lambda: self._depuis_catalogue(carte))
        h.addWidget(bt)
        v.addLayout(h)
        choisie = next((x for x in entrees if x["id"] == e.get("biblio")), None)
        if choisie:
            # 1.4.57 : la carte a gardé une copie ; si la bibliothèque a changé depuis, on le voit et on la reprend d'un clic
            desc_b = (choisie.get("description") or "").strip()
            if desc_b and desc_b != (e.get("description") or "").strip():
                hr = QHBoxLayout()
                lr = self._aide(_("La bibliothèque a une autre description (changée depuis)."))
                hr.addWidget(lr, 1)
                br = QPushButton(_("↻ Reprendre de la bibliothèque"))

                def reprendre(_c=False, x=choisie):
                    B.vers_carte(x, e)
                    carte.mettre_description(e.get("description", ""))
                    carte.rafraichir()
                    self._maj_cadres()
                br.clicked.connect(reprendre)
                hr.addWidget(br)
                v.addLayout(hr)
            hh = QHBoxLayout()
            if B.apercu(choisie):
                hh.addWidget(Vignette(B.apercu(choisie), 110))
            hh.addWidget(self._aide(B.resume(choisie)), 1)
            v.addLayout(hh)
            if e.get("type") == "personne":
                self._ligne_tenue(carte, v, biblio=True)
            self._ligne_gros_plan(carte, v, biblio=True)

        def choisir(_i):
            x = next((y for y in entrees if y["id"] == cb.currentData()), None)
            if x is None:
                return
            B.vers_carte(x, e)
            carte.nom.blockSignals(True)
            carte.nom.setText(e["nom"])
            carte.nom.blockSignals(False)
            carte.mettre_description(e.get("description", ""))
            carte.rafraichir()
            self._maj_cadres()
        cb.currentIndexChanged.connect(choisir)
        return w

    def garder_carte(self, carte, planche=""):
        """« ☆ Garder » : la carte telle qu'elle est (fiche, découpe, voix, style) rangée dans la bibliothèque, sous un nom choisi."""
        from . import bibliotheque_creations as B
        e = carte.e if hasattr(carte, "e") else carte
        if not planche and e.get("type") in ("personne", "objet"):
            p = next((x for x in self.seq["personnages"] if x["nom"].lower() == (e.get("nom") or "").lower()), None)
            planche = (p or {}).get("planche", "")
        nom, ok = self._precision(_("Garder dans ma bibliothèque"), _("Nom sous lequel le retrouver (ex. : « Chanteuse rock chaude », "
                                                                     "« Vieux marin à la barbe blanche ») :"), e.get("nom", ""))
        if not ok or not nom.strip():
            return
        try:
            x = B.depuis_carte(self.params, e, nom.strip(), planche)
        except Exception as err:      # noqa: BLE001
            self.etat.setText("✕ " + texte_erreur(err))
            return
        self.etat.setText(_("✓ « {n} » est dans votre bibliothèque ({g}).", n=x["nom"], g=B.GENRES[x["genre"]][0]))

    def _cartes_completes(self):
        manquent = [f"{k + 1}. {c.e.get('nom')} : {I.manque(c.e)}" for k, c in enumerate(self.cartes) if I.manque(c.e)]
        if manquent:
            self.etat.setText(_("A compléter : {l}", l=" · ".join(manquent)))
        return not manquent

    # ------------------------------------------------------------------ 3. plans (vidéo)
    def _page_plans(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(self._titre(_("Voici les plans, montés comme au cinéma")))
        self.l_aide_plans = self._aide(_("Chaque ligne est un plan joué d'une traite, à la durée de ses gestes ; au plus deux visages de face, et des plans "
                                 "de coupe sans visage (mains, pieds, porte, roue) qui cachent les raccords. Corrigez le texte, "
                                 "qui on voit (noms séparés par une virgule ; vide = personne, seulement le décor ou un objet), le "
                                 "cadrage, la durée ou qui est de face. Les personnes qui ne sont plus visibles (dans la voiture, sorties) ne "
                                 "reviennent pas : survolez « Qui » pour voir où elles sont. Chaque scène part de sa propre image "
                                 "de départ, que vous validez à l'étape suivante."))
        self._aide_plans_avant = self.l_aide_plans.text()
        v.addWidget(self.l_aide_plans)
        self.t_plans = QTableWidget(0, 5)
        self.t_plans.setHorizontalHeaderLabels([_("Ce qu'on voit"), _("Qui"), _("Cadrage"), _("Durée (s)"), _("De face")])
        self.t_plans.horizontalHeaderItem(4).setToolTip(_("Au plus deux personnes vues de face ; les autres sont de dos ou de loin. "
                                                          "« Plan de coupe » : aucun visage (mains, pieds, porte, roue…)"))
        self._table(self.t_plans, (1, 3, 4), 0)
        from .surbrillance import NomsColores                    # 1.4.198 : la couleur de la carte et de son cadre, dans le texte des plans
        self.noms_colores = NomsColores(self.t_plans, lambda: getattr(self, "_noms_plans", []))
        for col in (0, 1):
            self.t_plans.setItemDelegateForColumn(col, self.noms_colores)
        self.t_plans.itemChanged.connect(lambda _i: self._maj_noms_plans())
        # 1.4.4 : ce que la relecture sur ce poste relève dans les plans, avec « Corriger » (un clic, modifiable ensuite)
        hr = QHBoxLayout()
        self.l_releve = QLabel("")
        self.l_releve.setWordWrap(True)
        self.l_releve.setStyleSheet("color:#ffcc4d")
        hr.addWidget(self.l_releve, 1)
        self.b_releve = QPushButton(_("Corriger"))
        self.b_releve.setToolTip(_("Applique les corrections proposées ; tout reste modifiable dans le tableau"))
        self.b_releve.clicked.connect(self._corriger_releve)
        hr.addWidget(self.b_releve)
        v.addLayout(hr)
        v.addWidget(self.t_plans, 1)
        self.l_noms_plans = QLabel("")
        self.l_noms_plans.setWordWrap(True)
        self.l_noms_plans.hide()
        self.l_noms_plans.linkActivated.connect(self._joindre_biblio)
        v.addWidget(self.l_noms_plans)
        h = QHBoxLayout()
        for lib, fn in ((_("Ajouter un plan"), self._ajouter_plan), (_("Retirer"), lambda: self._retirer(self.t_plans)),
                        ("▲", lambda: self._deplacer_plan(-1)), ("▼", lambda: self._deplacer_plan(1)),
                        (_("Réunir ▼"), self._reunir_plans), (_("✨ Améliorer le plan choisi"), self._ameliorer_plan),
                        (_("✨ Vérifier la continuité"), self.verifier_continuite)):
            b = QPushButton(lib)
            b.clicked.connect(fn)
            if fn == self._reunir_plans:
                b.setToolTip(_("Le plan choisi et le suivant n'en font plus qu'un"))
            if lib in ("▲", "▼"):
                b.setToolTip(_("Monter le plan choisi") if lib == "▲" else _("Descendre le plan choisi"))
                b.setFixedWidth(40)
            h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        hm = QHBoxLayout()
        hm.addWidget(QLabel(_("Moteur vidéo")))
        self.moteur = QComboBox()
        from . import generateurs_video as GV
        conseil = A.moteur_conseille(self.params)
        self.moteur.addItem(_("IA de ce poste (gratuite ; plans courts, personnages peu fidèles)"), "locale")
        # 1.4.157 (Philippe, 19/12) : rangés par famille : scène complexe (Muse), simple ou moyenne (Grok), autres
        self._remplir_moteurs(conseil)
        self.moteur.setCurrentIndex(max(0, self.moteur.findData(A.moteur_de_depart(self.params))))   # 1.4.51
        self.moteur.currentIndexChanged.connect(self._moteur_choisi)
        hm.addWidget(self.moteur, 1)
        v.addLayout(hm)
        self.l_conseil_moteur = QLabel("")                # 1.4.157 : le moteur conseillé d'après la scène, et pourquoi
        self.l_conseil_moteur.setWordWrap(True)
        self.l_conseil_moteur.setStyleSheet("color:#9aa0b4")
        self.l_conseil_moteur.linkActivated.connect(lambda l: self.refaire_fiches_muse() if l == "fiches"
                                                    else self.prendre_moteur_conseille())
        v.addWidget(self.l_conseil_moteur)
        hi = QHBoxLayout()                              # 0.9.86 : qui fait les images de contrôle
        hi.addWidget(QLabel(_("Images de contrôle")))
        self.images_par = QComboBox()
        for k, lib in (("gemini", _("Gemini : visages fidèles, environ 0,04 $ l'image")),
                       ("locale", _("IA de ce poste : gratuite, visages approximatifs")),
                       ("aucune", _("Aucune : la vidéo part directement"))):
            self.images_par.addItem(lib, k)
        self.images_par.setToolTip(_("Avant la vidéo, une image de départ et une image d'arrivée par plan, à regarder et corriger. "
                                     "Gemini garde les visages des fiches ; l'IA de ce poste ne coûte rien mais les visages "
                                     "changent ; sans images, le moteur vidéo invente tout seul la fin de chaque plan."))
        self.images_par.setCurrentIndex(max(0, self.images_par.findData(A.images_par(self.seq, self.params))))
        self.images_par.currentIndexChanged.connect(self._images_par_change)
        hi.addWidget(self.images_par, 1)
        v.addLayout(hi)
        # 1.4.52 (Philippe, 05/12 : « Gemini ou Grok pour composer les images de départ, et les comparer ») : qui compose les
        # images de départ et les cadrages
        hc = QHBoxLayout()
        hc.addWidget(QLabel(_("Images de départ composées par")))
        self.compositeur = QComboBox()
        self.compositeur.addItem(_("Gemini : jusqu'à 8 images de référence, environ 0,04 $ l'image"), "gemini")
        self.compositeur.addItem(_("Grok Imagine Image : même famille que la vidéo Grok, 5 images de référence, environ 0,04 $"),
                                 "grok")
        self.compositeur.setToolTip(_("Celui qui compose l'image de départ d'un plan (et le « Cadrage du départ… ») à partir des "
                                      "fiches, des gros plans et de l'image d'avant ; changez-le et refaites le cadrage pour "
                                      "comparer"))
        self.compositeur.setCurrentIndex(max(0, self.compositeur.findData(A.compositeur(self.seq, self.params))))
        self.compositeur.currentIndexChanged.connect(self._compositeur_change)
        hc.addWidget(self.compositeur, 1)
        v.addLayout(hc)
        # 1.4.26 (idée de Philippe, 01/12) : la construction pas à pas
        self.c_pas = QCheckBox(_("Construire pas à pas (conseillé) : un plan à la fois, chacun part de la dernière image du "
                                 "précédent"))
        self.c_pas.setToolTip(_("Cochée : une seule image est préparée (le départ du plan 1). Vous fabriquez un plan, vous le "
                                "regardez, vous choisissez sa dernière image : elle devient la première du plan suivant. Aucune "
                                "image inventée à l'avance, donc ni faux lieu ni objet disparu. Décochée : l'ancienne méthode, "
                                "toutes les images puis toutes les vidéos d'un coup."))
        self.c_pas.setChecked(self._pas_voulu())
        self.c_pas.clicked.connect(self._pas_change)
        v.addWidget(self.c_pas)
        self.c_petit = QCheckBox(_("Essai en 480p d'abord (moitié prix) : pour juger l'histoire ; le 720p sera un nouveau tirage"))
        self.c_petit.clicked.connect(lambda on: (self.seq.__setitem__("essai_petit", bool(on)), Q.enregistrer(self.seq), self._maj_prix()))
        v.addWidget(self.c_petit)
        self.l_prix = QLabel("")
        self.l_prix.setWordWrap(True)
        v.addWidget(self.l_prix)
        return w

    def _reunir_plans(self):
        """1.4.245 : le plan choisi et le suivant n'en font plus qu'un (texte à la suite, durées ajoutées, personnes réunies)."""
        r = self.t_plans.currentRow()
        self._lire()
        plans = self.seq["plans"]
        if not 0 <= r < len(plans) - 1:
            self.etat.setText(_("Choisissez un plan qui en a un autre après lui."))
            return
        a, b = plans[r], plans[r + 1]
        d, m = int(a.get("duree") or 0) + int(b.get("duree") or 0), max(15, Q.duree_max(self.seq, self.params))
        if d > m:
            self.etat.setText(_("Réunis, ils feraient {d} s : ce moteur s'arrête à {m} s.", d=d, m=m))
            return
        a = copy.deepcopy(a)
        a.update(action=a["action"].rstrip(" .") + ". " + b["action"], duree=d, coupe=False, consigne="", fichier="", image_fin="", verdict=None,
                 personnages=list(dict.fromkeys((a.get("personnages") or []) + (b.get("personnages") or []))),
                 visages=list(dict.fromkeys((a.get("visages") or []) + (b.get("visages") or []))),
                 camera=", ".join(dict.fromkeys(x for x in (a.get("camera"), b.get("camera")) if x)))
        a["prises"] = [x for p in plans[r:r + 2] for x in p.get("prises") or []] + [p["fichier"] for p in plans[r:r + 2] if p.get("fichier")]
        plans[r:r + 2] = [a]
        if PAP.actif(self.seq):
            PAP.regler(self.seq)
        Q.enregistrer(self.seq)
        self._remplir_plans()
        self.t_plans.setCurrentCell(r, 0)
        self._maj_prix()
        self.etat.setText(_("✓ Plans réunis : {d} s. Les vidéos déjà faites restent dans « Prise ».", d=d))

    def _pas_voulu(self):
        """La construction pas à pas pour cette création : son choix, sinon le réglage (Préférences), sauf si des plans ont
        déjà été fabriqués avec l'ancienne méthode."""
        if "pas_a_pas" in self.seq:
            return bool(self.seq["pas_a_pas"])
        if any(pl.get("fichier") and os.path.exists(pl["fichier"]) for pl in self.seq.get("plans") or []):
            return False
        return bool(self.params.get("assistant_pas_a_pas", not os.environ.get("PHILCUT_TESTS")))

    def _maj_aide_plans(self):
        """1.4.27 : en construction pas à pas, l'aide de cette page ne parle plus d'images de départ par scène."""
        if not hasattr(self, "l_aide_plans") or not hasattr(self, "c_pas"):
            return
        if self.seq.get("longue"):
            self.l_aide_plans.setText(_("Vidéo longue : chaque ligne est une vidéo entière, faite en un seul calcul. Le texte entre crochets dit quand : "
                                        "« [0-7 s] … [7-13 s] … ». Corrigez les temps, les gestes, la caméra ; vos fiches et « Images jointes… » partent avec."))
            return
        self.l_aide_plans.setText(_(
            "Chaque ligne est un plan joué d'une traite, à la durée de ses gestes, dans l'ordre du temps. Corrigez le texte, qui on voit (noms "
            "séparés par une virgule ; vide = personne, seulement le décor ou un objet), le cadrage, la durée ou qui est de face. "
            "Seule l'image de départ du plan 1 est préparée : chaque plan suivant partira de la dernière image du plan d'avant, "
            "que vous choisirez après l'avoir regardé.") if self.c_pas.isChecked() else self._aide_plans_avant)

    def _pas_change(self, on):
        self._maj_aide_plans()
        self._lire()
        PAP.activer(self.seq, bool(on))
        Q.enregistrer(self.seq)
        self._maj_prix()
        self.etat.setText(_("Construction pas à pas : seule l'image de départ du plan 1 est préparée ; chaque plan suivant "
                            "partira de la dernière image du plan d'avant.") if on else
                          _("Ancienne méthode : toutes les images sont préparées, puis toutes les vidéos partent."))

    def _compositeur_change(self, _i=None):
        voulu = self.compositeur.currentData()
        from . import generateurs_video as GV
        if voulu == "grok" and not GV.clef(self.params, "xai"):
            self.etat.setText(_("Il faut une clef xAI (Préférences › IA › Connecter une IA) : Gemini compose en attendant."))
        self.seq["compositeur"] = voulu
        self.params["assistant_compositeur"] = voulu
        self._maj_credits()

    def _images_par_change(self, _i=None):
        voulu = self.images_par.currentData()
        if voulu == "gemini" and not self.params.get("clef_gemini"):
            self.etat.setText(_("Il faut une clef Gemini (Préférences › IA › Connecter une IA)."))
        elif voulu == "locale" and not A.image_locale_possible(self.params):
            self.etat.setText(_("Aucun modèle d'image sur ce poste : Préférences › IA locale."))
        self.seq["images_par"] = voulu
        self.params["assistant_images_par"] = voulu
        self.images_par.blockSignals(True)
        self.images_par.setCurrentIndex(max(0, self.images_par.findData(A.images_par(self.seq, self.params))))
        self.images_par.blockSignals(False)
        self._maj_prix()
        self._maj_credits()

    def _ameliorer_plan(self):
        r = self.t_plans.currentRow()
        if r < 0 or not self.t_plans.item(r, 0):
            self.etat.setText(_("Cliquez d'abord la ligne du plan."))
            return
        item = self.t_plans.item(r, 0)

        class _Champ:                                   # le texte de la cellule, vu comme un champ améliorable
            quoi = "plan"

            def texte(_s):
                return item.text()

            def mettre(_s, t):
                item.setText(t)
        self.ameliorer(_Champ(), self.c_histoire.texte())

    def _remplir_plans(self):
        t = self.t_plans
        t.blockSignals(True)
        t.setRowCount(0)
        for pl in self.seq["plans"]:
            self._ligne_plan(pl)
        t.blockSignals(False)
        t.resizeRowsToContents()
        self._maj_noms_plans()
        if hasattr(self, "c_pas"):
            self.c_pas.setChecked(self._pas_voulu())
            self._maj_aide_plans()
        self._maj_releve()

    def _maj_releve(self):
        """1.4.4 : relecture des plans sur ce poste (gratuite) ; les défauts connus sont dits, avec « Corriger »."""
        if not hasattr(self, "l_releve"):
            return
        self._releve = A.relire_plans(self.seq) if self.seq.get("montage") else []
        if not self._releve:
            self.l_releve.setText("")
            self.l_releve.hide()
            self.b_releve.hide()
            return
        self.l_releve.setText(_("A corriger : ") + " ; ".join(_("plan {i} : {p}", i=r["plan"] + 1, p=r["probleme"])
                                                                for r in self._releve) + ".")
        self.l_releve.show()
        self.b_releve.show()

    def _corriger_releve(self):
        self._lire()
        releve = A.relire_plans(self.seq)
        if releve:
            A.corriger_plans(self.seq, releve)
            Q.enregistrer(self.seq)
            self._remplir_plans()

    def _ligne_plan(self, pl):
        t = self.t_plans
        r = t.rowCount()
        t.insertRow(r)
        it = QTableWidgetItem(pl.get("action", ""))
        # 1.3.11 : tout ce que l'IA a proposé suit la ligne (avant, le départ, le lien et l'image clef proposés se perdaient
        # dès qu'on passait par cette page)
        # 1.4.30 (Philippe, 02/12 : « j'ai remis le lieu qui avait disparu ») : le lieu du plan suit aussi ; il n'a pas de colonne
        # dans ce tableau et se perdait à chaque passage par cette page
        meta = {k: pl.get(k) for k in ("hors_champ", "visibles_fixes", "enchainer_ia", "lien_pourquoi", "clef", "clef_pourquoi",
                                       "lieu") if pl.get(k)}
        if pl.get("etat_depart") or pl.get("depart"):
            meta["depart"] = pl.get("etat_depart") or pl.get("depart")
        it.setData(Qt.UserRole, meta)
        t.setItem(r, 0, it)
        qui = QTableWidgetItem(", ".join(pl.get("personnages") or []) if (pl.get("personnages") or pl.get("visibles_fixes"))
                               else ", ".join(p["nom"] for p in self.seq.get("personnages") or []))
        if pl.get("hors_champ"):
            qui.setToolTip(_("Pas visibles : {t}", t=pl["hors_champ"]))
        t.setItem(r, 1, qui)
        t.setItem(r, 2, QTableWidgetItem(pl.get("camera", "")))
        t.setItem(r, 3, QTableWidgetItem(str(int(pl.get("duree") or Q.DUREE_PLAN))))
        t.setItem(r, 4, QTableWidgetItem(_("Plan de coupe") if pl.get("coupe") else ", ".join(pl.get("visages") or [])))

    def verifier_continuite(self):
        """La scripte (0.9.86) : qui est visible plan par plan, où sont les autres, quel cadrage."""
        if self._en_calcul():
            return
        self._lire()
        seq, niveau = copy.deepcopy(self.seq), self._niveau()

        def fin(r, e):
            if e or r is None:
                return
            for a, b in zip(self.seq["plans"], seq["plans"]):
                for k in ("personnages", "hors_champ", "camera", "visibles_fixes"):
                    a[k] = b.get(k)
            if self._cloud():
                A.depenser(self.seq, _("Continuité"), A.PRIX_LECTURE)
            self._remplir_plans()
            self._maj_prix()
            self.etat.setText(_("✓ Continuité vérifiée : {n} plan(s) corrigé(s). Vérifiez « Qui » et « Cadrage ».", n=r))
        self._lancer(lambda _t: A.continuite(self.params, seq, niveau), _("L'assistant vérifie qui est visible dans chaque plan"), fin)

    def _ajouter_plan(self):
        # 1.4.51 (Philippe, 05/12 21h06 : « je fais rajouter un plan mais il se met en bas, impossible de le remonter ») : le
        # nouveau plan se place sous le plan choisi ; ▲ ▼ le déplacent
        t = self.t_plans
        apres = t.currentRow()
        self._ligne_plan({"action": "", "duree": Q.DUREE_PLAN})
        r = t.rowCount() - 1
        if 0 <= apres < r - 1:
            while r > apres + 1:
                self._echanger(r, r - 1)
                r -= 1
        t.setCurrentCell(r, 0)
        t.editItem(t.item(r, 0))

    def _echanger(self, a, b):
        t = self.t_plans
        for c in range(t.columnCount()):
            x, y = t.takeItem(a, c), t.takeItem(b, c)
            t.setItem(a, c, y)
            t.setItem(b, c, x)

    def _deplacer_plan(self, sens):
        t = self.t_plans
        r = t.currentRow()
        if r < 0 or not 0 <= r + sens < t.rowCount():
            return
        self._echanger(r, r + sens)
        t.setCurrentCell(r + sens, t.currentColumn() if t.currentColumn() >= 0 else 0)
        self._maj_prix()

    def _retirer(self, t):
        if t.currentRow() >= 0:
            t.removeRow(t.currentRow())
            self._maj_prix()
            if t is getattr(self, "t_plans", None):
                # 1.4.163 (Philippe, 19/12 : le message « A corriger » de l'ancienne liste restait après « Retirer ») :
                # la relecture se refait sur les plans qui restent
                try:
                    self._lire()
                    self._maj_releve()
                except Exception:      # noqa: BLE001
                    pass

    def _lire(self):
        """Ce que montrent les cartes et le tableau devient la séquence (ce qui n'a pas changé garde ses fiches, images, vidéos)."""
        if self.genre != "video":
            return
        persos = self._lire_cartes() if self.cartes or not self.seq["personnages"] else A.etat(self.seq)["personnages"]
        noms = {p["nom"].lower(): p["nom"] for p in persos}
        if len(persos) == len(self.seq["personnages"]):       # un nom corrigé suit dans les plans
            for vieux, neuf in zip(self.seq["personnages"], persos):
                noms.setdefault(vieux["nom"].lower(), neuf["nom"])
        if self.t_plans.rowCount() or not self.seq["plans"]:
            plans = []
            for r in range(self.t_plans.rowCount()):
                action = (self.t_plans.item(r, 0).text() if self.t_plans.item(r, 0) else "").strip()
                if not action:
                    continue
                qui = [noms[n.strip().lower()] for n in (self.t_plans.item(r, 1).text() if self.t_plans.item(r, 1) else "").split(",")
                       if n.strip().lower() in noms]
                try:
                    duree = int(float((self.t_plans.item(r, 3).text() or "").replace(",", ".")))
                except (ValueError, AttributeError):
                    duree = Q.DUREE_PLAN
                camera = (self.t_plans.item(r, 2).text() if self.t_plans.item(r, 2) else "").strip()
                pl = {"action": action, "personnages": qui, "duree": max(2, min(max(15, Q.duree_max(self.seq, self.params)), duree)), "camera": camera,
                      "visibles_fixes": True}                 # 0.9.86 : ce que montre « Qui » fait foi (vide = personne)
                pl.update({k: v for k, v in (self.t_plans.item(r, 0).data(Qt.UserRole) or {}).items() if k != "visibles_fixes"})
                face = (self.t_plans.item(r, 4).text() if self.t_plans.columnCount() > 4 and self.t_plans.item(r, 4) else "").strip()
                pl["coupe"] = "coupe" in face.lower() or face.lower() == _("Plan de coupe").lower()
                # 1.4.50 (Philippe, 05/12 22h15 : quatre noms écrits dans « De face », la consigne n'en gardait que deux et
                # disait aux deux autres de tourner le dos ; Maxime est arrivé de dos) : ce que vous écrivez fait foi. La règle
                # des deux visages (27/11) reste pour ce que l'IA propose, et la relecture peut le signaler.
                pl["visages"] = [] if pl["coupe"] else [noms[n.strip().lower()] for n in face.split(",")
                                                        if n.strip().lower() in noms]
                plans.append(pl)
        else:
            plans = A.etat(self.seq)["plans"]
            for pl in plans:
                pl["personnages"] = [noms[n.lower()] for n in pl["personnages"] if n.lower() in noms]
        analyse = {"personnages": persos, "plans": plans, "_cartes": True}      # 1.4.29 : ce sont les cartes de l'utilisateur
        if self.cartes:
            analyse["lieux"] = self._lire_lieux()
        A.appliquer(self.seq, analyse, self.image if self._suite() else None, self._image_cartes() if self._suite() else None)
        if "pas_a_pas" not in self.seq and self.seq.get("plans"):       # 1.4.26 : une nouvelle création suit le réglage
            PAP.activer(self.seq, self._pas_voulu())

    def _maj_prix(self):
        if self.pages.currentIndex() != P_PLANS:
            return
        self._lire()
        e = A.estimer(self.seq, self.moteur.currentData(), self.params, self._niveau())
        f, d, a = A.a_preparer(self.seq, self.params)
        from . import generateurs_video as GV
        self.c_petit.setVisible("480p" in ((GV.modele(self.moteur.currentData(), self.params) or {}).get("prix_petit") or {})
                                if self.moteur.currentData() not in (None, "locale") else False)
        self.c_petit.setChecked(bool(self.seq.get("essai_petit")))
        self.l_prix.setText(_("A prévoir : {n} image(s) de préparation {i} ; {p} plan(s) vidéo, {s} s, {v} ; relectures {l}. "
                              "Total : {t}, confirmé à l'étape suivante.", n=f + d + a, i=A.argent(e["images"]),
                              p=len(self.seq["plans"]), s=sum(int(pl.get("duree") or 0) for pl in self.seq["plans"]),
                              v=A.argent(e["videos"]), l=A.argent(e["lectures"]), t=A.argent(e["total"])))

    def _page_images(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(self._titre(_("Regardez avant la vidéo : les fiches et les images clefs")))
        v.addWidget(self._aide(_("Les fiches gardent chacun identique (personnes, objets, véhicules). Les images clefs fixent l'état "
                                 "de la scène là où il compte ; entre elles, les gestes s'enchaînent sur la vraie vidéo. Cliquez une "
                                 "image pour l'agrandir.")))
        self.zone_images = QScrollArea()
        self.zone_images.setWidgetResizable(True)
        self.zone_images.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        v.addWidget(self.zone_images, 1)
        h = QHBoxLayout()                                # 0.9.91 : voir toute la séquence avant de payer la vraie qualité
        self.b_brouillon = QPushButton(_("Brouillon de toute la séquence…"))
        self.b_brouillon.setToolTip(_("Voir la séquence entière avant la vraie fabrication : images et textes (gratuit), "
                                      "IA de ce poste (gratuit, lent) ou un modèle cloud bon marché"))
        self.b_brouillon.clicked.connect(self.menu_brouillon)
        h.addWidget(self.b_brouillon)
        self.b_voir_brouillon = QPushButton(_("Revoir le brouillon"))
        self.b_voir_brouillon.clicked.connect(lambda: self.voir_brouillon((self.seq.get("brouillon") or {}).get("fichier", "")))
        h.addWidget(self.b_voir_brouillon)
        self.b_dossier_brouillon = QPushButton(_("Ouvrir le dossier"))          # 1.0.8 : les plans du brouillon, un par un
        self.b_dossier_brouillon.setToolTip(_("Le dossier du brouillon : la séquence entière et chaque plan (plan01, plan02…)"))
        self.b_dossier_brouillon.clicked.connect(self._dossier_brouillon)
        h.addWidget(self.b_dossier_brouillon)
        h.addStretch(1)
        v.addLayout(h)
        return w

    # ------------------------------------------------------------------ 0.9.91 : brouillon
    def _dossier_brouillon(self):
        f = (self.seq.get("brouillon") or {}).get("fichier", "")
        if f and os.path.exists(f):
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(f)))
            return os.path.dirname(f)
        return ""

    def modes_brouillon(self):
        """[(mode, libellé, prix, possible)] dans l'ordre : gratuit d'abord."""
        from . import brouillon as B, packs_ia
        out = [("animatique", _("Images et textes, plan par plan (gratuit, tout de suite)"), 0.0, True)]
        locale = bool(packs_ia.modele_actif("video", self.params))
        out.append(("locale", _("IA vidéo de ce poste (gratuit, quelques minutes par plan)") if locale else
                    _("IA vidéo de ce poste : à installer dans Préférences › IA locale"), 0.0, locale))
        cloud = bool(self.params.get("clef_gemini"))
        p = B.prix(self.seq, "omni-360p", self.params)
        out.append(("omni-360p", _("Gemini Omni 360p, vidéo bon marché (environ {p})", p=A.argent(p)) if cloud else
                    _("Gemini Omni 360p : clef Gemini à mettre dans Préférences"), p, cloud))
        return out

    def menu_brouillon(self):
        m = QMenu(self)
        for mode, lib, _p, ok in self.modes_brouillon():
            a = m.addAction(lib)
            a.setEnabled(ok)
            a.triggered.connect(lambda _c=False, x=mode: self.faire_brouillon(x))
        m.exec(self.b_brouillon.mapToGlobal(self.b_brouillon.rect().bottomLeft()))

    def _brouillon_d_abord(self):
        """1.3.5 (choix de Philippe, 25/11 22h50) : avant la vraie fabrication, proposer le brouillon en basse définition de
        toute la séquence, relu par l'IA. Renvoie True si le brouillon part (la fabrication attend)."""
        from . import brouillon as B
        if self.seq.get("mode") != "scenes" or self.seq.get("longue") or self.seq.get("brouillon_vu") or not self.params.get("clef_gemini") \
                or not any(not pl.get("fichier") for pl in self.seq["plans"]):
            return False
        n = len(self.seq["plans"])
        p = B.prix(self.seq, "omni-360p", self.params) + (A.PRIX_LECTURE * n if self._cloud() else 0)
        choix = getattr(self, "_test_brouillon", None)
        if choix is None:
            if getattr(self, "_test_oui", None) is not None:
                return False
            m = QMessageBox(QMessageBox.Question, _("Brouillon avant de payer"), _(
                "Faire d'abord un brouillon de toute la séquence en basse définition (Gemini Omni 360p), relu par l'IA ? Environ "
                "{p}, contre {v} pour la vraie qualité. Vous voyez si l'histoire se joue bien, vous corrigez, et le rendu cher ne "
                "part que quand le brouillon vous va.\n\nLe brouillon vérifie l'histoire et les personnes ; le moteur final peut "
                "encore différer sur des détails.", p=A.argent(p),
                v=A.argent(A.estimer(self.seq, self.seq.get("moteur") or self.moteur.currentData(), self.params, self._niveau())["videos"])),
                QMessageBox.NoButton, self)
            b1 = m.addButton(_("Brouillon d'abord (conseillé)"), QMessageBox.AcceptRole)
            b2 = m.addButton(_("Fabriquer directement"), QMessageBox.DestructiveRole)
            m.addButton(_("Annuler"), QMessageBox.RejectRole)
            m.setDefaultButton(b1)
            m.exec()
            choix = "brouillon" if m.clickedButton() is b1 else "direct" if m.clickedButton() is b2 else "annuler"
        if choix == "direct":
            self.seq["brouillon_vu"] = True
            return False
        if choix == "brouillon":
            self.faire_brouillon("omni-360p", realisateur=True, relire=True, deja_demande=True)
        return True

    def faire_brouillon(self, mode, realisateur=False, relire=False, deja_demande=False):
        from . import brouillon as B
        p = B.prix(self.seq, mode, self.params)
        if p > 0 and not deja_demande and getattr(self, "_test_oui", None) is None and QMessageBox.question(
                self, _("Brouillon de toute la séquence"),
                _("Le brouillon en Gemini Omni 360p coûte environ {p} sur votre compte Google (hors budget de la création). "
                  "Rien n'est posé dans le film. Continuer ?", p=A.argent(p))) != QMessageBox.Yes:
            return
        seq = copy.deepcopy(self.seq)
        niveau = self._niveau()
        lectures = len(seq["plans"]) if relire and self._cloud() else 0

        def travail(t):
            f = B.fabriquer(seq, mode, self.params, lambda x, *_a: t.avancer(x * (0.85 if relire else 1.0), _("brouillon")), t.arret_demande)
            if relire:
                t.avancer(0.86, _("L'IA relit le brouillon…"))
                seq["brouillon"]["defauts"] = B.relire(seq, mode, self.params, niveau,
                                                       lambda x, *_a: t.avancer(0.86 + 0.14 * x, _("L'IA relit le brouillon…")))
            return f, seq.get("brouillon")

        def fin(r, e):
            if e or not r:
                self.etat.setText("✕ " + (texte_erreur(e) if e else _("rien n'a été fabriqué")))
                return
            self.seq["brouillon"] = r[1]
            self.seq["brouillon_vu"] = True
            if p > 0:
                A.depenser(self.seq, _("Brouillon"), p)
            if lectures:
                A.depenser(self.seq, _("Relecture du brouillon"), A.PRIX_LECTURE * lectures)
            Q.enregistrer(self.seq)
            self._maj_brouillon()
            self.voir_brouillon(r[0], realisateur)
        self._lancer(travail, _("Brouillon de toute la séquence"), fin)

    def _maj_brouillon(self):
        if hasattr(self, "b_voir_brouillon"):
            f = (self.seq.get("brouillon") or {}).get("fichier", "")
            self.b_voir_brouillon.setVisible(bool(f and os.path.exists(f)))
            self.b_dossier_brouillon.setVisible(bool(f and os.path.exists(f)))

    def voir_brouillon(self, chemin, realisateur=False):
        if not chemin or not os.path.exists(chemin):
            return
        from .dialogues_creatif import ApercuCreation
        d = QDialog(self)
        d.setWindowTitle(_("Brouillon de toute la séquence"))
        v = QVBoxLayout(d)
        l = QLabel(_("Brouillon : rien n'est posé dans le film. Si un plan ne va pas, revenez à « 3. Les plans » ou corrigez "
                     "ses images ; sinon, lancez la vraie fabrication."))
        l.setWordWrap(True)
        v.addWidget(l)
        ap = ApercuCreation(d)
        ap.charger(chemin, video=True)
        v.addWidget(ap, 1)
        defauts = (self.seq.get("brouillon") or {}).get("defauts")
        if defauts is not None and self.pages.currentIndex() == P_IMAGES:
            # 1.3.5 : la relecture de l'IA, et vos corrections (les siennes se reprennent d'un bouton, puis se modifient)
            from PySide6.QtWidgets import QPlainTextEdit
            from . import brouillon as B
            v.addWidget(QLabel(_("Relecture de l'IA : {n} défaut(s).", n=len(defauts)) if defauts else
                               _("Relecture de l'IA : rien à signaler.")))
            if defauts:
                lst = QListWidget()
                lst.setWordWrap(True)
                lst.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                lst.setMaximumHeight(110)
                for x in defauts:
                    lst.addItem(_("Scène {i}, {t} s : {x}", i=x["plan"] + 1, t=f"{x['t']:g}", x=x["texte"]))
                v.addWidget(lst)
            v.addWidget(QLabel(_("Corrections à appliquer aux scènes (écrivez les vôtres, ou reprenez celles de l'IA puis modifiez-les) :")))
            d.corrections = QPlainTextEdit()
            d.corrections.setMaximumHeight(90)
            v.addWidget(d.corrections)
            hc = QHBoxLayout()
            br = QPushButton(_("Reprendre les corrections de l'IA"))
            br.setEnabled(bool(defauts))
            br.clicked.connect(lambda: d.corrections.setPlainText(B.texte_corrections(defauts)))
            hc.addWidget(br)
            ba = QPushButton(_("Appliquer ces corrections"))
            ba.setToolTip(_("L'assistant corrige les scènes (environ 0,01 $) ; vous revenez aux scènes, puis aux images"))

            def appliquer():
                t = d.corrections.toPlainText().strip()
                if not t:
                    return
                self.seq["brouillon_vu"] = False          # les scènes changent : un nouveau brouillon sera proposé
                self.libre.setText(_("Corrige les scènes pour éviter ces défauts vus sur le brouillon : {t}", t=t))
                d.close()
                self.dire()
            ba.clicked.connect(appliquer)
            hc.addWidget(ba)
            hc.addStretch(1)
            v.addLayout(hc)
            d._br, d._ba = br, ba
        hb = QHBoxLayout()
        hb.addStretch(1)
        if self.pages.currentIndex() == P_IMAGES:
            # 0.9.98 : l'arrêt du Réalisateur : on regarde, puis on fabrique (ou on corrige d'abord)
            bo = QPushButton(_("Tout me va : fabriquer la vidéo"))
            bo.clicked.connect(lambda: (d.close(), self.suivant()))
            hb.addWidget(bo)
            bc = QPushButton(_("Je corrige d'abord"))
            bc.clicked.connect(lambda: (setattr(self, "_realisateur_pause", True), d.close(), self._maj()))
            hb.addWidget(bc)
        else:
            b = QPushButton(_("Fermer"))
            b.clicked.connect(d.close)
            hb.addWidget(b)
        v.addLayout(hb)
        d.resize(760, 700 if defauts is not None else 560)
        d.finished.connect(ap.arreter)
        self._dlg_brouillon = d
        d.show()

    def _page_video(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(self._titre(_("Fabrication : chaque plan est relu par l'assistant")))
        # 1.4.26 : construction pas à pas : où on en est, l'image de départ du plan à venir, et les gestes possibles
        self.cadre_pas = QWidget()
        hp = QHBoxLayout(self.cadre_pas)
        hp.setContentsMargins(0, 0, 0, 0)
        vp = QVBoxLayout()
        self.l_etape = QLabel("")
        self.l_etape.setWordWrap(True)
        self.l_etape.setStyleSheet("color:#ffcc4d")
        vp.addWidget(self.l_etape)
        # 1.4.57 : le conseiller (bouton conseillé et sa raison, ou une question simple)
        hc = QHBoxLayout()
        self.l_conseil = QLabel("")
        self.l_conseil.setWordWrap(True)
        self.l_conseil.setStyleSheet("color:#b9a6ff")
        hc.addWidget(self.l_conseil, 1)
        self.b_suite_oui = QPushButton(_("La scène continue"))
        self.b_suite_oui.clicked.connect(lambda: self._repondre_suite("continue"))
        self.b_suite_non = QPushButton(_("Il faut montrer autre chose"))
        self.b_suite_non.clicked.connect(lambda: self._repondre_suite("change"))
        for b in (self.b_suite_oui, self.b_suite_non):
            b.hide()
            hc.addWidget(b)
        vp.addLayout(hc)
        hb = QHBoxLayout()
        self.b_fab_pas = QPushButton("")
        self.b_fab_pas.setStyleSheet("font-weight:bold")
        self.b_fab_pas.setToolTip(_("Fabrique ce seul plan ; rien d'autre ne part"))
        self.b_fab_pas.clicked.connect(self.fabriquer)
        hb.addWidget(self.b_fab_pas)
        self.b_garder = QPushButton(_("✓ Garder ce plan…"))
        self.b_garder.setToolTip(_("Vous choisissez parmi ses dernières images celle sur laquelle il finit : elle devient la "
                                   "première image du plan suivant"))
        self.b_garder.clicked.connect(self.garder_plan)
        hb.addWidget(self.b_garder)
        self.b_prise_pas = QPushButton(_("Une autre prise…"))
        self.b_prise_pas.setToolTip(_("Refait le plan choisi dans la liste ; la prise actuelle est gardée"))
        self.b_prise_pas.clicked.connect(self.refaire_plan)
        hb.addWidget(self.b_prise_pas)
        self.b_prolonger = QPushButton(_("Prolonger…"))
        self.b_prolonger.setToolTip(_("Au lieu de repartir de la dernière image, l'IA continue la vidéo du plan d'avant : le geste "
                                      "se poursuit sans saut au raccord (Muse Video 2 avec les fiches, sinon Grok)"))
        self.b_prolonger.clicked.connect(self.prolonger_plan)
        hb.addWidget(self.b_prolonger)
        # 1.4.231 (Philippe, 30/12 : « Grok / Muse, pour moi ça ne sert à rien, enlève-le ») : « Comparer Muse / Grok… » n'est plus affiché ;
        # une comparaison déjà faite se choisit toujours avec les deux boutons ci-dessous (comparer_moteurs reste dans le code)
        # 1.4.163 (Philippe, 19/12 : « à gauche à droite j'ai rien, j'ai juste cette fenêtre ») : le choix se fait sous
        # l'aperçu, après avoir regardé la comparaison ; les boutons restent tant que rien n'est choisi
        self.b_garder_gauche = QPushButton(_("Garder la gauche"))
        self.b_garder_gauche.clicked.connect(lambda: self._garder_cote(0))
        self.b_garder_droite = QPushButton(_("Garder la droite"))
        self.b_garder_droite.clicked.connect(lambda: self._garder_cote(1))
        for b in (self.b_garder_gauche, self.b_garder_droite):
            b.setStyleSheet("background:#7c5cff;color:white;font-weight:600")
            b.hide()
            hb.addWidget(b)
        hb.addStretch(1)
        # 1.4.34 : ce qui vaut pour toute la séquence, à droite
        self.b_continuite = QPushButton(_("Continuité…"))
        self.b_continuite.setToolTip(_("La liste de ce qui ne doit pas changer d'un plan à l'autre (objets, couleurs, tenues, "
                                       "bijoux, états) : l'IA l'écrit d'après l'image validée, vous la corrigez, et elle part "
                                       "avec la consigne de chaque plan"))
        self.b_continuite.clicked.connect(self.feuille_continuite)
        hb.addWidget(self.b_continuite)
        self.b_qualite = QPushButton(_("Tout refaire avec un autre moteur…"))
        self.b_qualite.setToolTip(_("Du brouillon à la vraie qualité : toute la séquence est refaite plan par plan avec le moteur "
                                    "choisi ; les vidéos actuelles restent dans les prises"))
        self.b_qualite.clicked.connect(self.tout_refaire_moteur)
        hb.addWidget(self.b_qualite)
        vp.addLayout(hb)
        hb = QHBoxLayout()
        self.b_cadrage = QPushButton(_("Cadrage du départ…"))
        self.b_cadrage.setToolTip(_("Le plan à venir est filmé autrement (de face, de plus près) : son image de départ est "
                                    "recomposée à partir de la dernière image du plan d'avant (Gemini, environ 0,04 $)"))
        self.b_cadrage.clicked.connect(self.cadrage_depart)
        hb.addWidget(self.b_cadrage)
        # 1.4.54 (Philippe, 06/12 : « on n'a pas généré mon moment ») : un moment précis du plan, composé puis épinglé (Grok)
        self.b_instant = QPushButton(_("Instant clé (Grok)…"))
        self.b_instant.setToolTip(_("Un moment précis du plan à venir (la rencontre, la poignée de main) : son image est composée "
                                    "d'après l'image de départ et les fiches (environ 0,04 $), vous la regardez, et Grok passera "
                                    "exactement par elle à l'instant choisi. 4 au plus par plan."))
        self.b_instant.clicked.connect(self.instant_cle)
        hb.addWidget(self.b_instant)
        self.b_texte = QPushButton(_("Modifier le texte du plan…"))
        self.b_texte.setToolTip(_("Ce que fait le plan choisi dans la liste (ou le plan à venir) ; gratuit"))
        self.b_texte.clicked.connect(self.modifier_texte)
        hb.addWidget(self.b_texte)
        self.b_consigne = QPushButton(_("Consigne…"))
        self.b_consigne.setToolTip(_("Ce qui sera envoyé au moteur vidéo pour ce plan, dans votre langue et en anglais ; à lire, "
                                     "et à corriger si besoin, avant de payer"))
        self.b_consigne.clicked.connect(lambda: self.voir_consigne())
        hb.addWidget(self.b_consigne)
        self.b_refs = QPushButton(_("Images jointes…"))
        self.b_refs.setToolTip(_("Ce que le moteur vidéo reçoit en plus de l'image de départ pour ne rien changer : gros plans, "
                                 "fiches, lieu. PhilCut propose, vous cochez, dans la limite du moteur"))
        self.b_refs.clicked.connect(self.images_jointes)
        hb.addWidget(self.b_refs)
        self.b_entrer = QPushButton(_("Faire entrer…"))
        self.b_entrer.setToolTip(_("Quelqu'un revient dans ce plan : il n'est pas dans la dernière image du plan d'avant. Il est "
                                   "ajouté à l'image de départ d'après sa fiche et son gros plan (Gemini, environ 0,04 $)"))
        self.b_entrer.clicked.connect(self.faire_entrer)
        hb.addWidget(self.b_entrer)
        self.b_parle = QPushButton(_("Elle dit…"))
        self.b_parle.setToolTip(_("Ce que dit une personne dans ce plan, avec une voix de votre bibliothèque ; une fois le plan "
                                  "gardé, ses lèvres sont calées sur la voix (sur ce poste gratuit, ou par fal.ai)"))
        self.b_parle.clicked.connect(self.faire_parler)
        hb.addWidget(self.b_parle)
        hb.addStretch(1)
        vp.addLayout(hb)
        hp.addLayout(vp, 1)
        self.vg_depart_pas = Vignette("", 150, "")
        self.vg_depart_pas.clic.connect(lambda ch: agrandir(self, ch))
        hp.addWidget(self.vg_depart_pas)                 # 1.4.30 : cette ligne reste au-dessus de la page, qui défile sans elle
        self.l_plans = QListWidget()
        self.l_plans.setWordWrap(True)
        self.l_plans.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.l_plans.currentRowChanged.connect(self._voir_plan)
        v.addWidget(self.l_plans, 1)
        # 1.4.199 (Philippe, 25/12 : « rajouter cette option quand les choses sont complexes, tu peux le proposer ») : le tracé des
        # déplacements, rendu en gris par Blender ; le parcours habituel ne change pas
        htr = QHBoxLayout()
        self.b_tracer = QPushButton(_("🎬 Régler les déplacements (Blender)…"))
        self.b_tracer.setToolTip(_("Pour un plan complexe, ou un plan raté : vous tracez qui va où sur l'image et vu de dessus, vous le voyez en gris "
                                   "(gratuit, sur ce poste), puis l'IA vidéo le suit avec vos fiches. La prise actuelle est gardée."))
        self.b_tracer.clicked.connect(lambda: self.regler_deplacements())
        htr.addWidget(self.b_tracer)
        self.b_semi = QPushButton(_("Semi pro…"))            # 1.4.234 (Philippe, 30/12) : un outil EN PLUS, le reste ne change pas
        self.b_semi.setToolTip(_("Trois mises en scène en gris (gratuit), un essai rapide, puis le rendu final par le même modèle. Rien ne change sur "
                                 "ce plan tant que vous ne gardez pas une vidéo."))
        self.b_semi.clicked.connect(lambda: self.semi_pro())
        htr.addWidget(self.b_semi)
        self.l_tracer = QLabel("")
        self.l_tracer.setWordWrap(True)
        self.l_tracer.setStyleSheet("color:#c98a00")
        htr.addWidget(self.l_tracer, 1)
        v.addLayout(htr)
        from .dialogues_creatif import ApercuCreation
        self.apercu = ApercuCreation(self)
        self.apercu.hide()
        v.addWidget(self.apercu, 2)
        h = QHBoxLayout()
        self.b_refaire = QPushButton(_("Une autre prise…"))
        self.b_refaire.setToolTip(_("Refait ce plan ; la prise actuelle est gardée, vous choisissez ensuite la meilleure"))
        self.b_refaire.clicked.connect(self.refaire_plan)
        h.addWidget(self.b_refaire)
        # 1.3.11 (choix de Philippe, 27/11) : chaque essai est gardé comme une prise ; on monte la meilleure
        self.l_prise = QLabel(_("Prise :"))
        h.addWidget(self.l_prise)
        self.c_prise = QComboBox()
        self.c_prise.setToolTip(_("Chaque nouvel essai d'un plan est gardé : choisissez la prise qui sera posée dans le film"))
        self.c_prise.currentIndexChanged.connect(self._choisir_prise)
        h.addWidget(self.c_prise)
        self.b_reprendre = QPushButton(_("Fabriquer les plans qui manquent"))
        self.b_reprendre.clicked.connect(self.fabriquer)
        h.addWidget(self.b_reprendre)
        h.addStretch(1)
        v.addLayout(h)
        # 0.9.98 : le correcteur : ce qui ne va pas (relu par l'IA ou écrit par vous), puis une correction proposée
        v.addWidget(QLabel("<b>" + _("Ce qui ne va pas") + "</b>"))
        self.l_defauts = QListWidget()
        self.l_defauts.setWordWrap(True)
        self.l_defauts.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.l_defauts.setMaximumHeight(110)
        self.l_defauts.itemDoubleClicked.connect(lambda _i: self.proposer_correction())
        v.addWidget(self.l_defauts)
        hr = QHBoxLayout()
        self.e_remarque = QLineEdit()
        self.e_remarque.setPlaceholderText(_("Ce qui ne va pas, à l'instant de l'aperçu (ou écrivez l'instant : « à 0:12 le pilote "
                                             "n'a plus sa barbe »)"))
        self.e_remarque.returnPressed.connect(self.ajouter_remarque)
        hr.addWidget(self.e_remarque, 1)
        b = QPushButton(_("Ajouter"))
        b.clicked.connect(self.ajouter_remarque)
        hr.addWidget(b)
        v.addLayout(hr)
        hc = QHBoxLayout()
        self.b_relire = QPushButton(_("Relire les plans par l'IA…"))
        self.b_relire.setToolTip(_("L'IA compare chaque plan aux fiches et à l'action (visages, objets, gestes, raccords) et note "
                                   "les défauts avec leur instant ; environ 0,01 $ par plan"))
        self.b_relire.clicked.connect(lambda: self.relire_plans(None))
        hc.addWidget(self.b_relire)
        self.b_corriger = QPushButton(_("Proposer une correction"))
        self.b_corriger.setToolTip(_("Pour le défaut choisi : la cause probable, ce qui est refait et le prix ; rien n'est payé sans "
                                     "votre accord"))
        self.b_corriger.clicked.connect(self.proposer_correction)
        hc.addWidget(self.b_corriger)
        hc.addStretch(1)
        v.addLayout(hc)
        return w

    def _remplir_moteurs(self, conseil=None):
        from . import generateurs_video as GV
        from PySide6.QtGui import QStandardItemModel
        dispo = GV.disponibles(self.params)
        from . import choix_moteur as CM                 # 1.4.236 : par famille, avec ce qu'elle fait bien d'après nos essais
        for fam in sorted(CM.AVIS) + [""]:
            ms = sorted((m for m in dispo if CM.famille(m["id"]) == fam), key=lambda m: m["nom"].lower())
            if not ms:
                continue
            self.moteur.addItem("— " + (f"{fam.capitalize()} : {CM.AVIS[fam]['fort']}" if fam else _("Autres moteurs")) + " —", None)
            modele_ = self.moteur.model()
            if isinstance(modele_, QStandardItemModel):
                modele_.item(self.moteur.count() - 1).setEnabled(False)
            for m in ms:
                self.moteur.addItem("   " + m["nom"] + ("  ★ " + _("conseillé") if m["id"] == conseil else ""), m["id"])

    def _maj_conseil_moteur(self):
        """La ligne sous la liste : « Scène complexe (4 personnes…) : Muse Video 2 conseillé — le prendre »."""
        from . import generateurs_video as GV
        lb = getattr(self, "l_conseil_moteur", None)
        seq = getattr(self, "seq", None)
        if lb is None or not seq or not seq.get("plans"):
            return
        if seq.get("longue"):                            # la vidéo longue a pris le moteur le plus long exprès
            lb.setText("")
            return
        _niv, raison, voulu = self.conseiller_moteur()
        m = GV.modele(voulu, self.params) if voulu != "locale" else None
        if not m:
            lb.setText("")
            return
        actuel = self.moteur.currentData()
        texte = _("★ « {m} » conseillé ; {r}.", m=m["nom"], r=raison)
        if actuel != voulu:
            texte += f" <a href='prendre'>{_('Le prendre')}</a>"
        am = GV.modele(actuel, self.params) if actuel and actuel not in ("locale", "flow") else None
        # 1.4.164 (Philippe, 20/12 : « les modèles sans tête, pas bon ») : les fiches au format Muse (3 cases) reviennent à
        # l'ancien format (gros plan et corps entier) ; l'ancienne fiche gardée est remise, gratuitement
        fiches = Q.fiches_autre_format(seq, self.params, actuel)
        if fiches:
            payantes = sum(1 for _p, gratuit in fiches if not gratuit)
            texte += "<br>" + _("{n} fiche(s) au format 3 cases, sans tête au milieu.", n=len(fiches)) + \
                f" <a href='fiches'>{_('Les remettre au format visage et corps (environ {p})', p=A.argent(payantes * A.PRIX_IMAGE))}</a>"
        lb.setText(texte)

    def refaire_fiches_muse(self):
        """1.4.164 : les fiches au format Muse (3 cases) remises à l'ancien format (gros plan du visage et corps entier) :
        l'ancienne fiche gardée est remise telle quelle (gratuit), sinon la fiche est refaite."""
        if self._en_calcul():
            return None
        actuel = self.moteur.currentData()
        liste = Q.fiches_autre_format(self.seq, self.params, actuel)
        if not liste:
            return None
        payantes = sum(1 for _p, gratuit in liste if not gratuit)
        ok = getattr(self, "_test_oui", None)
        if ok is None:
            ok = QMessageBox.question(self, _("Fiches au format visage et corps"), _(
                "Remettre au format visage et corps : {n}. {g} fiche(s) gardée(s) remise(s) telle(s) quelle(s) (gratuit), {r} à "
                "refaire (environ {p}). Continuer ?", n=", ".join(p["nom"] for p, _g in liste), g=len(liste) - payantes,
                r=payantes, p=A.argent(payantes * A.PRIX_IMAGE))) == QMessageBox.Yes
        if not ok:
            return None
        seq, params = self.seq, self.params

        def fin(r, _e):
            if r is None:
                return
            if r:
                A.depenser(self.seq, _("Fiches au format du moteur"), r * A.PRIX_IMAGE)
            Q.enregistrer(self.seq)
            self._maj_conseil_moteur()
            try:
                self._remplir_images()
            except Exception:      # noqa: BLE001
                pass
            self.etat.setText(_("✓ Fiches remises au format visage et corps."))
        return self._lancer(lambda t: Q.fiches_au_format(seq, params, actuel, t.avancer, t.arret_demande),
                            _("Fiches au format visage et corps"), fin)

    def prendre_moteur_conseille(self):
        _niv, _r, voulu = self.conseiller_moteur()
        k = self.moteur.findData(voulu)
        if k >= 0:
            self.moteur.setCurrentIndex(k)
        self._maj_conseil_moteur()

    def conseiller_moteur(self):
        """Le moteur conseillé pour cette création, et pourquoi (1.4.236 : la même règle que le semi pro, choix_moteur.py)."""
        seq = getattr(self, "seq", None)
        voulu = A.moteur_conseille(self.params, seq)
        return A.complexite(seq)[0], A.conseil_moteur([voulu], seq)[1], voulu

    # ------------------------------------------------------------------ navigation
    def _moteur_choisi(self, _i=None):
        """1.4.47 (Philippe, 04/12 21h38 : Grok choisi dans la liste, mais le plan 1 est parti chez Kling, le moteur gardé par
        la création de la veille) : le moteur choisi dans la liste devient aussitôt celui de la création."""
        if getattr(self, "_sync_moteur", False):
            return
        m = self.moteur.currentData()
        if m is None and self.moteur.currentIndex() >= 0:      # 1.4.157 : un titre de famille n'est pas un moteur
            k = self.moteur.currentIndex() + 1
            if k < self.moteur.count():
                self.moteur.setCurrentIndex(k)
            return
        ancien = (getattr(self, "seq", None) or {}).get("moteur")
        if m and getattr(self, "seq", None) is not None:
            self.seq["moteur"] = m
            self.seq["moteur_choisi"] = True
            self.params["assistant_dernier_moteur"] = m              # 1.4.51 : la prochaine création repart de lui
        self._maj_conseil_moteur()
        self._maj_prix()
        self._maj_credits()
        if m and ancien and m != ancien:
            QTimer.singleShot(0, lambda: self._relancer_pour_moteur(ancien, m))

    def _relancer_pour_moteur(self, ancien, nouveau):
        """1.4.163 (Philippe, 19/12 23h01 et 23h07) : changer de moteur vidéo repose la question de relancer : A) les fiches au
        format du nouveau moteur (Muse : trois cases ; les autres : l'ancien format, remis gratuitement s'il a été gardé) ;
        C) les plans déjà fabriqués : gardés, ou à refaire avec le nouveau moteur. Rien n'est payé sans clic : les plans à
        refaire se fabriquent ensuite avec « Fabriquer », au prix annoncé."""
        from . import generateurs_video as GV
        seq = getattr(self, "seq", None)
        if not seq or seq.get("moteur") != nouveau or self._en_calcul():
            return None
        choix = getattr(self, "_test_relance", None)
        if choix is None and os.environ.get("PHILCUT_TESTS"):
            return None
        fiches = Q.fiches_autre_format(seq, self.params, nouveau)
        faits = [i for i, pl in enumerate(seq.get("plans") or []) if pl.get("fichier") and os.path.exists(pl["fichier"])]
        if not fiches and not faits:
            return None
        nom = (GV.modele(nouveau, self.params) or {}).get("nom", nouveau).split(" : ")[0]
        a_payer = [p for p, gratuit in fiches if not gratuit]
        prix_fiches = len(a_payer) * A.PRIX_IMAGE
        prix_plans = sum(A.prix_plan(seq, i, nouveau, self.params) for i in faits)
        if choix is None:
            d = QDialog(self)
            d.setWindowTitle(_("Moteur vidéo changé"))
            v = QVBoxLayout(d)
            lab = QLabel(_("Le moteur vidéo est maintenant « {m} ». Relancer la préparation pour lui ?", m=nom))
            lab.setWordWrap(True)
            v.addWidget(lab)
            c_fiches = QCheckBox(_("Mettre les {n} fiche(s) au format de ce moteur (environ {p} ; {g} remise(s) telle(s) quelle(s), "
                                   "gratuit)", n=len(fiches), p=A.argent(prix_fiches), g=len(fiches) - len(a_payer)))
            c_fiches.setChecked(bool(fiches))
            c_fiches.setVisible(bool(fiches))
            v.addWidget(c_fiches)
            c_plans = QCheckBox(_("Refaire avec ce moteur les {n} plan(s) déjà fabriqué(s) (environ {p}, payé au moment de "
                                  "fabriquer ; les vidéos actuelles restent dans les prises)", n=len(faits), p=A.argent(prix_plans)))
            c_plans.setChecked(False)
            c_plans.setVisible(bool(faits))
            v.addWidget(c_plans)
            bb = QDialogButtonBox()
            b_ok = bb.addButton(_("Relancer"), QDialogButtonBox.AcceptRole)
            bb.addButton(_("Garder tel quel"), QDialogButtonBox.RejectRole)
            b_ok.clicked.connect(d.accept)
            bb.rejected.connect(d.reject)
            v.addWidget(bb)
            if d.exec() != QDialog.Accepted:
                self.etat.setText(_("Moteur « {m} » : fiches et plans gardés tels quels.", m=nom))
                return None
            choix = {"fiches": c_fiches.isChecked() and bool(fiches), "plans": c_plans.isChecked() and bool(faits)}
        if choix.get("plans"):
            for i in faits:
                pl = seq["plans"][i]
                pl["prises"] = [x for x in list(dict.fromkeys((pl.get("prises") or []) + [pl["fichier"]])) if os.path.exists(x)]
                pl["fichier"], pl["verdict"] = "", None
            Q.enregistrer(seq)
            self._remplir_video()
        if not choix.get("fiches"):
            self.etat.setText(_("Moteur « {m} » : les plans à refaire se fabriquent avec « Fabriquer ».", m=nom)
                              if choix.get("plans") else "")
            return None
        params = self.params
        copie = copy.deepcopy(seq)

        def travail(t):
            n = Q.fiches_au_format(copie, params, nouveau, t.avancer, t.arret_demande)
            return copie, n

        def fin(r, e):
            if not r:
                return
            autre, n = r
            for a, b in zip(seq["personnages"], autre["personnages"]):
                for cle in ("planche", "planche_format", "format_fiche", "planches_avant"):
                    if cle in b:
                        a[cle] = b[cle]
            if n:
                A.depenser(seq, _("Fiches au format du moteur"), n * A.PRIX_IMAGE)
            Q.enregistrer(seq)
            try:
                self._remplir_images()
            except Exception:      # noqa: BLE001
                pass
            self.etat.setText(_("Fiches au format de « {m} » : regardez-les à l'étape des images.", m=nom))
        return self._lancer(travail, _("Fiches au format de « {m} »", m=nom), fin)

    def _montrer_moteur(self):
        """La liste montre le moteur de la création (reprise d'une création : plus de « conseillé » qui la contredit)."""
        if hasattr(self, "compositeur") and getattr(self, "seq", None) is not None:
            k = self.compositeur.findData(A.compositeur(self.seq, self.params))
            if k >= 0 and k != self.compositeur.currentIndex():
                self.compositeur.blockSignals(True)
                self.compositeur.setCurrentIndex(k)
                self.compositeur.blockSignals(False)
        seq = getattr(self, "seq", None) or {}
        self._maj_conseil_moteur()
        m = seq.get("moteur")
        if not m or not hasattr(self, "moteur") or (m == "locale" and not seq.get("moteur_choisi")):
            return                                       # une création neuve (« locale » par défaut) garde le conseil
        k = self.moteur.findData(m)
        if k >= 0 and k != self.moteur.currentIndex():
            self._sync_moteur = True
            try:
                self.moteur.setCurrentIndex(k)
            finally:
                self._sync_moteur = False

    def aller(self, k):
        self._montrer_moteur()
        self.pages.setCurrentIndex(k)
        etapes = ETAPES.get(self.genre, ETAPES["video"])
        self._vues = getattr(self, "_vues", set()) | {k}
        if self.genre == "video" and getattr(self, "seq", None) and self.seq.get("plans"):
            # 1.4.51 (Philippe, 04/12 : « 2. Qui et quoi » pas cliquable après une reprise ; « on ne peut pas cliquer sur 5
            # avant de lancer la fabrication ») : les étapes d'une création qui a des plans sont toutes atteignables ;
            # la page 5 aussi en pas à pas : on y règle images jointes, consigne et continuité avant de payer
            self._vues |= {P_IDEE, P_QUI, P_PLANS}
            if k >= P_IMAGES or any(pl.get("image") for pl in self.seq["plans"]):
                self._vues.add(P_IMAGES)
                if PAP.actif(self.seq):
                    self._vues.add(P_VIDEO)
        self.fil.setText("   ›   ".join(f"<b>{e}</b>" if p == k else (f"<a href='{p}'>{e}</a>" if p in self._vues else e)
                                        for p, e in etapes))
        if k == P_IDEE:
            self._page_selon_genre()
        self.b_suiv.setText(_("Tout me convient : fabriquer le plan {n} ›", n=PAP.etape(self.seq)["plan"] + 1)
                            if k == P_IMAGES and PAP.actif(self.seq) and self.seq.get("plans")
                            and PAP.etape(self.seq)["quoi"] == "fabriquer" else
                            _("Tout me convient : continuer ›") if k == P_IMAGES and PAP.actif(self.seq) and self.seq.get("plans")
                            else BOUTONS[k])
        self._maj()
        self._maj_credits()
        if self._realisateur_actif() and self.genre == "video":
            QTimer.singleShot(400, lambda k=k: self._enchainer(k))

    def _en_calcul(self):
        return self.tache is not None and self.tache.isRunning()

    # ------------------------------------------------------------------ 0.9.98 : le Réalisateur
    def _realisateur_actif(self):
        return bool(self.params.get("assistant_realisateur", A.REALISATEUR_DEFAUT)) and not getattr(self, "_realisateur_pause", False)

    def relancer_realisateur(self):
        self._realisateur_pause = False
        self._auto_fait = set()
        self._maj()
        self._enchainer(self.pages.currentIndex())

    def _enchainer(self, k):
        """Le Réalisateur passe à l'étape suivante tout seul, sauf aux arrêts : accord des personnes réelles, carte incomplète,
        prix (posé par la préparation), brouillon (« Tout me va » pour fabriquer)."""
        if not self._realisateur_actif() or self._en_calcul() or self.pages.currentIndex() != k or not self.isVisible():
            return
        fait = getattr(self, "_auto_fait", set())
        if k in fait:
            return
        self._auto_fait = fait | {k}
        if k == P_QUI:
            pris = self._bibliotheque_auto()
            if pris:
                self.etat.setText(_("Réalisateur : pris dans votre bibliothèque : {l}.", l=", ".join(pris)))
            if not self._cartes_completes():
                self._realisateur_pause = True
                self._maj()
                return
            if self._avec_personnes_reelles() and not self.accord.isChecked():
                self._realisateur_pause = True
                self.etat.setText(_("Réalisateur en pause : cochez l'accord des personnes réelles, puis « Relancer le Réalisateur »."))
                self._maj()
                return
            self.suivant()
        elif k == P_PLANS:
            self.suivant()                              # la préparation demande le prix : premier arrêt
        elif k == P_IMAGES:
            if any(not pl.get("fichier") for pl in self.seq["plans"]) and not PAP.actif(self.seq):
                self.faire_brouillon("animatique", realisateur=True)

    def _noms_du_recit(self, texte):
        """Les noms du récit qui ont leur image : d'abord les cartes (personnes et objets encadrés dans l'image, photos), puis les fiches de
        la bibliothèque, que l'assistant prend d'office (_bibliotheque_auto). Pas pour une musique."""
        if hasattr(self, "r_musique") and self.r_musique.isChecked():
            return []
        cartes = self._noms_des_cartes()
        pris = {SB_plat(n) for c in cartes for n in c[1]}
        from . import bibliotheque_creations as B, motion_pro as MP, surbrillance as SB
        try:
            entrees = B.lister(self.params, ("personnage", "musicien", "objet", "lieu"))
        except OSError:
            return []
        out = []
        for e in entrees:
            noms = [n for n in MP.noms_de(e) if len(n) > 2]
            if noms and not pris & {SB_plat(n) for n in noms} and SB.reperer(texte, [noms]):
                ch = MP.fiche_de(e) or B.apercu(e)
                out.append((e["nom"], noms, bool(ch and os.path.exists(ch))))
        # 1.4.231 (Philippe, 30/12) : « Directrice » pour la fiche « Directrice Phimax » ; plusieurs fiches possibles : une liste, dessous
        exacts, ambigus = [n for x in out for n in x[1]], {}
        for mot, es in MP.noms_partiels(entrees, pris).items():
            trouves = SB.reperer(texte, [[n for c in cartes for n in c[1]] + exacts, [mot]])
            if not any(r == 1 for _a, _b, r in trouves):
                continue
            voulu = (self.seq.get("choix_biblio") or {}).get(mot)
            e = next((x for x in es if x["id"] == voulu), es[0])
            ch = MP.fiche_de(e) or B.apercu(e)
            out.append((e["nom"], [mot], bool(ch and os.path.exists(ch))))
            if len(es) > 1:
                ambigus[mot] = (e["id"], [(x["nom"], x["id"]) for x in es])
        if hasattr(self, "w_choix_noms"):
            self._montrer_choix_noms(ambigus)
        vus = {r for _a, _b, r in SB.reperer(texte, [c[1] for c in cartes])}
        tous = [c for k, c in enumerate(cartes) if k in vus]
        libres = [c for c in SB.COULEURS if c not in {x[3] for x in tous}]
        return tous + [x + (libres[k % len(libres)],) for k, x in enumerate(out)]

    def _montrer_choix_noms(self, ambigus):
        if ambigus == getattr(self, "_ambigus", {}):
            return
        self._ambigus = ambigus
        vider(self.g_choix_noms)
        for k, (mot, (ident, choix)) in enumerate(sorted(ambigus.items())):
            self.g_choix_noms.addWidget(QLabel(_("« {n} » : quelle fiche ?", n=mot.capitalize())), k, 0)
            cb = QComboBox()
            cb.setAccessibleName(_("« {n} » : quelle fiche ?", n=mot.capitalize()))
            for nom, i in choix:
                cb.addItem(nom, i)
            cb.setCurrentIndex(max(0, cb.findData(ident)))
            cb.currentIndexChanged.connect(lambda _i, m=mot, c=cb: self._choisir_nom(m, c.currentData()))
            self.g_choix_noms.addWidget(cb, k, 1)
        self.g_choix_noms.setColumnStretch(1, 1)
        self.w_choix_noms.setVisible(bool(ambigus))

    def _choisir_nom(self, mot, ident):
        """La fiche choisie à l'étape 1 est celle de la carte à l'étape 2 (où la liste de la carte permet encore d'en changer)."""
        self.seq["choix_biblio"] = dict(self.seq.get("choix_biblio") or {}, **{mot: ident})
        self.suivi_noms.minuterie.start()

    def _noms_des_cartes(self):
        """1.4.198 (Philippe, 25/12 : « on a même la sélection par cadre des visages, des personnes ») : [(nom, [noms et alias], image ?,
        couleur de sa carte et de son cadre)] des cartes de l'étape 2, ou de la création reprise."""
        from . import bibliotheque_creations as B, motion_pro as MP
        if self.cartes:
            es = [dict(c.e, genre=c.e["type"], couleur=c._couleur) for c in self.cartes]
        else:
            es = [dict(p, couleur=COULEURS[k % len(COULEURS)]) for k, p in enumerate(
                (self.seq.get("personnages") or []) + [dict(li, genre="lieu") for li in self.seq.get("lieux") or []])]
        la = lambda x: bool(x and os.path.exists(x))
        out = []
        for e in es:
            nom = (e.get("nom") or "").strip()
            if not nom:
                continue
            noms = [nom]
            if e.get("biblio"):
                x = next((B.lire(self.params, g, e["biblio"]) for g in ("personnage", "musicien", "objet", "lieu")
                          if B.lire(self.params, g, e["biblio"])), None)
                noms += [n for n in (MP.noms_de(x) if x else []) if n not in noms and len(n) > 2]
            src = e.get("source") or ("image" if e.get("sur_image") else "inventer")
            image = la(e.get("planche")) or (src == "image" and la(self._image_cartes())) or (src == "photo" and la(e.get("photo"))) or (
                src != "inventer" and (la(e.get("decoupe")) or any(la(i) for i in e.get("images") or [])))
            out.append((nom, noms, image, e["couleur"]))
        # 1.4.231 : la carte « Directrice Phimax » répond aussi à « Directrice », si une seule carte commence ainsi ; jamais un lieu
        # (1.4.236 : « le bureau », le meuble, n'est pas « Bureau Phimax »)
        premiers = ["" if (x.get("genre") or x.get("type")) == "lieu" else SB_plat(x["nom"]).split()[0] for x in es if (x.get("nom") or "").strip()]
        for (nom, noms, _im, _c), mot in zip(out, premiers):
            if len(mot) >= 4 and premiers.count(mot) == 1 and mot not in {SB_plat(n) for x in out for n in x[1]}:
                noms.append(mot)
        return out

    def _phrase_sans_image(self):
        """Tant que les cartes n'existent pas, rien n'est encore « inventé » : on dit quoi faire à l'étape 2."""
        if self.cartes:
            return _("Sans image, l'IA les inventera : {l}")
        if self._suite():
            return _("Pas encore reliés à une image : {l}. A l'étape 2, encadrez-les dans l'image, ou donnez une photo ou une fiche.")
        return _("Pas encore reliés à une image : {l}. A l'étape 2, donnez une photo ou une fiche ; sinon l'IA les inventera.")

    def _biblio_sans_carte(self, texte):
        """Les entrées de la bibliothèque (nom ou alias) nommées dans le texte, qui n'ont pas de carte."""
        from . import bibliotheque_creations as B, motion_pro as MP, surbrillance as SB
        try:
            entrees = B.lister(self.params, ("personnage", "musicien", "objet", "lieu"))
        except OSError:
            return []
        noms = [[n for n in MP.noms_de(e) if len(n) > 2] for e in entrees]
        cartes = [c[1] for c in self._noms_des_cartes()]
        vus = {r for _a, _b, r in SB.reperer(texte, cartes + noms)}                  # le nom le plus long d'abord, cartes comprises
        pris = {SB_plat(n) for c in cartes for n in c}
        out = [e for k, e in enumerate(entrees) if len(cartes) + k in vus and not pris & {SB_plat(n) for n in noms[k]}]
        partiels = MP.noms_partiels([e for e in entrees if e.get("genre") != "lieu"], pris)             # 1.4.231 : « Directrice » propose toutes les fiches « Directrice … »
        mots = list(partiels)
        base = cartes + noms
        for r in sorted({r - len(base) for _a, _b, r in SB.reperer(texte, base + [[m] for m in mots]) if r >= len(base)}):
            out += [e for e in partiels[mots[r]] if e not in out and not pris & {SB_plat(n) for n in MP.noms_de(e)}]
        return out

    def _joindre_biblio(self, lien):
        """« + Nom » sous les plans : sa carte est ajoutée (fiche, photos), et la personne ou l'objet entre dans les plans qui le nomment."""
        from . import bibliotheque_creations as B, motion_pro as MP, surbrillance as SB
        try:
            x = self._biblio_plans[int(lien)]
        except (ValueError, IndexError):
            return
        genre = next(g for g in ("personne", "objet", "lieu") if x["genre"] in B.CARTES_POUR[g])
        if not self.cartes and (self.seq.get("personnages") or self.seq.get("lieux")):
            self._remplir_cartes()
        e = I.element(genre, x["nom"], "", "bibliotheque", genre=genre)
        B.vers_carte(x, e)
        self._carte(e)
        self._maj_cadres()
        if genre != "lieu":
            noms, t = [n for n in MP.noms_de(x) if len(n) > 2] + [m for m, es in MP.noms_partiels([x]).items() if es], self.t_plans
            t.blockSignals(True)
            for r in range(t.rowCount()):
                qui = t.item(r, 1)
                if t.item(r, 0) and qui and SB.reperer(t.item(r, 0).text(), [noms]):
                    deja = [n.strip() for n in qui.text().split(",") if n.strip()]
                    if x["nom"].lower() not in [n.lower() for n in deja]:
                        qui.setText(", ".join(deja + [x["nom"]]))
            t.blockSignals(False)
            t.resizeRowsToContents()
        self._lire()
        Q.enregistrer(self.seq)
        self._maj_noms_plans()
        self._maj_prix()
        self.etat.setText(_("✓ « {n} » joint à la vidéo, avec ses images de votre bibliothèque.", n=x["nom"]))

    def _maj_noms_plans(self):
        """Sous les plans : qui part avec son image, et qui serait inventé."""
        from . import surbrillance as SB
        t = self.t_plans
        texte = "\n".join(t.item(r, c).text() for r in range(t.rowCount()) for c in (0, 1) if t.item(r, c))
        noms = self._noms_plans = self._noms_des_cartes()          # gardés : le dessin des cases ne relit pas le disque
        cites = {r for _a, _b, r in SB.reperer(texte, [n[1] for n in noms])}
        avec = [n for k, n in enumerate(noms) if k in cites and n[2]]
        ou = {}                                                    # 1.4.236 : dans quels plans, pour ne pas inquiéter pour les autres
        for r in range(t.rowCount()):
            ici = "\n".join(t.item(r, c).text() for c in (0, 1) if t.item(r, c))
            for _a, _b, k in SB.reperer(ici, [n[1] for n in noms]):
                ou.setdefault(k, []).append(r + 1)
        sans = [n[0] + (" (" + (_("plan {n}") if len(set(ou[k])) == 1 else _("plans {n}")).format(n=", ".join(map(str, sorted(set(ou[k]))))) + ")"
                        if ou.get(k) and t.rowCount() > 1 else "") for k, n in enumerate(noms) if k in cites and not n[2]]
        bouts = [_("Avec leur image : {l}", l=", ".join(
            f"<span style='background:{n[3]};color:{SB.encre(n[3])}'>&nbsp;{html.escape(n[0])}&nbsp;</span>" for n in avec))] if avec else []
        if sans:
            bouts.append("<span style='color:#ff9800'>⚠ " + _("Sans image, l'IA les inventera : {l}", l=html.escape(", ".join(sans))) + "</span>")
        # Philippe, 25/12 : « et biblio aussi, car parfois apparaissent des persos ou objets de la biblio » : nommés dans un plan sans avoir
        # leur carte, ils ne partiraient pas : c'est dit, et un clic les ajoute
        self._biblio_plans = [e for e in self._biblio_sans_carte(texte)]
        if self._biblio_plans:
            bouts.append(_("Dans votre bibliothèque, mais pas joints à cette vidéo : {l}", l=", ".join(
                f"<a href='{k}'>+ {html.escape(e['nom'])}</a>" for k, e in enumerate(self._biblio_plans))))
        self.l_noms_plans.setText("<br>".join(bouts))
        self.l_noms_plans.setVisible(bool(bouts))
        t.viewport().update()

    def _bibliotheque_auto(self):
        """Chaque carte dont le nom correspond à une entrée de la bibliothèque (même genre, accents ignorés) la prend. Renvoie
        les noms pris."""
        from . import bibliotheque_creations as B, motion_pro as MP
        import unicodedata

        def net(t):
            t = unicodedata.normalize("NFD", (t or "").lower())
            return " ".join("".join(c for c in t if unicodedata.category(c) != "Mn" and (c.isalnum() or c == " ")).split())
        pris = []
        for c in self.cartes:
            e = c.e
            if e.get("source") == "bibliotheque":
                continue
            # 1.1.11 (Philippe, 22/11 00h26 : « Pilote Maxime » pas repris : l'IA l'avait cru sur l'image, un agent de piste
            # découpé) : le nom exact d'une entrée de la bibliothèque l'emporte sur une découpe de l'image
            decoupe = e.get("source") in ("image", "photo") and e.get("decoupe")
            entrees = B.lister(self.params, B.CARTES_POUR.get(e.get("type"), ()))
            n = net(e.get("nom"))
            if not n:
                continue
            x = next((y for y in entrees if n in [net(a) for a in MP.noms_de(y)]), None)      # nom ou alias
            if x is None and not decoupe:
                proches = [y for y in entrees if len(net(y["nom"])) > 3 and (net(y["nom"]) in n or n in net(y["nom"]))]
                voulu = (self.seq.get("choix_biblio") or {}).get(n.split()[0])       # 1.4.231 : celle choisie à l'étape 1
                x = next((y for y in proches if y["id"] == voulu), proches[0] if proches else None)
            if x is None:
                continue
            B.vers_carte(x, e)
            e["source"] = "bibliotheque"
            try:
                c.nom.blockSignals(True)
                c.nom.setText(e["nom"])
                c.nom.blockSignals(False)
                c.mettre_description(e.get("description", ""))
                c.rafraichir()
            except (AttributeError, RuntimeError):
                pass
            pris.append(x["nom"])
        return pris

    def _maj(self):
        calc = self._en_calcul()
        k = self.pages.currentIndex()
        self.b_prec.setEnabled(k > P_IDEE)                # 1.4.21 : pendant un calcul, il propose de l'arrêter
        pret = True
        if k == P_VIDEO:
            pret = any(pl.get("fichier") and os.path.exists(pl["fichier"]) for pl in self.seq["plans"])
        elif k == P_M_CREER:
            pret = bool(getattr(self, "resultat", ""))
        elif k == P_I_CREER:
            pret = bool(getattr(self, "intro_fichier", ""))
        self.b_suiv.setEnabled(not calc and pret)
        self.b_dire.setEnabled(not calc)
        self.b_reduire.setVisible(True)        # 1.1.2 : Réduire toujours là
        self.b_manuel.setEnabled(not calc and k != P_IDEE)
        self.b_relancer.setVisible(bool(self.params.get("assistant_realisateur", A.REALISATEUR_DEFAUT)) and self.genre == "video" and
                                   k not in (P_IDEE, P_VIDEO) and getattr(self, "_realisateur_pause", False) and not calc)
        if k == P_VIDEO:
            self._maj_comparaison(calc)
            self.b_refaire.setEnabled(not calc and self.l_plans.currentRow() >= 0)
            self.b_reprendre.setVisible(not calc and any(not pl.get("fichier") for pl in self.seq["plans"]))
            self._maj_pas(calc)
        if k == P_M_CREER:
            self._maj_creer()
        if k == P_I_CREER:
            self.b_fab_intro.setEnabled(not calc)
            self.b_garder_style.setEnabled(not calc)
        b = A.budget(self._etat_budget())
        if not b.get("prevu") and b.get("depense"):
            self.l_budget.setText(_("Dépensé jusqu'ici : <b>{d}</b> (le budget prévu est annoncé avant la première fabrication payante)",
                                    d=A.argent(b["depense"])))
        elif b.get("prevu") or b.get("depense"):
            rouge = A.depasse(self._etat_budget())
            dep = A.argent(b.get("depense", 0))
            self.l_budget.setText(_("Budget prévu : <b>{p}</b>   ·   dépensé : {d}", p=A.argent(b.get("prevu", 0)),
                                    d=f"<b style='color:#e5484d'>{dep}</b> ⚠ " + _("dépassé") if rouge else f"<b>{dep}</b>"))
        else:
            self.l_budget.setText("")

    def _maj_conseil(self, calc=False):
        """1.4.57 : le conseiller — un bouton mis en avant, sa raison ; une question quand PhilCut ne peut pas savoir."""
        if not hasattr(self, "l_conseil"):
            return
        boutons = {"garder": self.b_garder, "cadrage": self.b_cadrage, "prolonger": self.b_prolonger,
                   "fabriquer": self.b_fab_pas}
        for k, b in boutons.items():
            b.setStyleSheet("font-weight:bold" if k == "fabriquer" else "")
        c = PAP.conseil(self.seq, self.params) if not calc else {"bouton": "", "raison": ""}
        q = c["bouton"] == "question"
        self.l_conseil.setVisible(bool(c["raison"]))
        self.l_conseil.setText(("❓ " if q else "★ " + _("Conseillé") + " : ") + c["raison"])
        self.b_suite_oui.setVisible(q)
        self.b_suite_non.setVisible(q)
        b = boutons.get(c["bouton"])
        if b is not None and b.isVisible():
            b.setStyleSheet("background:#7c5cff;color:white;font-weight:600")

    def _repondre_suite(self, valeur):
        e = PAP.etape(self.seq)
        i = e.get("plan", 0)
        if 0 <= i < len(self.seq["plans"]):
            self.seq["plans"][i]["suite"] = valeur
            Q.enregistrer(self.seq)
        self._maj_pas()

    def _maj_pas(self, calc=False):
        """1.4.26 : la ligne d'étape de la construction pas à pas (page vidéo)."""
        if not calc:
            self._maj_credits()                          # 1.4.249 : « dépensé ce mois : 0,00 $ » restait celui de l'ouverture
        pas = PAP.actif(self.seq) and bool(self.seq.get("plans"))
        self.cadre_pas.setVisible(pas)
        if not pas:
            self.b_refaire.show()
            return
        plans = self.seq["plans"]
        e = PAP.etape(self.seq)
        i, n = e["plan"], len(plans)
        moteur_video = self.seq.get("moteur") or self.moteur.currentData()
        if e["quoi"] == "fabriquer" and not calc and PAP.reprendre_depart(self.seq, i):
            Q.enregistrer(self.seq)
        ok, pourquoi = PAP.peut_fabriquer(self.seq, i) if e["quoi"] == "fabriquer" else (False, "")
        depart = plans[i].get("image") if e["quoi"] == "fabriquer" else ""
        if calc:
            t = _("Calcul en cours…")
        elif e["quoi"] == "fabriquer" and ok:
            t = _("Plan {i} sur {n} à fabriquer : « {a} »", i=i + 1, n=n, a=plans[i].get("action", ""))
            if depart and os.path.exists(depart):
                t += " " + (_("Il partira de l'image ci-contre, la dernière du plan {p}.", p=i) if i > 0 else
                            _("Il partira de l'image ci-contre."))
        elif e["quoi"] == "fabriquer":
            t = pourquoi
        elif e["quoi"] == "regarder":
            t = _("Plan {i} fabriqué : regardez-le. S'il vous convient, « ✓ Garder ce plan… » ; sinon « Une autre prise… » ou "
                  "« Modifier le texte du plan… ».", i=i + 1)
            saut = float(plans[i].get("saut_debut") or 0)
            if saut:
                t += " " + _("Attention : son début saute à {s} s (le moteur n'est pas parti de l'image de départ). Le début est "
                             "déjà réglé juste après, sous l'aperçu (« Garder de ») : changez-le si besoin.", s=f"{saut:.1f}".replace(".", ","))
            if i > 0 and saut:
                t += " " + _("Le raccord avec le plan {p} ne sera donc pas parfait : « Une autre prise… » est préférable.", p=i)
        else:
            t = _("Les {n} plans sont gardés : « Poser dans le film ». Pour passer d'un brouillon à la vraie qualité : « Tout "
                  "refaire avec un autre moteur… ».", n=n)
        self.l_etape.setText(t)
        self.vg_depart_pas.montrer(depart if depart and os.path.exists(depart) else "", 150, "")
        self.vg_depart_pas.setVisible(bool(depart and os.path.exists(depart)))
        r = self.l_plans.currentRow()
        sans_depart = e["quoi"] == "fabriquer" and not ok and i > 0 and bool(plans[i - 1].get("garde"))
        self.b_garder.setText(_("Choisir le départ du plan {n}…", n=i + 1) if sans_depart else _("✓ Garder ce plan…"))
        regarde = sans_depart or e["quoi"] == "regarder" or bool(0 <= r < n - 1 and plans[r].get("garde") and not plans[r + 1].get("fichier"))
        fait = bool(0 <= r < n and plans[r].get("fichier") and os.path.exists(plans[r]["fichier"]))
        self.b_garder.setVisible(regarde)
        self.b_garder.setEnabled(not calc)
        self.b_prise_pas.setVisible(fait)
        self.b_prise_pas.setEnabled(not calc)
        self.b_cadrage.setVisible(bool(e["quoi"] == "fabriquer" and i > 0 and ok))
        self.b_cadrage.setEnabled(not calc)
        self.b_instant.setVisible(bool(e["quoi"] == "fabriquer" and ok and Q.moteur_grok(self.seq, self.params)))
        self.b_instant.setEnabled(not calc)
        nb = len((self.seq["plans"][i].get("instants") or [])) if 0 <= i < len(self.seq["plans"]) else 0
        self.b_instant.setText(_("Instant clé (Grok) : {n}…", n=nb) if nb else _("Instant clé (Grok)…"))
        self.b_texte.setEnabled(not calc)
        self.b_consigne.setEnabled(not calc)
        self.b_refs.setEnabled(not calc)
        self.b_continuite.setEnabled(not calc)
        self.b_continuite.setText(_("Continuité ✓…") if Q.continuite(self.seq) else _("Continuité…"))
        rev = PAP.revenants(self.seq, i) if e["quoi"] == "fabriquer" and ok else []
        self.b_entrer.setVisible(bool(rev) or bool(e["quoi"] == "fabriquer" and ok and plans[i].get("entres")))
        self.b_entrer.setEnabled(not calc)
        self.b_parle.setEnabled(not calc)
        av_ = plans[e["plan"] - 1] if 0 < e["plan"] <= n else {}
        self.b_prolonger.setVisible(self._moteur_xai() and e["quoi"] == "fabriquer" and e["plan"] > 0
                                    and bool(av_.get("fichier") and os.path.exists(av_["fichier"])))
        self.b_prolonger.setEnabled(not calc)
        ip = self._plan_parle()
        dit = (plans[ip].get("dit") or {}) if 0 <= ip < n else {}
        self.b_parle.setText(_("Elle dit ✓…") if dit.get("texte") else _("Elle dit…"))
        if rev and not calc:
            self.l_etape.setText(self.l_etape.text() + " " + _(
                "Attention : {l} n'est pas dans cette image (absent du plan d'avant) : le moteur l'inventerait. « Faire entrer… » "
                "l'y ajoute d'après sa fiche, avant la vidéo.", l=", ".join(rev)))
        self.b_qualite.setVisible(any(bool(pl.get("fichier")) for pl in plans))
        self._maj_conseil(calc)
        self.b_qualite.setEnabled(not calc)
        self.b_reprendre.hide()                          # le bouton du plan à fabriquer est en haut, avec son prix
        self.b_refaire.hide()
        self.b_fab_pas.setVisible(bool(e["quoi"] == "fabriquer" and ok))
        self.b_fab_pas.setEnabled(not calc)
        self.b_fab_pas.setText(_("Fabriquer le plan {i} (environ {p})", i=i + 1,
                                 p=A.argent(A.prix_plan(self.seq, i, moteur_video, self.params))))

    def revenir_a(self, cible):
        """Clic sur une étape du fil (0.9.86) : on y revient, ce qui est fait est gardé ; en avançant, seul ce qui a changé est
        refait."""
        k = self.pages.currentIndex()
        if cible == k:
            return
        if self._en_calcul() and k in (P_QUI, P_PLANS):
            from .widgets import arreter_calcul           # 1.4.21 : revenir en arrière arrête le calcul, sur accord
            if not arreter_calcul(self, _("Revenir en arrière")):
                self.etat.setText(_("L'assistant calcule : attendez la fin, ou « Réduire »."))
                return
            self._realisateur_pause = True
            self.tache = None
        if k in (P_QUI, P_PLANS) and not self._en_calcul():
            self._lire()
        if k in (P_M_DEROULE, P_M_PAROLES):
            self._lire_musique()
        if cible == P_QUI:
            self._remplir_cartes()
        elif cible == P_PLANS:
            self._remplir_plans()
            self._maj_prix()
        elif cible == P_IMAGES:
            self._remplir_images()
        elif cible == P_VIDEO:
            self._remplir_video()
        self.aller(cible)

    def precedent(self):
        k = self.pages.currentIndex()
        if self._en_calcul() and k in (P_QUI, P_PLANS):
            from .widgets import arreter_calcul
            if not arreter_calcul(self, _("‹ Précédent")):
                return
            self.tache = None
        self._realisateur_pause = True            # 0.9.98 : on revient en arrière : le Réalisateur attend
        if k in (P_QUI, P_PLANS):
            self._lire()
        if k in (P_M_DEROULE, P_M_PAROLES):
            self._lire_musique()
        if k == P_I_TEXTE:
            self._lire_intro()
        if self.genre == "intro":
            ordre = [p for p, _e in ETAPES["intro"]]
            self.aller(ordre[max(0, ordre.index(k) - 1)])
            return
        if self.genre == "musique":
            ordre = [p for p, _e in ETAPES["musique"]]
            cible = ordre[max(0, ordre.index(k) - 1)]
            if cible == P_M_PAROLES and self.musique["elements"][2]["source"] == "aucune":
                cible = P_M_DEROULE
            self.aller(cible)
        else:
            self.aller(max(P_IDEE, k - 1))

    def suivant(self):
        k = self.pages.currentIndex()
        if k == P_IDEE:
            self.params["musique_ia_ecrire"] = self._niveau()
            if self.r_logo.isChecked():
                self.genre = "intro"
                self.analyser_intro()
                return
            if self.r_musique.isChecked():
                self.genre = "musique"
                self.analyser_musique()
            else:
                self.genre = "video"
                if self.seq.get("plans") and self._gestes() and self._cloud():
                    oui = getattr(self, "_test_redecouper", None) or (getattr(self, "_test_oui", None) is None and QMessageBox.question(
                        self, _("Découpage en plans de montage"),
                        _("Cette création a {n} plan(s) longs ou sans plan de coupe. Votre découpe est bonne telle quelle : "
                          "« Non » la garde (conseillé si elle vous convient). « Oui » la fait redécouper par l'IA en plans de "
                          "montage de 5 à 8 s (au plus deux visages de face, plans de coupe sans visage) : les personnages, "
                          "leurs fiches et les lieux sont gardés, mais les images et vidéos des plans actuels ne servent plus "
                          "(environ 0,01 $).", n=len(self.seq["plans"])), QMessageBox.Yes | QMessageBox.No,
                        QMessageBox.No) == QMessageBox.Yes)
                    if oui or getattr(self, "_test_oui", None) is None:
                        self.seq["decoupe_gardee"] = True      # la question n'est pas reposée
                    if oui:
                        self.redecouper()                 # 1.3.5
                        return
                if self.seq.get("plans") and self.seq.get("histoire") == self.c_histoire.texte() and \
                        getattr(self, "_lue_avec", None) == (self._suite(), self._niveau(), self._raccord()) and \
                        bool(self.seq.get("longue")) == (self.longueur.currentData() == "longue"):
                    self.aller(P_QUI)              # 0.9.86 : rien n'a changé : on retrouve tout tel quel
                    return
                if self.seq.get("plans") and getattr(self, "_lue_avec", None) and getattr(self, "_test_oui", None) is None \
                        and QMessageBox.question(
                        self, _("Assistant de création"),
                        _("Votre idée a changé. Relire l'idée ? Les cartes et les plans seront refaits ; les fiches, images et "
                          "vidéos des plans qui ne changent pas sont gardées.\n\n« Non » garde tout tel quel.")) != QMessageBox.Yes:
                    self.aller(P_QUI)
                    return
                self.analyser()
        elif k == P_QUI:
            if not self._cartes_completes():
                return
            if self._avec_personnes_reelles() and not self.accord.isChecked():
                self.etat.setText(_("Cochez la case : les personnes réelles doivent être d'accord pour être animées par l'IA."))
                return
            self._lire()
            self._remplir_plans()
            self.aller(P_PLANS)
            self._maj_prix()
            if self.seq["personnages"] and not any(pl.get("visibles_fixes") for pl in self.seq["plans"]):
                self.verifier_continuite()        # 0.9.86 : découpage fait sans l'IA : la scripte passe d'office
        elif k == P_PLANS:
            self.preparer()
        elif k == P_IMAGES:
            # 1.1.23 (choix de Philippe, 23/11 23h40) : pas de vidéo tant qu'une personne n'a pas sa fiche (face, profil, en pied)
            manquent = Q.personnes_sans_fiche(self.seq)
            if manquent and not getattr(self, "_test_sans_fiche", False):
                r = QMessageBox.question(self, _("Fiches manquantes"), _(
                    "Ces personnes n'ont pas encore de fiche (face, trois quarts, profil, en pied) : {n}. Sans elle, le moteur ne "
                    "connaît ni leur profil ni leur tenue entière, et les visages dérivent. Faire les fiches maintenant ? (environ "
                    "0,04 $ chacune ; Seedream prend le relais si Gemini refuse un vrai visage)", n=", ".join(manquent)),
                    QMessageBox.Yes | QMessageBox.Cancel, QMessageBox.Yes)
                if r == QMessageBox.Yes:
                    self.seq["images_par"] = "gemini"
                    self.aller(P_PLANS)
                    self.preparer()
                return
            if not PAP.actif(self.seq) and self._brouillon_d_abord():            # 1.3.5 : un brouillon relu par l'IA avant le rendu cher
                return
            for pl in self.seq["plans"]:
                pl["images_ok"] = True
            Q.enregistrer(self.seq)
            self._remplir_video()
            self.aller(P_VIDEO)
            self.fabriquer()
        elif k == P_VIDEO:
            self.poser()
        elif k == P_M_ELEM:
            if not self._cartes_musique_completes():
                return
            self._remplir_deroule()
            self.aller(P_M_DEROULE)
        elif k == P_M_DEROULE:
            self._lire_musique()
            if self.musique["elements"][2]["source"] == "aucune":
                self._preparer_creer()
                self.aller(P_M_CREER)
            else:
                self._remplir_paroles()
                self.aller(P_M_PAROLES)
        elif k == P_M_PAROLES:
            self._lire_musique()
            if not self.musique["elements"][2].get("texte", "").strip():
                self.etat.setText(_("Ecrivez les paroles, ou « Ecrire avec l'IA ».") )
                return
            self._preparer_creer()
            self.aller(P_M_CREER)
        elif k == P_M_CREER:
            self.poser_musique(False)
        elif k == P_I_ELEM:
            manquent = [f"{c.e.get('nom')} : {I.manque(c.e)}" for c in self.icartes if I.manque(c.e)]
            if manquent:
                self.etat.setText(_("A compléter : {l}", l=" · ".join(manquent)))
                return
            self._remplir_texte_intro()
            self.aller(P_I_TEXTE)
        elif k == P_I_TEXTE:
            self._lire_intro()
            self.aller(P_I_CREER)
            self.fabriquer_intro()
        elif k == P_I_CREER:
            self.poser_intro()

    def _lancer(self, travail, texte, fin):
        """Un calcul suivi (barre du bas, Réduire) ; `travail(tache)` hors de l'interface, `fin(resultat, erreur)` dedans."""
        t = Tache(travail, _("Assistant de création"))
        self.tache = t
        self.taches.append(t)
        suivre_en_fond(self, t, texte)
        self.etat.setText(texte + "…")
        t.progression.connect(lambda f, tx="": self.etat.setText(f"{texte} : {tx or ''} {int(f * 100)} %"), Qt.QueuedConnection)

        def fini(r, e):
            try:
                if e:
                    self.etat.setText(_("✕ {e}", e=texte_erreur(e)[:400]))
                fin(r, e)
                self._maj()
            except RuntimeError:
                pass
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()
        self._maj()


    # ------------------------------------------------------------------ analyse de l'idée (vidéo)
    def analyser(self):
        histoire = self.c_histoire.texte()
        if len(histoire) < 8:
            self.etat.setText(_("Racontez d'abord ce qui doit se passer."))
            return
        self.seq["histoire"] = histoire
        image = self.image if self._suite() else None
        niveau = self._niveau()
        raccord = self._raccord()
        if raccord:
            self.seq["raccord"] = {"image_debut": self.image, "image_fin": self.image_b,
                                   "clip_b": (self.clip_b or {}).get("id", "")}
        else:
            self.seq.pop("raccord", None)
        vue = self._image_cartes() if image else None
        longue = self.longueur.currentData() == "longue" and not raccord and A.moteur_long(self.params)
        if longue:                                          # 1.4.245 : le moteur le plus long ; rien n'est composé d'avance
            self.seq.update(longue=True, moteur=longue, essai_petit=True, pas_a_pas=False)
            self.seq.pop("continu", None)
        elif self.seq.pop("longue", None):
            self.seq.pop("essai_petit", None)
            self.seq.pop("pas_a_pas", None)
        self._montrer_moteur()
        dmax = Q.duree_max(self.seq, self.params, self.seq.get("moteur") or A.moteur_de_depart(self.params))

        def travail(_t):
            try:
                return A.analyser(self.params, histoire, vue, niveau, image_fin=self.image_b if raccord else None, longue=bool(longue),
                                  duree_max=dmax), None
            except Exception as e:      # noqa: BLE001 : sans IA, on découpe simplement et on le dit
                return A.analyse_simple(histoire), e

        def fin(r, e):
            if e or not r:
                return
            analyse, souci = r
            if not analyse["plans"]:
                self.etat.setText(_("✕ {e}", e=texte_erreur(souci)[:300]) if souci else _("Rien à découper : détaillez l'histoire."))
                return
            if self._cloud() and not souci:
                A.depenser(self.seq, _("Lecture de l'histoire"), A.PRIX_LECTURE)
            A.appliquer(self.seq, analyse, image, vue)
            self.seq["durees_vraies"] = True
            self._lue_avec = (bool(image), niveau, raccord) if not souci else None     # lecture ratée : « Suivant » réessaie
            self._remplir_cartes()
            self._remplir_plans()
            self.aller(P_QUI)
            if self.cartes:
                self._activer(self.cartes[0])
            self.etat.setText(_("⚠ L'assistant n'a pas pu lire votre idée ({e}). PhilCut l'a découpée sans IA, phrase par phrase : "
                                "ajoutez les personnes avec « + Une personne » ; à l'étape des plans, l'assistant vérifiera qui "
                                "est visible dans chaque plan. Ou « ‹ Précédent » pour réessayer, ou changer d'assistant.",
                                e=texte_erreur(souci)[:160]) if souci else
                              (analyse.get("remarques") or _("Vérifiez chaque carte, corrigez ce qui ne va pas, puis continuez.")))
        self._lancer(travail, _("L'assistant lit votre idée et regarde l'image") if image else _("L'assistant lit votre idée"), fin)

    def _gestes(self):
        """1.3.9 (Philippe, 26/11 23h31) : une création marquée « scènes » par une correction peut garder ses anciens plans
        geste par geste (3-4 s) : on propose aussi de la redécouper."""
        # 1.3.11 : toute création qui n'est pas encore en plans de montage (deux visages au plus, plans de coupe).
        # 1.4.3 (Philippe, 29/11) : une correction faite avec une version récente marquait « montage » des scènes anciennes
        # (10 à 15 s, sans « De face » ni plan de coupe) : on regarde aussi les plans eux-mêmes.
        # 1.4.165 (Philippe, 20/12 : « une question ancienne méthode, nouvelle méthode, c'est quoi ? cette découpe n'était
        # pas fausse ») : la question n'est posée qu'une fois par création, et jamais avec Muse (plans longs voulus)
        combo = getattr(self, "moteur", None)
        if self.seq.get("decoupe_gardee") or (self.seq.get("durees_vraies") and self.seq.get("montage")) or Q.moteur_muse(self.seq, getattr(self, "params", None),
                                                          (combo.currentData() if combo is not None else None) or None):
            return False
        if not self.seq.get("montage"):
            return True
        plans = self.seq.get("plans") or []
        if any(float(pl.get("duree") or 0) > 9 for pl in plans):
            return True
        return bool(plans) and not any(pl.get("coupe") or pl.get("visages") for pl in plans)

    def redecouper(self):
        """1.3.5 : une création découpée geste par geste est redécoupée en scènes ; personnages, fiches et lieux gardés."""
        self._remplir_cartes()
        self._remplir_plans()
        self.aller(P_PLANS)
        self.seq["brouillon_vu"] = False
        self._garder_persos = (copy.deepcopy(self.seq["personnages"]), copy.deepcopy(self.seq.get("lieux") or []))
        self.libre.setText(_("Redécoupe toute l'histoire en plans de montage selon les règles (chaque plan dure le temps réel de ses gestes, au plus deux visages de face, des plans de coupe sans visage), sans changer aucun personnage ni lieu "
                             "(mêmes noms, mêmes descriptions, mot pour mot). L'histoire : {h}", h=self.c_histoire.texte()))
        self.dire()

    # ------------------------------------------------------------------ écrire librement
    def dire(self):
        texte = self.libre.text().strip()
        if not texte or self._en_calcul():
            return
        k = self.pages.currentIndex()
        if k == P_IDEE:
            self.c_histoire.mettre((self.c_histoire.texte() + " " + texte).strip())
            self.libre.clear()
            return
        if self.genre == "musique":
            self._dire_musique(texte)
            return
        if self.genre == "intro":
            self._dire_intro(texte)
            return
        if k in (P_QUI, P_PLANS):
            self._lire()
        seq = copy.deepcopy(self.seq)
        niveau = self._niveau()
        image = self.image if self._suite() else None

        def fin(r, e):
            if e or not r:
                return
            self.seq, message = r
            gardes = getattr(self, "_garder_persos", None)
            self._garder_persos = None
            if gardes and {p["nom"].lower() for p in gardes[0]} == {p["nom"].lower() for p in self.seq["personnages"]}:
                # redécoupage : les personnages, leurs fiches payées et les lieux restent exactement ceux d'avant
                par_nom = {p["nom"].lower(): p for p in gardes[0]}
                self.seq["personnages"] = [par_nom[p["nom"].lower()] for p in self.seq["personnages"]]
                if gardes[1]:
                    self.seq["lieux"] = gardes[1]
            if self._cloud():
                A.depenser(self.seq, _("Correction en clair"), A.PRIX_LECTURE)
            self.libre.clear()
            self._remplir_cartes()
            self._remplir_plans()
            if k >= P_IMAGES:
                self.aller(P_PLANS)
            self._maj_prix()
            self.etat.setText("✓ " + (message or _("C'est modifié : vérifiez, puis continuez.")))
        self._lancer(lambda _t: A.modifier(self.params, seq, texte, niveau, image), _("L'assistant applique votre demande"), fin)

    # ------------------------------------------------------------------ 5. fiches et images
    def preparer(self):
        self._lire()
        if not self.seq["plans"]:
            self.etat.setText(_("Il faut au moins un plan."))
            return
        self._remplir_plans()
        self._verifier_format()
        moteur_video = self.moteur.currentData()
        self.seq["moteur"] = moteur_video
        self.seq["moteur_choisi"] = True
        correction = getattr(self, "_apres_preparation", None) is not None    # 0.9.98 : prix déjà accepté
        if A.images_par(self.seq, self.params) != "aucune" and sum(A.a_preparer(self.seq, self.params)) == 0:
            if correction:
                self._apres_preparation = None
                return self.fabriquer()
            self._remplir_images()                 # 0.9.86 : tout est déjà fait : rien à repayer
            self.aller(P_IMAGES)
            self.etat.setText(_("Les fiches et images sont déjà faites : rien n'a été refait."))
            return
        e = A.estimer(self.seq, moteur_video, self.params, self._niveau())
        if e["total"] > 0 and not correction and getattr(self, "_test_oui", None) is None and QMessageBox.question(
                self, _("Assistant de création"),
                _("Budget prévu pour cette création : {t} sur vos comptes ({i} d'images de préparation, {v} de vidéo, {l} de "
                  "relectures, {r} de réserve pour trois corrections d'images).\n\nD'abord les fiches et les images ({i}) : vous "
                  "les verrez avant que la vidéo parte. Un plan refait s'ajoute : le dépensé passe en rouge s'il dépasse le prévu. "
                  "Continuer ?", t=A.argent(e["total"]), i=A.argent(e["images"]), v=A.argent(e["videos"]), l=A.argent(e["lectures"]),
                  r=A.argent(e["reserve"]))) != QMessageBox.Yes:
            return
        if not correction:
            A.prevoir(self.seq, e["total"])
        if A.images_par(self.seq, self.params) == "aucune":     # pas d'images de contrôle : droit à la vidéo
            self._remplir_video()
            self.aller(P_VIDEO)
            self.fabriquer()
            return
        seq = copy.deepcopy(self.seq)

        def travail(t):
            # 0.9.96 : une image ratée en route (réseau, crédit) ne fait plus perdre celles déjà faites : on les garde
            avant = sum(A.a_preparer(seq, self.params))
            try:
                A.preparer(seq, self.params, t.avancer, t.arret_demande)
                erreur = None
            except InterruptedError:
                erreur = _("arrêté")
            except Exception as e:      # noqa: BLE001
                erreur = texte_erreur(e)
            return seq, max(0, avant - sum(A.a_preparer(seq, self.params))), erreur

        def fin(r, err):
            if not r:
                return
            self._reprendre_images(r[0])
            if r[1]:
                A.depenser(self.seq, _("Fiches et images"), A.PRIX_IMAGE * r[1])
            Q.enregistrer(self.seq)
            self._remplir_images()
            apres = getattr(self, "_apres_preparation", None)
            self._apres_preparation = None
            if apres is not None and not r[2]:          # 0.9.98 : correction : la fiche refaite, on refabrique tout de suite
                apres()
                return
            self.aller(P_IMAGES)
            if r[2]:
                self.etat.setText("✕ " + _("{n} fiche(s) ou image(s) faite(s) et gardée(s), puis : {e}. « ‹ Précédent » puis "
                                          "« Préparer les images » ne refait que ce qui manque.", n=r[1], e=r[2]))
            else:
                self.etat.setText(_("Regardez chaque image ; corrigez celles qui ne vont pas, puis lancez la vidéo."))
        self._lancer(travail, _("L'assistant prépare les fiches et les images"), fin)

    def _verifier_format(self):
        """1.4.6 (Philippe, 29/11 : rushes en paysage, images préparées en portrait car le projet était réglé en 9:16) : la
        forme des images suit les rushes, sur accord ; les images déjà faites dans l'autre forme sont refaites."""
        noms = {"16:9": _("paysage 16:9"), "9:16": _("portrait 9:16"), "1:1": _("carré 1:1")}
        if not self.seq.get("image_rush"):                              # 1.4.8 : un seul rush, sans raccord
            p0 = (self.seq.get("plans") or [{}])[0].get("image") or ""
            dossier = os.path.normcase(os.path.abspath(Q.dossier(self.seq)))
            if self._suite() and self.image and os.path.exists(self.image):
                self.seq["image_rush"] = self.image
            elif p0 and os.path.exists(p0) and (os.path.basename(p0) == "depart.png"
                                                 or not os.path.normcase(os.path.abspath(p0)).startswith(dossier)):
                self.seq["image_rush"] = p0                # reprise : le départ du plan 1, pris hors des images préparées
        rush, fmt = Q.format_des_rushes(self.seq), self.seq.get("format", "16:9")
        if rush and rush != fmt:
            oui = getattr(self, "_test_oui", None)
            if oui is None:
                oui = QMessageBox.question(
                    self, _("Assistant de création"),
                    _("Vos rushes sont en {r}, mais les images de cette création sont réglées en {f} (le format du projet). "
                      "Préparer les images en {r}, comme les rushes ?", r=noms.get(rush, rush), f=noms.get(fmt, fmt))) \
                    == QMessageBox.Yes
            if oui:
                self.seq["format"] = rush
        n = Q.retirer_hors_format(self.seq)
        if n:
            Q.enregistrer(self.seq)
            self.etat.setText(_("{n} image(s) dans l'autre forme : elles seront refaites en {f} (les anciennes restent dans le "
                                "dossier).", n=n, f=noms.get(self.seq["format"], self.seq["format"])))

    def _reprendre_images(self, autre):
        for a, b in zip(self.seq["personnages"], autre["personnages"]):
            if b.get("planche"):
                a["planche"] = b["planche"]
            for cle in ("planche_tenue", "de_cote"):              # 1.4.231 : les gros plans d'avant une fiche refaite restent de côté
                if b.get(cle) is not None:
                    a[cle] = b[cle]
            a["description"] = b.get("description", a.get("description"))
        for a, b in zip(self.seq["plans"], autre["plans"]):
            for cle in ("image", "image_fin", "sans_fin", "images_avant", "depart_de"):
                if cle in b:
                    a[cle] = b[cle]

    def _remplir_images(self, cible=None):
        """cible = (plan, "depart" / "arrivee") : l'image qu'on vient de refaire, montrée et entourée (0.9.86)."""
        self._maj_brouillon()
        self._vignettes_plans = {}
        w = QWidget()
        g = QGridLayout(w)
        ligne = 0
        g.addWidget(self._titre(_("Personnages et objets")), ligne, 0, 1, 3)
        ligne += 1
        for k, p in enumerate(self.seq["personnages"]):
            # 1.1.20 (Philippe, 23/11 : « il manque les fiches des deux femmes ») : une personne réelle sans planche (Gemini refuse
            # souvent de redessiner un vrai visage) garde sa découpe de la photo, qui part comme fiche : on la montre
            planche = p.get("planche") if p.get("planche") and os.path.exists(p["planche"]) else ""
            decoupe = p.get("decoupe") if p.get("decoupe") and os.path.exists(p["decoupe"]) else ""
            vg = Vignette(planche or decoupe, 170, _("Pas de fiche"))
            vg.clic.connect(lambda ch: agrandir(self, ch))
            g.addWidget(vg, ligne, 0)
            note = "" if planche else (_("Découpe de votre photo : elle sert de fiche (vrai visage).") if decoupe else "")
            lb = QLabel(f"<b>{p['nom']}</b><br>{p.get('description', '')}" + (f"<br><i>{note}</i>" if note else ""))
            lb.setWordWrap(True)
            g.addWidget(lb, ligne, 1)
            bl = QVBoxLayout()
            b = QPushButton(_("Corriger…"))
            b.clicked.connect(lambda _c=False, k=k: self.corriger_fiche(k))
            bl.addWidget(b)
            bg = QPushButton(_("☆ Garder"))
            bg.setToolTip(_("Ranger cette fiche dans « Ma bibliothèque de créations »"))
            bg.clicked.connect(lambda _c=False, k=k: self._garder_fiche(k))
            bl.addWidget(bg)
            bl.addStretch(1)
            g.addLayout(bl, ligne, 2)
            ligne += 1
        pas = PAP.actif(self.seq)
        self.b_brouillon.setVisible(not pas)             # le brouillon se fait plan par plan, avec un moteur économique
        if pas:                                          # 1.4.26 : une seule image avant la vidéo
            self.b_voir_brouillon.hide()
            self.b_dossier_brouillon.hide()
            g.addWidget(self._titre(_("Le départ du plan 1")), ligne, 0, 1, 3)
            ligne += 1
            g.addWidget(self._aide(_("Construction pas à pas : seule cette image est préparée avant la vidéo. Chaque plan "
                                     "suivant partira de la dernière image du plan d'avant, que vous choisirez après l'avoir "
                                     "regardé : rien n'est inventé à l'avance.") + " " + _(
                "Ce qu'on cherche : l'instant d'AVANT l'action du plan 1 (la personne pas encore arrivée, l'objet pas encore "
                "ouvert), dans le bon lieu, avec la bonne tenue. Sinon « Corriger le départ… » et décrivez ce début.")),
                        ligne, 0, 1, 3)
            ligne += 1
            for i, pl in enumerate(self.seq["plans"]):
                lb = QLabel(_("<b>Plan {i}</b> ({d} s) : {a}", i=i + 1, d=pl.get("duree"), a=pl.get("action", "")))
                lb.setWordWrap(True)
                if i > 0:
                    g.addWidget(lb, ligne, 0, 1, 3)
                    ligne += 1
                    continue
                vg = Vignette(Q.depart_prevu(self.seq, 0), 260, _("Pas d'image de départ"))
                vg.clic.connect(lambda ch: agrandir(self, ch))
                self._vignettes_plans[(0, "depart")] = vg
                if cible == (0, "depart"):
                    vg.setStyleSheet("border: 3px solid #f5a524; border-radius: 6px;")
                g.addWidget(vg, ligne, 0)
                env = pl.get("depart_envoye")
                if isinstance(env, list) and not self._image_du_rush(0):      # 1.4.28 : ce que Gemini a reçu pour cette image
                    lb.setText(lb.text() + "<br><span style='color:#9aa'>" + (
                        _("Envoyé à Gemini pour cette image : {l}.", l=", ".join(env)) if env else
                        _("Rien n'a été envoyé à Gemini pour cette image : ni fiche ni photo du lieu.")) + "</span>")
                    noms_lieux = {x["nom"] for x in self.seq.get("lieux") or []}
                    if not noms_lieux & set(env):            # 1.4.29 : sans photo du lieu, Gemini invente une autre pièce
                        lb.setText(lb.text() + "<br><span style='color:#f5a524'>" + _(
                            "Aucune photo du lieu n'a été envoyée : le décor de cette image est inventé. A « 2. Qui et quoi », "
                            "ajoutez le lieu depuis la bibliothèque ou avec une photo, puis « Corriger le départ… ».") + "</span>")
                g.addWidget(lb, ligne, 1)
                g.addLayout(self._boutons_depart(0), ligne, 2)
                ligne += 1
            g.setColumnStretch(1, 1)
            g.setRowStretch(ligne, 1)
            self.zone_images.setWidget(w)
            return
        g.addWidget(self._titre(_("Les images clefs")), ligne, 0, 1, 3)
        ligne += 1
        g.addWidget(self._aide(_("Chaque plan part de la vraie fin de la vidéo du plan d'avant : les gestes s'enchaînent sans image "
                                 "inventée. On n'impose une image de fin (image clef) que là où la scène doit être exactement "
                                 "respectée : un nouveau lieu, quelqu'un qui attend ou arrive, et la fin. Une image clef se crée "
                                 "avec vos fiches et les photos réelles du lieu, ou se prend dans un rush (ligne rouge).")), ligne, 0, 1, 3)
        ligne += 1
        n = len(self.seq["plans"])
        for i, pl in enumerate(self.seq["plans"]):
            lb = QLabel(_("<b>Plan {i}</b> ({d} s) : {a}", i=i + 1, d=pl.get("duree"), a=pl.get("action", "")))
            lb.setWordWrap(True)
            g.addWidget(lb, ligne, 0, 1, 3)
            ligne += 1
            # départ
            bloc = QVBoxLayout()
            depart = Q.depart_prevu(self.seq, i)
            enchaine = i > 0 and pl.get("enchainer", True) and not pl.get("image")
            vg = Vignette(depart, 200, _("Part de la fin de la vidéo du plan {k}", k=i) if enchaine else _("Pas d'image de départ"))
            vg.clic.connect(lambda ch: agrandir(self, ch))
            self._vignettes_plans[(i, "depart")] = vg
            if cible == (i, "depart"):
                vg.setStyleSheet("border: 3px solid #f5a524; border-radius: 6px;")
            bloc.addWidget(vg)
            if not enchaine:
                bloc.addLayout(self._boutons_depart(i))
            if i > 0 and self.seq.get("mode") == "scenes":         # 1.3.7 : le lien avec la scène d'avant, au choix
                ce = QCheckBox(_("Enchaîner sur la fin de la scène d'avant"))
                ce.setChecked(bool(pl.get("enchainer")))
                ce.setToolTip(_("Cochée : la scène part de la vraie dernière image de la scène d'avant (continuité exacte, mais un "
                                "défaut de la scène d'avant se retrouve ici). Décochée : elle part de sa propre image de départ, "
                                "composée avec les mêmes fiches, le même décor et la même lumière (un raccord comme au cinéma)."))
                ce.toggled.connect(lambda on, i=i: QTimer.singleShot(0, lambda: self._basculer_enchainement(i, on)))
                bloc.addWidget(ce)
                if pl.get("lien_pourquoi") and not pl.get("enchaine_main"):
                    bloc.addWidget(self._aide(_("Proposé par l'IA : {p}", p=pl["lien_pourquoi"])))
            g.addLayout(bloc, ligne, 0)
            # fin
            bloc = QVBoxLayout()
            if pl.get("fin_reelle"):
                vg = Vignette(pl.get("image_fin", ""), 200, "")
                bloc.addWidget(vg)
                bloc.addWidget(self._aide(_("Image réelle : le début du rush suivant. La vidéo y arrive exactement.")))
            else:
                case = QCheckBox(_("Image clef à la fin de ce plan"))
                case.setChecked(not pl.get("sans_fin"))
                case.setToolTip(_("Cochée : la vidéo doit arriver sur cette image (lieu, personnes, état de la scène). "
                                  "Décochée : le moteur enchaîne librement les gestes (souvent plus naturel)."))
                # 1.1.11 : après le signal (la page est refaite : refaire la case pendant son propre signal plantait PhilCut)
                case.toggled.connect(lambda on, i=i: QTimer.singleShot(0, lambda: self._basculer_clef(i, on)))
                bloc.addWidget(case)
                if pl.get("clef_pourquoi") and not pl.get("sans_fin"):
                    bloc.addWidget(self._aide(_("Pourquoi : {p}", p=pl["clef_pourquoi"])))
                if not pl.get("sans_fin"):
                    vg = Vignette(pl.get("image_fin", ""), 200, _("Image clef à créer"))
                    vg.clic.connect(lambda ch: agrandir(self, ch))
                    self._vignettes_plans[(i, "arrivee")] = vg
                    if cible == (i, "arrivee"):
                        vg.setStyleSheet("border: 3px solid #f5a524; border-radius: 6px;")
                        vg.setToolTip(_("L'image refaite"))
                    bloc.addWidget(vg)
                    hb = QHBoxLayout()
                    b = QPushButton(_("Créer…") if not pl.get("image_fin") else _("Corriger…"))
                    b.setToolTip(_("Avec vos fiches et les photos réelles du lieu ; dites ce qu'on doit voir et le cadrage"))
                    b.clicked.connect(lambda _c=False, i=i: self.corriger_image(i, "arrivee"))
                    hb.addWidget(b)
                    br = QPushButton(_("Image de la ligne rouge"))
                    br.setToolTip(_("Prend l'image affichée à la ligne rouge dans la timeline (un autre rush, une photo) comme "
                                    "image clef"))
                    br.clicked.connect(lambda _c=False, i=i: self.clef_ligne_rouge(i))
                    hb.addWidget(br)
                    bloc.addLayout(hb)
            g.addLayout(bloc, ligne, 1)
            ligne += 1
        g.setColumnStretch(1, 1)
        g.setRowStretch(ligne, 1)
        self.zone_images.setWidget(w)
        if cible in self._vignettes_plans:
            vg = self._vignettes_plans[cible]
            QTimer.singleShot(0, lambda: self.zone_images.ensureWidgetVisible(vg, 40, 120))

    def _image_du_rush(self, i):
        """L'image posée est-elle celle du rush ? 1.4.247 : avant, on le disait de toute image d'une création partie d'un rush, sans rien proposer."""
        ch = self.seq["plans"][i].get("image") or ""
        return i == 0 and bool(ch) and any(c and os.path.normcase(os.path.abspath(c)) == os.path.normcase(os.path.abspath(ch))
                                           for c in (self.seq.get("image_rush"), self.image if self._suite() else ""))

    def _boutons_depart(self, i):
        """Sous une image de départ : ce qu'elle est, la corriger, en composer une neuve, revenir à une autre déjà faite."""
        v, pl, rush = QVBoxLayout(), self.seq["plans"][i], self._image_du_rush(i)
        if rush:
            v.addWidget(self._aide(_("Image réelle : la fin du rush.")))
        if pl.get("depart_a_revoir") and pl["depart_a_revoir"] == pl.get("image"):
            lb = self._aide(_("⚠ Le texte du plan a changé depuis cette image : elle est gardée, vérifiez qu'elle convient encore."))
            lb.setStyleSheet("color:#f5a524")
            v.addWidget(lb)
        b = QPushButton(_("Corriger le départ…"))
        b.clicked.connect(lambda _c=False: self.corriger_image(i, "depart"))
        v.addWidget(b)
        if Q.depart_est_photo(self.seq, i):
            b = QPushButton(_("Composer un départ neuf…"))
            b.setToolTip(_("Une nouvelle image d'après le texte du plan, les fiches et le lieu (environ 0,04 $) ; celle-ci reste dans « Autres départs… »"))
            b.clicked.connect(lambda _c=False: self.corriger_image(i, "depart", neuf=True))
            v.addWidget(b)
        n = len(Q.departs_faits(self.seq, i))
        if n:
            b = QPushButton(_("Autres départs ({n})…", n=n))
            b.setToolTip(_("Les images de départ déjà faites pour ce plan : y revenir est gratuit"))
            b.clicked.connect(lambda _c=False: self.autres_departs(i))
            v.addWidget(b)
        v.addStretch(1)
        return v

    def autres_departs(self, i):
        """1.4.247 : revenir à une image de départ déjà faite, sans rien repayer."""
        d = QDialog(self)
        d.setWindowTitle(_("Plan {n} : les départs déjà faits", n=i + 1))
        v = QVBoxLayout(d)
        v.addWidget(self._aide(_("Cliquez l'image à remettre. Celle d'aujourd'hui reste dans cette liste.")))
        zone, w = QScrollArea(), QWidget()
        g = QGridLayout(w)
        for k, c in enumerate(Q.departs_faits(self.seq, i)):
            vg = Vignette(c, 260, "")
            vg.clic.connect(lambda _ch, c=c: (self.poser_depart(i, c), d.accept()))
            g.addWidget(vg, k // 2, k % 2)
        zone.setWidget(w)
        zone.setWidgetResizable(True)
        v.addWidget(zone, 1)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(d.reject)
        v.addWidget(b, 0, Qt.AlignRight)
        d.resize(600, 480)
        if hasattr(self, "_test_departs"):
            return self._test_departs(d)
        d.exec()

    def poser_depart(self, i, chemin):
        pl = self.seq["plans"][i]
        avant = pl.get("image")
        if avant and avant != chemin:
            pl["images_avant"] = [x for x in pl.get("images_avant") or [] if x != avant] + [avant]
        pl["image"] = chemin
        pl.pop("depart_a_revoir", None)
        PAP.ranger(pl)
        Q.enregistrer(self.seq)
        self._remplir_images((i, "depart"))
        self.etat.setText(_("✓ Départ remis. La vidéo de ce plan, s'il y en avait une, reste dans « Prise »."))

    def _basculer_enchainement(self, i, on):
        """1.3.7 : la scène i part de la fin de la scène d'avant (cochée) ou de sa propre image de départ."""
        pl = self.seq["plans"][i]
        pl["enchainer"], pl["enchaine_main"] = bool(on), True
        pl["fichier"], pl["images_ok"] = "", False
        if on:
            pl["image"] = ""
            self.etat.setText(_("La scène {n} partira de la fin de la scène {p}. Pour fixer exactement ce raccord, cochez « Image "
                                "clef à la fin de ce plan » sur la scène {p} : la même image finira l'une et commencera l'autre.",
                                n=i + 1, p=i))
        else:
            self.etat.setText(_("La scène {n} aura sa propre image de départ : « Préparer les images » la compose (environ "
                                "0,04 $).", n=i + 1))
        Q.enregistrer(self.seq)
        self._remplir_images((i, "depart"))

    def _basculer_clef(self, i, on):
        pl = self.seq["plans"][i]
        pl["clef"], pl["sans_fin"] = bool(on), not on
        pl["clef_main"] = bool(on)                   # 1.3.6 : choisie par vous : une correction ou un redécoupage la garde
        pl["fichier"], pl["images_ok"] = "", False
        if not on:
            pl["image_fin"] = ""
        if i + 1 < len(self.seq["plans"]):
            self.seq["plans"][i + 1]["fichier"] = ""
        self._remplir_images((i, "arrivee"))
        if on:
            self.etat.setText(_("Image clef du plan {n} : « Créer… » la dessine avec vos fiches (Gemini, environ 0,04 $), ou « Image "
                                "de la ligne rouge » prend une vraie image du montage (gratuit).", n=i + 1))

    def clef_ligne_rouge(self, i):
        """L'image affichée à la ligne rouge devient l'image clef du plan i (0.9.87 : des éléments du réel)."""
        p, t = self.ed.projet, self.ed.timeline.position
        c = p.plan_visible(t)
        m = p.media(c["media"]) if c else None
        if not (c and m and os.path.exists(m.get("chemin") or "")):
            self.etat.setText(_("Placez la ligne rouge sur une image d'un rush ou d'une photo, puis recommencez."))
            return
        if m.get("genre") == "image":
            chemin = m["chemin"]
        else:
            from . import images_plan
            src = float(c.get("src_debut") or 0.0) + (t - c["debut"]) * float(c.get("vitesse") or 1.0)
            r = images_plan.extraire(p, c, [src])
            chemin = r[0] if r else ""
        if not chemin:
            self.etat.setText(_("Image illisible à la ligne rouge."))
            return
        pl = self.seq["plans"][i]
        pl.update(image_fin=chemin, clef=True, sans_fin=False, fichier="", images_ok=False)
        if i + 1 < len(self.seq["plans"]):
            self.seq["plans"][i + 1]["fichier"] = ""
        self._remplir_images((i, "arrivee"))
        self.etat.setText(_("✓ Image clef prise à la ligne rouge (réelle, gratuite)."))

    def _texte_long(self, titre, question, defaut="", noms=False):
        """1.4.165 (Philippe, 20/12 : texte du plan sur une seule ligne, à faire défiler : « saut de ligne pour corriger, ce
        serait plus simple ») : un long texte à corriger, dans une grande case où il revient à la ligne. (texte, ok)."""
        from PySide6.QtWidgets import QPlainTextEdit, QDialogButtonBox as _BB
        d = QDialog(self)
        d.setWindowTitle(titre)
        v = QVBoxLayout(d)
        lab = QLabel(question)
        lab.setWordWrap(True)
        v.addWidget(lab)
        c = QPlainTextEdit()
        c.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        c.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        c.setPlainText(defaut)
        c.setTabChangesFocus(True)
        v.addWidget(c, 1)
        if noms:
            from .surbrillance import Suivi
            l_n = QLabel("")
            v.addWidget(l_n)
            d.suivi = Suivi(c, l_n, lambda _t: self._noms_des_cartes())
        bb = _BB(_BB.Ok | _BB.Cancel)
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        v.addWidget(bb)
        d.resize(760, 340)
        d._defilant = True                 # la case a déjà son défilement vertical
        ok = d.exec() == QDialog.Accepted
        return " ".join(c.toPlainText().split()) if ok else defaut, ok

    def _precision(self, titre, question, defaut=""):
        if getattr(self, "_test_precision", None) is not None:
            return self._test_precision or defaut, True
        d = QInputDialog(self)                       # 0.9.90 : question à la ligne (jamais plus large que l'écran)
        d.setWindowTitle(titre)
        d.setLabelText(question)
        d.setTextValue(defaut)
        for l in d.findChildren(QLabel):
            l.setWordWrap(True)
        d.resize(560, d.sizeHint().height())
        ok = d.exec() == QDialog.Accepted
        return d.textValue(), ok

    def _garder_fiche(self, k):
        p = self.seq["personnages"][k]
        e = self._element_de(p)
        e["accord"] = bool(p.get("accord"))
        e["images"] = list(p.get("images") or [])
        self.garder_carte(e, p.get("planche", ""))

    def corriger_fiche(self, k):
        """1.4.57 (Philippe, 06/12 : description écrite deux fois, « pour les personnages corriger on n'a pas ») : la description
        entière, modifiable ; « Reprendre de la bibliothèque » ; texte seul (gratuit) ou fiche refaite (environ 0,04 $)."""
        p = self.seq["personnages"][k]
        essai = getattr(self, "_test_corriger", None)
        if essai is not None:
            quoi, texte = essai
        else:
            quoi, texte = DialogueCorrigerPersonne(self, p, self.params).demander()
        if quoi == "biblio":
            if A.reprendre_de_bibliotheque(self.params, p):
                p.pop("brut", None)
                Q.enregistrer(self.seq)
                self._remplir_cartes()
                self._remplir_images() if self.pages.currentIndex() == P_IMAGES else None
                self.etat.setText(_("« {n} » repris de la bibliothèque : description, fiche et gros plans.", n=p["nom"]))
            else:
                self.etat.setText(_("« {n} » est déjà comme dans la bibliothèque.", n=p["nom"]))
            return
        if not quoi or not texte.strip():
            return
        if quoi == "texte":
            p["description"] = p["brut"] = texte.strip()
            Q.enregistrer(self.seq)
            self._remplir_cartes()
            self._remplir_images() if self.pages.currentIndex() == P_IMAGES else None
            self.etat.setText(_("Description de « {n} » changée (sa fiche reste la même).", n=p["nom"]))
            return
        seq = copy.deepcopy(self.seq)

        def travail(_t):
            q = seq["personnages"][k]
            q["description"] = texte.strip()            # 1.4.57 : remplacée, plus ajoutée au bout
            q["brut"] = q["description"]
            q["planche"] = ""
            Q.planche_personnage(seq, q, self.params)
            return seq

        def fin(r, e):
            if r:
                self._reprendre_images(r)
                self.seq["personnages"][k]["brut"] = self.seq["personnages"][k]["description"]
                A.depenser(self.seq, _("Fiche refaite"), A.PRIX_IMAGE)
                self._remplir_images()
                self._remplir_cartes()
                self.etat.setText(_("Fiche refaite. Si elle change beaucoup, corrigez aussi les images des plans où on le voit."))
        self._lancer(travail, _("Nouvelle fiche de « {n} »", n=p["nom"]), fin)

    def corriger_image(self, i, quoi, texte=None, neuf=False):
        photo = quoi == "depart" and Q.depart_est_photo(self.seq, i) and not neuf
        if texte is None:
            if photo:       # 1.4.163 : une vraie photo est retouchée, pas recomposée
                texte, ok = self._precision(_("Retoucher la photo de départ"), _(
                    "Votre photo reste telle quelle (cadrage, visages, lumière) ; seul ce que vous écrivez change. Exemple : "
                    "« l'hôtesse et le pilote Maxime debout au loin, près de l'avion ». Les fiches des personnes nommées sont "
                    "jointes. Environ 0,04 $ :"))
            else:
                texte, ok = self._precision(_("Corriger l'image"), _("Ce qui ne va pas, ou ce que vous voulez voir. Le cadrage compte : "
                                                                     "« plan large, on voit tout le véhicule », « plus près des mains », "
                                                                     "« elle n'est plus là ». Environ 0,04 $ :"))
            if not ok:
                return
        seq = copy.deepcopy(self.seq)

        def travail(_t):
            if photo and texte.strip():
                Q.retoucher_depart_photo(seq, i, self.params, texte.strip())
                return seq
            if quoi == "depart":
                p = seq["plans"][i]
                if p.get("image"):
                    p["images_avant"] = [x for x in p.get("images_avant") or [] if x != p["image"]] + [p["image"]]
                p["image"] = ""
            Q.preparer_images(seq, i, self.params, (quoi,), texte.strip(), force=True)
            return seq

        def fin(r, e):
            if r:
                self._reprendre_images(r)
                self.seq["plans"][i]["fichier"] = ""
                A.depenser(self.seq, _("Image refaite"), A.PRIX_IMAGE)
                self._remplir_images((i, quoi))
                self.etat.setText(_("Image refaite : regardez-la (entourée en orange)."))
                suivant = i + 1
                if quoi == "arrivee" and suivant < len(self.seq["plans"]) and self.seq["plans"][suivant].get("enchainer", True) \
                        and not self.seq["plans"][suivant].get("fin_reelle") \
                        and not self.seq["plans"][suivant].get("image"):
                    nxt = self.seq["plans"][suivant]       # 0.9.86 : cette arrivée est le départ du plan suivant
                    nxt["fichier"], nxt["images_ok"] = "", False
                    if nxt.get("image_fin") and (getattr(self, "_test_oui", None) is not None or QMessageBox.question(
                            self, _("Assistant de création"),
                            _("Cette image est aussi le départ du plan {n}. Refaire son arrivée pour qu'elle suive (environ "
                              "0,04 $) ?", n=suivant + 1)) == QMessageBox.Yes):
                        QTimer.singleShot(0, lambda: self.corriger_image(suivant, "arrivee", ""))
        self._lancer(travail, _("Nouvelle image du plan {i}", i=i + 1), fin)

    # ------------------------------------------------------------------ 6. vidéo
    def _texte_plan(self, i):
        pl = self.seq["plans"][i]
        if pl.get("fichier") and os.path.exists(pl["fichier"]):
            etat = A.texte_verdict(pl.get("verdict"))
            if PAP.actif(self.seq):
                etat = (_("✓ gardé") if pl.get("garde") else _("à regarder, puis à garder ou refaire")) + ("   " + etat if etat else "")
        elif pl.get("erreur"):
            etat = "✕ " + pl["erreur"]
        elif i in self.file or self._plan_en_cours == i or i in self._groupe_en_cours:
            etat = _("en fabrication…") if (self._plan_en_cours == i or i in self._groupe_en_cours) else _("en attente")
        else:
            etat = _("à fabriquer")
            from .images_fiche import depart_perime
            vieux = depart_perime(self.seq, i)
            if vieux:
                etat += "   ⚠ " + _("image de départ faite avant la nouvelle fiche de : {l}", l=", ".join(vieux))
        lien = ""
        if pl.get("groupe") and i + 1 < len(self.seq["plans"]) and self.seq["plans"][i + 1].get("groupe") == pl["groupe"]:
            lien = "  ⛓ " + _("d'un seul tenant avec le plan suivant")
        return _("Plan {i} ({d} s) : {a}", i=i + 1, d=pl.get("duree"), a=pl.get("action", "")) + "\n      " + etat + lien

    _plan_en_cours = -1
    _groupe_en_cours = []

    def _remplir_video(self):
        r = self.l_plans.currentRow()
        self.l_plans.blockSignals(True)
        self.l_plans.clear()
        for i in range(len(self.seq["plans"])):
            self.l_plans.addItem(QListWidgetItem(self._texte_plan(i)))
        self.l_plans.blockSignals(False)
        if 0 <= r < self.l_plans.count():
            self.l_plans.setCurrentRow(r)
        self._remplir_defauts()
        if hasattr(self, "b_tracer"):
            self._maj_tracer()

    # ------------------------------------------------------------------ 0.9.98 : le correcteur
    def _remplir_defauts(self):
        if not hasattr(self, "l_defauts"):
            return
        self.l_defauts.clear()
        # 1.4.29 (Philippe, 01/12 : remarques sur le plan 1 et le plan 2 pendant la fabrication du plan 1) : une remarque de
        # l'IA porte sur une vidéo ; quand le plan n'a plus de vidéo (à fabriquer, à refaire), elle n'a plus lieu d'être
        plans = self.seq.get("plans") or []
        self.seq["defauts"] = [d for d in self.seq.get("defauts") or [] if d.get("source") != "ia" or (
            0 <= d.get("plan", -1) < len(plans) and plans[d["plan"]].get("fichier") and os.path.exists(plans[d["plan"]]["fichier"])
            # 1.4.249 : « non vérifié » : la vidéo a été changée depuis la relecture, ces remarques parlaient de l'ancienne (les sauts sont mesurés, pas relus)
            and (plans[d["plan"]].get("verdict") is not None or str(d.get("id", "")).startswith("s")))]
        # 1.4.163 (Philippe, 19/12 : les vrais problèmes noyés dans la liste) : par plan, les remarques graves d'abord
        # (personnes, action), les sauts d'image ensuite ; les vôtres restent dans l'ordre où vous les avez écrites
        ordre = sorted(self.seq.get("defauts") or [], key=lambda d: (d.get("plan", 0), d.get("source") == "ia",
                                                                      int(d.get("gravite", 0)), d.get("t_seq", 0)))
        for d in ordre:
            m, sec = divmod(d.get("t_seq", 0), 60)
            qui = _("IA") if d.get("source") == "ia" else _("vous")
            it = QListWidgetItem(("✓ " if d.get("fait") else "• ") + _("Plan {p}, {t} ({q}) : {x}", p=d["plan"] + 1,
                                                                        t=f"{int(m)}:{int(sec):02d}", q=qui, x=d["texte"]))
            it.setData(Qt.UserRole, d["id"])
            self.l_defauts.addItem(it)
        if hasattr(self, "b_corriger"):
            self.b_corriger.setEnabled(self.l_defauts.count() > 0)
            grok = self._moteur_xai()
            self.b_corriger.setText(_("Retoucher le plan (Grok)…") if grok else _("Proposer une correction"))
            self.b_corriger.setToolTip(_("Grok retouche le plan du défaut choisi : vous écrivez ce qui doit se voir, le reste de la "
                                         "vidéo est gardé ; l'original reste dans les prises (avant / après)") if grok else
                                       _("Pour le défaut choisi : la cause probable, ce qui est refait et le prix ; rien n'est payé sans "
                                         "votre accord"))

    def _instant_apercu(self):
        """L'instant de la ligne rouge de l'aperçu, dans toute la séquence."""
        from . import correcteur as C
        i = self.l_plans.currentRow()
        if i < 0:
            return 0.0
        pos = 0.0
        try:
            pos = float(self.apercu.position() or 0)
        except Exception:      # noqa: BLE001
            pos = 0.0
        return C.debuts(self.seq)[i] + pos

    def ajouter_remarque(self):
        from . import correcteur as C
        texte = self.e_remarque.text().strip()
        if not texte or not self.seq.get("plans"):
            return
        d = C.remarque(self.seq, texte, self._instant_apercu())
        self.e_remarque.clear()
        Q.enregistrer(self.seq)
        self._remplir_defauts()
        self.l_defauts.setCurrentRow(self.l_defauts.count() - 1)
        self.etat.setText(_("Noté au plan {p}. « Proposer une correction » dit ce qu'il faut refaire et le prix.", p=d["plan"] + 1))
        self._proposer_de_retenir()

    def _proposer_de_retenir(self):
        """Deux remarques sur le même élément : l'écrire dans sa fiche pour que ça ne revienne plus."""
        from . import correcteur as C
        for element, textes in C.a_retenir(self.seq):
            self.seq.setdefault("retenus", []).append(element)
            ok = getattr(self, "_test_oui", None)
            if ok is None:
                ok = QMessageBox.question(self, _("Retenir dans la fiche"), _(
                    "Deux remarques sur « {e} » :\n· {l}\n\nL'écrire dans sa fiche (et dans votre bibliothèque si elle en vient) pour "
                    "que ça ne revienne plus ?", e=element, l="\n· ".join(textes[-3:]))) == QMessageBox.Yes
            if ok:
                self._retenir_dans_fiche(element, " ; ".join(textes[-3:]))

    def _retenir_dans_fiche(self, element, ajout):
        from . import bibliotheque_creations as B
        p = next((x for x in self.seq["personnages"] if x["nom"] == element), None)
        if p is None:
            return
        p["description"] = ((p.get("description") or "") + " " + ajout).strip()
        if p.get("biblio"):
            try:
                genre = "objet" if p.get("genre") == "objet" else "personnage"
                x = B.lire(self.params, genre, p["biblio"])
                if x:
                    B.garder(self.params, genre, x["nom"], ((x.get("description") or "") + " " + ajout).strip(), ident=p["biblio"])
            except Exception:      # noqa: BLE001 : la séquence a déjà la précision
                pass
        Q.enregistrer(self.seq)
        self.etat.setText(_("✓ Retenu dans la fiche de « {e} ».", e=element))

    def relire_plans(self, plans=None):
        from . import correcteur as C
        faits = [i for i, pl in enumerate(self.seq["plans"]) if pl.get("fichier") and os.path.exists(pl["fichier"])]
        plans = faits if plans is None else plans
        if not plans:
            return
        if getattr(self, "_test_oui", None) is None and QMessageBox.question(
                self, _("Relecture des plans"), _("Faire relire {n} plan(s) par l'IA (environ {p}) ?", n=len(plans),
                                                  p=A.argent(A.PRIX_LECTURE * len(plans)))) != QMessageBox.Yes:
            return
        seq, niveau = copy.deepcopy(self.seq), self._niveau()

        def travail(t):
            for k, i in enumerate(plans):
                t.avancer(k / len(plans), _("relecture du plan {i}", i=i + 1))
                C.relire(self.params, seq, i, niveau)
            return seq

        def fin(r, e):
            if e or not r:
                self.etat.setText("✕ " + (texte_erreur(e) if e else _("rien n'a été relu")))
                return
            self.seq["defauts"] = r.get("defauts") or []
            for i in plans:
                self.seq["plans"][i]["verdict"] = r["plans"][i].get("verdict")
            A.depenser(self.seq, _("Relecture"), A.PRIX_LECTURE * len(plans))
            Q.enregistrer(self.seq)
            self._remplir_video()
            n = sum(1 for d in self.seq["defauts"] if d["source"] == "ia" and not d.get("fait"))
            self.etat.setText(_("Relecture : {n} défaut(s) noté(s).", n=n) if n else _("Relecture : rien à signaler."))
        self._lancer(travail, _("Relecture des plans par l'IA"), fin)

    def _moteur_xai(self):
        """1.4.45 : le moteur vidéo de la création est-il Grok (xAI) ?"""
        from . import generateurs_video as GV
        m = self.seq.get("moteur") or (self.moteur.currentData() if hasattr(self, "moteur") else None)
        return (GV.modele(m, self.params) or {}).get("fournisseur") == "xai"

    def proposer_correction(self):
        from . import correcteur as C
        it = self.l_defauts.currentItem() or (self.l_defauts.item(0) if self.l_defauts.count() else None)
        if it is None:
            return
        d = next((x for x in self.seq.get("defauts") or [] if x["id"] == it.data(Qt.UserRole)), None)
        if d is None:
            return
        if self._moteur_xai():                           # 1.4.45 : avec Grok, on retouche le plan au lieu de le refaire
            return self.retoucher_plan(d)
        seq, niveau = copy.deepcopy(self.seq), self._niveau()

        def fin(p, e):
            if e or not p:
                self.etat.setText("✕ " + (texte_erreur(e) if e else _("pas de correction proposée")))
                return
            ok = getattr(self, "_test_oui", None)
            if ok is None:
                ok = QMessageBox.question(self, _("Correction proposée"), C.texte_proposition(p) + "\n\n" +
                                          _("La faire ? (rien n'est payé sans votre accord)")) == QMessageBox.Yes
            if not ok:
                return
            C.appliquer(self.seq, p)
            Q.enregistrer(self.seq)
            self._remplir_video()
            if Q.sans_planche(self.seq, range(len(self.seq["plans"]))) or any(
                    pl.get("clef") and not pl.get("image_fin") and not pl.get("sans_fin") for pl in self.seq["plans"]):
                self._apres_preparation = self.fabriquer            # la fiche ou l'image clef d'abord, puis la vidéo
                self.preparer()
            else:
                self.fabriquer()
        self._lancer(lambda t: C.proposer(self.params, seq, d, niveau), _("Le correcteur cherche la cause"), fin)

    def retoucher_plan(self, defaut=None):
        """1.4.45 (Philippe, 03/12 : la retouche de Grok « Precision edits ») : le plan est retouché, pas refait. On écrit ce qui
        doit se voir, par l'affirmative ; le reste est gardé tel quel. L'original reste dans les prises : avant / après."""
        from . import generateurs_video as GV, moteur
        if self._en_calcul():
            return
        i = int(defaut["plan"]) if defaut else self.l_plans.currentRow()
        if not (0 <= i < len(self.seq["plans"])):
            return
        pl = self.seq["plans"][i]
        src = pl.get("fichier")
        if not (src and os.path.exists(src)):
            self.etat.setText(_("Le plan {n} n'est pas fabriqué.", n=i + 1))
            return
        duree = float((moteur.sonder(src) or {}).get("duree") or 0)
        muse = PAP.par_muse(self.seq, self.params)              # 1.4.157 : Muse Video 2 retouche avec les fiches
        prix = GV.prix_muse_retouche(duree) if muse else GV.prix_retouche(duree)
        essai = getattr(self, "_test_retouche", None)
        if essai is not None:
            texte = essai
        else:
            dl = QDialog(self)
            dl.setWindowTitle(_("Retoucher le plan {n} (Muse Video 2)", n=i + 1) if muse else _("Retoucher le plan {n} (Grok)", n=i + 1))
            dl.resize(700, 380)
            v = QVBoxLayout(dl)
            if defaut:
                lb = QLabel(_("Défaut relevé : {t}", t=defaut["texte"]))
                lb.setWordWrap(True)
                lb.setStyleSheet("color:#ffcc4d")
                v.addWidget(lb)
            v.addWidget(aide(_("Ecrivez ce qui doit se voir, comme une description et par l'affirmative : « le fauteuil de bureau "
                               "est en cuir brun, dossier haut », plutôt que « ne le rends pas noir ». Le reste de la vidéo (visages, "
                               "gestes, rythme, cadrage, décor) est gardé. Au-delà de 8,5 s, le plan est retouché en morceaux.")))
            t = QPlainTextEdit()
            t.setPlaceholderText(_("Le fauteuil de bureau est en cuir brun, dossier haut, du début à la fin."))
            v.addWidget(t, 1)
            v.addWidget(QLabel(_("Plan de {d} s : environ {p} (votre clef fal.ai, 0,08 $ la seconde envoyée et rendue).",
                                 d=f"{duree:.1f}".replace(".", ","), p=A.argent(prix)) if muse else
                               _("Plan de {d} s : environ {p} (votre clef xAI, prix relevé : 0,05 $ la seconde).",
                                 d=f"{duree:.1f}".replace(".", ","), p=A.argent(prix))))
            h = QHBoxLayout()
            h.addStretch(1)
            ba = QPushButton(_("Annuler"))
            ba.clicked.connect(dl.reject)
            h.addWidget(ba)
            bo = QPushButton(_("Retoucher ({p})", p=A.argent(prix)))
            bo.setDefault(True)
            bo.clicked.connect(dl.accept)
            h.addWidget(bo)
            v.addLayout(h)
            if dl.exec() != QDialog.Accepted:
                return
            texte = t.toPlainText().strip()
        if not texte:
            return
        params, sortie = self.params, os.path.join(Q.dossier(self.seq), f"plan{i + 1:02d}_retouche_{int(time.time())}.mp4")

        refs = Q.references_du_plan(self.seq, pl) if muse else None

        def travail(tache):
            en = Q._anglais(texte, True)
            if muse:
                return GV.retoucher_muse(params, src, en, sortie, tache.avancer, tache.arret_demande, refs)
            return GV.retoucher_xai(params, src, en, sortie, tache.avancer, tache.arret_demande)

        def fin(r, _e):
            if not r:
                return
            p_ = self.seq["plans"][i]
            p_["prises"] = self._prises(p_)              # l'original reste : avant / après dans « Prise »
            p_["fichier"] = r
            p_.setdefault("retouches", []).append(texte)
            if defaut:
                defaut["retouche"] = True
            A.depenser(self.seq, _("Retouche du plan {n}", n=i + 1), prix)
            Q.enregistrer(self.seq)
            self._remplir_video()
            self.l_plans.setCurrentRow(i)
            self._voir_plan(i)
            self.etat.setText(_("Plan {n} retouché : regardez-le. L'original est dans « Prise » pour comparer ; gardez la "
                                "meilleure.", n=i + 1))
        self._lancer(travail, _("Retouche du plan {n} (Grok)", n=i + 1), fin)

    def prolonger_plan(self):
        """1.4.45 : le plan à venir est la suite de la vidéo du plan d'avant, imaginée par Grok (le geste continue)."""
        if self._en_calcul() or not PAP.actif(self.seq):
            return
        e = PAP.etape(self.seq)
        i = e["plan"]
        if e["quoi"] != "fabriquer" or i < 1:
            return
        prix = PAP.prix_prolonger(self.seq, i, self.params)
        ok = getattr(self, "_test_oui", None)
        if ok is None:
            if PAP.par_muse(self.seq, self.params):           # 1.4.157
                q = _("Le plan {n} sera la suite de la vidéo du plan {m}, imaginée par Muse Video 2 à partir de sa fin, avec les fiches "
                      "des personnes et la voix de celle qui parle : le geste continue, sans saut au raccord. Environ {p} (votre clef "
                      "fal.ai ; les secondes envoyées sont aussi comptées). Prolonger ?", n=i + 1, m=i, p=A.argent(prix))
            else:
                q = _("Le plan {n} sera la suite de la vidéo du plan {m}, imaginée par Grok à partir de sa fin : le geste continue, "
                      "sans saut au raccord. Ce modèle ne reçoit ni image de départ ni images jointes : les visages tiennent par la "
                      "vidéo d'avant. Environ {p} (votre clef xAI). Prolonger ?", n=i + 1, m=i, p=A.argent(prix))
            ok = QMessageBox.question(self, _("Prolonger le plan {n}", n=i), q) == QMessageBox.Yes
        if not ok:
            return
        seq, params = copy.deepcopy(self.seq), self.params

        def fin(r, _e):
            if not r:
                return
            self.seq["plans"][i] = r["plans"][i]
            A.depenser(self.seq, _("Plan {n} prolongé", n=i + 1), prix)
            Q.enregistrer(self.seq)
            self._remplir_video()
            self.l_plans.setCurrentRow(i)
            self._voir_plan(i)
            self._maj()
            self.etat.setText(_("Plan {n} : regardez la suite ; bon : « ✓ Garder ce plan… », sinon « Une autre prise… ».", n=i + 1))
        self._lancer(lambda t: (PAP.prolonger(seq, i, params, t.avancer, t.arret_demande), seq)[1],
                     _("Plan {n} : la suite du plan {m} (Grok)", n=i + 1, m=i), fin)

    def _prises(self, pl):
        """1.3.11 : les prises d'un plan qui existent encore, la prise posée comprise."""
        out = [f for f in pl.get("prises") or [] if f and os.path.exists(f)]
        if pl.get("fichier") and os.path.exists(pl["fichier"]) and pl["fichier"] not in out:
            out.append(pl["fichier"])
        return out

    def _plan_a_tracer(self):
        """Le plan choisi dans la liste, sinon celui à fabriquer."""
        plans = self.seq.get("plans") or []
        r = self.l_plans.currentRow()
        if 0 <= r < len(plans):
            return r
        i = PAP.etape(self.seq)["plan"] if PAP.actif(self.seq) else next((k for k, p in enumerate(plans) if not p.get("fichier")), 0)
        return i if 0 <= i < len(plans) else -1

    def _maj_tracer(self):
        """Proposé, jamais imposé : la raison à côté du bouton, seulement quand le plan est complexe."""
        i = self._plan_a_tracer()
        self.b_tracer.setEnabled(i >= 0 and not self._en_calcul())
        self.b_semi.setEnabled(i >= 0 and not self._en_calcul())
        if i < 0:
            self.l_tracer.setText("")
            return
        from . import trace_plan as TP
        pl = self.seq["plans"][i]
        raison = TP.complexe(pl.get("action"), Q.visibles(self.seq, pl))
        self.l_tracer.setText(_("Plan {n} : déplacements déjà tracés, à reprendre si besoin.", n=i + 1) if pl.get("trace") else
                              _("★ Plan {n} complexe ({r}) : tracez-le avant de payer.", n=i + 1, r=raison) if raison and not pl.get("garde") else "")

    def regler_deplacements(self, i=None):
        """Tracer → voir en gris (Blender) → l'IA vidéo suit : une prise de plus, l'ancienne est gardée."""
        from . import trace_plan as TP
        from .dialogues_trace_plan import DialogueTracePlan
        i = self._plan_a_tracer() if i is None else i
        if i < 0 or self._en_calcul():
            return
        self._suivre_bibliotheque(False)
        self.l_plans.setCurrentRow(i)
        gardes = PAP.garder_ceux_d_avant(self.seq, i) if PAP.actif(self.seq) else []      # tracer la suite d'un plan, c'est le garder
        if gardes:
            Q.enregistrer(self.seq)
            self._remplir_video()
            self.l_plans.setCurrentRow(i)
        depart = Q.depart_prevu(self.seq, i) or (self.image if i == 0 and self._suite() else "")
        if not depart or not os.path.exists(depart):
            self.etat.setText(_("Plan {n} : il faut d'abord son image de départ (étape « 4. Les images », ou garder le plan d'avant).", n=i + 1))
            return
        pl = self.seq["plans"][i]
        sujets, a_placer = TP.sujets_du_plan(self.seq, i, depart, self._image_cartes() or "")
        if not sujets:
            self.etat.setText(_("Plan {n} : aucune personne ni objet à déplacer. Mettez d'abord les personnes et objets dans « Qui » (étape 3).", n=i + 1))
            return
        from . import blender
        note = pl.get("action") or ""
        if not blender.trouver(self.params):
            note += "\n" + _("Blender sera téléchargé une fois depuis blender.org (environ {t} Mo).", t=blender.TAILLE_MO)
        d = DialogueTracePlan(self, _("Plan {n} : régler les déplacements", n=i + 1), depart, sujets, pl.get("duree") or Q.DUREE_PLAN,
                              pl.get("trace"), note)
        d.partir(pl.get("action"))
        if a_placer and not pl.get("trace"):
            d.deplacer_depart.setChecked(True)
            d.annoncer(_("Placez d'abord chacun sur l'image (tirez-le), puis décochez « Déplacer sa place de départ » pour tracer."))
        elif gardes:
            d.annoncer(_("Plan {n} gardé : ce plan part de sa dernière image.", n=gardes[-1] + 1))
        ok = self._test_trace(d) if hasattr(self, "_test_trace") else d.exec() == QDialog.Accepted
        pl["trace"] = d.trace
        Q.enregistrer(self.seq)
        self._maj_tracer()
        if ok:
            self._tracer_en_gris(i, d.trace, d.taille, depart)

    def semi_pro(self, i=None):
        """1.4.234 : mise en scène grise → essai rapide → final par le même modèle (dialogues_semi_pro.py)."""
        from .dialogues_semi_pro import DialogueSemiPro
        i = self._plan_a_tracer() if i is None else i
        if i < 0 or self._en_calcul():
            return None
        ancienne = getattr(self, "_semi", None)
        if ancienne is not None and ancienne.tache is not None:          # un essai en cours : on la montre, on n'en ouvre pas une autre
            reafficher(ancienne)
            return ancienne
        self._suivre_bibliotheque(False)
        self.l_plans.setCurrentRow(i)
        if PAP.actif(self.seq) and PAP.garder_ceux_d_avant(self.seq, i):          # comme « Régler les déplacements » : la suite part de leur fin
            Q.enregistrer(self.seq)
            self._remplir_video()
            self.l_plans.setCurrentRow(i)
        depart = Q.depart_prevu(self.seq, i) or (self.image if i == 0 and self._suite() else "")
        if not depart or not os.path.exists(depart):
            self.etat.setText(_("Plan {n} : il faut d'abord son image de départ (étape « 4. Les images », ou garder le plan d'avant).", n=i + 1))
            return None
        self._semi = DialogueSemiPro(self, i, depart)
        self._semi.show()                                  # 1.4.238 : sans bloquer PhilCut, pour suivre le calcul en bas
        return self._semi

    def _tracer_en_gris(self, i, trace, taille, depart):
        from . import trace_plan as TP
        params, dossier = self.params, Q.dossier(self.seq)

        def fin(b, _e):
            if not b:
                return
            from . import generateurs_video as GV
            from .dialogues_brouillon3d import DialogueBrouillon3D
            plan, images = TP.preparer(self.seq, i, trace, depart, taille, b.get("action_en", ""), b.get("tenues_en"), b.get("continuite_en", ""))
            m = GV.guide(b["modele_guide"])
            d = DialogueBrouillon3D(self, params, b, plan["en"], m, plan["duree"], dossier)
            d.b_sans.setText(_("‹ Revenir au tracé"))
            avis = [] if any(x["id"] == m["id"] for x in GV.guides(params)) else [
                _("Aucune clef pour « {m} » : le brouillon reste gratuit, mais le plan final demande une clef fal.ai.", m=m["nom"].split(" :")[0])]
            if (self.seq["plans"][i].get("dit") or {}).get("texte"):
                avis.append(_("Sa phrase (« Elle dit… ») part avec le gris si le modèle choisi est Muse ; avec un autre, « Faire parler » la posera ensuite.")
                            if TP.parle(self.seq, i) else _("Sa phrase ne part pas : les lèvres demandent un visage inventé, le vôtre, ou l'accord de la personne."))
            d.regler(plan, images, avis)
            d.montrer_images()
            ok = self._test_gris(d) if hasattr(self, "_test_gris") else d.exec() == QDialog.Accepted
            if not ok:
                if d.sans:
                    self.regler_deplacements(i)
                else:
                    self.etat.setText(_("Brouillon laissé de côté : le tracé est gardé, rien n'est payé."))
                return
            if not self._defaire_d_accord(i, _("Plan {n} d'après le tracé", n=i + 1)):
                return
            plan["en"] = d.description()
            plan["duree"] = float((d.brouillon.get("scene") or {}).get("duree") or plan["duree"])
            self._filmer_trace(i, plan, images, d.brouillon, GV.prix_guide(d.modele or m, plan["duree"]))
        action, seq = self.seq["plans"][i].get("action") or "", copy.deepcopy(self.seq)
        self._lancer(lambda t: dict(TP.brouillon(params, trace, taille, dossier, i, depart, t.avancer, lambda: t.arret, action),
                                    tenues_en=TP.tenues_ecrites(seq, i), continuite_en=Q.continuite_en(seq, pl=seq["plans"][i])),
                     _("Plan {n} : le tracé rendu en gris par Blender", n=i + 1), fin)

    def _filmer_trace(self, i, plan, images, b, prix):
        from . import motion_pro as MP
        params, dossier, format_ = self.params, Q.dossier(self.seq), self.seq.get("format", "16:9")
        seq, dits = copy.deepcopy(self.seq), []

        def travail(t):
            from . import trace_plan as TP
            m = MP.modele_guide(dict(params or {}, motion_pro_guide=b["modele_guide"]) if b.get("modele_guide") else params) or {}
            if m.get("muse") and b.get("finition") not in ("blender", "embellir"):
                t.avancer(0.01, _("La voix dit la phrase…"))
                dits.append(TP.faire_dire(plan, seq, i, params))
            r = MP.filmer_plan3d(params, plan, b, images, dossier, format_, t.avancer, lambda: t.arret)
            sortie = os.path.join(dossier, f"plan{i + 1:02d}_trace_{int(time.time())}.mp4")
            os.replace(r["chemin"], sortie)
            return sortie

        def fin(ch, _e):
            if ch:
                self._poser_prise_tracee(i, ch, plan["duree"], self.seq["plans"][i].get("trace"), prix,
                                         _("✓ Plan {n} fait d'après votre tracé : regardez-le. L'ancienne prise reste dans « Prise ».", n=i + 1), dits[0] if dits else None)
        self._lancer(travail, _("Plan {n} : l'IA vidéo suit votre tracé", n=i + 1), fin)

    def _poser_prise_tracee(self, i, ch, duree, trace, prix, message, dit=None):
        """Une vidéo faite d'après un tracé devient la prise du plan i ; les autres prises restent. prix : 0 si déjà compté."""
        pl = self.seq["plans"][i]
        prises = self._prises(pl)
        PAP.ranger(pl)
        pl["prises"] = [x for x in dict.fromkeys(prises + (pl.get("prises") or [])) if os.path.exists(x)]
        self.seq["defauts"] = [d for d in self.seq.get("defauts") or [] if not (d.get("plan") == i and d.get("source") == "ia")]
        if PAP.actif(self.seq):
            PAP.defaire_apres(self.seq, i)
        pl.update(fichier=ch, trace=trace, verdict=None, duree=int(round(duree)), suit_plan_avant=i > 0)
        if dit:                                          # elle parle : notre son est déjà dans la vidéo, il reste au montage
            pl.update(dit={k: v for k, v in dit.items() if k != "parole_wav"}, levres=ch, parole_wav=dit.get("parole_wav"), mime_muse=True)
        if prix:
            A.depenser(self.seq, _("Plan {i}", i=i + 1), prix)
        Q.enregistrer(self.seq)
        self._remplir_video()
        self.l_plans.setCurrentRow(i)
        self._voir_plan(i)
        self._maj()
        self.etat.setText(message)

    def _voir_plan(self, r):
        if hasattr(self, "b_tracer"):
            self._maj_tracer()
        if 0 <= r < len(self.seq["plans"]):
            pl = self.seq["plans"][r]
            f = pl.get("fichier")
            attente = self._comparaison_en_attente(r)
            if attente and os.path.exists(attente.get("comparaison") or ""):     # 1.4.163 : le choix n'est pas encore fait
                self.apercu.charger(attente["comparaison"], video=True)
                self.apercu.show()
            elif f and os.path.exists(f):
                self.apercu.charger(f, video=True)
                self.apercu.show()
                saut = float(pl.get("saut_debut") or 0)
                if PAP.actif(self.seq) and saut and not pl.get("garde"):      # 1.4.30 : le début qui saute est déjà écarté
                    import math
                    self.apercu.debut.setValue(min(math.ceil(saut * 10) / 10.0, max(0.0, self.apercu.duree - 0.6)))
            else:                                          # 1.4.228 (Philippe, 28/12 : « il remontre toujours la même vidéo ») : ce plan n'en a pas
                self.apercu.vider()
            if hasattr(self, "c_prise"):
                prises = self._prises(pl)
                self.c_prise.blockSignals(True)
                self.c_prise.clear()
                a_faire = not (f and os.path.exists(f))
                if a_faire and prises:                     # sa vidéo est rangée dans ses prises : elle se reprend, sans repayer
                    self.c_prise.addItem(_("Reprendre une prise déjà faite (gratuit)…"), None)
                for k, x in enumerate(prises):
                    self.c_prise.addItem(_("Prise {n}", n=k + 1), x)
                self.c_prise.setCurrentIndex(0 if a_faire else max(0, self.c_prise.findData(f)))
                self.c_prise.blockSignals(False)
                voir = len(prises) > 1 or (a_faire and bool(prises))
                self.c_prise.setVisible(voir)
                self.l_prise.setVisible(voir)
        self._maj()

    def _choisir_prise(self, k):
        r = self.l_plans.currentRow()
        f = self.c_prise.itemData(k)
        if not (0 <= r < len(self.seq["plans"])) or not f or not os.path.exists(f):
            return
        pl = self.seq["plans"][r]
        if PAP.actif(self.seq) and f != pl.get("fichier"):          # 1.4.26 : une autre prise change la fin du plan
            if not self._defaire_d_accord(r, _("Choisir une autre prise du plan {i}", i=r + 1)):
                self._voir_plan(r)
                return
            ent, pr = pl.get("entier"), self._prises(pl)
            if ent and os.path.exists(ent):              # la prise coupée laisse la place à la vidéo entière
                pr = [x for x in pr if x != pl.get("fichier")] + ([ent] if ent not in pr else [])
            pl["prises"] = pr
            pl.pop("entier", None)
            PAP.garder_ceux_d_avant(self.seq, r)          # 1.4.228 : la prise du plan 2 garde le plan 1, dont elle est la suite
            PAP.defaire_apres(self.seq, r)
            pl["suit_plan_avant"] = r > 0
        pl["prises"] = self._prises(pl)
        pl["fichier"], pl["verdict"] = f, None
        Q.enregistrer(self.seq)
        if PAP.actif(self.seq):
            self._remplir_video()
        self.apercu.charger(f, video=True)
        self.apercu.show()
        self._voir_plan(r)
        self.etat.setText(_("Plan {i} : prise {n} choisie ; c'est elle qui sera posée dans le film.", i=r + 1, n=self._prises(pl).index(f) + 1))

    # ------------------------------------------------------------------ 1.4.26 : construction pas à pas
    def _defaire_d_accord(self, i, titre, prix=None):
        """Changer le plan i défait les plans d'après (ils partaient de sa fin) : on le dit et on demande."""
        apres = [j + 1 for j in range(i + 1, len(self.seq["plans"]))
                 if self.seq["plans"][j].get("fichier") or self.seq["plans"][j].get("garde")]
        if prix is None and not apres:
            return True
        t = (_("Environ {p} ; la prise actuelle est gardée, vous choisirez ensuite la meilleure.", p=A.argent(prix)) + " ") \
            if prix is not None else ""
        if apres:
            t += _("Les plans {l} partaient de la fin de celui-ci : ils seront à refaire ensuite, dans l'ordre (leurs vidéos "
                   "restent dans leurs prises).", l=", ".join(map(str, apres))) + " "
        if getattr(self, "_test_oui", None) is not None:
            return bool(self._test_oui)
        return QMessageBox.question(self, titre, t + _("Continuer ?")) == QMessageBox.Yes

    def moteurs_a_comparer(self):
        """Muse Video 2 Référence et Grok Référence, si leurs clefs sont là (sinon Muse et le moteur de la création)."""
        from . import generateurs_video as GV, registre_ia as REG
        dispo = {m["id"] for m in GV.disponibles(self.params)}
        out = [x for x in (REG.modele("video_reference_muse", self.params), REG.modele("video_reference_grok", self.params))
               if x in dispo]
        actuel = self.seq.get("moteur") or self.moteur.currentData()
        if len(out) < 2 and actuel in dispo and actuel not in out:
            out.append(actuel)
        return out[:2]

    def comparer_moteurs(self, fabriquer=None):
        """1.4.157 : le plan choisi par deux moteurs, côte à côte, puis on garde le meilleur."""
        from . import generateurs_video as GV
        if self._en_calcul():
            return None
        i = self.l_plans.currentRow()
        if not (0 <= i < len(self.seq.get("plans") or [])):
            self.etat.setText(_("Choisissez d'abord un plan dans la liste."))
            return None
        moteurs = self.moteurs_a_comparer()
        if len(moteurs) < 2:
            self.etat.setText(_("Il faut deux moteurs : une clef fal.ai (Muse Video 2) et une clef xAI (Grok), dans Préférences › IA."))
            return None
        noms = " / ".join((GV.modele(m, self.params) or {}).get("nom", m) for m in moteurs)
        # 1.4.163 (Philippe, 19/12 : la prise Muse refaite alors qu'elle existait) : la prise déjà faite par l'un des deux
        # moteurs peut servir telle quelle ; seul l'autre est payé
        deja = self._prise_existante(i, moteurs)
        reutiliser = getattr(self, "_test_reutiliser", None)
        if deja and reutiliser is None:
            mv = next(iter(deja))
            autre = next(m for m in moteurs if m != mv)
            nom_deja = (GV.modele(mv, self.params) or {}).get("nom", mv).split(" : ")[0]
            mb = QMessageBox(self)
            mb.setWindowTitle(_("Comparer les moteurs"))
            mb.setText(_("Le plan {n} a déjà une prise faite par {m}. La reprendre telle quelle et ne fabriquer que l'autre "
                         "moteur (environ {p}), ou tout refaire (environ {t}) ?", n=i + 1, m=nom_deja,
                         p=A.argent(A.prix_plan(self.seq, i, autre, self.params)),
                         t=A.argent(sum(A.prix_plan(self.seq, i, m, self.params) for m in moteurs))))
            b_reprendre = mb.addButton(_("Reprendre la prise faite"), QMessageBox.AcceptRole)
            b_tout = mb.addButton(_("Tout refaire"), QMessageBox.AcceptRole)
            mb.addButton(_("Annuler"), QMessageBox.RejectRole)
            mb.exec()
            if mb.clickedButton() not in (b_reprendre, b_tout):
                return None
            reutiliser = mb.clickedButton() is b_reprendre
            ok = True
        else:
            ok = None
        deja = deja if (deja and reutiliser) else {}
        a_payer = [m for m in moteurs if m not in deja]
        prix = sum(A.prix_plan(self.seq, i, m, self.params) for m in a_payer)
        if ok is None:
            ok = getattr(self, "_test_oui", None)
        if ok is None:
            ok = QMessageBox.question(self, _("Comparer les moteurs"), _(
                "Le plan {n} sera fabriqué deux fois ({m}), puis montré côte à côte ; vous gardez le meilleur, l'autre reste dans "
                "« Prise ». Environ {p} au total. Continuer ?", n=i + 1, m=noms, p=A.argent(prix))) == QMessageBox.Yes
        if not ok:
            return None
        seq, params = copy.deepcopy(self.seq), self.params

        def fin(r, _e):
            if not r:
                return
            r["moteurs"] = list(moteurs)
            self.seq["plans"][i]["comparaison"] = r
            for m in a_payer:
                A.depenser(self.seq, _("Plan {n} comparé ({m})", n=i + 1, m=(GV.modele(m, self.params) or {}).get("nom", m)),
                           A.prix_plan(self.seq, i, m, self.params))
            Q.enregistrer(self.seq)
            self.apercu.charger(r["comparaison"], video=True)
            self.apercu.show()
            self._choisir_comparaison(i, moteurs)
        return self._lancer(lambda t: Q.comparer_moteurs(seq, i, params, moteurs, t.avancer, t.arret_demande, fabriquer,
                                                         deja=deja),
                            _("Comparaison des moteurs, plan {n}", n=i + 1), fin)

    def _prise_existante(self, i, moteurs):
        """{moteur: fichier} : la vidéo actuelle du plan, si elle a été faite par l'un des moteurs comparés."""
        pl = self.seq["plans"][i]
        f = pl.get("fichier")
        if not (f and os.path.exists(f)):
            return {}
        mv = pl.get("fait_par") or pl.get("moteur_garde") or self.seq.get("moteur")
        return {mv: f} if mv in moteurs else {}

    def _comparaison_en_attente(self, i=None):
        i = self.l_plans.currentRow() if i is None else i
        if not (0 <= i < len(self.seq.get("plans") or [])):
            return None
        c = self.seq["plans"][i].get("comparaison") or {}
        if c and not c.get("moteurs"):                    # comparaison faite avant 1.4.163 : l'ordre des fichiers
            c["moteurs"] = list((c.get("fichiers") or {}).keys())
        if c.get("choisi") or len(c.get("moteurs") or []) < 2 or not all(
                os.path.exists(x) for x in (c.get("fichiers") or {}).values()):
            return None
        return c

    def _maj_comparaison(self, calc=False):
        if not hasattr(self, "b_garder_gauche"):
            return
        from . import generateurs_video as GV
        c = None if calc else self._comparaison_en_attente()
        for k, b in enumerate((self.b_garder_gauche, self.b_garder_droite)):
            b.setVisible(bool(c))
            if c:
                nom = (GV.modele(c["moteurs"][k], self.params) or {}).get("nom", c["moteurs"][k]).split(" : ")[0].split(" (")[0]
                b.setText((_("Garder la gauche") if k == 0 else _("Garder la droite")) + f" ({nom})")

    def _garder_cote(self, k):
        i = self.l_plans.currentRow()
        c = self._comparaison_en_attente(i)
        if c:
            self._choisir_comparaison(i, c["moteurs"], k)

    def _choisir_comparaison(self, i, moteurs, choix=None):
        """1.4.163 : plus de fenêtre qui bloque l'aperçu ; la comparaison se lit, puis « Garder la gauche / la droite » sous
        l'aperçu (les boutons restent tant que rien n'est choisi, même après avoir fermé l'assistant)."""
        from . import generateurs_video as GV
        noms = [(GV.modele(m, self.params) or {}).get("nom", m).split(" : ")[0] for m in moteurs]
        if choix is None:
            choix = getattr(self, "_test_choix", None)
        if choix is None:
            self._maj_comparaison()
            self.etat.setText(_("Plan {n} : à gauche {a}, à droite {b}. Regardez la vidéo côte à côte ci-dessous, puis « Garder la "
                                "gauche » ou « Garder la droite ».", n=i + 1, a=noms[0], b=noms[1]))
            return
        f = Q.garder_comparaison(self.seq, i, moteurs[choix])
        Q.enregistrer(self.seq)
        self.apercu.charger(f, video=True)
        self._maj()
        self.etat.setText(_("✓ Plan {n} : version {m} gardée ; l'autre reste dans « Prise ».", n=i + 1, m=noms[choix]))

    def _refaire_pas(self, i):
        pl = self.seq["plans"][i]
        if not (pl.get("fichier") and os.path.exists(pl["fichier"])):
            self.etat.setText(_("Ce plan n'est pas encore fabriqué."))
            return
        moteur_video = self.seq.get("moteur") or self.moteur.currentData()
        suivants = any(p.get("fichier") or p.get("garde") for p in self.seq["plans"][i + 1:])
        if suivants and not self._defaire_d_accord(i, _("Une autre prise du plan {i}", i=i + 1),
                                                   A.prix_plan(self.seq, i, moteur_video, self.params)):
            return
        self.apercu.arreter()
        PAP.ranger(pl)
        PAP.defaire_apres(self.seq, i)
        Q.enregistrer(self.seq)
        # 1.4.56 (Philippe, 06/12 22h17, tarmac plan 3 : « Cadrage du départ, je ne l'ai pas ») : une autre prise ne part plus
        # aussitôt ; le plan revient « à fabriquer », avec Cadrage du départ, Instant clé, Images jointes, Consigne, puis
        # « Fabriquer » (prix demandé). L'ancienne prise reste dans « Prise ».
        self._remplir_video() if hasattr(self, "_remplir_video") else None
        self._maj()
        self.etat.setText(_("Plan {i} prêt pour une autre prise : réglez si besoin « Cadrage du départ… », « Images jointes… », "
                            "« Consigne… », puis « Fabriquer le plan {i} ». L'ancienne prise reste dans « Prise ».", i=i + 1))

    def garder_plan(self):
        if self._en_calcul() or not PAP.actif(self.seq):
            return
        plans = self.seq["plans"]
        e, r, n = PAP.etape(self.seq), self.l_plans.currentRow(), len(plans)
        if e["quoi"] == "regarder":
            i = e["plan"]
        elif e["quoi"] == "fabriquer" and e["plan"] > 0 and plans[e["plan"] - 1].get("garde") and not PAP.peut_fabriquer(self.seq, e["plan"])[0]:
            i = e["plan"] - 1                            # 1.4.249 : le plan à faire n'a pas d'image : on rechoisit la fin de celui d'avant
        elif 0 <= r < n - 1 and plans[r].get("garde") and not plans[r + 1].get("fichier"):
            i = r                                        # déjà gardé, plan suivant pas encore fait : on peut rechoisir sa fin
        else:
            self.etat.setText(_("Il n'y a pas de plan à garder pour l'instant."))
            return
        self.apercu.arreter()
        pl = plans[i]
        if i + 1 >= n:
            source = pl.get("entier") if pl.get("entier") and os.path.exists(pl["entier"]) else pl.get("fichier")
            debut = float(self.apercu.debut.value()) if getattr(self.apercu, "chemin", "") == source and not pl.get("garde") else 0.0
            PAP.garder(self.seq, i, None, getattr(self, "_test_debut", debut))
            Q.enregistrer(self.seq)
            self._remplir_video()
            self._maj()
            self.etat.setText(self.l_etape.text())
            return
        source = pl.get("entier") if pl.get("entier") and os.path.exists(pl["entier"]) else pl.get("fichier")
        try:
            cands = PAP.dernieres_images(source, Q.dossier(self.seq), f"plan{i + 1:02d}")
        except Exception as ex:                          # noqa: BLE001
            cands = []
            self.etat.setText("✕ " + texte_erreur(ex)[:300])
        if not cands:
            return
        essai = getattr(self, "_test_fin", None)
        if essai is not None:
            k, cadrage = essai
        else:
            d = DialogueFinDePlan(self, self.seq, i, cands, bool(self.params.get("clef_gemini")))
            if d.exec() != QDialog.Accepted:
                return
            k, cadrage = d.choix()
        seq = copy.deepcopy(self.seq)
        # 1.4.30 : le début réglé sous l'aperçu (« Garder de ») est dans le plan gardé ; avant, il n'était repris nulle part
        debut = 0.0
        if getattr(self.apercu, "chemin", "") == source and not pl.get("garde"):
            debut = float(self.apercu.debut.value())
        debut = getattr(self, "_test_debut", debut)

        def travail(_t):
            PAP.garder(seq, i, cands[k], debut)
            err = ""
            if cadrage:
                try:
                    PAP.recadrer(seq, i + 1, self.params, cadrage)
                except Exception as ex:                  # noqa: BLE001 : le plan reste gardé, il repart de l'image telle quelle
                    err = texte_erreur(ex)[:300]
            return seq, err

        def fin(res, _e):
            if not res:
                return
            autre, err = res
            self.seq["plans"][i], self.seq["plans"][i + 1] = autre["plans"][i], autre["plans"][i + 1]
            if cadrage and not err:
                A.depenser(self.seq, _("Image de départ recadrée"), A.PRIX_IMAGE)
            Q.enregistrer(self.seq)
            self._remplir_video()
            self.l_plans.setCurrentRow(i + 1)
            self._maj()
            self.etat.setText(("✕ " + _("Cadrage non refait ({e}) : le plan {s} repart de l'image telle quelle.", e=err, s=i + 2))
                              if err else
                              _("Plan {i} gardé. Regardez l'image de départ du plan {s} (cliquez-la pour l'agrandir), puis "
                                "« Fabriquer le plan {s} ».", i=i + 1, s=i + 2))
        self._lancer(travail, _("Plan {i} gardé : préparation du plan {s}", i=i + 1, s=i + 2), fin)

    def cadrage_depart(self):
        if self._en_calcul() or not PAP.actif(self.seq):
            return
        e = PAP.etape(self.seq)
        i = e["plan"]
        if e["quoi"] != "fabriquer" or i <= 0:
            return
        pl = self.seq["plans"][i]
        texte, ok = self._precision(_("Cadrage du départ du plan {i}", i=i + 1), _(
            "Comment ce plan est filmé au départ (de face, plan rapproché, vu de la porte…). Son image de départ est recomposée à "
            "partir de la dernière image du plan {p} : même décor, même tenue, même instant (Gemini, environ 0,04 $). Vide : il "
            "repart de cette image telle quelle (gratuit).", p=i), pl.get("cadrage_depart") or pl.get("camera") or "")
        if not ok:
            return
        texte = texte.strip()
        if not texte:
            PAP.meme_image(self.seq, i)
            Q.enregistrer(self.seq)
            self._maj()
            self.etat.setText(_("Le plan {i} repart de la dernière image du plan {p}, telle quelle.", i=i + 1, p=i))
            return
        if not self.params.get("clef_gemini"):
            self.etat.setText(_("Il faut une clef Gemini (Préférences › IA › Connecter une IA)."))
            return
        seq = copy.deepcopy(self.seq)

        def fin(res, _e):
            if not res:
                return
            self.seq["plans"][i] = res["plans"][i]
            A.depenser(self.seq, _("Image de départ recadrée"), A.PRIX_IMAGE)
            Q.enregistrer(self.seq)
            self._maj()
            self.etat.setText(_("Nouveau départ du plan {i} : regardez-le (cliquez-le pour l'agrandir). S'il ne va pas, "
                                "« Cadrage du départ… » le refait, ou videz le texte pour revenir à l'image telle quelle.", i=i + 1))
        self._lancer(lambda _t: (PAP.recadrer(seq, i, self.params, texte), seq)[1],
                     _("Nouveau cadrage du départ du plan {i}", i=i + 1), fin)

    def instant_cle(self):
        if self._en_calcul() or not PAP.actif(self.seq):
            return
        e = PAP.etape(self.seq)
        i = e["plan"]
        if e["quoi"] != "fabriquer":
            return
        pl = self.seq["plans"][i]
        duree = int(pl.get("duree") or Q.DUREE_PLAN)
        deja = pl.get("instants") or []
        if deja and getattr(self, "_test_precision", None) is None:
            r = QMessageBox.question(self, _("Instants clés du plan {i}", i=i + 1), _(
                "Ce plan a déjà {n} instant(s) clé(s) : {l}. Oui : en ajouter un. Non : les retirer tous.", n=len(deja),
                l=" ; ".join(f"{x['t']} s : {x.get('texte', '')[:50]}" for x in deja)),
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel)
            if r == QMessageBox.Cancel:
                return
            if r == QMessageBox.No:
                pl["instants"] = []
                Q.enregistrer(self.seq)
                self._maj()
                self.etat.setText(_("Instants clés du plan {i} retirés.", i=i + 1))
                return
        texte, ok = self._precision(_("Instant clé du plan {i}", i=i + 1), _(
            "Ce qu'on voit à ce moment précis (nommez les personnes comme sur leurs cartes). Exemple : « Maxime serre la main de "
            "la femme brune, tous deux souriants, de trois quarts ». L'image est composée d'après l'image de départ et les fiches "
            "(environ 0,04 $) ; vous la regardez avant de payer la vidéo."))
        if not ok or not texte.strip():
            return
        essai = getattr(self, "_test_instant", None)
        if essai is not None:
            t, ok = essai, True
        else:
            t, ok = QInputDialog.getDouble(self, _("Instant clé du plan {i}", i=i + 1), _(
                "A quel instant du plan (en secondes, entre 0 et {d}) ?", d=duree), round(duree * 0.6, 1), 0.4, duree - 0.4, 1)
        if not ok:
            return
        seq = copy.deepcopy(self.seq)

        def fin(res, _e):
            if not res:
                return
            self.seq["plans"][i] = res["plans"][i]
            A.depenser(self.seq, _("Instant clé composé"), A.PRIX_IMAGE)
            Q.enregistrer(self.seq)
            self._maj()
            img = max(self.seq["plans"][i]["instants"], key=lambda x: os.path.getmtime(x["image"]))["image"]
            self.etat.setText(_("Instant clé à {t} s composé. Regardez-le avant de fabriquer.", t=t))
            if getattr(self, "_test_instant", None) is None:
                agrandir(self, img)
        self._lancer(lambda _t: (PAP.instant_cle(seq, i, self.params, texte.strip(), t), seq)[1],
                     _("Composition de l'instant clé du plan {i}", i=i + 1), fin)

    def modifier_texte(self):
        if self._en_calcul():
            return
        plans = self.seq["plans"]
        r = self.l_plans.currentRow()
        i = r if 0 <= r < len(plans) else PAP.etape(self.seq)["plan"]
        pl = plans[i]
        essai = getattr(self, "_test_texte", None)
        if essai is not None:
            texte, ok = essai, True
        else:
            texte, ok = self._texte_long(_("Texte du plan {i}", i=i + 1), _("Ce qu'on voit dans ce plan, d'une traite :"),
                                         pl.get("action", ""), noms=True)
        texte = (texte or "").strip()
        if not ok or not texte or texte == pl.get("action"):
            return
        pl["action"] = texte
        pl.pop("etat_depart", None)                    # 1.4.57 : l'ancien état prévu ne vaut plus
        pl.pop("consigne", None)
        Q.enregistrer(self.seq)
        self._remplir_plans()
        self._remplir_video()
        self.l_plans.setCurrentRow(i)
        fait = pl.get("fichier") and os.path.exists(pl["fichier"])
        self.etat.setText(_("Texte du plan {i} changé. « Une autre prise… » le refait avec ce texte.", i=i + 1) if fait else
                          _("Texte du plan {i} changé.", i=i + 1))

    # ------------------------------------------------------------------ 1.4.34 : rien ne change sans qu'on le demande
    def _plan_vise(self):
        """Le plan sur lequel portent « Consigne… », « Images jointes… » : celui à fabriquer, sinon celui de la liste."""
        plans = self.seq["plans"]
        e, r = PAP.etape(self.seq), self.l_plans.currentRow()
        return e["plan"] if e["quoi"] == "fabriquer" else (r if 0 <= r < len(plans) else e["plan"])

    def feuille_continuite(self):
        """La feuille de continuité : écrite par l'IA d'après l'image validée, relue et corrigée par l'utilisateur."""
        if self._en_calcul():
            return
        plans = self.seq["plans"]
        depart = Q.depart_prevu(self.seq, 0) if plans else ""
        derniere = next((pl.get("fin_choisie") for pl in reversed(plans)
                         if pl.get("fin_choisie") and os.path.exists(pl["fin_choisie"])), "")
        essai = getattr(self, "_test_continuite", None)
        choisis = []
        r = self.l_plans.currentRow()
        rang = r if 0 <= r < len(plans) else 0
        depuis = getattr(self, "_test_depuis", False)

        def poser(texte):
            """Pour toute la création, ou à partir du plan choisi dans la liste."""
            if depuis and rang > 0:
                plans[rang]["continuite"] = texte
                return
            self.seq["continuite"] = {"texte": texte}
            if rang < len(plans):
                plans[rang].pop("continuite", None)
        if essai is not None:
            geste, texte = essai[0], essai[1]
        else:
            d = DialogueContinuite(self, Q.continuite(self.seq, plans[rang]) if plans else "", bool(depart), bool(derniere), self._niveau(),
                                   A.defauts_ouverts(self.seq), rang)
            if d.exec() != QDialog.Accepted:
                return
            geste, texte, depuis = d.geste, d.texte(), d.c_plan.isChecked()
            choisis = d.choisis
        if essai is not None:
            choisis = list(essai[2]) if len(essai) > 2 else []
        if geste == "garder":
            poser(texte.strip())
            if not texte.strip() and not (depuis and rang > 0):
                self.seq.pop("continuite", None)
            Q.enregistrer(self.seq)
            self._maj()
            self.etat.setText(_("Feuille de continuité gardée : elle part avec la consigne de chaque plan.") if texte.strip() else
                              _("Plus de feuille de continuité."))
            return
        image = depart if geste == "depart" else derniere
        if geste == "defauts":
            image = None
        elif not (image and os.path.exists(image)):
            self.etat.setText(_("Il faut d'abord une image validée (le départ du plan 1)."))
            return
        seq, params, niveau, avant = copy.deepcopy(self.seq), self.params, self._niveau(), texte.strip()

        def fin(r, _e):
            if not r:
                return
            if niveau != "locale":
                A.depenser(self.seq, _("Feuille de continuité"), A.PRIX_CONTINUITE)
            # ce que l'utilisateur avait écrit n'est pas perdu : les nouvelles lignes s'ajoutent aux siennes
            deja = {x.strip(" •-·").lower() for x in avant.splitlines()}
            neuves = [x for x in r.splitlines() if x.strip(" •-·").lower() not in deja]
            poser("\n".join(([avant] if avant else []) + neuves))
            if geste == "defauts":                       # ces défauts ne sont plus proposés : ils sont dans la feuille
                ids = {(c.get("id"), c.get("texte")) for c in choisis}
                for df in self.seq.get("defauts") or []:
                    if (df.get("id"), df.get("texte")) in ids:
                        df["en_continuite"] = True
            Q.enregistrer(self.seq)
            self._maj()
            self.etat.setText(_("Feuille de continuité écrite : relisez-la et corrigez-la."))
            if getattr(self, "_test_continuite", None) is None:
                QTimer.singleShot(0, self.feuille_continuite)
        if geste == "defauts":
            self._lancer(lambda _t: A.lignes_depuis_defauts(params, choisis, seq, niveau), _("Feuille de continuité"), fin)
            return
        self._lancer(lambda _t: A.feuille_de_continuite(params, image, seq, niveau), _("Feuille de continuité"), fin)

    def images_jointes(self):
        """« Ce que le moteur reçoit » : PhilCut propose, l'utilisateur coche, dans la limite du moteur."""
        if self._en_calcul():
            return
        from . import generateurs_video as GV
        i = self._plan_vise()
        pl = self.seq["plans"][i]
        moteur_video = self.seq.get("moteur") or self.moteur.currentData()
        mod = GV.modele(moteur_video, self.params) or {}
        avec_image = bool(pl.get("image") and os.path.exists(pl["image"])) or i > 0
        limite = Q.limite_references(mod, avec_image)
        if hasattr(self, "_test_refs"):
            choix = self._test_refs
        else:
            d = DialogueReferences(self, self.seq, i, mod, limite, avec_image)
            if d.exec() != QDialog.Accepted:
                return
            choix = d.choix()
        if choix is None:
            pl.pop("refs", None)
        else:
            ok, pourquoi = Q.references_dans_la_limite(self.seq, pl, limite, choix, avec_image)
            if not ok and limite["genre"] != "images":
                self.etat.setText("✕ " + pourquoi)
                return
            pl["refs"] = list(choix)
        Q.enregistrer(self.seq)
        n = sum(len(im) for _n, im in Q.references_du_plan(self.seq, pl, sans_objets=avec_image))
        self.etat.setText(_("Plan {i} : {n} image(s) jointe(s) à l'image de départ.", i=i + 1, n=n) if limite else
                          _("Ce moteur ne reçoit que l'image de départ."))

    def faire_entrer(self):
        if self._en_calcul() or not PAP.actif(self.seq):
            return
        e = PAP.etape(self.seq)
        i = e["plan"]
        if e["quoi"] != "fabriquer" or i <= 0:
            return
        pl = self.seq["plans"][i]
        noms = PAP.revenants(self.seq, i) or list(pl.get("entres") or [])
        if not noms:
            return
        if not self.params.get("clef_gemini"):
            self.etat.setText(_("Il faut une clef Gemini (Préférences › IA › Connecter une IA)."))
            return
        texte, ok = self._precision(_("Faire entrer {l} dans l'image de départ du plan {i}", l=", ".join(noms), i=i + 1), _(
            "{l} n'est pas dans la dernière image du plan {p}. Dites où et comment on le voit au début de ce plan (« il entre par "
            "la porte, à gauche », « elles sont au pied de la passerelle »). L'image du plan {p} est reprise telle quelle et "
            "seule cette entrée y est ajoutée, d'après la fiche et le gros plan (Gemini, environ 0,04 $). Vous validez l'image "
            "avant de fabriquer.", l=", ".join(noms), p=i), pl.get("entree_ou") or "")
        if not ok:
            return
        if pl.get("entres"):                             # on repart de l'image telle quelle, pas d'une entrée déjà faite
            PAP.meme_image(self.seq, i)
            pl = self.seq["plans"][i]
        seq = copy.deepcopy(self.seq)

        def fin(res, _e):
            if not res:
                return
            self.seq["plans"][i] = res["plans"][i]
            A.depenser(self.seq, _("Entrée dans l'image de départ"), A.PRIX_IMAGE)
            Q.enregistrer(self.seq)
            self._maj()
            self.etat.setText(_("{l} est dans l'image de départ du plan {i} : regardez-la (cliquez-la pour l'agrandir). Si elle "
                                "ne va pas, « Faire entrer… » la refait.", l=", ".join(noms), i=i + 1))
        self._lancer(lambda _t: (PAP.faire_entrer(seq, i, self.params, noms, texte.strip()), seq)[1],
                     _("Entrée de {l} dans l'image de départ", l=", ".join(noms)), fin)

    def _plan_parle(self):
        """Le plan de « Elle dit… » : celui choisi dans la liste, sinon celui à fabriquer."""
        r = self.l_plans.currentRow()
        return r if 0 <= r < len(self.seq.get("plans") or []) else self._plan_vise()

    def faire_parler(self):
        """1.4.37 : « elle dit : … » : noter la phrase et la voix, puis caler les lèvres sur le plan gardé."""
        if self._en_calcul() or not self.seq.get("plans"):
            return
        i = self._plan_parle()
        pl = self.seq["plans"][i]
        essai = getattr(self, "_test_parole", None)
        if essai is not None:
            geste, val = essai
        else:
            d = DialogueParole(self, self.seq, i, self.params)
            if d.exec() != QDialog.Accepted:
                return
            geste, val = d.geste, d.valeurs()
        if geste == "retirer":
            PAP.retirer_parole(self.seq, i)
            Q.enregistrer(self.seq)
            self._maj()
            self.etat.setText(_("Le plan {n} ne parle plus (sa phrase reste notée).", n=i + 1))
            return
        avant = (pl.get("dit") or {}).get("texte"), ((pl.get("dit") or {}).get("voix") or {}).get("chemin")
        PAP.noter_parole(self.seq, i, val["qui"], val["texte"], val["voix"], val.get("accord"))
        if val.get("duree") and val["duree"] != int(round(float(pl.get("duree") or 0))) and not (pl.get("fichier") and os.path.exists(pl["fichier"])):
            pl["duree"] = val["duree"]                   # 1.4.248 : réglée dans « Elle dit… » pour que la phrase tienne
        if pl.get("dit"):
            if val.get("dite"):
                pl["dit"]["dite"] = val["dite"]
            pl["dit"]["par_grok"] = val.get("ou") in ("grok", "grok_voix")
            pl["dit"]["voix_dessus"] = val.get("ou") == "grok_voix"
            if val.get("ou") != "grok_voix":
                pl["dit"].pop("voix_dessus_ok", None)
        if geste == "parler" and val.get("ou") == "grok_voix" and pl.get("fichier") and os.path.exists(pl["fichier"]) \
                and PAP.parole_de_grok(pl["fichier"]):
            # 1.4.46 : le plan est déjà fait par Grok avec sa voix : la vôtre est calée dessus (gratuit, sur ce poste)
            Q.enregistrer(self.seq)
            seq, params = copy.deepcopy(self.seq), self.params

            def fin_v(r, _e):
                if not r:
                    return
                self.seq["plans"][i] = r["plans"][i]
                Q.enregistrer(self.seq)
                self._maj()
                c = self.seq["plans"][i]["dit"].get("calage") or {}
                self.etat.setText(_("Plan {n} : votre voix est calée sur les lèvres de Grok (de {a} s à {b} s, vitesse x{v}) ; son de "
                                    "Grok coupé dans le film. « Poser dans le film » pour l'écouter.", n=i + 1,
                                    a=f"{c.get('debut', 0):.1f}", b=f"{c.get('fin', 0):.1f}", v=f"{c.get('tempo', 1):.2f}"))
            self._lancer(lambda _t: (PAP.caler_voix_sur_grok(seq, i, params), seq)[1],
                         _("Plan {n} : votre voix sur les lèvres de Grok", n=i + 1), fin_v)
            return
        if geste == "parler" and val.get("ou") in ("grok", "grok_voix"):   # 1.4.45 : la phrase part avec le plan
            Q.enregistrer(self.seq)
            self._maj()
            fait = bool(pl.get("fichier") and os.path.exists(pl["fichier"]))
            self.etat.setText(_("Plan {n} : Grok dira la phrase en le refaisant : « Une autre prise… ».", n=i + 1) if fait else
                              _("Plan {n} : Grok dira la phrase en le fabriquant.", n=i + 1))
            if val.get("ou") == "grok_voix":
                self.etat.setText(self.etat.text() + " " + _("Ensuite, « Elle dit… » › « Faire parler » cale votre voix dessus."))
            return
        if pl.get("levres") and avant != (val["texte"], (val["voix"] or {}).get("chemin")):
            PAP.retirer_parole(self.seq, i)              # la phrase ou la voix a changé : l'ancienne parole est retirée
        Q.enregistrer(self.seq)
        if geste != "parler" or not val["texte"]:
            self._maj()
            if val["texte"] and val.get("ou") == "moteur" and pl.get("fichier") and os.path.exists(pl["fichier"]):
                self.etat.setText(_("Plan {n} : phrase notée. « Une autre prise… » le refait avec cette voix.", n=i + 1))
                return
            self.etat.setText(_("Plan {n} : phrase notée.", n=i + 1) if val["texte"] else
                              _("Plan {n} : plus de phrase.", n=i + 1))
            return
        ou, seq, params = val.get("ou") or "local", copy.deepcopy(self.seq), self.params
        from . import levres as LV
        prix = LV.prix("latentsync", PAP.duree_plan(pl) or 5) if ou == "cloud" else 0.0

        def fin(res, _e):
            if not res:
                return
            self.seq["plans"][i] = res["plans"][i]
            self.seq["personnages"] = res["personnages"]
            if prix:
                A.depenser(self.seq, _("Lèvres calées sur la voix"), prix)
            Q.enregistrer(self.seq)
            self._remplir_video()
            self.l_plans.setCurrentRow(i)
            self._voir_plan(i)                           # on le regarde tout de suite, avec sa voix
            self._maj()
            self.etat.setText(_("Le plan {n} parle : regardez-le. Pas convaincant : « Elle dit… », autre voix ou autre phrase, "
                                "ou « Retirer la parole ».", n=i + 1))
        self._lancer(lambda t: (PAP.faire_parler(seq, i, params, ou, t.avancer, t.arret_demande), seq)[1],
                     _("Plan {n} : la voix et les lèvres", n=i + 1), fin)

    def detailler_consigne(self, i):
        """1.4.165 : l'IA écrit la consigne détaillée du plan i (seconde par seconde) ; elle revient dans la fenêtre de la
        consigne, à relire avant de la garder."""
        if self._en_calcul():
            return None
        if not self._cloud():
            self.etat.setText(_("Il faut une IA en ligne (Claude, Gemini…) comme assistant pour détailler la consigne."))
            return None
        seq, params, mv, niveau = copy.deepcopy(self.seq), self.params, self.moteur.currentData(), self._niveau()

        def fin(r, _e):
            if not r:
                return
            A.depenser(self.seq, _("Consigne détaillée du plan {n}", n=i + 1), A.PRIX_LECTURE)
            Q.enregistrer(self.seq)
            self.voir_consigne(propose=r, plan=i)
        return self._lancer(lambda _t: A.consigne_detaillee(params, seq, i, mv, niveau),
                            _("L'IA détaille la consigne du plan {n}", n=i + 1), fin)

    def voir_consigne(self, propose=None, plan=None, auto=None):
        if self._en_calcul():
            return
        plans = self.seq["plans"]
        e, r = PAP.etape(self.seq), self.l_plans.currentRow()
        i = e["plan"] if e["quoi"] == "fabriquer" else (r if 0 <= r < len(plans) else e["plan"])
        if plan is not None:
            i = plan
        essai = getattr(self, "_test_consigne", None)
        if essai is not None:
            texte = essai
        else:
            if auto is None and not getattr(self, "_test_directe", False):
                # 1.4.231 (Philippe, 30/12 : « la consigne est longue à venir, on croit que c'est figé ») : traduite hors de l'interface,
                # et l'état le dit ; la fenêtre s'ouvre quand elle est prête
                seq, params = copy.deepcopy(self.seq), self.params
                self._lancer(lambda _t: Q.consigne(seq, seq["plans"][i], params), _("La consigne du plan {n} se prépare et se traduit", n=i + 1),
                             lambda r, e: QTimer.singleShot(0, lambda: self.voir_consigne(propose, i, r)) if r else None)
                return
            d = DialogueConsigne(self, self.seq, i, self.params, propose, auto)
            if d.exec() != QDialog.Accepted:
                if d.detailler:
                    self.detailler_consigne(i)
                return
            texte = d.texte()
        if texte:
            plans[i]["consigne"] = texte
        else:
            plans[i].pop("consigne", None)
        Q.enregistrer(self.seq)
        self.etat.setText(_("Consigne du plan {i} corrigée : elle sera envoyée telle quelle.", i=i + 1) if texte else
                          _("Consigne du plan {i} : celle de PhilCut, rédigée d'après le plan.", i=i + 1))

    def tout_refaire_moteur(self):
        if self._en_calcul() or not PAP.actif(self.seq):
            return
        from . import generateurs_video as GV
        n = len(self.seq["plans"])
        choix = getattr(self, "_test_moteur", None)
        if choix is None:
            m = QMenu(self)
            for x in sorted(GV.disponibles(self.params), key=lambda x: x["nom"].lower()):
                total = sum(A.prix_plan(self.seq, j, x["id"], self.params) for j in range(n))
                a = m.addAction(_("{m} : environ {p} pour les {n} plans", m=x["nom"], p=A.argent(total), n=n))
                a.setData(x["id"])
            a = m.exec(self.b_qualite.mapToGlobal(self.b_qualite.rect().bottomLeft()))
            if a is None:
                return
            choix = a.data()
        mod = GV.modele(choix, self.params) or {}
        total = sum(A.prix_plan(self.seq, j, choix, self.params) for j in range(n))
        if getattr(self, "_test_oui", None) is None and QMessageBox.question(self, _("Tout refaire avec un autre moteur"), _(
                "Refaire les {n} plans avec « {m} » : environ {p} en tout, payé plan par plan, dans l'ordre et à votre rythme. Un "
                "plan refait n'a pas exactement la même dernière image : c'est pourquoi tout repart du plan 1, dont l'image de "
                "départ est gardée. Les vidéos actuelles restent dans les prises. Continuer ?",
                n=n, m=mod.get("nom", choix), p=A.argent(total))) != QMessageBox.Yes:
            return
        self.apercu.arreter()
        PAP.tout_refaire(self.seq, choix)
        k = self.moteur.findData(choix)
        if k >= 0:
            self.moteur.setCurrentIndex(k)
        self.seq["moteur"] = choix
        Q.enregistrer(self.seq)
        self._remplir_video()
        self.l_plans.setCurrentRow(0)
        self._maj()
        self.etat.setText(_("Tout repart du plan 1 avec « {m} » : « Fabriquer le plan 1 ».", m=mod.get("nom", choix)))

    def _comparer_fiches(self):
        """1.4.52 (Philippe, 05/12 23h10 : « avertir quand une description contredit sa fiche ») : avant de payer, l'IA compare
        la description et la fiche des personnes du plan (proposé une fois par création, prix affiché). True : la suite est
        prise en main ici (vérification en cours ou réponse attendue)."""
        e = PAP.etape(self.seq) if PAP.actif(self.seq) else {"plan": None}
        liste = A.fiches_a_verifier(self.seq, e.get("plan"))
        if not liste or self.seq.get("verifier_fiches") is False or not self._cloud():
            return False
        if "verifier_fiches" not in self.seq:
            essai = getattr(self, "_test_fiches", None)
            if essai is None and os.environ.get("PHILCUT_TESTS"):
                return False                            # tests : seuls ceux qui le demandent passent par ici
            oui = essai if essai is not None else QMessageBox.question(self, _("Fiches et descriptions"), _(
                "Avant de payer la vidéo, faire vérifier par l'IA que la description de chaque personne dit la même chose que sa "
                "fiche (cheveux, coiffure, couvre-chef, tenue) ? Quand ils se contredisent, le moteur suit souvent le texte "
                "(l'hôtesse brune devenue blonde). Environ {p} par personne, une seule fois tant que rien ne change.",
                p=A.argent(A.PRIX_LECTURE))) == QMessageBox.Yes
            self.seq["verifier_fiches"] = bool(oui)
            Q.enregistrer(self.seq)
            if not oui:
                return False
        params = self.params

        def travail(_t):
            return [(p["nom"], A.empreinte_fiche(p), A.verifier_fiche(params, p)) for p in liste]

        def fin(res, err):
            if err or res is None:
                self.etat.setText("✕ " + _("Vérification des fiches impossible : {e}", e=texte_erreur(err)[:200] if err else "?"))
                return
            faites = self.seq.setdefault("fiches_verifiees", {})
            a_voir = []
            for nom, emp, r in res:
                faites[nom] = emp
                A.depenser(self.seq, _("Fiche comparée : {n}", n=nom), A.PRIX_LECTURE)
                if r["contradictions"]:
                    a_voir.append((nom, r))
            Q.enregistrer(self.seq)
            if not a_voir:
                self.etat.setText(_("Fiches et descriptions disent la même chose."))
                self.fabriquer()
                return
            choix = getattr(self, "_test_choix_fiches", None)
            if choix is None:
                choix = DialogueFichesContredites(self, a_voir).demander()
            if choix == "corriger":
                for nom, r in a_voir:
                    p = next((x for x in self.seq["personnages"] if x["nom"] == nom), None)
                    if p is not None and r["description_corrigee"]:
                        p["description"] = r["description_corrigee"]
                        faites[nom] = A.empreinte_fiche(p)
                Q.enregistrer(self.seq)
                self._remplir_cartes()
                self.etat.setText(_("Descriptions corrigées d'après les fiches : relisez-les à l'étape « 2. Qui et quoi », puis "
                                    "fabriquez."))
            elif choix == "quand_meme":
                self.fabriquer()
        self._lancer(travail, _("Comparaison des fiches et des descriptions"), fin)
        return True

    def _duree_grok_ok(self):
        """1.4.55 (Philippe, 06/12 12h54 : « 8 s ok mais 12 s est tout à fait envisageable ») : rien à demander jusqu'à 12 s ;
        au-delà (Grok va jusqu'à 15 s), une ligne dans la barre, sans arrêter."""
        if PAP.actif(self.seq) and Q.moteur_grok(self.seq, self.params):
            i = PAP.etape(self.seq).get("plan", 0)
            if 0 <= i < len(self.seq["plans"]) and int(self.seq["plans"][i].get("duree") or 0) > 12:
                self.etat.setText(_("Plan de plus de 12 s : si les visages dérivent, coupez-le en deux."))
        return True

    def _entrees_ok(self):
        """1.4.55 (« prévois les cas pour avancer en automatique et simple ») : quand des personnes entrent dans le plan sans
        être sur son image de départ, PhilCut propose de les y placer d'abord (cadrage déjà écrit, environ 0,04 $) : on
        regarde l'image, puis on fabrique. True : on fabrique tout de suite."""
        if not PAP.actif(self.seq):
            return True
        e = PAP.etape(self.seq)
        i = e.get("plan", 0)
        if e.get("quoi") != "fabriquer" or i <= 0 or not 0 <= i < len(self.seq["plans"]):
            return True
        pl = self.seq["plans"][i]
        entrent = PAP.revenants(self.seq, i)
        if not entrent or pl.get("cadrage_depart") or pl.get("entrees_vues"):
            return True
        essai = getattr(self, "_test_entrees", None)
        if essai is None and os.environ.get("PHILCUT_TESTS"):
            return True
        pl["entrees_vues"] = True
        Q.enregistrer(self.seq)
        tous = ", ".join(Q.visibles(self.seq, pl))
        cadrage = _("{c} : {t}, tous visibles, de face ou de trois quarts",
                    c=(pl.get("camera") or "").rstrip(" ,.") or _("Plan moyen"), t=tous)
        if essai is None:
            r = QMessageBox.question(self, _("Personnes qui entrent"), _(
                "Au plan {i}, {n} entre(nt) dans l'image. Les placer d'abord sur l'image de départ, d'après leur fiche et leur "
                "gros plan (environ {p}) ? Vous regardez l'image, puis « Fabriquer ». Cadrage proposé : « {c} ».\n\nNon : "
                "fabriquer tout de suite, le moteur les fera entrer.", i=i + 1, n=", ".join(entrent), p=A.argent(A.PRIX_IMAGE),
                c=cadrage), QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel, QMessageBox.Yes)
            if r == QMessageBox.Cancel:
                pl.pop("entrees_vues", None)
                return False
            essai = r == QMessageBox.Yes
        if not essai:
            return True
        seq = copy.deepcopy(self.seq)

        def fin(res, _e):
            if not res:
                return
            self.seq["plans"][i] = res["plans"][i]
            A.depenser(self.seq, _("Image de départ recadrée"), A.PRIX_IMAGE)
            Q.enregistrer(self.seq)
            self._maj()
            self.etat.setText(_("Nouveau départ du plan {i} avec tout le monde : regardez-le (cliquez-le pour l'agrandir), puis "
                                "« Fabriquer le plan {i} ». S'il ne va pas : « Cadrage du départ… ».", i=i + 1))
        self._lancer(lambda _t: (PAP.recadrer(seq, i, self.params, cadrage), seq)[1],
                     _("Nouveau cadrage du départ du plan {i}", i=i + 1), fin)
        return False

    def _limite_personnes_ok(self):
        """1.4.51 (Philippe, 03/12 22h46 : « le moteur ne recevrait que 3 personnes or on en a 4 » : Kling O3 avait remplacé
        l'hôtesse par une des amies) : avant de payer, PhilCut dit quand le moteur ne peut pas recevoir tout le monde du plan,
        et propose d'en changer. True : on fabrique."""
        from . import generateurs_video as GV
        moteur_video = self.seq.get("moteur") or self.moteur.currentData()
        mod = GV.modele(moteur_video, self.params) or {}
        e = PAP.etape(self.seq) if PAP.actif(self.seq) else {"plan": 0}
        i = e.get("plan", 0)
        if not (0 <= i < len(self.seq["plans"])):
            return True
        pl = self.seq["plans"][i]
        avec_image = bool(pl.get("image") and os.path.exists(pl["image"])) or i > 0
        limite = Q.limite_references(mod, avec_image)
        if not limite or limite["genre"] != "elements":
            return True
        gens = [n for n in Q.visibles(self.seq, pl) if any(p["nom"].lower() == n.lower() and p.get("genre") != "objet"
                                                         for p in self.seq["personnages"])]
        if len(gens) <= limite["max"]:
            return True
        if getattr(self, "_test_limite", None) is not None:
            return self._test_limite
        r = QMessageBox.question(self, _("Trop de personnes pour ce moteur"), _(
            "Le plan {i} montre {n} personnes ({l}), mais « {m} » n'en reçoit que {x} avec une image de départ : les autres "
            "seront inventées ou remplacées par quelqu'un de l'image. Grok Imagine 1.5 Référence en reçoit jusqu'à 13. "
            "Fabriquer quand même ?", i=i + 1, n=len(gens), l=", ".join(gens), m=mod.get("nom", moteur_video), x=limite["max"]),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if r != QMessageBox.Yes:
            self.etat.setText(_("Changez de moteur à l'étape « 3. Les plans » (liste « Moteur vidéo »), ou retirez quelqu'un du "
                                "plan."))
            return False
        return True

    def controle_avant_paiement(self):
        """1.4.25 : les règles du banc d'essai vérifiées sur cette création avant de payer ; True = on peut fabriquer."""
        from . import controle as C
        rel = C.graves(self.seq)
        if not rel:
            return True
        if getattr(self, "_test_controle", None) is not None:
            return self._test_controle
        if getattr(self, "_test_oui", None) is not None or os.environ.get("PHILCUT_TESTS"):
            self.etat.setText(C.texte(rel[:3]))
            return True
        m = QMessageBox(self)
        m.setWindowTitle(_("Contrôle avant de payer"))
        m.setText(_("Avant de payer la vidéo, PhilCut a vérifié la création. A corriger :") + "\n\n" + C.texte(rel[:8]))
        b_corr = m.addButton(_("Corriger d'abord"), QMessageBox.AcceptRole)
        m.addButton(_("Fabriquer quand même"), QMessageBox.DestructiveRole)
        m.setDefaultButton(b_corr)
        m.exec()
        if m.clickedButton() is b_corr:
            self.etat.setText(_("A corriger avant de payer : ") + rel[0]["texte"] + " " + rel[0]["quoi"])
            return False
        return True

    def _plans_a_fabriquer(self):
        file = [i for i, pl in enumerate(self.seq["plans"]) if not (pl.get("fichier") and os.path.exists(pl["fichier"]))]
        if PAP.actif(self.seq):
            e = PAP.etape(self.seq)
            file = [e["plan"]] if e["quoi"] == "fabriquer" else []
        return file

    def _sans_depart_exact(self, i):
        """Le plan i sera fait par Muse avec des fiches : pas d'image de départ exacte à vérifier."""
        from . import generateurs_video as GV
        mv = self.moteur.currentData()
        if not mv or mv in ("locale", "flow"):
            return False
        mv = Q.moteur_du_plan(self.seq, self.seq["plans"][i], self.params, mv)
        m = GV.modele(mv, self.params) or {}
        return False            # 1.4.167 : la vérification du départ reste faite pour tous (comme en 1.4.163)

    def _departs_a_jour(self):
        """1.4.231 (Philippe, 30/12 : « il m'a gardé l'ancienne photo de départ ») : avant de payer un plan dont l'image de départ montre encore
        la fiche d'avant, on propose de la recomposer. True : on peut fabriquer."""
        from .images_fiche import depart_perime
        for i in self._plans_a_fabriquer():
            vieux = depart_perime(self.seq, i)
            cle = (i, self.seq["plans"][i].get("image"))
            if not vieux or cle in getattr(self, "_departs_acceptes", set()):
                continue
            choix = getattr(self, "_test_depart_vieux", None)
            if choix is None:
                if os.environ.get("PHILCUT_TESTS"):
                    return True
                m = QMessageBox(self)
                m.setWindowTitle(_("Image de départ"))
                m.setText(_("L'image de départ du plan {n} a été faite avant la nouvelle fiche de : {l}. Elle montre peut-être encore l'ancien "
                            "visage ou l'ancienne tenue. La recomposer coûte environ 0,04 $ ; vous la regardez avant de fabriquer.",
                            n=i + 1, l=", ".join(vieux)))
                b1 = m.addButton(_("La recomposer (0,04 $)"), QMessageBox.AcceptRole)
                b2 = m.addButton(_("La garder et fabriquer"), QMessageBox.DestructiveRole)
                m.addButton(_("Annuler"), QMessageBox.RejectRole)
                m.exec()
                choix = "refaire" if m.clickedButton() is b1 else "garder" if m.clickedButton() is b2 else "annuler"
            if choix == "garder":
                self._departs_acceptes = getattr(self, "_departs_acceptes", set()) | {cle}
                continue
            if choix == "refaire":
                self.corriger_image(i, "depart", "")
            return False
        return True

    def _depart_coherent(self):
        """1.4.71 (Philippe, 09/12 : plan Phimax : l'image de départ la montre au bureau, l'action la fait entrer) : avant de
        payer, l'IA regarde l'image de départ de chaque plan à fabriquer et son action ; si elles ne vont pas ensemble, on le
        dit (avec une action réécrite proposée) au lieu de payer un plan qui saute. True : on peut fabriquer."""
        if getattr(self, "_test_depart", None) is not None:
            return self._test_depart
        if os.environ.get("PHILCUT_TESTS") and not getattr(self, "_test_depart_ia", False):
            return True
        a_voir = []
        deja = getattr(self, "_departs_vus", set())
        for i in self._plans_a_fabriquer():
            pl = self.seq["plans"][i]
            img = pl.get("image") or Q.depart_prevu(self.seq, i)
            cle = (i, img or "", pl.get("action") or "")
            if img and os.path.exists(img) and (pl.get("action") or "").strip() and cle not in deja \
                    and not self._sans_depart_exact(i):
                a_voir.append((i, img, pl["action"], cle))
        if not a_voir or not self._cloud():
            return True
        params = self.params
        avec_fiche = {p["nom"].lower(): p["nom"] for p in self.seq.get("personnages") or []
                      if p.get("planche") and os.path.exists(p["planche"]) and p.get("genre") != "objet"}
        noms = {i: [avec_fiche[n.lower()] for n in Q.visibles(self.seq, self.seq["plans"][i]) if n.lower() in avec_fiche]
                for i, _img, _a, _c in a_voir}

        def travail(t):
            out = []
            for k, (i, img, action, cle) in enumerate(a_voir):
                t.avancer(k / max(1, len(a_voir)), _("Image de départ du plan {n}", n=i + 1))
                out.append((i, cle, Q.depart_et_action(params, img, action, noms.get(i))))
            return out

        def fin(r, e):
            self._departs_vus = getattr(self, "_departs_vus", set())
            if e or not r:
                for i, img, action, cle in a_voir:
                    self._departs_vus.add(cle)       # la vérification est un plus : on n'empêche pas de fabriquer
                return self.fabriquer()
            soucis = [(i, v) for i, cle, v in r if v and not v.get("ok")]
            for i, cle, v in r:
                self._departs_vus.add(cle)
                # 1.4.163 : ceux qui ne sont pas sur l'image de départ entreront dans le champ (la consigne le dit)
                if v is not None:
                    if v.get("absents"):
                        self.seq["plans"][i]["entrent"] = list(v["absents"])
                    else:
                        self.seq["plans"][i].pop("entrent", None)
            Q.enregistrer(self.seq)
            A.depenser(self.seq, _("Relecture"), A.PRIX_LECTURE * len(r))
            if soucis:
                m = QMessageBox(self)
                m.setWindowTitle(_("Image de départ et action"))
                lignes = []
                for i, v in soucis:
                    lignes.append(_("Plan {n} : {p}", n=i + 1, p=v.get("pourquoi", "")))
                    if v.get("action_proposee"):
                        lignes.append(_("Action qui partirait de cette image : « {a} »", a=v["action_proposee"]))
                m.setText(_("Le moteur partira exactement de l'image de départ. Ici, elle ne va pas avec l'action : la vidéo risque de "
                            "montrer l'image un instant puis de sauter.") + "\n\n" + "\n".join(lignes))
                b_prendre = m.addButton(_("Prendre l'action proposée"), QMessageBox.AcceptRole) if any(v.get("action_proposee") for _i, v in soucis) else None
                # 1.4.248 (Philippe, 01/01 : « on devrait avoir un recul de la caméra pour laisser réapparaître le bureau »)
                b_recul = m.addButton(_("La caméra recule d'abord"), QMessageBox.AcceptRole)
                b_corr = m.addButton(_("Corriger d'abord"), QMessageBox.RejectRole)
                m.addButton(_("Fabriquer quand même"), QMessageBox.DestructiveRole)
                m.setDefaultButton(b_corr)
                m.exec()
                if b_prendre is not None and m.clickedButton() is b_prendre:
                    for i, v in soucis:
                        if v.get("action_proposee"):
                            self.seq["plans"][i]["action"] = v["action_proposee"]
                            self.seq["plans"][i].pop("consigne", None)
                            self._departs_vus.add((i, self.seq["plans"][i].get("image") or Q.depart_prevu(self.seq, i) or "",
                                                   v["action_proposee"]))     # 1.4.163 : pas de nouvelle question en boucle
                    Q.enregistrer(self.seq)
                    self._remplir_video()
                    self.etat.setText(_("Action reprise : relisez-la, puis fabriquez."))
                    return
                if m.clickedButton() is b_recul:
                    for i, _v in soucis:
                        self._reculer(i)
                    Q.enregistrer(self.seq)
                    self._remplir_video()
                if m.clickedButton() is b_corr:
                    self.etat.setText(_("A corriger avant de payer : l'image de départ ou l'action du plan {n}.", n=soucis[0][0] + 1))
                    return
            self.fabriquer()
        self._lancer(travail, _("Vérification des images de départ (environ {p})", p=A.argent(A.PRIX_LECTURE * len(a_voir))), fin)
        return False

    def _reculer(self, i):
        """Le cadrage du plan i devient un recul : la caméra part de l'image de départ et découvre ce qui n'y est pas."""
        pl = self.seq["plans"][i]
        pl["camera"] = _("la caméra part de ce cadre et recule dès la première seconde, d'un mouvement continu, jusqu'au plan large où l'on voit toute la "
                         "pièce, le bureau et le fauteuil")
        pl.pop("consigne", None)

    def fabriquer(self):
        manquent = Q.personnes_sans_fiche(self.seq)
        if manquent and not getattr(self, "_test_sans_fiche", False):      # 1.4.51 : la page 5 s'atteint sans « Tout me convient »
            self.etat.setText(_("Ces personnes n'ont pas encore de fiche : {n}. « ‹ Précédent », puis « Tout me convient » à "
                                "l'étape des images les fait (environ 0,04 $ chacune).", n=", ".join(manquent)))
            return
        if not self._limite_personnes_ok():
            return
        if not self._duree_grok_ok():
            return
        if not self._entrees_ok():
            return
        if self._comparer_fiches():
            return
        if not self.controle_avant_paiement():
            return
        if not self._departs_a_jour():
            return
        if not self._depart_coherent():
            return
        self.file = [i for i, pl in enumerate(self.seq["plans"]) if not (pl.get("fichier") and os.path.exists(pl["fichier"]))]
        restent = len(self.file)
        if PAP.actif(self.seq):                          # 1.4.26 : un plan à la fois, après avoir gardé celui d'avant
            e = PAP.etape(self.seq)
            ok, pourquoi = PAP.peut_fabriquer(self.seq, e["plan"]) if e["quoi"] == "fabriquer" else (False, "")
            if not ok:
                self.file = []
                self._remplir_video()
                if 0 <= e["plan"] < self.l_plans.count():
                    self.l_plans.setCurrentRow(e["plan"])
                self._maj()
                self.etat.setText(pourquoi or self.l_etape.text())
                return
            self.file = [e["plan"]]
        if self.file and "relire" not in self.seq:
            # 0.9.98 : la relecture de chaque plan par l'IA est proposée (pas d'office), une fois par création
            n = restent
            self.seq["relire"] = getattr(self, "_test_relire", None) if getattr(self, "_test_relire", None) is not None else \
                False if not A.REALISATEUR_DEFAUT else QMessageBox.question(self, _("Relecture des plans"), _(
                    "Faire relire chaque plan fabriqué par l'IA ? Elle compare visages, objets, gestes et raccords aux fiches et "
                    "note chaque défaut avec son instant. Environ {p} pour {n} plan(s).", p=A.argent(A.PRIX_LECTURE * n), n=n)
                ) == QMessageBox.Yes
        for i in self.file:
            self.seq["plans"][i].pop("erreur", None)
        self._suivant_de_la_file()

    def _suivant_de_la_file(self):
        if not self.file:
            self._plan_en_cours = -1
            self._remplir_video()
            if PAP.actif(self.seq):                      # 1.4.26 : on s'arrête après chaque plan : à vous de regarder
                e = PAP.etape(self.seq)
                if 0 <= e["plan"] < self.l_plans.count():
                    self.l_plans.setCurrentRow(e["plan"])
                self._maj()
                self.etat.setText(self.l_etape.text())
                return
            rates = [i + 1 for i, pl in enumerate(self.seq["plans"]) if pl.get("verdict") and not pl["verdict"].get("ok")]
            texte = (_("Terminé. L'assistant conseille de revoir le(s) plan(s) {l} : cliquez-le, regardez, puis « Une autre "
                       "prise… » ou gardez-le.", l=", ".join(map(str, rates))) if rates else
                     _("Terminé : regardez les plans, puis « Poser dans le film »."))
            entrants = [i + 1 for i, pl in enumerate(self.seq["plans"]) if pl.get("entrent") and (i + 1) in rates]
            if entrants:            # 1.4.163 (Philippe, 19/12 : « si erreur de vidéo, alors proposer de refaire l'image »)
                texte += " " + _("Plan {l} : si les personnes qui entrent dans le champ sont ratées, mettez-les au loin sur l'image "
                                 "de départ : « ‹ Précédent », « Corriger le départ… » (environ 0,04 $).",
                                 l=", ".join(map(str, entrants)))
            self.etat.setText(texte)
            self._maj()
            return
        moteur_video, niveau = self.seq.get("moteur") or self.moteur.currentData(), self._niveau()
        # 0.9.90 : les plans d'un même moment (jusqu'à la prochaine image clef) se font d'un seul calcul, gestes enchaînés
        groupe = Q.groupe_continu(self.seq, self.file[0], self.file, moteur_video, self.params)
        self.file = [x for x in self.file if x not in groupe]
        i = groupe[0]
        self._plan_en_cours = i
        self._groupe_en_cours = groupe
        self._remplir_video()
        seq = copy.deepcopy(self.seq)

        sauts = {}                                       # 1.4.30 : plan → instant où son début saute

        def travail(t):
            pl = seq["plans"][i]
            if not pl.get("image"):
                depart = Q.depart_prevu(seq, i)
                if depart:
                    pl["image"] = depart                 # tout moteur part de l'image validée
            nom = _("plans {a} à {b}", a=i + 1, b=groupe[-1] + 1) if len(groupe) > 1 else _("plan {i}", i=i + 1)
            fichiers = Q.fabriquer_groupe(seq, groupe, self.params, moteur_video, lambda x, *_a: t.avancer(0.85 * x, nom), t.arret_demande)
            out = []
            for k, (j, f) in enumerate(zip(groupe, fichiers)):
                seq["plans"][j]["fichier"] = f
                t.avancer(0.86 + 0.13 * k / len(groupe), _("relecture du plan {i}", i=j + 1))
                verdict = None
                PAP.normaliser(f)                        # 1.4.71 : le lecteur de Windows voit bien la première image
                if PAP.actif(seq):                       # 1.4.30 : le moteur est-il bien parti de l'image de départ ?
                    sauts[j] = PAP.saut_au_debut(f)
                if seq.get("relire"):
                    try:
                        from . import correcteur as C
                        C.relire(self.params, seq, j, niveau)
                        verdict = seq["plans"][j].get("verdict")
                    except Exception:      # noqa: BLE001 : la relecture est un plus, jamais un blocage
                        verdict = None
                # 1.4.71 (Philippe, 09/12) : un saut brusque plus loin dans le plan (personne qui se téléporte, coupe)
                import uuid
                # 1.4.163 (Philippe, 19/12 : une ligne par saut, toutes les 0,17 s, « n'aide en rien ») : les sauts proches
                # forment un seul moment, et tous les moments tiennent sur une seule ligne
                moments = PAP.regrouper_sauts([x for x in PAP.sauts(f) if x > 1.0])
                if moments:
                    vf = lambda x: f"{x:.1f}".replace(".", ",")
                    quand = ", ".join(vf(a) if b - a < 0.3 else f"{vf(a)}–{vf(b)}" for a, b in moments[:5])
                    seq.setdefault("defauts", []).append({
                        "id": "s" + uuid.uuid4().hex[:9], "plan": j, "t": moments[0][0], "t_seq": moments[0][0],
                        "quoi": "continuite", "element": "", "gravite": 1,
                        "texte": _("L'image saute d'un coup vers {t} s (coupe, ou personne qui change de place). Regardez ce "
                                   "moment : coupez avant (« Fin ici ] » sous l'aperçu) ou « Une autre prise… ».", t=quand),
                        "source": "ia", "fait": False})
                out.append((j, f, verdict, seq["plans"][j].get("groupe", ""),
                            [d for d in seq.get("defauts") or [] if d["plan"] == j and d["source"] == "ia"]))
            return out

        def fin(r, e):
            self._plan_en_cours = -1
            self._groupe_en_cours = []
            if e or not r:
                self.seq["plans"][i]["erreur"] = texte_erreur(e)[:200] if e else _("rien n'a été fabriqué")
                self.file = []
                self._remplir_video()
                return
            for j, f, verdict, g, defauts in r:
                pl = self.seq["plans"][j]
                pl["fichier"], pl["verdict"] = f, verdict
                pl["fait_par"] = moteur_video             # 1.4.163 : pour reprendre cette prise dans une comparaison
                pl["saut_debut"] = sauts.get(j, 0.0)
                self.seq["defauts"] = [d for d in self.seq.get("defauts") or [] if not (d["plan"] == j and d["source"] == "ia")] \
                    + defauts
                if g:
                    pl["groupe"] = g
                else:
                    pl.pop("groupe", None)
                A.depenser(self.seq, _("Plan {i}", i=j + 1), A.prix_plan(self.seq, j, moteur_video, self.params))
                if verdict is not None and self._cloud():
                    A.depenser(self.seq, _("Relecture"), A.PRIX_LECTURE)
            Q.enregistrer(self.seq)
            self._remplir_video()
            self.l_plans.setCurrentRow(i)
            self._suivant_de_la_file()
        titre = _("Fabrication des plans {a} à {b} d'un seul tenant", a=i + 1, b=groupe[-1] + 1) if len(groupe) > 1 else \
            _("Fabrication du plan {i} sur {n}", i=i + 1, n=len(self.seq["plans"]))
        from . import generateurs_video as GV
        nom_moteur = (GV.modele(moteur_video, self.params) or {}).get("nom") or moteur_video
        titre += " (" + nom_moteur.split(" : ")[0] + ")"     # 1.4.47 : le moteur qui travaille, sous les yeux
        self._lancer(travail, titre, fin)

    def refaire_plan(self):
        i = self.l_plans.currentRow()
        if i < 0 or self._en_calcul():
            return
        if PAP.actif(self.seq):
            return self._refaire_pas(i)
        a_refaire = Q.plans_du_groupe_apres(self.seq, i)      # 0.9.90 : ceux du même calcul partent de sa fin
        prix = sum(A.prix_plan(self.seq, j, self.seq.get("moteur") or self.moteur.currentData(), self.params) for j in a_refaire)
        aussi = (" " + _("Les plans {l}, faits d'un seul tenant avec lui, sont refaits aussi (ils partent de sa fin).",
                         l=", ".join(str(j + 1) for j in a_refaire[1:]))) if len(a_refaire) > 1 else ""
        texte, ok = self._precision(_("Une autre prise du plan {i}", i=i + 1), _(
            "Environ {p} ; la prise actuelle est gardée. Ce qu'il faut changer dans l'image d'arrivée (facultatif ; vide = même images, nouvel essai) :",
            p=A.argent(prix)) + aussi)
        if not ok:
            return
        self.apercu.arreter()
        for j in a_refaire:
            self.seq["plans"][j]["prises"] = self._prises(self.seq["plans"][j])      # 1.3.11 : l'ancienne prise est gardée
            self.seq["plans"][j]["fichier"], self.seq["plans"][j]["verdict"] = "", None
            self.seq["plans"][j].pop("groupe", None)
        pl = self.seq["plans"][i]
        if texte.strip() and A.images_par(self.seq, self.params) != "aucune":
            seq = copy.deepcopy(self.seq)

            def fin(r, e):
                if r:
                    self._reprendre_images(r)
                    A.depenser(self.seq, _("Image refaite"), A.PRIX_IMAGE)
                    self.fabriquer()
            self._lancer(lambda _t: (Q.preparer_images(seq, i, self.params, ("arrivee",), texte.strip(), force=True), seq)[1],
                         _("Nouvelle image d'arrivée du plan {i}", i=i + 1), fin)
        else:
            self.fabriquer()

    # ================================================================== MUSIQUE (0.9.80)
    def analyser_musique(self):
        texte = self.c_histoire.texte()
        if len(texte) < 4:
            self.etat.setText(_("Dites d'abord quelle musique vous voulez."))
            return
        niveau = self._niveau()

        def travail(_t):
            try:
                return I.analyser_musique(self.params, texte, niveau), None
            except Exception as e:      # noqa: BLE001 : sans IA, des cartes pré-remplies par les mots
                return I.analyse_musique_simple(texte), e

        def fin(r, e):
            if e or not r:
                return
            etat, souci = r
            etat["idee"] = texte
            if self.musique and self.musique.get("budget"):
                etat["budget"] = self.musique["budget"]
            self.musique = etat
            if self._cloud() and not souci:
                A.depenser(self.musique, _("Lecture de l'idée"), A.PRIX_LECTURE)
            if self._cloud() and not A.budget(self.musique).get("prevu"):
                A.prevoir(self.musique, 8 * A.PRIX_LECTURE)      # quelques lectures (améliorations, paroles) ; la création est gratuite ici
            self.resultat, self.parties_faites = "", {}
            self._remplir_mcartes()
            self.aller(P_M_ELEM)
            self.etat.setText(_("L'IA n'a pas répondu ({e}) : les cartes sont pré-remplies d'après vos mots ; complétez-les.",
                                e=texte_erreur(souci)[:160]) if souci else
                              (etat.get("remarques") or _("Pour chaque carte, choisissez d'où elle vient, puis continuez.")))
        self._lancer(travail, _("L'assistant lit votre idée"), fin)

    def _dire_musique(self, texte):
        if self.pages.currentIndex() in (P_M_DEROULE, P_M_PAROLES):
            self._lire_musique()
        etat, niveau = copy.deepcopy(self.musique), self._niveau()

        def fin(r, e):
            if e or not r:
                return
            neuf, message = r
            for k in ("budget", "idee"):
                if self.musique.get(k):
                    neuf[k] = self.musique[k]
            self.musique = neuf
            if self._cloud():
                A.depenser(self.musique, _("Correction en clair"), A.PRIX_LECTURE)
            self.libre.clear()
            self.parties_faites = {}
            self._remplir_mcartes()
            self._remplir_deroule()
            self._remplir_paroles()
            if self.pages.currentIndex() == P_M_CREER:
                self.aller(P_M_DEROULE)
            self.etat.setText("✓ " + (message or _("C'est modifié : vérifiez, puis continuez.")))
        self._lancer(lambda _t: I.modifier_musique(self.params, etat, texte, niveau), _("L'assistant applique votre demande"), fin)

    # ------------------------------------------------------------------ 2. ce qu'il faut (cartes style, voix, paroles)
    def _page_m_elements(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(self._titre(_("Ce qu'il faut pour cette musique : vérifiez chaque carte")))
        v.addWidget(self._aide(_("Pour le style et la voix : un morceau à vous (votre groupe…), un morceau trouvé en ligne, une "
                                 "description, ou la liste de PhilCut. Un morceau donné peut servir de deux façons, expliquées sur la "
                                 "carte ; c'est vous qui choisissez. Tout reste sur ce poste.")))
        self.w_mcartes = QWidget()
        self.v_mcartes = QVBoxLayout(self.w_mcartes)
        v.addWidget(_defile(self.w_mcartes), 1)
        return w

    def _remplir_mcartes(self):
        vider(self.v_mcartes)
        self.mcartes = []
        titres = {"style": _("Style"), "voix": _("Voix"), "paroles": _("Paroles")}
        for k, e in enumerate(self.musique["elements"]):
            e.setdefault("genre", {"paroles": "theme"}.get(e["type"], e["type"]))
            c = CarteElement(e, I.sources(e["type"]), self._options_musique, I.manque, self.ameliorer, COULEURS[k], None, titres[e["type"]],
                             self.garder_carte if e["type"] in ("style", "voix") else None)
            c.change.connect(self._maj)
            self.mcartes.append(c)
            self.v_mcartes.addWidget(c)
        self.v_mcartes.addStretch(1)

    def _cartes_musique_completes(self):
        manquent = [f"{c.e.get('nom')} : {I.manque(c.e)}" for c in self.mcartes if I.manque(c.e)]
        if manquent:
            self.etat.setText(_("A compléter : {l}", l=" · ".join(manquent)))
        return not manquent

    def _options_musique(self, carte, source):
        e = carte.e
        t = e["type"]
        if source == "bibliotheque":
            return self._options_bibliotheque(carte)
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(24, 0, 0, 0)
        if t in ("style", "voix") and source in ("fichier", "en_ligne"):
            h = QHBoxLayout()
            b = QPushButton(_("Choisir le morceau…") if source == "fichier" else _("Chercher en ligne…"))
            b.clicked.connect(lambda: self._morceau(carte, source))
            h.addWidget(b)
            br = QPushButton(_("Récents"))
            br.setToolTip(_("Les morceaux déjà choisis ou trouvés (les 20 derniers)"))
            br.clicked.connect(lambda: self._morceau(carte, "recent"))
            h.addWidget(br)
            autre = self.musique["elements"][0] if t == "voix" else None
            if autre is not None and autre.get("chemin") and autre.get("chemin") != e.get("chemin"):
                b2 = QPushButton(_("Le même que pour le style"))
                b2.clicked.connect(lambda: self._fichier_choisi(carte, autre["chemin"], autre.get("nom_fichier"), passage=False))
                h.addWidget(b2)
            h.addWidget(QLabel(e.get("nom_fichier") or _("aucun")), 1)
            v.addLayout(h)
            if e.get("chemin"):
                g = QButtonGroup(w)
                for cle, lib, expl in I.USAGES[t]:
                    r = QRadioButton(lib)
                    r.setChecked(e.get("usage") == cle)
                    g.addButton(r)
                    v.addWidget(r)
                    lb = aide(expl)
                    lb.setContentsMargins(24, 0, 0, 0)
                    v.addWidget(lb)
                    r.toggled.connect(lambda on, cle=cle: on and self._usage(carte, cle))
                self._options_usage(carte, v)
        elif source == "liste" and t in ("style", "voix"):
            cb = QComboBox()
            if t == "style":
                from . import musique_ia as MI
                items = sorted(((s[1], s[0]) for s in MI.STYLES), key=lambda x: _alpha(x[0]))
            else:
                from . import musique_ia as MI
                items = sorted(((lib, k) for k, (lib, _en) in MI.voix_disponibles().items() if k != "auto"), key=lambda x: _alpha(x[0]))
            cb.addItem(_("Choisir…"), "")
            for lib, k in items:
                cb.addItem(lib, k)
            cb.setCurrentIndex(max(0, cb.findData(e.get("choix") or "")))
            cb.currentIndexChanged.connect(lambda _i: (e.update(choix=cb.currentData()), carte.maj()))
            v.addWidget(cb)
        if t == "voix" and source != "aucune":
            from . import bibliotheque_creations as B
            hr = QHBoxLayout()
            hr.addWidget(QLabel(_("C'est une voix de")))
            cr = QComboBox()
            cr.addItem(_("Au choix"), "")
            for k, lib in B.ROLES_VOIX:
                cr.addItem(lib, k)
            cr.setCurrentIndex(max(0, cr.findData(e.get("role") or "")))
            cr.currentIndexChanged.connect(lambda _i: e.update(role=cr.currentData()))
            hr.addWidget(cr)
            hr.addStretch(1)
            v.addLayout(hr)
            h = QHBoxLayout()
            h.addWidget(QLabel(_("A changer dans cette voix :")))
            rt = ChampAmeliorable(e.get("retouche", ""), "voix", 1, None, _("ex. : plus féminine et chaude, plus grave…"))
            rt.change.connect(lambda: e.update(retouche=rt.texte()))
            h.addWidget(rt, 1)
            v.addLayout(h)
        if t == "paroles" and source in ("j_ecris", "ia"):
            from . import paroles as PA
            h = QHBoxLayout()
            h.addWidget(QLabel(_("Langue")))
            cb = QComboBox()
            for k, lib in sorted(PA.LANGUES.items(), key=lambda x: _alpha(x[1])):
                cb.addItem(lib, k)
            cb.setCurrentIndex(max(0, cb.findData(e.get("langue") or "fr")))
            cb.currentIndexChanged.connect(lambda _i: e.update(langue=cb.currentData()))
            h.addWidget(cb)
            h.addStretch(1)
            v.addLayout(h)
            v.addWidget(self._aide(_("Le texte s'écrit à l'étape « Paroles » ; la description ci-dessus sert de thème.")))
        return w

    def _options_usage(self, carte, v):
        e, t, u = carte.e, carte.e["type"], carte.e.get("usage")
        if not u:
            return
        h = QHBoxLayout()
        if t == "style" and u == "reprendre":
            if not e.get("droits_ok"):
                b = QPushButton(_("Ce morceau est à moi, ou libre de droits…"))
                b.clicked.connect(lambda: self._declarer(carte))
                h.addWidget(b)
            else:
                h.addWidget(QLabel(_("✓ Déclaré à vous ou libre de droits")))
                h.addWidget(QLabel(_("Proche")))
                f = QDoubleSpinBox()
                f.setRange(0.1, 0.9)
                f.setSingleStep(0.1)
                f.setValue(float(e.get("force", 0.5)))
                f.setToolTip(_("Proche : le morceau reste reconnaissable ; libre : le moteur s'en éloigne"))
                f.valueChanged.connect(lambda x: e.update(force=x))
                h.addWidget(f)
                h.addWidget(QLabel(_("Libre")))
        if t == "style":
            b = QPushButton(_("Ecouter et décrire (sur ce poste, gratuit)") if not e.get("pret") else _("Réécouter"))
            b.clicked.connect(lambda: self._analyser_style(carte))
            h.addWidget(b)
        elif u == "decrire":
            b = QPushButton(_("Isoler et décrire la voix (sur ce poste)") if not e.get("pret") else _("Redécrire"))
            b.clicked.connect(lambda: self._voix(carte, "decrire"))
            h.addWidget(b)
        elif u == "timbre":
            acc = QCheckBox(_("La personne qui chante est d'accord (ou c'est moi)"))
            acc.setChecked(bool(e.get("accord")))
            acc.toggled.connect(lambda on: (e.update(accord=on), carte.maj()))
            h.addWidget(acc)
            b = QPushButton(_("Isoler la voix (sur ce poste)") if not e.get("voix_seule") else _("Isoler à nouveau"))
            b.clicked.connect(lambda: self._voix(carte, "timbre"))
            h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        if t == "style" and e.get("inspiration"):
            v.addWidget(self._aide(_("Entendu : {r}", r=e["inspiration"].get("resume", ""))))
        if t == "voix" and e.get("voix_decrite"):
            v.addWidget(self._aide(_("Voix décrite : {d}", d=e["voix_decrite"].get("fr", ""))))
        if t == "voix" and e.get("voix_seule"):
            v.addWidget(self._aide(_("Voix isolée : {f}", f=os.path.basename(e["voix_seule"]))))

    def _usage(self, carte, cle):
        carte.e["usage"] = cle
        carte.rafraichir()

    def _morceau(self, carte, source):
        from . import morceaux_recents as MR
        if source == "fichier":
            from .widgets import ouvrir_fichier
            ch = ouvrir_fichier(self, _("Morceau"), SONS, "musique", self.params)
            if ch:
                MR.noter(ch, "poste")
                self._fichier_choisi(carte, ch)
            return
        if source == "recent":
            m = QMenu(self)
            MR.menu(m, lambda ch: self._fichier_choisi(carte, ch))
            m.exec(QCursor.pos())
            return
        from .dialogues_musique_ia import DialogueMusiqueEnLigne
        DialogueMusiqueEnLigne(self, self.params, utiliser=lambda ch: (MR.noter(ch, "en_ligne"), self._fichier_choisi(carte, ch)),
                               libelle_utiliser=_("Utiliser ce morceau"),
                               aide=_("<b>Cherchez le morceau</b> : écoutez, téléchargez, puis « Utiliser ce morceau ». Il reviendra sur "
                                      "la carte, où vous choisirez ce que PhilCut en fait.")).exec()

    def _fichier_choisi(self, carte, ch, nom=None, passage=True):
        from . import musique_ia as MI
        from .dialogues_musique_ia import choisir_passage
        e = carte.e
        if passage:
            p = choisir_passage(self, ch, _("Passage à utiliser"),
                                _("Gardez tout le morceau, ou le passage qui compte (pour une voix : 15 à 40 s où elle chante bien)."))
            if not p:
                return
            try:
                ch2 = MI.extraire_passage(ch, *p)
            except RuntimeError as err:
                self.etat.setText("✕ " + texte_erreur(err))
                return
        else:
            ch2 = ch
        e.update(chemin=ch2, nom_fichier=nom or os.path.basename(ch), pret=False, inspiration=None, voix_decrite=None, voix_seule="",
                 droits_ok=MI.peut_partir_de(ch2))
        if e["type"] == "voix":
            e["usage"] = e.get("usage") if e.get("usage") in ("decrire", "timbre") else ""
        carte.rafraichir()

    def _declarer(self, carte):
        from . import musique_ia as MI
        from .musique_en_ligne import LEGAL_MUSIQUE
        ch = carte.e.get("chemin")
        if not ch:
            return
        d = QMessageBox(self)
        d.setWindowTitle(_("Morceau à vous ou libre de droits"))
        d.setTextFormat(Qt.RichText)
        d.setText(LEGAL_MUSIQUE + "<br><br>" + _("Ce morceau (l'œuvre <b>et</b> cet enregistrement) est-il à vous, ou libre de droits ?"))
        b_moi = d.addButton(_("C'est le mien"), QMessageBox.AcceptRole)
        b_libre = d.addButton(_("Libre de droits"), QMessageBox.AcceptRole)
        d.addButton(_("Non, m'en inspirer seulement"), QMessageBox.RejectRole)
        if getattr(self, "_test_oui", None) is not None:
            MI.declarer(ch, a_moi=True)
        else:
            d.exec()
            if d.clickedButton() is b_moi:
                MI.declarer(ch, a_moi=True)
            elif d.clickedButton() is b_libre:
                MI.declarer(ch, libre=True)
            else:
                carte.e["usage"] = "inspirer"
                carte.rafraichir()
                return
        carte.e["droits_ok"] = MI.peut_partir_de(ch)
        carte.rafraichir()

    def _analyser_style(self, carte):
        from . import musique_ia as MI
        e, params = carte.e, self.params

        def fin(r, err):
            if err or not r:
                return
            e["inspiration"], e["pret"] = r, True
            if not self.musique.get("tonalite") and r.get("tonalite"):
                self.musique["tonalite"] = r["tonalite"]
            carte.rafraichir()
            self.etat.setText(_("✓ Style entendu : {r}", r=r.get("resume", "")))
        self._lancer(lambda t: MI.analyser(e["chemin"], params, t.avancer, t.arret_demande), _("Ecoute du morceau sur ce poste"), fin)

    def _voix(self, carte, usage):
        from . import creatif
        from . import musique_ia as MI
        manque = creatif.separation_manquante(self.params)
        if manque:
            QMessageBox.information(self, _("Voix"), manque)
            return
        e, params = carte.e, self.params
        if usage == "timbre" and not e.get("accord"):
            self.etat.setText(_("Cochez d'abord l'accord de la personne qui chante (ou c'est vous)."))
            return
        from .creations import dossier
        sortie = os.path.join(dossier(), os.path.splitext(os.path.basename(e["chemin"]))[0][:50] + f"_voix_{int(time.time())}.wav")

        def travail(t):
            voix = creatif.extraire_voix(e["chemin"], sortie, params, lambda f, x="": t.avancer(0.8 * f, x), t.arret_demande)
            if usage == "timbre":
                MI.declarer(voix, voix_accord=True)
                return {"voix_seule": voix}
            r = MI.decrire_voix(voix, lambda f, x="": t.avancer(0.8 + 0.2 * f, x), t.arret_demande)
            from . import voix_familles as VF
            return {"voix_decrite": VF.avec_genre({k: r[k] for k in ("en", "fr") if k in r}, VF.GENRE_DU_ROLE.get(e.get("role") or "", ""))}

        def fin(r, err):
            if err or not r:
                return
            e.update(r)
            e["pret"] = True
            carte.rafraichir()
            self.etat.setText(_("✓ Voix prête."))
        self._lancer(travail, _("La voix est isolée sur ce poste"), fin)

    # ------------------------------------------------------------------ 3. le déroulé
    def _page_m_deroule(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(self._titre(_("Le déroulé : chaque partie à son tempo")))
        v.addWidget(self._aide(_("Chaque partie est fabriquée à son tempo, avec le même style, la même voix et la même tonalité, puis les "
                                 "parties sont enchaînées en fondu d'une mesure. Ecoutez les raccords : une partie se refait seule.")))
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Durée totale (s)")))
        self.m_duree = QDoubleSpinBox()
        self.m_duree.setRange(10, 600)
        self.m_duree.setDecimals(0)
        h.addWidget(self.m_duree)
        b = QPushButton(_("Recaler les parties"))
        b.setToolTip(_("Les durées des parties sont ramenées à la durée totale, proportions gardées"))
        b.clicked.connect(self._recaler)
        h.addWidget(b)
        h.addWidget(QLabel(_("Tonalité")))
        self.m_ton = QLineEdit()
        self.m_ton.setPlaceholderText(_("ex. E minor ; vide = au choix"))
        h.addWidget(self.m_ton)
        h.addStretch(1)
        v.addLayout(h)
        self.t_parties = QTableWidget(0, 6)
        self.t_parties.setHorizontalHeaderLabels([_("Partie"), _("Durée (s)"), _("Tempo"), _("Energie"), _("Chantée"), _("Ce qu'on entend")])
        self._table(self.t_parties, (0, 1, 2, 3, 4), 5)
        v.addWidget(self.t_parties, 1)
        h = QHBoxLayout()
        for lib, fn in ((_("Ajouter une partie"), self._ajouter_partie), (_("Retirer"), lambda: self._retirer(self.t_parties)),
                        (_("✨ Améliorer la partie choisie"), self._ameliorer_partie)):
            b = QPushButton(lib)
            b.clicked.connect(fn)
            h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        return w

    def _remplir_deroule(self):
        m = self.musique
        self.m_duree.setValue(float(m["duree"]))
        self.m_ton.setText(m.get("tonalite") or "")
        t = self.t_parties
        t.blockSignals(True)
        t.setRowCount(0)
        for p in m["parties"]:
            self._ligne_partie(p)
        t.blockSignals(False)
        t.resizeRowsToContents()

    def _ligne_partie(self, p):
        t = self.t_parties
        r = t.rowCount()
        t.insertRow(r)
        t.setItem(r, 0, QTableWidgetItem(p.get("nom", "")))
        t.setItem(r, 1, QTableWidgetItem(str(int(p.get("duree") or 20))))
        t.setItem(r, 2, QTableWidgetItem(str(int(p.get("tempo") or 100))))
        cb = QComboBox()
        for k, lib in ENERGIES:
            cb.addItem(lib, k)
        cb.setCurrentIndex(max(0, cb.findData(p.get("energie") or "moyenne")))
        t.setCellWidget(r, 3, cb)
        it = QTableWidgetItem("")
        it.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
        it.setCheckState(Qt.Checked if p.get("chant") else Qt.Unchecked)
        t.setItem(r, 4, it)
        t.setItem(r, 5, QTableWidgetItem(p.get("description", "")))

    def _ajouter_partie(self):
        self._ligne_partie({"nom": _("Partie {n}", n=self.t_parties.rowCount() + 1), "duree": 20, "tempo": 100, "energie": "moyenne"})

    def _ameliorer_partie(self):
        r = self.t_parties.currentRow()
        if r < 0:
            self.etat.setText(_("Cliquez d'abord la ligne de la partie."))
            return
        item = self.t_parties.item(r, 5) or QTableWidgetItem("")
        if self.t_parties.item(r, 5) is None:
            self.t_parties.setItem(r, 5, item)

        class _Champ:
            quoi = "partie"

            def texte(_s):
                return item.text() or (self.t_parties.item(r, 0).text() if self.t_parties.item(r, 0) else "")

            def mettre(_s, t):
                item.setText(t)
        self.ameliorer(_Champ(), self.c_histoire.texte())

    def _recaler(self):
        self._lire_musique(recaler=True)
        self._remplir_deroule()

    def _lire_musique(self, recaler=False):
        m = self.musique
        if m is None:
            return
        if self.t_parties.rowCount():
            parties = []
            for r in range(self.t_parties.rowCount()):
                def txt(c):
                    return (self.t_parties.item(r, c).text() if self.t_parties.item(r, c) else "").strip()
                parties.append({"nom": txt(0) or _("Partie {n}", n=r + 1), "duree": I._num(txt(1).replace(",", "."), 20.0, 5.0, 240.0),
                                "tempo": int(I._num(txt(2), 100, 40, 220)), "energie": self.t_parties.cellWidget(r, 3).currentData(),
                                "chant": self.t_parties.item(r, 4).checkState() == Qt.Checked if self.t_parties.item(r, 4) else False,
                                "description": txt(5)})
            vieilles = m["parties"]
            if [(p["duree"], p["tempo"], p["energie"], p["chant"], p["description"]) for p in parties] != \
                    [(p["duree"], p["tempo"], p["energie"], p["chant"], p["description"]) for p in vieilles]:
                self.parties_faites = {k: f for k, f in (getattr(self, "parties_faites", {}) or {}).items()
                                       if k < len(parties) and k < len(vieilles) and parties[k] == vieilles[k]}
            m["parties"] = parties
            m["duree"] = float(self.m_duree.value()) if recaler else float(sum(p["duree"] for p in parties))
            if recaler:
                I.caler(m["parties"], m["duree"])
            m["tonalite"] = self.m_ton.text().strip()
        if hasattr(self, "c_paroles") and self.pages.currentIndex() == P_M_PAROLES:
            m["elements"][2]["texte"] = self.c_paroles.texte()

    # ------------------------------------------------------------------ 4. les paroles
    def _page_m_paroles(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(self._titre(_("Les paroles")))
        self.l_balises = self._aide("")
        v.addWidget(self.l_balises)
        self.c_paroles = ChampAmeliorable("", "paroles", 0, self.ameliorer, _("[verse]\n…\n[chorus]\n…"))
        v.addWidget(self.c_paroles, 1)
        h = QHBoxLayout()
        b = QPushButton(_("Ecrire avec l'IA"))
        b.setToolTip(_("D'après le thème de la carte Paroles et le déroulé ; ce que vous avez déjà écrit est gardé en tête"))
        b.clicked.connect(self._ecrire_paroles)
        h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        return w

    def _remplir_paroles(self):
        if self.musique is None:
            return
        chantees = [p["nom"] for p in self.musique["parties"] if p.get("chant")]
        self.l_balises.setText(_("Un bloc par partie chantée, dans l'ordre, chacun commencé par une balise ([verse] couplet, [chorus] "
                                 "refrain, [bridge] passage lent) : {l}. Les parties sans chant restent instrumentales.",
                                 l=" › ".join(chantees) or _("aucune partie chantée : cochez « Chantée » dans le déroulé")))
        self.c_paroles.mettre(self.musique["elements"][2].get("texte", ""))

    def _ecrire_paroles(self):
        from . import paroles as PA
        from .dialogues_musique_ia import _avec_moteur
        pa = self.musique["elements"][2]
        niveau = self._niveau()
        plan = ", ".join(f"{p['nom']} ({int(p['duree'])} s, {'chantée' if p.get('chant') else 'instrumentale'})" for p in self.musique["parties"])
        theme = (pa.get("description") or self.c_histoire.texte()) + ". " + _("Déroulé : {p}.", p=plan)
        args = (theme, self.c_paroles.texte(), pa.get("langue") or "fr", "auto", self.musique["duree"], self.params)

        def fin(r, err):
            if err or not r:
                return
            if self._cloud():
                A.depenser(self.musique, _("Paroles écrites"), A.PRIX_LECTURE)
            choisi = choisir_proposition(self, self.c_paroles.texte(), r) if self.c_paroles.texte() else r
            if choisi is not None:
                self.c_paroles.mettre(choisi)
                pa["texte"] = choisi
        self._lancer(lambda _t: _avec_moteur(niveau, lambda: PA.ecrire(*args, "locale" if niveau == "locale" else "cloud")),
                     _("L'IA écrit les paroles"), fin)

    # ------------------------------------------------------------------ 5. la création
    def _page_m_creer(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(self._titre(_("La musique : partie par partie, puis enchaînée")))
        self.l_resume = self._aide("")
        v.addWidget(self.l_resume)
        self.l_parties = QListWidget()
        self.l_parties.setWordWrap(True)
        self.l_parties.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.l_parties.currentRowChanged.connect(self._voir_partie)
        v.addWidget(self.l_parties, 1)
        from .dialogues_creatif import ApercuCreation
        self.apercu_m = ApercuCreation(self)
        self.apercu_m.hide()
        v.addWidget(self.apercu_m, 1)
        h = QHBoxLayout()
        self.b_creer = QPushButton(_("Créer la musique (sur ce poste, gratuit)"))
        self.b_creer.setStyleSheet("font-weight:600")
        self.b_creer.clicked.connect(self.creer_musique)
        h.addWidget(self.b_creer)
        self.b_refaire_partie = QPushButton(_("Refaire la partie choisie"))
        self.b_refaire_partie.clicked.connect(self.refaire_partie)
        h.addWidget(self.b_refaire_partie)
        self.b_ligne = QPushButton(_("Poser à la ligne rouge"))
        self.b_ligne.clicked.connect(lambda: self.poser_musique(True))
        h.addWidget(self.b_ligne)
        self.b_sous = QPushButton(_("Enregistrer sous…"))
        self.b_sous.clicked.connect(self._enregistrer_musique)
        h.addWidget(self.b_sous)
        self.b_garder_m = QPushButton(_("☆ Garder dans ma bibliothèque"))
        self.b_garder_m.clicked.connect(self._garder_musique)
        h.addWidget(self.b_garder_m)
        h.addStretch(1)
        v.addLayout(h)
        return w

    def _preparer_creer(self):
        self.l_resume.setText(I.resume(self.musique))
        self._remplir_lparties()
        if getattr(self, "resultat", ""):
            self.apercu_m.charger(self.resultat, video=False)
            self.apercu_m.show()

    def _remplir_lparties(self):
        r = self.l_parties.currentRow()
        self.l_parties.blockSignals(True)
        self.l_parties.clear()
        faits = getattr(self, "parties_faites", {}) or {}
        for k, p in enumerate(self.musique["parties"]):
            ok = faits.get(k) and os.path.exists(faits[k])
            self.l_parties.addItem(QListWidgetItem(f"{'✓' if ok else '○'}  {p['nom']} — {int(p['duree'])} s, {p['tempo']} bpm, "
                                                   f"{dict(ENERGIES).get(p.get('energie'), '')}" + (" ♪" if p.get("chant") else "")))
        self.l_parties.blockSignals(False)
        if 0 <= r < self.l_parties.count():
            self.l_parties.setCurrentRow(r)

    def _voir_partie(self, r):
        f = (getattr(self, "parties_faites", {}) or {}).get(r)
        if f and os.path.exists(f) and not self._en_calcul():
            self.apercu_m.charger(f, video=False)
            self.apercu_m.show()
        self._maj()

    def _maj_creer(self):
        calc = self._en_calcul()
        fait = bool(getattr(self, "resultat", ""))
        self.b_creer.setEnabled(not calc)
        self.b_creer.setText(_("Créer les parties qui manquent") if fait or getattr(self, "parties_faites", None) else
                             _("Créer la musique (sur ce poste, gratuit)"))
        self.b_refaire_partie.setEnabled(not calc and self.l_parties.currentRow() >= 0 and bool(getattr(self, "parties_faites", None)))
        self.b_ligne.setEnabled(not calc and fait)
        self.b_sous.setEnabled(not calc and fait)
        self.b_garder_m.setEnabled(not calc and fait)

    def creer_musique(self):
        if self._en_calcul():
            return
        from . import traduction_recherche as TR
        etat, params = copy.deepcopy(self.musique), self.params
        deja = dict(getattr(self, "parties_faites", {}) or {})
        dossier = os.path.join(Q.dossier(self.seq), "musique")
        os.makedirs(dossier, exist_ok=True)
        try:
            self.apercu_m.arreter()
        except RuntimeError:
            pass

        def traduire(x):
            en, comment, manque = TR.phrase_en_anglais(x)
            if manque and comment != "service":
                raise RuntimeError(_("Pas de traduction pour « {m} » (pas de réseau ?) : écrivez ces mots en anglais.",
                                     m=", ".join(dict.fromkeys(manque))))
            return en

        def travail(t):
            return I.creer_parties(etat, dossier, params, t.avancer, t.arret_demande, traduire, deja)

        def fin(r, err):
            if err or not r:
                self._remplir_lparties()
                return
            final, faits, base = r
            self.parties_faites, self.resultat = faits, final
            from . import creations
            from . import musique_ia as MI
            try:
                creations.ecrire(final, dict(MI.recette(base, {"caption": ""}), assistant=I.etat_musique(self.musique)))
            except Exception:      # noqa: BLE001 : la recette est un plus
                pass
            self._remplir_lparties()
            self.apercu_m.charger(final, video=False)
            self.apercu_m.show()
            self.etat.setText(_("✓ Musique créée ({n} parties enchaînées). Ecoutez les raccords ; une partie se refait seule, puis "
                                "« Poser sous la vidéo ».", n=len(faits)))
        self._lancer(travail, _("Création de la musique sur ce poste"), fin)

    def refaire_partie(self):
        k = self.l_parties.currentRow()
        if k < 0 or self._en_calcul():
            return
        (self.parties_faites or {}).pop(k, None)
        self.resultat = ""
        self.creer_musique()

    def poser_musique(self, a_la_ligne):
        if not getattr(self, "resultat", ""):
            return
        r = self.apercu_m.reglages()
        self.apercu_m.arreter()
        ed = self.ed
        ed._piste_depot = ("audio", float(ed.timeline.position if a_la_ligne else 0.0), dict(r, volume=0.8, _couper_fin=True))
        ed.importer([self.resultat])
        self.etat.setText(_("✓ Morceau posé ({d:.0f} s) sur la piste Musique ; Ctrl+Z pour revenir.", d=r["src_fin"] - r["src_debut"]))

    def _garder_musique(self):
        from . import bibliotheque_creations as B
        nom, ok = self._precision(_("Garder dans ma bibliothèque"), _("Nom du morceau :"), self.musique.get("titre") or _("Musique"))
        if not ok or not nom.strip():
            return
        x = B.garder(self.params, "musique", nom.strip(), I.resume(self.musique), {"morceau": self.resultat},
                     {"assistant": I.etat_musique(self.musique)})
        self.etat.setText(_("✓ « {n} » est dans votre bibliothèque ({g}).", n=x["nom"], g=B.GENRES["musique"][0]))

    def _enregistrer_musique(self):
        from .dialogues_creatif import enregistrer_copie
        c = enregistrer_copie(self, self.resultat, self.params)
        if c:
            self.etat.setText(_("✓ Copie enregistrée : {f}", f=c))

    # ================================================================== INTRO ET LOGO (0.9.82)
    def analyser_intro(self):
        from . import assistant_intro as AI
        texte = self.c_histoire.texte()
        if len(texte) < 4:
            self.etat.setText(_("Dites d'abord quelle intro vous voulez."))
            return
        niveau = self._niveau()

        def travail(_t):
            try:
                return AI.analyser_intro(self.params, texte, niveau), None
            except Exception as e:      # noqa: BLE001 : sans IA, des cartes pré-remplies par les mots
                return AI.analyse_intro_simple(texte), e

        def fin(r, e):
            if e or not r:
                return
            etat, souci = r
            etat["idee"] = texte
            if getattr(self, "intro", None) and self.intro.get("budget"):
                etat["budget"] = self.intro["budget"]
            self.intro, self.intro_fichier = etat, ""
            if self._cloud() and not souci:
                A.depenser(self.intro, _("Lecture de l'idée"), A.PRIX_LECTURE)
            if self._cloud() and not A.budget(self.intro).get("prevu"):
                A.prevoir(self.intro, 6 * A.PRIX_LECTURE + 2 * A.PRIX_IMAGE)
            self._remplir_icartes()
            self.aller(P_I_ELEM)
            self.etat.setText(_("L'IA n'a pas répondu ({e}) : les cartes sont pré-remplies d'après vos mots ; complétez-les.",
                                e=texte_erreur(souci)[:160]) if souci else
                              (etat.get("remarques") or _("Pour chaque carte, choisissez d'où elle vient, puis continuez.")))
        self._lancer(travail, _("L'assistant lit votre idée"), fin)

    def _dire_intro(self, texte):
        """Une demande en clair : relue avec l'idée de départ ; ce qui a été choisi (fichiers, logos, jingle) est gardé."""
        from . import assistant_intro as AI
        self._lire_intro()
        ancien, niveau = self.intro, self._niveau()
        idee = (ancien.get("idee", "") + ". " + _("Correction : {c}", c=texte)).strip()

        def fin(r, e):
            if e or not r:
                return
            neuf = r
            for vieux, el in zip(ancien["elements"], neuf["elements"]):
                if el.get("source") == vieux.get("source"):
                    for k in ("chemin", "biblio", "choix", "accent", "couleur"):
                        if vieux.get(k) and not el.get(k):
                            el[k] = vieux[k]
            for k in ("budget", "idee"):
                if ancien.get(k):
                    neuf[k] = ancien[k]
            self.intro, self.intro_fichier = neuf, ""
            if self._cloud():
                A.depenser(self.intro, _("Correction en clair"), A.PRIX_LECTURE)
            self.libre.clear()
            self._remplir_icartes()
            self._remplir_texte_intro()
            if self.pages.currentIndex() == P_I_CREER:
                self.aller(P_I_TEXTE)
            self.etat.setText("✓ " + (neuf.get("remarques") or _("C'est modifié : vérifiez, puis continuez.")))
        self._lancer(lambda _t: AI.analyser_intro(self.params, idee, niveau), _("L'assistant applique votre demande"), fin)

    # ------------------------------------------------------------------ 2. ce qu'il faut (logo, style, fond, son)
    def _page_i_elements(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(self._titre(_("Ce qu'il faut pour cette intro : vérifiez chaque carte")))
        v.addWidget(self._aide(_("Le logo, l'allure de l'animation, le fond et le son. Chaque carte dit d'où ils viennent, avec toutes les "
                                 "possibilités ; le texte et la durée se règlent à l'étape suivante, avec l'aperçu animé.")))
        self.w_icartes = QWidget()
        self.v_icartes = QVBoxLayout(self.w_icartes)
        v.addWidget(_defile(self.w_icartes), 1)
        self.icartes = []
        return w

    def _remplir_icartes(self):
        vider(self.v_icartes)
        self.icartes = []
        titres = {"logo": _("Logo"), "style_intro": _("Style"), "fond": _("Fond"), "son": _("Son")}
        for k, e in enumerate(self.intro["elements"]):
            e.setdefault("genre", {"style_intro": "style", "son": "partie", "logo": "logo", "fond": "fond"}.get(e["type"], "idee"))
            c = CarteElement(e, I.sources(e["type"]), self._options_intro, I.manque, self.ameliorer, COULEURS[k], None, titres[e["type"]],
                             self.garder_carte)
            c.change.connect(self._maj)
            self.icartes.append(c)
            self.v_icartes.addWidget(c)
        self.v_icartes.addStretch(1)

    def _options_intro(self, carte, source):
        from . import bruitages as BR
        from . import intros as IN
        e, t = carte.e, carte.e["type"]
        if source == "bibliotheque":
            return self._options_bibliotheque(carte)
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(24, 0, 0, 0)
        h = QHBoxLayout()
        if t == "logo" and source == "atelier":
            from . import logo as LG
            logos = sorted(LG.liste(), key=lambda x: _alpha(x.get("nom", "")))
            cb = QComboBox()
            cb.addItem(_("Choisir…") if logos else _("Aucun logo encore : ouvrez l'Atelier de logo"), "")
            for x in logos:
                cb.addItem(x.get("nom", ""), x.get("nom", ""))

            def choisir(_i):
                x = next((y for y in logos if y.get("nom") == cb.currentData()), None)
                if x is not None:
                    e["chemin"] = LG.enregistrer(x)
                    carte.rafraichir()
            if e.get("chemin"):
                cb.setCurrentIndex(max(0, cb.findText(os.path.splitext(os.path.basename(e["chemin"]))[0])))
            cb.currentIndexChanged.connect(choisir)
            h.addWidget(cb, 1)
            b = QPushButton(_("Atelier de logo…"))
            b.clicked.connect(lambda: self.ed.window().atelier_logo())
            h.addWidget(b)
        elif source in ("fichier_image", "fichier"):
            b = QPushButton(_("Choisir le fichier…"))
            b.clicked.connect(lambda: self._fichier_intro(carte, source))
            h.addWidget(b)
            h.addWidget(QLabel(os.path.basename(e.get("chemin") or "") or _("aucun")), 1)
        elif source == "creer_ia":
            b = QPushButton(_("Le faire dessiner (environ 0,04 $)") if not e.get("chemin") else _("Le redessiner (environ 0,04 $)"))
            b.clicked.connect(lambda: self._dessiner_intro(carte))
            h.addWidget(b)
            h.addStretch(1)
        elif t == "style_intro" and source in ("liste", "decrire"):
            cb = QComboBox()
            for k, (fam, lib, expl) in sorted(IN.MODELES.items(), key=lambda x: _alpha(x[1][1])):
                cb.addItem(f"{lib} ({IN.FAMILLES[fam]})", k)
                cb.setItemData(cb.count() - 1, expl, Qt.ToolTipRole)
            cb.setCurrentIndex(max(0, cb.findData(e.get("choix") or "masque")))
            cb.currentIndexChanged.connect(lambda _i: (e.update(choix=cb.currentData()), carte.maj()))
            h.addWidget(cb, 1)
            if source == "decrire":
                b = QPushButton(_("Choisir d'après la description"))
                b.clicked.connect(lambda: self._style_d_apres_description(carte))
                h.addWidget(b)
            self._bouton_couleur(h, e, "accent", _("Couleur d'accent…"))
        elif t == "fond" and source == "uni":
            self._bouton_couleur(h, e, "couleur", _("Couleur du fond…"))
            h.addStretch(1)
        elif t == "son" and source == "bruitage":
            cb = QComboBox()
            for k, (lib, expl, *_r) in sorted(BR.SONS.items(), key=lambda x: _alpha(x[1][0])):
                cb.addItem(lib, k)
                cb.setItemData(cb.count() - 1, expl, Qt.ToolTipRole)
            cb.setCurrentIndex(max(0, cb.findData(e.get("choix") or "whoosh")))
            e["choix"] = cb.currentData()
            cb.currentIndexChanged.connect(lambda _i: (e.update(choix=cb.currentData()), carte.maj()))
            h.addWidget(cb, 1)
        elif t == "son" and source == "jingle":
            b = QPushButton(_("Créer le jingle (sur ce poste, gratuit)") if not e.get("chemin") else _("Recréer le jingle"))
            b.clicked.connect(lambda: self._creer_jingle(carte))
            h.addWidget(b)
            h.addStretch(1)
        else:
            return None
        v.addLayout(h)
        if t in ("logo", "fond") and e.get("chemin") and os.path.exists(e["chemin"]) and source in ("atelier", "fichier_image", "creer_ia"):
            v.addWidget(Vignette(e["chemin"], 160))
        return w

    def _bouton_couleur(self, h, e, cle, libelle):
        from PySide6.QtGui import QColor
        from PySide6.QtWidgets import QColorDialog
        b = QPushButton(libelle)
        if e.get(cle):
            b.setStyleSheet(f"border-left:14px solid {e[cle]}")

        def choisir():
            c = QColorDialog.getColor(QColor(e.get(cle) or "#3a7bd5"), self, libelle)
            if c.isValid():
                e[cle] = c.name()
                b.setStyleSheet(f"border-left:14px solid {e[cle]}")
        b.clicked.connect(choisir)
        h.addWidget(b)

    def _fichier_intro(self, carte, source):
        from .widgets import ouvrir_fichier
        if source == "fichier":
            ch = ouvrir_fichier(self, _("Son"), SONS, "musique", self.params)
        else:
            ch = ouvrir_fichier(self, _("Image"), _("Images") + " (*.png *.jpg *.jpeg *.webp)", "image", self.params)
        if ch:
            carte.e["chemin"] = ch
            carte.rafraichir()

    def _dessiner_intro(self, carte):
        from . import assistant_intro as AI
        e = carte.e
        if len((e.get("description") or "").strip()) < 4:
            self.etat.setText(_("Décrivez-le d'abord dans la carte."))
            return
        if getattr(self, "_test_oui", None) is None and QMessageBox.question(
                self, _("Le faire dessiner"), _("Gemini le dessine d'après la description, environ 0,04 $ sur votre clef. Continuer ?")) \
                != QMessageBox.Yes:
            return
        quoi = "logo" if e["type"] == "logo" else "fond"
        from .creations import dossier
        sortie = os.path.join(dossier(), f"intro_{quoi}_{int(time.time())}.png")
        etat, params = copy.deepcopy(self.intro), self.params

        def fin(r, err):
            if err or not r:
                return
            A.depenser(self.intro, _("Image dessinée"), A.PRIX_IMAGE)
            e["chemin"] = r
            carte.rafraichir()
        self._lancer(lambda _t: AI.image_ia(params, etat, quoi, sortie), _("Gemini dessine"), fin)

    def _style_d_apres_description(self, carte):
        from . import assistant_intro as AI
        e, niveau = carte.e, self._niveau()
        texte = (e.get("description") or "") + " — " + self.c_histoire.texte()

        def fin(r, err):
            if err or not r:
                return
            st = r["elements"][1]
            e["choix"] = st.get("choix") or e.get("choix")
            if st.get("accent"):
                e["accent"] = st["accent"]
            carte.rafraichir()
        self._lancer(lambda _t: AI.analyser_intro(self.params, texte, niveau), _("L'IA choisit le modèle"), fin)

    def _creer_jingle(self, carte):
        from . import assistant_intro as AI
        from . import traduction_recherche as TR
        e = carte.e
        self._lire_intro()
        etat, params = copy.deepcopy(self.intro), self.params
        from .creations import dossier
        sortie = os.path.join(dossier(), f"jingle_{int(time.time())}.mp3")

        def traduire(x):
            return TR.phrase_en_anglais(x)[0]

        def fin(r, err):
            if err or not r:
                return
            e["chemin"] = r
            carte.rafraichir()
            self.etat.setText(_("✓ Jingle créé : il s'entendra dans l'aperçu de l'intro."))
        self._lancer(lambda t: AI.creer_jingle(etat, sortie, params, t.avancer, t.arret_demande, traduire), _("Création du jingle sur ce poste"),
                     fin)

    # ------------------------------------------------------------------ 3. le texte et le rendu (aperçu animé)
    def _page_i_texte(self):
        from PySide6.QtCore import QTimer
        w = QWidget()
        h = QHBoxLayout(w)
        v = QVBoxLayout()
        v.addWidget(self._titre(_("Le texte et le rendu")))
        v.addWidget(QLabel(_("Titre")))
        self.c_titre = ChampAmeliorable("", "titre", 1, self.ameliorer, _("ex. : Cuisine du marché"))
        v.addWidget(self.c_titre)
        v.addWidget(QLabel(_("Sous-titre (facultatif)")))
        self.c_sous = ChampAmeliorable("", "titre", 1, self.ameliorer, _("ex. : épisode 3"))
        v.addWidget(self.c_sous)
        hd = QHBoxLayout()
        hd.addWidget(QLabel(_("Durée (s)")))
        self.i_duree = QDoubleSpinBox()
        self.i_duree.setRange(2, 8)
        self.i_duree.setSingleStep(0.5)
        self.i_duree.setDecimals(1)
        hd.addWidget(self.i_duree)
        hd.addStretch(1)
        v.addLayout(hd)
        v.addWidget(QLabel(_("Où la poser ?")))
        self.i_place = QComboBox()
        for k, lib in PLACEMENTS:
            self.i_place.addItem(lib, k)
        v.addWidget(self.i_place)
        v.addStretch(1)
        h.addLayout(v, 1)
        va = QVBoxLayout()
        va.addWidget(QLabel(_("Aperçu (sans le son) :")))
        self.i_apercu = QLabel()
        self.i_apercu.setFixedSize(400, 225)
        self.i_apercu.setStyleSheet("background:#000;border-radius:6px")
        va.addWidget(self.i_apercu)
        va.addStretch(1)
        h.addLayout(va)
        for c in (self.c_titre, self.c_sous):
            c.change.connect(self._apercu_change)
        self.i_duree.valueChanged.connect(lambda _x: self._apercu_change())
        self._minuterie_intro = QTimer(self)
        self._minuterie_intro.timeout.connect(self._image_suivante)
        self._ctx_intro, self._t_intro = None, 0.0
        return w

    def _remplir_texte_intro(self):
        m = self.intro
        self._remplissage = True                          # remplir les champs ne doit pas relire les autres, encore vides
        try:
            self.c_titre.mettre(m.get("titre", ""))
            self.c_sous.mettre(m.get("sous_titre", ""))
            self.i_duree.setValue(float(m.get("duree", 3.0)))
            voulu = m.get("placement") if m.get("placement") in ("debut", "fin", "ligne", "medias") else "debut"
            self.i_place.setCurrentIndex(max(0, self.i_place.findData(voulu)))
        finally:
            self._remplissage = False
        self._apercu_change()
        self._minuterie_intro.start(66)

    def _lire_intro(self):
        m = getattr(self, "intro", None)
        if m is None or not hasattr(self, "c_titre") or getattr(self, "_remplissage", False):
            return
        if self.c_titre.texte() or self.pages.currentIndex() == P_I_TEXTE:
            m["titre"] = self.c_titre.texte()
            m["sous_titre"] = self.c_sous.texte()
            m["duree"] = float(self.i_duree.value())
            m["placement"] = self.i_place.currentData()

    def _image_film(self):
        """La première image du film (pour le fond « images du film »), une fois."""
        if getattr(self, "_film_img", None) is not None:
            return self._film_img or None
        self._film_img = ""
        p = self.ed.projet
        c = next(iter(sorted(p.clips_piste("video"), key=lambda c: c["debut"])), None)
        m = p.media(c["media"]) if c else None
        if m and os.path.exists(m.get("chemin") or ""):
            if m.get("genre") == "image":
                self._film_img = m["chemin"]
            else:
                from . import prolonger
                sortie = os.path.join(Q.dossier(self.seq), "film_debut.png")
                try:
                    self._film_img = prolonger._image(m["chemin"], float(c.get("src_debut", 0)) + 0.5, sortie)
                except Exception:      # noqa: BLE001
                    self._film_img = ""
        return self._film_img or None

    def _apercu_change(self):
        from . import assistant_intro as AI
        if getattr(self, "intro", None) is None:
            return
        self._lire_intro()
        try:
            self._ctx_intro = AI.contexte(self.intro, 400, 225, self._image_film())
        except Exception:      # noqa: BLE001 : l'aperçu ne doit jamais bloquer
            self._ctx_intro = None
        self._t_intro = 0.0

    def _image_suivante(self):
        from PySide6.QtGui import QPixmap
        from . import intros as IN
        if self.pages.currentIndex() != P_I_TEXTE or not self.isVisible() or self._ctx_intro is None:
            return
        d = float(self.intro.get("duree", 3.0))
        self._t_intro = (self._t_intro + 1 / 15) % (d + 0.6)
        self.i_apercu.setPixmap(QPixmap.fromImage(IN.image(self._ctx_intro, min(self._t_intro, d))))

    # ------------------------------------------------------------------ 4. l'intro : fabrication, écoute, pose
    def _page_i_creer(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(self._titre(_("L'intro : regardez-la, avec son son, avant de la poser")))
        self.l_resume_i = self._aide("")
        v.addWidget(self.l_resume_i)
        from .dialogues_creatif import ApercuCreation
        self.apercu_i = ApercuCreation(self)
        v.addWidget(self.apercu_i, 1)
        h = QHBoxLayout()
        self.b_fab_intro = QPushButton(_("Refabriquer"))
        self.b_fab_intro.clicked.connect(self.fabriquer_intro)
        h.addWidget(self.b_fab_intro)
        self.b_garder_style = QPushButton(_("☆ Garder ce style d'intro"))
        self.b_garder_style.setToolTip(_("Le modèle, les couleurs et le fond, nommés, pour refaire la même allure plus tard"))
        self.b_garder_style.clicked.connect(lambda: self.garder_carte(self.intro["elements"][1]))
        h.addWidget(self.b_garder_style)
        h.addStretch(1)
        v.addLayout(h)
        return w

    def fabriquer_intro(self):
        from . import assistant_intro as AI
        if self._en_calcul():
            return
        self._lire_intro()
        etat = copy.deepcopy(self.intro)
        L, H = self.ed.projet.taille
        cadence = self.ed.projet.cadence
        film = self._image_film()
        dossier = os.path.join(Q.dossier(self.seq), "intro")
        lieu = dict(PLACEMENTS).get(etat.get("placement"), "")
        self.l_resume_i.setText(_("« {t} » — {m}, {d:.1f} s ; pose : {p}.", t=etat.get("titre") or _("Votre titre"),
                                  m=etat["elements"][1].get("choix"), d=float(etat["duree"]), p=lieu))
        try:
            self.apercu_i.arreter()
        except RuntimeError:
            pass

        def fin(r, err):
            if err or not r:
                return
            self.intro_fichier = r
            self.apercu_i.charger(r, video=True)
            self.etat.setText(_("✓ Intro fabriquée : regardez-la, puis « Poser l'intro »."))
        self._lancer(lambda t: AI.fabriquer(etat, dossier, L, H, cadence, film, t.avancer), _("Fabrication de l'intro"), fin)

    def poser_intro(self):
        if not getattr(self, "intro_fichier", ""):
            return
        try:
            self.apercu_i.arreter()
        except RuntimeError:
            pass
        place = self.intro.get("placement", "debut")
        ed, f = self.ed, self.intro_fichier
        if place == "ligne":
            from . import prolonger
            ed.projet.marquer()
            prolonger.inserer(ed.projet, f, ed.timeline.position, nom=self.intro.get("titre") or _("Intro"))
            ed.biblio.remplir(ed.projet)
            ed.rafraichir()
        else:
            ed.window()._logo_pret(ed, f, place if place in ("debut", "fin") else "", None)
        self.etat.setText(_("✓ Intro posée ({p}) ; Ctrl+Z pour revenir.", p=dict(PLACEMENTS).get(place, "")))

    # ------------------------------------------------------------------ poser (vidéo), mode manuel, fermeture
    def poser(self):
        p = self.ed.projet
        from .projet import fin_clip
        c = p.clip(self.clip["id"]) if self.clip and self._suite() else None
        t = fin_clip(c) if c else self.ed.timeline.position
        self.apercu.arreter()
        if self.seq.get("voix") != "moteur" and Q.plans_avec_son(self.seq):
            # 1.4.167 : le son du moteur vidéo (ambiance) : au choix au moment de poser ; le choix d'avant est proposé
            choix = getattr(self, "_test_son", None)
            if choix is None and not os.environ.get("PHILCUT_TESTS"):
                mb = QMessageBox(self)
                mb.setWindowTitle(_("Son des plans"))
                mb.setText(_("Les vidéos ont un son fabriqué par le moteur (ambiance, bruits). Le garder dans le film, ou poser "
                             "les plans muets ? Un plan où quelqu'un parle avec les lèvres calées garde toujours sa voix."))
                b_garder = mb.addButton(_("Garder le son"), QMessageBox.AcceptRole)
                b_muet = mb.addButton(_("Poser muet"), QMessageBox.AcceptRole)
                mb.addButton(_("Annuler"), QMessageBox.RejectRole)
                mb.setDefaultButton(b_garder if self.seq.get("garder_son") else b_muet)
                mb.exec()
                if mb.clickedButton() not in (b_garder, b_muet):
                    return
                choix = mb.clickedButton() is b_garder
            if choix is not None:
                self.seq["garder_son"] = bool(choix)
        p.marquer()
        n, duree = Q.monter(p, self.seq, t)
        self._garder_dans_projet()
        self.ed.biblio.remplir(p)
        self.ed.rafraichir()
        self.etat.setText(_("✓ {n} plan(s) posés ({d} s) {ou} ; Ctrl+Z pour revenir.", n=n, d=int(duree),
                            ou=_("à la suite du rush") if c else _("à la ligne rouge")))

    def _garder_dans_projet(self):
        p = self.ed.projet
        p.d["sequences_ia"] = [s for s in p.d.get("sequences_ia") or [] if s.get("cree") != self.seq.get("cree")] + [copy.deepcopy(self.seq)]
        Q.enregistrer(self.seq)

    def _etat_musique_en_cours(self):
        if self.genre != "musique" or not self.musique:
            return None
        return {"musique": self.musique, "resultat": getattr(self, "resultat", "") or "",
                "parties_faites": getattr(self, "parties_faites", {}) or {}, "page": self.pages.currentIndex()}

    def reprendre_musique(self, e):
        """1.2.1 : une musique de l'assistant reprise là où elle en était (cartes, déroulé, paroles, parties déjà faites)."""
        self.genre, self._genre_choisi = "musique", True
        self.musique = copy.deepcopy(e.get("musique") or {})
        self.resultat = e.get("resultat") if e.get("resultat") and os.path.exists(e["resultat"]) else ""
        self.parties_faites = {k: f for k, f in (e.get("parties_faites") or {}).items() if f and os.path.exists(f)}
        self._remplir_mcartes()
        self._remplir_deroule()
        self._remplir_paroles()
        page = int(e.get("page") or P_M_ELEM)
        self.aller(page if page in (P_M_ELEM, P_M_DEROULE, P_M_PAROLES, P_M_CREER) else P_M_ELEM)
        if page == P_M_CREER:
            self._preparer_creer()
        self.show()
        self.raise_()
        self.etat.setText(_("Musique reprise là où vous en étiez ; rien de déjà fait n'est refait."))

    def reprendre_en_cours(self):
        liste = Q.en_cours()
        if not liste:
            self.etat.setText(_("Aucune création de l'assistant gardée sur ce poste."))
            return
        noms = [Q.resume_en_cours(s) for _c, s in liste]
        essai = getattr(self, "_test_reprendre", None)
        if essai is not None:
            nom, ok = noms[essai], True
        else:
            nom, ok = choisir_creation(self, noms)
        if not ok:
            return
        seq = liste[noms.index(nom)][1]
        self._realisateur_pause = True                  # on reprend : rien ne repart tout seul
        self.reprendre_sequence(seq)
        self._suivre_bibliotheque()
        faits = [p for p in self.seq["plans"] if p.get("fichier") and os.path.exists(p["fichier"])]
        images = any(p.get("image_fin") and os.path.exists(p["image_fin"]) for p in self.seq["plans"]) or (
            PAP.actif(self.seq) and bool(Q.depart_prevu(self.seq, 0)))
        if faits:
            self._remplir_video()
            self.aller(P_VIDEO)
        elif images:
            self._remplir_images()
            self.aller(P_IMAGES)
        self.etat.setText(_("Création reprise : {n} plan(s) déjà fait(s) gardé(s) ; « Fabriquer les plans qui restent » continue.",
                            n=len(faits)))

    def _suivre_bibliotheque(self, encore=True):
        """1.4.57 : à la reprise, les personnes changées dans la bibliothèque depuis sont signalées ; une seule question.
        1.4.236 : aussi avant « Semi pro » et « Régler les déplacements » (création restée ouverte ; `encore` False : pas deux fois la même question) ;
        une carte non reliée est proposée à la fiche du même nom ; un lieu sans image reprend la sienne."""
        lieux = [li["nom"] for li in self.seq.get("lieux") or [] if A.relier_lieu(self.params, li)]
        if lieux:
            Q.enregistrer(self.seq)
            self.etat.setText(_("✓ {l} : images reprises de votre bibliothèque.", l=", ".join(lieux)))
        vus = {} if encore else self.__dict__.setdefault("_biblio_vus", {})
        chg, liens = [], {}
        for p in self.seq.get("personnages") or []:
            x = A.homonyme(self.params, p) if p.get("genre") != "objet" else None
            c = [_("fiche du même nom")] if x else A.change_dans_bibliotheque(self.params, p) if p.get("biblio") else []
            if c and vus.get(p["nom"]) != c:
                self.__dict__.setdefault("_biblio_vus", {})[p["nom"]] = c
                chg.append((p, c))
                if x:
                    liens[p["nom"]] = x
        if not chg:
            return
        essai = getattr(self, "_test_suivre", None)
        if essai is None and os.environ.get("PHILCUT_TESTS"):
            return
        oui = essai if essai is not None else QMessageBox.question(self, _("Bibliothèque changée"), _(
            "Depuis cette création, la bibliothèque a changé pour : {l}. Reprendre ces changements dans la création ? (Les plans "
            "déjà gardés ne changent pas.)", l=" ; ".join(f"{p['nom']} ({', '.join(c)})" for p, c in chg)),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes) == QMessageBox.Yes
        if not oui:
            return
        for p, _c in chg:
            if p["nom"] in liens:
                p.update(biblio=liens[p["nom"]]["id"], biblio_genre=liens[p["nom"]]["genre"])
            A.reprendre_de_bibliotheque(self.params, p)
        Q.enregistrer(self.seq)
        self._remplir_cartes()

    def _maj_style_visuel(self):
        sv = (getattr(self, "seq", None) or {}).get("style_visuel") or {}
        if hasattr(self, "b_style_visuel"):
            self.b_style_visuel.setText(sv.get("nom") or _("Aucun (rendu réaliste)"))

    def choisir_style_visuel(self, aucun=False):
        if aucun:
            self.seq.pop("style_visuel", None)
        else:
            from .dialogues_bibliotheque_creations import choisir_entree
            x = choisir_entree(self, self.params, ("style_visuel",),
                               vide=_("Aucun style visuel gardé : Fabrique IA › « Ma bibliothèque de créations… » › « Nouveau… » "
                                      "› Style visuel, puis « D'après une image ou une vidéo… » ou « Chercher en ligne… »."))
            if x is None:
                return
            d = x.get("donnees") or {}
            en = (d.get("style_decrit") or {}).get("en") or x.get("description", "")
            self.seq["style_visuel"] = {"nom": x["nom"], "en": en, "biblio": x["id"]}
        self._maj_style_visuel()
        if self.seq.get("plans"):
            self.etat.setText(_("Style visuel changé : il s'applique aux images et aux vidéos préparées à partir de maintenant ; "
                                "« Corriger » sur une image la refait avec ce style."))

    def reprendre_sequence(self, seq):
        """Retour du réglage manuel : la séquence réglée à la main reprend sa place dans l'assistant."""
        import copy as _c
        self.genre = "video"
        self.seq = _c.deepcopy(seq)
        self._maj_style_visuel()
        self._lue_avec = (self._suite(), self._niveau(), self._raccord())
        self.longueur.setCurrentIndex(1 if self.seq.get("longue") else 0)
        if self.seq.get("histoire"):
            self.c_histoire.mettre(self.seq["histoire"])
        self._remplir_cartes()
        self._remplir_plans()
        if "pas_a_pas" not in self.seq and self.seq.get("plans"):     # 1.4.26 : une création sans vidéo passe au pas à pas
            PAP.activer(self.seq, self._pas_voulu())
        self.aller(P_PLANS)
        self._maj_prix()
        self.show()
        self.raise_()
        self.etat.setText(_("De retour dans l'assistant, avec vos réglages."))

    def mode_manuel(self):
        """Ce qui est préparé, dans la fenêtre habituelle : la Séquence IA (vidéo), la Fabrique musique ou la Fabrique (intro),
        pré-remplie."""
        if self.genre == "intro" and getattr(self, "intro", None) is not None:
            self._lire_intro()
            from . import assistant_intro as AI
            self.hide()
            self.ed.window().fabrique(image=AI.logo_chemin(self.intro), texte=self.intro.get("titre") or None, onglet=0)
            return
        if self.genre == "musique" and self.musique is not None:
            self._lire_musique()
            f = I.fiche_base(self.musique)
            f["paroles"] = self.musique["elements"][2].get("texte", "") if not f.get("instrumental") else ""
            f["structure"] = ""
            f["phrase"] = ", ".join(x for x in (f.get("phrase"), " ; ".join(f"{p['nom']} {int(p['duree'])} s {p['tempo']} bpm" +
                                                                          (f" ({p['description']})" if p.get("description") else "")
                                                                          for p in self.musique["parties"])) if x)
            self.ed.fabrique_musique(fiche=f)
            self.hide()
            return
        if self.pages.currentIndex() in (P_QUI, P_PLANS):
            self._lire()
        self._garder_dans_projet()
        self.ed._sequence = None
        self.ed.sequence_ia()
        self.hide()

    def done(self, r):
        if garder_calcul(self, self._en_calcul()):
            return
        for a in ("apercu", "apercu_m", "apercu_i"):
            try:
                getattr(self, a).arreter()
            except (RuntimeError, AttributeError):
                pass
        try:
            self._minuterie_intro.stop()
        except (RuntimeError, AttributeError):
            pass
        super().done(r)


class DialogueFichesContredites(QDialog):
    """1.4.52 : ce que dit le texte, ce que montre la fiche ; corriger les descriptions d'après les fiches, ou fabriquer quand
    même, ou revenir."""

    def __init__(self, parent, a_voir):
        super().__init__(parent)
        self.setWindowTitle(_("La description contredit la fiche"))
        v = QVBoxLayout(self)
        lignes = []
        for nom, r in a_voir:
            lignes.append(f"<b>{nom}</b>")
            for c in r["contradictions"]:
                lignes.append("• " + _("{q} : le texte dit « {t} », la fiche montre « {i} »", q=c.get("quoi", ""),
                                       t=c.get("texte", ""), i=c.get("image", "")))
            if r["description_corrigee"]:
                lignes.append("<i>" + _("Proposé : {d}", d=r["description_corrigee"]) + "</i>")
        lb = QLabel("<br>".join(lignes))
        lb.setWordWrap(True)
        lb.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(lb)
        v.addWidget(aide(_("Le moteur vidéo suit souvent le texte quand il contredit l'image : mieux vaut qu'ils disent la même "
                           "chose.")))
        h = QHBoxLayout()
        h.addStretch(1)
        self.choix = ""
        for lib, val in ((_("Revenir"), ""), (_("Fabriquer quand même"), "quand_meme"),
                         (_("Corriger les descriptions d'après les fiches"), "corriger")):
            b = QPushButton(lib)
            b.clicked.connect(lambda _c=False, val=val: (setattr(self, "choix", val), self.accept()))
            h.addWidget(b)
        v.addLayout(h)

    def demander(self):
        self.exec()
        return self.choix


class DialogueCorrigerPersonne(QDialog):
    """1.4.57 : corriger une personne de la création."""

    def __init__(self, parent, p, params):
        super().__init__(parent)
        self.setWindowTitle(_("Corriger « {n} »", n=p["nom"]))
        self.quoi = ""
        v = QVBoxLayout(self)
        v.addWidget(aide(_("La description entière, telle qu'elle part dans les consignes : modifiez-la pour qu'elle dise ce que "
                           "montre la fiche.")))
        self.texte = QPlainTextEdit(p.get("description") or "")
        self.texte.setMinimumHeight(120)
        v.addWidget(self.texte)
        change = A.change_dans_bibliotheque(params, p) if p.get("biblio") else []
        if p.get("biblio"):
            lb = QLabel(_("Changé dans la bibliothèque depuis : {c}.", c=", ".join(change)) if change else
                        _("Identique à la bibliothèque."))
            lb.setWordWrap(True)
            v.addWidget(lb)
        h = QHBoxLayout()
        boutons = []
        if p.get("biblio"):
            boutons.append((_("Reprendre de la bibliothèque"), "biblio"))
        boutons += [(_("Changer le texte seulement (gratuit)"), "texte"),
                    (_("Refaire la fiche avec ce texte (environ {p})…", p=A.argent(A.PRIX_IMAGE)), "fiche")]
        for lib, val in boutons:
            b = QPushButton(lib)
            b.clicked.connect(lambda _c=False, val=val: (setattr(self, "quoi", val), self.accept()))
            h.addWidget(b)
        ba = QPushButton(_("Annuler"))
        ba.clicked.connect(self.reject)
        h.addWidget(ba)
        v.addLayout(h)
        self.resize(760, 320)

    def demander(self):
        self.exec()
        return self.quoi, self.texte.toPlainText()


def choisir_creation(parent, noms):
    """1.4.51 (Philippe, 04/12 et 05/12 : « fenêtre mal cadrée pour reprendre une création en cours ») : une liste où chaque
    création tient sur plusieurs lignes, centrée sur la fenêtre et à sa mesure (avant : une liste déroulante aussi large que
    le plus long résumé, qui débordait de l'écran). Rend (nom, ok)."""
    from PySide6.QtWidgets import QDialogButtonBox, QListWidget
    d = QDialog(parent)
    d.setWindowTitle(_("Reprendre une création en cours"))
    v = QVBoxLayout(d)
    v.addWidget(QLabel(_("Création :")))
    liste = QListWidget()
    liste.setWordWrap(True)
    liste.addItems(noms)
    liste.setCurrentRow(0)
    liste.itemDoubleClicked.connect(lambda _i: d.accept())
    v.addWidget(liste, 1)
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    v.addWidget(bb)
    ecran = (parent.screen() if parent is not None else None)
    large = min(900, int((ecran.availableGeometry().width() if ecran else 1024) * 0.8))
    d.resize(large, 360)
    # 1.4.57 (Philippe, 06/12 21h36 : « fenêtre de reprise toujours pas alignée ») : le centre est pris sur la fenêtre de
    # premier niveau visible, en coordonnées d'écran (avant : la géométrie d'un widget intérieur, relative à son parent)
    ref = parent
    while ref is not None and not ref.isVisible() and ref.parentWidget() is not None:
        ref = ref.parentWidget()
    if ref is not None:
        top = ref.window()
        centre = top.frameGeometry().center() if top.isVisible() else ref.mapToGlobal(ref.rect().center())
        if ecran is not None:
            zone = ecran.availableGeometry()
            x = min(max(zone.left(), centre.x() - large // 2), zone.right() - large)
            y = min(max(zone.top(), centre.y() - 180), zone.bottom() - 360)
        else:
            x, y = centre.x() - large // 2, centre.y() - 180
        d.move(x, y)
    if d.exec() != QDialog.Accepted or liste.currentRow() < 0:
        return "", False
    return noms[liste.currentRow()], True
