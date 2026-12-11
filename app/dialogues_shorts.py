"""Shorts et résumé (1.4.66) : chercher les passages (paroles, action, IA), les cocher et les revoir, créer les projets."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QRadioButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from . import shorts as SH
from .langue import _
from .taches import Tache, texte_erreur


def _tc(t):
    m, s = divmod(max(0.0, t), 60)
    return f"{int(m)}:{int(s):02d}"


class DialogueShorts(QDialog):
    def __init__(self, ed):
        super().__init__(ed)
        self.ed = ed
        self.setWindowTitle(_("Shorts ou résumé"))
        self.resize(820, 640)
        self.taches = []
        self.passages = []
        self.ph = []
        v = QVBoxLayout(self)
        aide = QLabel(_("PhilCut cherche les meilleurs passages du film. Chaque passage se coche, se renomme et se revoit (▶ le lit dans "
                        "l'aperçu). « Créer » fait de nouveaux projets : le film d'origine ne change pas."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        g = QGridLayout()
        self.r_shorts = QRadioButton(_("Plusieurs Shorts (9:16, 20 à 60 s, recadrés sur la personne, sous-titres, titre d'accroche)"))
        self.r_resume = QRadioButton(_("Un résumé pour YouTube (16:9, dans l'ordre de l'histoire, avec chapitres)"))
        self.r_shorts.setChecked(True)
        bg = QButtonGroup(self)
        bg.addButton(self.r_shorts)
        bg.addButton(self.r_resume)
        self.nb = QSpinBox()
        self.nb.setRange(1, 10)
        self.nb.setValue(3)
        self.nb.setSuffix(_(" Shorts"))
        self.duree = QComboBox()
        for m in (1, 2, 3, 5):
            self.duree.addItem(_("{m} min", m=m), m * 60)
        self.duree.setCurrentIndex(1)
        g.addWidget(self.r_shorts, 0, 0)
        g.addWidget(self.nb, 0, 1)
        g.addWidget(self.r_resume, 1, 0)
        g.addWidget(self.duree, 1, 1)
        v.addLayout(g)
        hs = QHBoxLayout()
        hs.addWidget(QLabel(_("Choisir d'après :")))
        self.c_paroles = QCheckBox(_("Les paroles"))
        self.c_action = QCheckBox(_("L'action"))
        self.c_ia = QCheckBox(_("L'IA (lit ce qui est dit ; payant, confirmé)"))
        for c in (self.c_paroles, self.c_action, self.c_ia):
            c.setChecked(True)
            hs.addWidget(c)
        hs.addStretch(1)
        v.addLayout(hs)
        self.c_recadrer = QCheckBox(_("Recadrer sur la personne (suivi sur ce poste, plus long)"))
        self.c_recadrer.setChecked(True)
        v.addWidget(self.c_recadrer)
        self.b_chercher = QPushButton(_("Chercher les passages"))
        self.b_chercher.clicked.connect(self.chercher)
        v.addWidget(self.b_chercher)
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        v.addWidget(self.zone, 1)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        hb = QHBoxLayout()
        hb.addStretch(1)
        b_ann = QPushButton(_("Fermer"))
        b_ann.clicked.connect(self.reject)
        self.b_creer = QPushButton(_("Créer"))
        self.b_creer.setDefault(True)
        self.b_creer.setEnabled(False)
        self.b_creer.clicked.connect(self.creer)
        hb.addWidget(b_ann)
        hb.addWidget(self.b_creer)
        v.addLayout(hb)
        self.r_shorts.toggled.connect(lambda on: self.c_recadrer.setEnabled(on))

    def _tache(self, f, titre, fin):
        t = Tache(f, titre)
        self.taches.append(t)
        t.progression.connect(lambda fr, txt: self.etat.setText(f"{txt or titre} ({int(fr * 100)} %)"))
        t.fini.connect(lambda r, e: (self.etat.setText(_("✕ {e}", e=texte_erreur(e))), self._occupe(False)) if e else fin(r))
        t.start()

    def _occupe(self, oui):
        self.b_chercher.setEnabled(not oui)
        self.b_creer.setEnabled(not oui and bool(self.passages))

    def chercher(self):
        from . import ia
        par_ia = self.c_ia.isChecked()
        if par_ia:
            ms = ia.moteurs_pilote(self.ed.params)
            if not ms:
                self.etat.setText(_("✕ Aucune clef d'IA cloud : décochez « L'IA », ou Edition › Préférences › IA."))
                return
            if not ia.confirmer_cout(self, self.ed.params, 6000, 0, _("Choisir les passages"), moteurs_choisis=ms):
                return
        projet, params = self.ed.projet, self.ed.params
        shorts, n, cible = self.r_shorts.isChecked(), self.nb.value(), float(self.duree.currentData())
        paroles, act = self.c_paroles.isChecked(), self.c_action.isChecked()
        self._occupe(True)

        def faire(t):
            t.avancer(0.02, _("Ce qui est dit (transcription sur ce poste)…"))
            ph = SH.phrases(projet, params, progression=lambda f, nom="": t.avancer(0.02 + 0.6 * f, _("Transcription : {n}", n=nom)))
            t.avancer(0.65, _("L'action (son, coupes, mouvements)…"))
            prof = SH.action(projet)
            if par_ia and ph:
                t.avancer(0.75, _("L'IA choisit les passages…"))
                ps = SH.par_ia(projet, params, ph, prof, "shorts" if shorts else "resume", n, cible)
            elif shorts:
                t.avancer(0.8, _("Les plans nets…"))
                cands = SH.avec_nettete(projet, SH.candidats(projet, ph, prof, paroles=paroles or not act, act=act), 4 * n,
                                        arret=lambda: t.arret)
                ps = SH.choisir(cands, n)
            else:
                ps = SH.pour_resume(projet, ph, prof, cible)
            return ph, ps

        def fin(r):
            self.ph, self.passages = r
            self._occupe(False)
            self.remplir()
            self.etat.setText(_("{n} passage(s) trouvé(s).", n=len(self.passages)) if self.passages else
                              _("Aucun passage trouvé : le film est peut-être trop court, ou sans paroles (cochez « L'action »)."))
        self._tache(faire, _("Shorts ou résumé"), fin)

    def remplir(self):
        w = QWidget()
        vl = QVBoxLayout(w)
        self.lignes = []
        for p in self.passages:
            f = QFrame()
            f.setFrameShape(QFrame.StyledPanel)
            h = QHBoxLayout(f)
            cb = QCheckBox(f"{_tc(p['debut'])} → {_tc(p['fin'])} ({p['fin'] - p['debut']:.0f} s)")
            cb.setChecked(True)
            titre = QLineEdit(p.get("titre", ""))
            titre.setPlaceholderText(_("Titre (accroche du Short, chapitre du résumé)"))
            lb = QLabel(p.get("raison", ""))
            lb.setStyleSheet("color:#999")
            b = QPushButton("▶")
            b.setToolTip(_("Lire ce passage dans l'aperçu"))
            b.setFixedWidth(34)
            b.clicked.connect(lambda _c=False, p=p: self.revoir(p))
            h.addWidget(cb)
            h.addWidget(titre, 1)
            h.addWidget(lb)
            h.addWidget(b)
            vl.addWidget(f)
            self.lignes.append((cb, titre, p))
        vl.addStretch(1)
        self.zone.setWidget(w)
        self.b_creer.setEnabled(bool(self.passages))

    def revoir(self, p):
        self.ed.aller_a(p["debut"])
        if not getattr(self.ed.apercu, "en_lecture", False):
            self.ed.lecture_auto()

    def choisis(self):
        return [dict(p, titre=t.text().strip()) for cb, t, p in self.lignes if cb.isChecked()]

    def creer(self):
        ps = self.choisis()
        if not ps:
            return
        projet, ph, shorts, recadrer = self.ed.projet, self.ph, self.r_shorts.isChecked(), self.c_recadrer.isChecked()
        nom0 = projet.nom
        self._occupe(True)

        def faire(t):
            if not shorts:
                t.avancer(0.3, _("Assemblage du résumé…"))
                return [SH.projet_resume(projet, ps, ph, _("{n} — résumé", n=nom0))]
            out = []
            for i, p in enumerate(ps):
                t.avancer(i / len(ps), _("Short {i} sur {n}…", i=i + 1, n=len(ps)))
                out.append(SH.projet_short(projet, p, ph, _("{n} — Short {i}", n=nom0, i=i + 1), recadrer,
                                           progression=lambda f, i=i: t.avancer((i + f) / len(ps), _("Short {i} : recadrage sur la personne…", i=i + 1)),
                                           arret=lambda: t.arret))
            return out

        def fin(projets):
            f = self.ed.window()
            for p in projets:
                p.modifie = True
                if hasattr(f, "ajouter_onglet"):
                    f.ajouter_onglet(p)
            if not shorts and projets and projets[0].d.get("chapitres"):
                from PySide6.QtWidgets import QApplication
                txt = SH.texte_chapitres(projets[0].d["chapitres"])
                QApplication.clipboard().setText(txt)
                msg = _("Résumé créé dans un nouvel onglet. Chapitres copiés pour la description YouTube :\n{c}", c=txt)
            else:
                msg = _("{n} Short(s) créé(s), chacun dans un nouvel onglet.", n=len(projets))
            ed = f.editeur_courant() if hasattr(f, "editeur_courant") else None
            if hasattr(f, "publier"):
                (ed or self.ed).encart.suivre_message(msg, (_("Publier sur YouTube…"), lambda: f.publier()), 60000)
            else:
                (ed or self.ed).encart.message(msg, 12000)
            self.accept()
        self._tache(faire, _("Shorts ou résumé"), fin)

    def done(self, r):
        for t in self.taches:
            if t.isRunning():
                t.arret = True
                t.wait(30000)
        super().done(r)
