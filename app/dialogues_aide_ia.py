"""Fenêtre « Demander à l'aide » (1.1.12) : une discussion avec une IA qui connaît PhilCut (voir aide_ia).

Non bloquante, à côté du film ; « Réduire » toujours là. Chaque réponse peut montrer les menus (« Montrez-moi »), ouvrir
l'outil (« Le faire pour moi ») ou passer une phrase à « Dites-le en clair ». Rien ne part sans un clic sur « Envoyer ».
"""
import html

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QTextBrowser,
                               QVBoxLayout, QWidget)

from . import aide_ia as AI
from .langue import _
from .taches import Tache, texte_erreur

EXEMPLE = _("Comment rallonger un plan à partir d'une photo ?")


class DialogueAideIA(QDialog):
    def __init__(self, fenetre, question=""):
        super().__init__(fenetre)
        self.fenetre = fenetre
        self.params = fenetre.params
        self.setWindowTitle(_("Demander à l'aide"))
        self.setWindowFlag(Qt.WindowMinimizeButtonHint, True)
        self.resize(620, 680)
        self.historique = []                # [(question, réponse en texte)]
        self.derniere = None
        self.tache = None
        self._test_envoi = None             # essais : fonction (consignes, texte, images, niveau) -> réponse
        self._test_pilote = None            # essais : idem, pour le pilotage étape par étape
        self._attente_pilote = 900
        v = QVBoxLayout(self)
        intro = QLabel(_("Posez votre question comme à un formateur : l'aide lit les menus de PhilCut, ses guides et ce qui est à "
                         "l'écran, puis vous montre où cliquer. Rien n'est envoyé avant « Envoyer »."))
        intro.setWordWrap(True)
        v.addWidget(intro)
        self.fil = QTextBrowser()
        self.fil.setOpenLinks(False)
        v.addWidget(self.fil, 1)
        # 1.4.94 : le pas à pas — l'aide montre ET fait chaque étape, comme un formateur à côté
        self.pas = QWidget()
        vp = QVBoxLayout(self.pas)
        vp.setContentsMargins(0, 0, 0, 0)
        self.l_pas = QLabel("")
        self.l_pas.setWordWrap(True)
        self.l_pas.setStyleSheet("font-weight:600")
        vp.addWidget(self.l_pas)
        hp = QHBoxLayout()
        self.b_prec = QPushButton("◀")
        self.b_prec.setToolTip(_("Etape précédente"))
        self.b_prec.clicked.connect(lambda: self.aller(self.n_pas - 1))
        hp.addWidget(self.b_prec)
        self.b_montrer_pas = QPushButton(_("Montrez-moi"))
        self.b_montrer_pas.clicked.connect(self.montrer_pas)
        hp.addWidget(self.b_montrer_pas)
        self.b_faire_pas = QPushButton("▶ " + _("Faites-le pour moi"))
        self.b_faire_pas.setStyleSheet("font-weight:600")
        self.b_faire_pas.clicked.connect(self.faire_pas)
        hp.addWidget(self.b_faire_pas)
        self.b_tout = QPushButton("⏩ " + _("Tout faire"))
        self.b_tout.setToolTip(_("L'aide enchaîne les étapes qu'elle peut faire ; elle s'arrête quand c'est à vous (un fichier à "
                                 "choisir, un résultat à regarder). Toute dépense reste demandée par la fenêtre, prix affiché."))
        self.b_tout.clicked.connect(self.tout_faire)
        hp.addWidget(self.b_tout)
        self.b_suiv = QPushButton(_("Suivante") + " ▶")
        self.b_suiv.clicked.connect(lambda: self.aller(self.n_pas + 1))
        hp.addWidget(self.b_suiv)
        hp.addStretch(1)
        vp.addLayout(hp)
        v.addWidget(self.pas)
        self.pas.hide()
        # 1.4.98 : l'assistante pilote PhilCut avec vous, une étape à la fois (« Suivant » à chaque fois)
        self.pilote = QWidget()
        vq = QVBoxLayout(self.pilote)
        vq.setContentsMargins(0, 0, 0, 0)
        self.l_pil = QLabel("")
        self.l_pil.setWordWrap(True)
        self.l_pil.setStyleSheet("font-weight:600")
        vq.addWidget(self.l_pil)
        self.zone_choix = QWidget()
        from .widgets import FluxLayout as FluxLayout_
        self.flux_choix = FluxLayout_(self.zone_choix, marge=0, espace=4)
        vq.addWidget(self.zone_choix)
        hq = QHBoxLayout()
        self.b_pil_montrer = QPushButton(_("Montrez-moi"))
        self.b_pil_montrer.clicked.connect(self.pil_montrer)
        hq.addWidget(self.b_pil_montrer)
        self.b_pil_suiv = QPushButton(_("Suivant") + " ▶")
        self.b_pil_suiv.setStyleSheet("font-weight:600")
        self.b_pil_suiv.setToolTip(_("PhilCut fait l'étape (sauf un bouton payant : c'est vous qui cliquez), relit l'écran et "
                                     "demande l'étape d'après à l'IA"))
        self.b_pil_suiv.clicked.connect(self.pil_suivant)
        hq.addWidget(self.b_pil_suiv)
        self.b_pil_stop = QPushButton(_("Arrêter"))
        self.b_pil_stop.clicked.connect(self.pil_arreter)
        hq.addWidget(self.b_pil_stop)
        hq.addStretch(1)
        vq.addLayout(hq)
        v.addWidget(self.pilote)
        self.pilote.hide()
        self.mission, self.faites, self.tour, self.questions = "", [], None, []
        self.n_pas, self._enchainer = 0, False
        from PySide6.QtCore import QTimer
        self._veille = QTimer(self)                 # l'utilisateur a fait l'étape lui-même : on passe à la suivante
        self._veille.timeout.connect(self._surveiller)
        self.zone_actions = QWidget()
        from .widgets import FluxLayout
        self.flux = FluxLayout(self.zone_actions, marge=0, espace=4)
        v.addWidget(self.zone_actions)
        self.question = QPlainTextEdit(question)
        self.question.setPlaceholderText(EXEMPLE)
        self.question.setMaximumHeight(84)
        v.addWidget(self.question)
        h = QHBoxLayout()
        self.capture = QCheckBox(_("Joindre ce que je vois (capture de PhilCut)"))
        self.capture.setToolTip(_("Une image de la fenêtre de PhilCut (et de la fenêtre de travail ouverte) part avec la question : "
                                  "l'aide voit où vous en êtes"))
        self.capture.setChecked(bool(self.params.get("aide_ia_capture", True)))
        self.capture.toggled.connect(lambda on: (self.params.__setitem__("aide_ia_capture", on), self._maj_prix()))
        h.addWidget(self.capture, 1)
        self.piloter = QCheckBox(_("Piloter avec moi, étape par étape"))
        self.piloter.setToolTip(_("L'aide agit dans PhilCut une étape à la fois : vous cliquez « Suivant » à chaque fois. Elle ne "
                                  "clique jamais un bouton payant : elle vous le montre."))
        self.piloter.setChecked(bool(self.params.get("aide_ia_piloter", False)))
        self.piloter.toggled.connect(lambda on: self.params.__setitem__("aide_ia_piloter", on))
        h.addWidget(self.piloter)
        self.b_envoyer = QPushButton(_("Envoyer"))
        self.b_envoyer.setStyleSheet("font-weight:600")
        self.b_envoyer.setToolTip(_("Ctrl + Entrée"))
        self.b_envoyer.clicked.connect(self.envoyer)
        h.addWidget(self.b_envoyer)
        v.addLayout(h)
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.envoyer)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Répondre avec")))
        from . import assistant_creation as A
        self.niveau = QComboBox()
        for k, lib in A.niveaux(self.params):
            self.niveau.addItem(lib, k)
        self.niveau.setCurrentIndex(max(0, self.niveau.findData(self.params.get("aide_ia_niveau") or "")))
        self.niveau.currentIndexChanged.connect(lambda _i: (self.params.__setitem__("aide_ia_niveau", self.niveau.currentData()),
                                                            self._maj_prix()))
        h.addWidget(self.niveau, 1)
        self.l_prix = QLabel("")
        h.addWidget(self.l_prix)
        v.addLayout(h)
        from .credit_ia import LignesCredit
        self.credits = LignesCredit(self.params, ["anthropic", "google"], self)
        v.addWidget(self.credits)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        self.credits.surveiller(self.etat)
        h = QHBoxLayout()
        b = QPushButton(_("Nouvelle discussion"))
        b.clicked.connect(self.nouvelle)
        h.addWidget(b)
        b = QPushButton(_("Guides pas à pas…"))
        b.setToolTip(_("Les cas concrets déjà écrits, sans IA"))
        b.clicked.connect(lambda: self.fenetre.guides())
        h.addWidget(b)
        h.addStretch(1)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        h.addWidget(b)
        v.addLayout(h)
        self._accueil()
        self._maj_prix()

    # ------------------------------------------------------------------ affichage
    def _accueil(self):
        self.fil.setHtml("<p style='color:#888'>" + html.escape(_("Exemples : « {a} », « {b} », « {c} »",
                         a=EXEMPLE, b=_("Comment garder les mêmes musiciens dans tous mes clips ?"),
                         c=_("Où changer le moteur vidéo de l'assistant ?"))) + "</p>")

    def _ed(self):
        return self.fenetre.editeur_courant()

    def _maj_prix(self):
        niveau = self.niveau.currentData()
        if niveau == "locale":
            self.l_prix.setText(_("gratuit"))
            return
        c = AI.prix_question(self.params, niveau, 60000 if not self.historique else 9000, 1 if self.capture.isChecked() else 0)
        self.l_prix.setText(_("environ {p} $ la question", p=f"{max(c, 0.01):.2f}".replace(".", ",")))
        self.l_prix.setToolTip(_("Indicatif : le manuel de PhilCut part avec la première question ; les suivantes coûtent moins "
                                 "(il est gardé en cache par le service). Facturé sur votre clef."))

    def nouvelle(self):
        if self.tache is not None and self.tache.isRunning():
            return
        self.historique = []
        self.derniere = None
        self._actions(None)
        self._accueil()
        self.etat.setText("")
        self._maj_prix()

    def _ajouter(self, qui, texte, couleur):
        if not self.historique and self.derniere is None and qui == _("Vous"):
            self.fil.clear()
        self.fil.append(f"<p><b style='color:{couleur}'>{html.escape(qui)}</b><br>{texte}</p>")
        self.fil.verticalScrollBar().setValue(self.fil.verticalScrollBar().maximum())

    @staticmethod
    def texte_reponse(r):
        """La réponse en HTML : texte, étapes numérotées (chemins en gras), ce qui manque."""
        out = [html.escape(r["reponse"]).replace("\n", "<br>")] if r["reponse"] else []
        if r["etapes"]:
            out.append("<ol>" + "".join(f"<li>{html.escape(e['texte'])}" + (" 👁" if e["montrer"] else "") + "</li>"
                                         for e in r["etapes"]) + "</ol>")
        if r["manque"]:
            out.append("<i>" + html.escape(_("Pas encore dans PhilCut : {m}", m=r["manque"])) + "</i>")
        return "".join(out)

    @staticmethod
    def texte_brut(r):
        lignes = [r["reponse"]] + [f"{k}. {e['texte']}" for k, e in enumerate(r["etapes"], 1)]
        if r["manque"]:
            lignes.append("Manque : " + r["manque"])
        return "\n".join(x for x in lignes if x)

    def _actions(self, r):
        while self.flux.count():
            it = self.flux.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self._enchainer = False
        self._veille.stop()
        if not r:
            self.pas.hide()
            return
        if any(e["montrer"] for e in r["etapes"]):
            self.pas.show()
            self.aller(0)
        else:
            self.pas.hide()
        if r["dites_le"] and self._ed() is not None:
            b = QPushButton(_("Dites-le en clair : « {p} »", p=r["dites_le"][:60]))
            b.setToolTip(_("PhilCut montre les actions ; rien n'est fait avant « Faire »"))
            b.clicked.connect(lambda _c=False, p=r["dites_le"]: self._ed().dites_le(p))
            self.flux.addWidget(b)

    # ------------------------------------------------------------------ 1.4.94 : pas à pas
    def _etapes(self):
        return (self.derniere or {}).get("etapes") or []

    @staticmethod
    def _cible_texte(m):
        if not m:
            return ""
        if m.get("menu"):
            return " › ".join(m["menu"])
        if m.get("clic_droit"):
            return _("Clic droit sur le plan") + " › " + " › ".join(m["clic_droit"])
        if m.get("volet"):
            return _("Volet des effets") + (f" : {m['chercher']}" if m.get("chercher") else "")
        for g in ("bouton", "champ", "liste", "onglet", "ligne"):
            if m.get(g):
                return f"« {m[g]} »"
        return ""

    def aller(self, n):
        et = self._etapes()
        if not et:
            return
        self.n_pas = max(0, min(len(et) - 1, n))
        e = et[self.n_pas]
        self.l_pas.setText(_("Etape {k}/{n} : {t}", k=self.n_pas + 1, n=len(et), t=e["texte"]))
        self.b_prec.setEnabled(self.n_pas > 0)
        self.b_suiv.setEnabled(self.n_pas < len(et) - 1)
        self.b_montrer_pas.setEnabled(bool(e["montrer"]))
        self.b_montrer_pas.setToolTip(self._cible_texte(e["montrer"]))
        self.b_faire_pas.setEnabled(bool(e.get("faire") and e["montrer"]))
        self.b_tout.setEnabled(any(x.get("faire") for x in et[self.n_pas:]))
        self._suivante_visible_avant = self._suivante_visible()
        self._veille.start(700)

    def _suivante_visible(self):
        from . import aide_pilote as AP
        et = self._etapes()
        if self.n_pas + 1 >= len(et):
            return False
        m = et[self.n_pas + 1]["montrer"] or {}
        return any(m.get(g) for g in AP.GENRES_CIBLE) and AP.visible(m, (self,))

    def _surveiller(self):
        """L'utilisateur a fait l'étape lui-même (la fenêtre de l'étape suivante vient de s'ouvrir) : on avance."""
        try:
            if not self.pas.isVisible() or self._enchainer:
                return
            if not self._suivante_visible_avant and self._suivante_visible():
                self.aller(self.n_pas + 1)
                self.etat.setText(_("✓ Vu : on passe à l'étape suivante."))
        except RuntimeError:
            self._veille.stop()

    def montrer_pas(self):
        et = self._etapes()
        if et and et[self.n_pas]["montrer"]:
            self._montrer(et[self.n_pas]["montrer"])

    def faire_pas(self):
        """Fait l'étape en cours ; renvoie True si c'est fait (et passe à la suivante)."""
        et = self._etapes()
        if not et:
            return False
        e = et[self.n_pas]
        if not (e.get("faire") and e["montrer"]):
            return False
        ok = AI.faire(self.fenetre, self._ed(), e["montrer"])
        if not ok:
            self.etat.setText(_("Je ne trouve pas {c} ici : faites l'étape d'avant, ou « Montrez-moi ».",
                                c=self._cible_texte(e["montrer"])))
            return False
        self.etat.setText(_("✓ Etape {k} faite.", k=self.n_pas + 1))
        if self.n_pas < len(et) - 1:
            self.aller(self.n_pas + 1)
        return True

    def tout_faire(self):
        """Enchaîne les étapes faisables, une toutes les 0,8 s (le temps qu'une fenêtre s'ouvre) ; s'arrête quand c'est à
        l'utilisateur ou quand un élément manque."""
        from PySide6.QtCore import QTimer
        self._enchainer = True

        def suite(essais=0):
            if not self._enchainer:
                return
            et = self._etapes()
            if not et:
                return
            e = et[self.n_pas]
            if not e.get("faire"):
                self._enchainer = False
                self.etat.setText(_("A vous pour cette étape ; « Suivante » quand c'est fait."))
                self.montrer_pas()
                return
            dernier = self.n_pas == len(et) - 1
            if self.faire_pas():
                if dernier:
                    self._enchainer = False
                    self.etat.setText(_("✓ Toutes les étapes sont faites."))
                    return
                QTimer.singleShot(800, suite)
            elif essais < 4:                         # la fenêtre de l'étape d'avant met un instant à s'ouvrir
                QTimer.singleShot(700, lambda: suite(essais + 1))
            else:
                self._enchainer = False
        suite()

    def _montrer(self, m):
        if not AI.montrer(self.fenetre, self._ed(), m):
            self.etat.setText(_("Je n'ai pas pu ouvrir ce menu ici (ouvrez d'abord un projet avec un plan, puis réessayez)."))

    def _faire(self, m):
        if AI.faire(self.fenetre, self._ed(), m):
            self.etat.setText(_("✓ Ouvert : suivez les étapes, l'aide reste à côté."))
        else:
            self.etat.setText(_("Je n'ai pas pu le faire ici : utilisez « Montrez-moi »."))

    # ------------------------------------------------------------------ envoi
    def envoyer(self):
        q = self.question.toPlainText().strip()
        if not q or (self.tache is not None and self.tache.isRunning()):
            return
        if self.piloter.isChecked():
            self.question.clear()
            if self.mission and self.tour is not None and not self.tour["fini"]:
                self.pil_repondre(q)                        # réponse à sa question, ou précision en cours de route
            else:
                self.pil_commencer(q)
            return
        niveau = self.niveau.currentData() or "claude"
        ed = self._ed()
        try:
            consignes, texte = AI.preparer(self.fenetre, ed, self.params, q, self.historique, niveau)
            images = AI.capture(self.fenetre) if self.capture.isChecked() else []
        except Exception as err:                      # lire les menus ne doit jamais empêcher de poser la question
            self.etat.setText("✕ " + texte_erreur(err))
            return
        self._ajouter(_("Vous"), html.escape(q).replace("\n", "<br>"), "#2a7de1")
        self.question.clear()
        self.b_envoyer.setEnabled(False)
        self.etat.setText(_("L'aide lit le manuel de PhilCut et prépare sa réponse…"))
        envoi = self._test_envoi or (lambda c, t, i, n: AI.envoyer(self.params, c, t, i, n))
        self.tache = Tache(lambda _t: envoi(consignes, texte, images, niveau), _("Aide"))
        self.tache.lier(self)
        self.tache.progression.connect(lambda f, t: self.etat.setText(t) if t else None)
        self.tache.fini.connect(lambda r, e, q_=q: self._fin(q_, r, e))
        self.tache.start()

    def _fin(self, q, r, err):
        self.b_envoyer.setEnabled(True)
        if err is not None:
            self.etat.setText("✕ " + texte_erreur(err))
            self.credits.signaler(texte_erreur(err))
            self.question.setPlainText(q)
            return
        r = AI.lire_reponse(r)
        retires = AI.verifier(r, self.fenetre, self._ed())
        self.derniere = r
        self.historique.append((q, self.texte_brut(r)))
        self._ajouter(_("Aide"), self.texte_reponse(r), "#1a9e5a")
        self._actions(r)
        self.etat.setText(_("{n} chemin(s) cité(s) par l'IA introuvable(s) dans les menus : pas de bouton pour eux.", n=retires)
                          if retires else "")
        self._maj_prix()

    # ------------------------------------------------------------------ 1.4.98 : l'assistante pilote, une étape à la fois
    def pil_commencer(self, mission):
        self.pas.hide()
        self.mission, self.faites, self.questions, self.tour = mission, [], [], None
        self._ajouter(_("Vous"), html.escape(mission).replace("\n", "<br>"), "#2a7de1")
        self._pil_demander()

    def pil_repondre(self, texte):
        q = (self.tour or {}).get("question") or ""
        if q:
            self.questions.append((q, texte))
        else:
            self.faites.append(f"L'utilisateur précise : {texte}")
        self._ajouter(_("Vous"), html.escape(texte), "#2a7de1")
        self._pil_demander(reponse=texte)

    def pil_arreter(self):
        self.mission, self.tour = "", None
        self.pilote.hide()
        self.etat.setText(_("Pilotage arrêté. Ecrivez une nouvelle demande quand vous voulez."))

    def _pil_demander(self, reponse=None):
        if self.tache is not None and self.tache.isRunning():
            return
        niveau = self.niveau.currentData() or "claude"
        from . import aide_pilotage as AP
        try:
            consignes, texte = AP.preparer(self.fenetre, self._ed(), self.params, self.mission, self.faites, reponse,
                                           self.questions, niveau)
            images = AI.capture(self.fenetre) if self.capture.isChecked() else []
        except Exception as err:       # noqa: BLE001
            self.etat.setText("✕ " + texte_erreur(err))
            return
        self.pilote.show()
        self.b_pil_suiv.setEnabled(False)
        self.b_envoyer.setEnabled(False)
        self.l_pil.setText(_("L'assistante regarde l'écran et prépare l'étape suivante…"))
        envoi = self._test_pilote or (lambda c, t, i, n: AP.envoyer(self.params, c, t, i, n))
        self.tache = Tache(lambda _t: envoi(consignes, texte, images, niveau), _("Aide"))
        self.tache.lier(self)
        self.tache.progression.connect(lambda f, t: self.etat.setText(t) if t else None)
        self.tache.fini.connect(self._pil_fin)
        self.tache.start()

    def _pil_fin(self, r, err):
        self.b_envoyer.setEnabled(True)
        self.b_pil_suiv.setEnabled(True)
        if err is not None:
            self.etat.setText("✕ " + texte_erreur(err))
            self.credits.signaler(texte_erreur(err))
            self.l_pil.setText(_("Pas de réponse de l'IA. « Suivant » pour réessayer."))
            self.tour = {"dire": "", "etape": None, "question": "", "choix": [], "fini": False, "_erreur": True}
            return
        from . import aide_pilotage as AP
        t = AP.lire_tour(r)
        e = t["etape"]
        if e and e["montrer"] and not AI.chemin_valide(self.fenetre, self._ed(), e["montrer"]):
            e["montrer"], e["faire"] = None, False
        self.tour = t
        bouts = [html.escape(t["dire"])] if t["dire"] else []
        if t["question"]:
            bouts.append("<b>" + html.escape(t["question"]) + "</b>")
        if bouts:
            self._ajouter(_("Aide"), "<br>".join(bouts), "#1a9e5a")
        while self.flux_choix.count():
            it = self.flux_choix.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for c in t["choix"] if t["question"] else []:
            b = QPushButton(c)
            b.clicked.connect(lambda _c=False, c_=c: self.pil_repondre(c_))
            self.flux_choix.addWidget(b)
        self.b_pil_montrer.setEnabled(bool(e and e["montrer"]))
        if t["fini"]:
            self.l_pil.setText("✓ " + _("C'est fait. Une autre demande ? Ecrivez-la en bas."))
            self.b_pil_suiv.setEnabled(False)
            self.b_pil_montrer.setEnabled(False)
            self.mission = ""
        elif t["question"]:
            self.l_pil.setText(_("Une question avant de continuer : cliquez un choix, ou écrivez votre réponse puis « Envoyer »."))
            self.b_pil_suiv.setEnabled(False)
        elif e:
            if e.get("payant"):
                self.l_pil.setText(_("A vous : {t} C'est payant, la fenêtre affiche le prix ; cliquez vous-même, puis « Suivant ».",
                                     t=e["texte"]))
                if e["montrer"]:
                    self._montrer(e["montrer"])
            elif e.get("faire"):
                self.l_pil.setText(_("Etape suivante : {t}", t=e["texte"]))
            else:
                self.l_pil.setText(_("A vous : {t} Puis « Suivant ».", t=e["texte"]))
        else:
            self.l_pil.setText(_("L'assistante n'a pas proposé d'étape. « Suivant » pour réessayer, ou précisez en bas."))
        self._maj_prix()

    def pil_montrer(self):
        e = (self.tour or {}).get("etape")
        if e and e["montrer"]:
            self._montrer(e["montrer"])

    def pil_suivant(self):
        """Fait l'étape en cours (si elle est faisable et gratuite), la note avec ce qui s'est passé, demande la suivante."""
        if not self.mission:
            return
        t = self.tour or {}
        e = t.get("etape")
        if e:
            if e.get("faire") and not e.get("payant"):
                from . import aide_pilote as APi
                m = e["montrer"]
                if any(m.get(g) for g in APi.GENRES_CIBLE):
                    fait = APi.faire(m, exclure=(self,))
                else:
                    fait = _("ouvert") if AI.faire(self.fenetre, self._ed(), m) else None
                if fait:
                    self.faites.append(f"{e['texte']} → réussi ({fait})")
                    self.etat.setText("✓ " + str(fait))
                else:
                    self.faites.append(f"{e['texte']} → ECHEC : élément introuvable à l'écran")
                    self.etat.setText(_("Je n'ai pas trouvé {c} : je demande une autre façon de faire.",
                                        c=self._cible_texte(m)))
            else:
                self.faites.append(f"{e['texte']} → à faire par l'utilisateur (il dit que c'est fait)")
        from PySide6.QtCore import QTimer
        self.b_pil_suiv.setEnabled(False)
        QTimer.singleShot(self._attente_pilote, self._pil_demander)  # le temps qu'une fenêtre s'ouvre

    def en_calcul(self):
        return self.tache is not None and self.tache.isRunning()

    def a_garder(self):
        return bool(self.historique)

    def closeEvent(self, ev):
        from .widgets import garder_calcul
        if garder_calcul(self, self.en_calcul()):
            ev.ignore()
            return
        super().closeEvent(ev)


def ouvrir(fenetre, question=""):
    """Une seule fenêtre d'aide ; une question passée est écrite (pas envoyée : rien ne part sans clic)."""
    from .widgets import non_bloquante
    d = non_bloquante(fenetre, "aide_ia", lambda: DialogueAideIA(fenetre, question))
    if question and not d.question.toPlainText().strip():
        d.question.setPlainText(question)
    return d
