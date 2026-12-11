"""1.4.53 : la fenêtre du Labo Grok (voir labo_grok.py)."""
import html
import os
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QHBoxLayout, QInputDialog, QLabel,
                               QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from . import labo_grok as L
from .cartes_assistant import aide
from .langue import _
from .taches import Tache, texte_erreur
from .widgets import fenetre_de_travail, ouvrir_fichier, ouvrir_fichiers, suivre_en_fond

FILTRE = "Images (*.png *.jpg *.jpeg *.webp *.bmp)"


def vignette(chemin, h=56):
    lb = QLabel()
    p = QPixmap(chemin) if chemin and os.path.exists(chemin) else QPixmap()
    if not p.isNull():
        lb.setPixmap(p.scaledToHeight(h, Qt.SmoothTransformation))
    lb.setToolTip(chemin or "")
    return lb


class DialogueLaboGrok(QDialog):
    def __init__(self, fenetre, params):
        super().__init__(fenetre)
        self.fenetre, self.params = fenetre, params
        self.setWindowTitle(_("Labo Grok : essayer une vidéo"))
        self.depart, self.fin = "", ""
        self.cles = []                                # [(image, temps)]
        self.tache, self.video = None, ""
        racine = QVBoxLayout(self)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)       # 1.4.82 : jamais de défilement horizontal
        w = QWidget()
        v = QVBoxLayout(w)
        zone.setWidget(w)
        racine.addWidget(zone, 1)
        v.addWidget(aide(_(
            "Un essai tout à la main : vous voyez exactement ce qui part chez Grok. Conseils (de Grok lui-même et de nos essais) : "
            "2 à 4 photos nettes par personne, de face ou de trois quarts ; une vidéo de 6 à 8 s ; deux ou trois phrases, sans "
            "décrire le visage ; et pour un moment précis (la rencontre), une image clé à cet instant, composée d'abord. Le texte "
            "ne doit pas contredire l'image de départ (un manteau demandé, un pull sur l'image : Grok garde l'image).")))

        # image de départ, dernière image
        self.l_depart, self.l_fin = QHBoxLayout(), QHBoxLayout()
        self.l_depart._garder = self.l_fin._garder = True    # refaites à la volée (1.4.82 : pas de mise en flux)
        for titre, lay, quoi in ((_("Image de départ (<IMAGE_0>, épinglée)"), self.l_depart, "depart"),
                                 (_("Dernière image (facultatif)"), self.l_fin, "fin")):
            v.addWidget(QLabel("<b>" + html.escape(titre) + "</b>"))      # 1.4.82 : <IMAGE_0> était pris pour une balise
            v.addLayout(lay)
            self._rangee_image(quoi)

        # instants clés
        v.addWidget(QLabel("<b>" + _("Instants clés (4 au plus) : une image à un moment précis") + "</b>"))
        self.l_cles = QVBoxLayout()
        self.l_cles._garder = True                    # rangées refaites à la volée : pas de mise en flux
        v.addLayout(self.l_cles)
        h = QHBoxLayout()
        for lib, fn in ((_("Ajouter une image clé…"), self._ajouter_cle), (_("Composer une image clé…"), self._composer_cle)):
            b = QPushButton(lib)
            b.clicked.connect(fn)
            h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)

        # références
        v.addWidget(QLabel("<b>" + html.escape(_("Références (14 au plus) : <IMAGE_1>, <IMAGE_2>… dans cet ordre")) + "</b>"))
        self.t_refs = QTableWidget(0, 3)
        self.t_refs.setHorizontalHeaderLabels([_("Image"), _("Rôle"), _("Nom (le même pour les photos d'une personne)")])
        self.t_refs.horizontalHeader().setStretchLastSection(True)
        self.t_refs.verticalHeader().setDefaultSectionSize(60)
        self.t_refs.setMinimumHeight(170)
        v.addWidget(self.t_refs)
        h = QHBoxLayout()
        for lib, fn in ((_("Ajouter des images…"), self._ajouter_refs), (_("Retirer"), self._retirer_ref),
                        ("▲", lambda: self._deplacer_ref(-1)), ("▼", lambda: self._deplacer_ref(1))):
            b = QPushButton(lib)
            b.clicked.connect(fn)
            h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        from .widgets import CaseLongue
        self.accord = CaseLongue(_("Les personnes réelles de ces images, c'est moi, ou elles m'ont donné leur accord (jamais une "
                                  "personne connue)"))
        v.addWidget(self.accord)

        # consigne
        v.addWidget(QLabel("<b>" + _("Ce qui se passe (deux ou trois phrases, en français ; nommez les personnes comme dans le "
                                     "tableau)") + "</b>"))
        self.action = QPlainTextEdit()
        self.action.setMaximumHeight(80)
        v.addWidget(self.action)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Caméra")))
        self.camera = QLineEdit()
        self.camera.setPlaceholderText(_("ex. plan moyen, la caméra suit la femme, fixe à la fin"))
        h.addWidget(self.camera, 1)
        v.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Durée (s)")))
        self.duree = QSpinBox()
        self.duree.setRange(1, 15)
        self.duree.setValue(L.DUREE_CONSEILLEE)
        h.addWidget(self.duree)
        h.addWidget(QLabel(_("Format")))
        self.format = QComboBox()
        for f in ("9:16", "16:9"):
            self.format.addItem(f, f)
        h.addWidget(self.format)
        h.addWidget(QLabel(_("Modèle")))
        self.modele = QComboBox()
        from . import generateurs_video as GV
        for ident in L.MODELES:
            m = GV.modele(ident, self.params)
            if m:
                self.modele.addItem(f"{m['nom']} ({m['prix_s']:.2f} $/s)", ident)
        h.addWidget(self.modele)
        self.son = QCheckBox(_("Son de Grok"))
        h.addWidget(self.son)
        h.addStretch(1)
        v.addLayout(h)
        b = QPushButton(_("Écrire la consigne anglaise ↓"))
        b.clicked.connect(self.ecrire)
        v.addWidget(b)
        v.addWidget(QLabel(_("Ce qui part chez Grok (modifiable ; traduction du français ci-dessus)")))
        self.anglais = QPlainTextEdit()
        self.anglais.setMinimumHeight(110)
        v.addWidget(self.anglais)
        for x in (self.duree, self.modele):
            (x.valueChanged if hasattr(x, "valueChanged") else x.currentIndexChanged).connect(lambda *_a: self._maj_prix())

        # essais précédents
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Essais précédents")))
        self.liste_essais = QComboBox()
        h.addWidget(self.liste_essais, 1)
        b = QPushButton(_("Reprendre"))
        b.clicked.connect(self._reprendre)
        h.addWidget(b)
        v.addLayout(h)
        self._remplir_essais()

        # bas
        from .credit_ia import LigneCredit
        self.credit = LigneCredit(self.params, "xai", self, compact=True)
        racine.addWidget(self.credit)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        racine.addWidget(self.etat)
        h = QHBoxLayout()
        self.b_generer = QPushButton(_("Générer…"))
        self.b_generer.clicked.connect(self.generer)
        h.addWidget(self.b_generer)
        self.b_ouvrir = QPushButton(_("Ouvrir la vidéo"))
        self.b_ouvrir.clicked.connect(self._ouvrir)
        self.b_importer = QPushButton(_("Mettre dans le projet"))
        self.b_importer.clicked.connect(self._importer)
        for b in (self.b_ouvrir, self.b_importer):
            b.setEnabled(False)
            h.addWidget(b)
        h.addStretch(1)
        bf = QPushButton(_("Fermer"))
        bf.clicked.connect(self.close)
        h.addWidget(bf)
        racine.addLayout(h)
        self.resize(980, 720)
        fenetre_de_travail(self, lambda: DialogueLaboGrok(fenetre, params).show())
        from .widgets import en_flux
        en_flux(self)                                 # 1.4.82 : rangées qui vont à la ligne, rien de coupé ni hors fenêtre
        self._maj_prix()

    # ---------------------------------------------------------------- images
    def _rangee_image(self, quoi):
        lay = self.l_depart if quoi == "depart" else self.l_fin
        while lay.count():
            it = lay.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        chemin = self.depart if quoi == "depart" else self.fin
        lay.addWidget(vignette(chemin))
        lay.addWidget(QLabel(os.path.basename(chemin) if chemin else _("aucune")), 1)
        for lib, fn in ((_("Choisir…"), lambda: self._choisir(quoi)), (_("Composer…"), lambda: self._composer(quoi)),
                        (_("Retirer"), lambda: self._poser(quoi, ""))):
            b = QPushButton(lib)
            b.clicked.connect(fn)
            lay.addWidget(b)

    def _poser(self, quoi, chemin):
        if quoi == "depart":
            self.depart = chemin
        else:
            self.fin = chemin
        self._rangee_image(quoi)
        self._maj_prix()

    def _choisir(self, quoi):
        f = ouvrir_fichier(self, _("Choisir une image"), FILTRE, "images", self.params)
        if f:
            self._poser(quoi, f)

    def _ajouter_cle(self, chemin=None):
        if not chemin:
            chemin = ouvrir_fichier(self, _("Image clé"), FILTRE, "images", self.params)
        if not chemin:
            return
        if len(self.cles) >= L.MAX_CLES:
            self.etat.setText(_("4 instants clés au plus."))
            return
        t = round(self.duree.value() * (len(self.cles) + 1) / (L.MAX_CLES + 1), 1)
        self.cles.append([chemin, t])
        self._remplir_cles()

    def _remplir_cles(self):
        while self.l_cles.count():
            it = self.l_cles.takeAt(0)
            lay = it.layout()
            if lay is not None:
                while lay.count():
                    x = lay.takeAt(0)
                    if x.widget():
                        x.widget().deleteLater()
        for k, (chemin, t) in enumerate(self.cles):
            h = QHBoxLayout()
            h.addWidget(vignette(chemin))
            h.addWidget(QLabel(os.path.basename(chemin)), 1)
            h.addWidget(QLabel(_("à")))
            s = QDoubleSpinBox()
            s.setRange(0.1, 14.9)
            s.setSingleStep(0.5)
            s.setSuffix(" s")
            s.setValue(float(t))
            s.valueChanged.connect(lambda val, k=k: self.cles[k].__setitem__(1, val))
            h.addWidget(s)
            b = QPushButton(_("Retirer"))
            b.clicked.connect(lambda _c=False, k=k: (self.cles.pop(k), self._remplir_cles(), self._maj_prix()))
            h.addWidget(b)
            self.l_cles.addLayout(h)
        self._maj_prix()

    def _ajouter_refs(self):
        fichiers = ouvrir_fichiers(self, _("Images de référence"), FILTRE, "images", self.params)
        for f in fichiers:
            if self.t_refs.rowCount() >= L.MAX_REFS:
                self.etat.setText(_("{m} références au plus.", m=L.MAX_REFS))
                break
            self._ligne_ref({"image": f, "role": "personne", "nom": ""})
        self._maj_prix()

    def _ligne_ref(self, r):
        t = self.t_refs
        i = t.rowCount()
        t.insertRow(i)
        t.setCellWidget(i, 0, vignette(r["image"]))
        it = QTableWidgetItem("")
        it.setData(Qt.UserRole, r["image"])
        t.setItem(i, 0, it)
        c = QComboBox()
        for role in L.ROLES:
            c.addItem(L.NOMS_ROLES[role], role)
        c.setCurrentIndex(max(0, c.findData(r.get("role", "personne"))))
        t.setCellWidget(i, 1, c)
        t.setItem(i, 2, QTableWidgetItem(r.get("nom", "")))

    def _refs(self):
        t, res = self.t_refs, []
        for i in range(t.rowCount()):
            res.append({"image": t.item(i, 0).data(Qt.UserRole), "role": t.cellWidget(i, 1).currentData(),
                        "nom": (t.item(i, 2).text() if t.item(i, 2) else "").strip()})
        return res

    def _remettre_refs(self, refs):
        self.t_refs.setRowCount(0)
        for r in refs:
            self._ligne_ref(r)

    def _retirer_ref(self):
        r = self.t_refs.currentRow()
        if r >= 0:
            self.t_refs.removeRow(r)
            self._maj_prix()

    def _deplacer_ref(self, sens):
        refs, r = self._refs(), self.t_refs.currentRow()
        if r < 0 or not 0 <= r + sens < len(refs):
            return
        refs[r], refs[r + sens] = refs[r + sens], refs[r]
        self._remettre_refs(refs)
        self.t_refs.setCurrentCell(r + sens, 2)

    # ---------------------------------------------------------------- composer une image (départ, clé, fin)
    def _composer(self, quoi):
        self._composer_image(lambda chemin: self._poser(quoi, chemin))

    def _composer_cle(self):
        self._composer_image(self._ajouter_cle)

    def _composer_image(self, poser):
        """Une image composée d'après les références (et l'image de départ) : la rencontre, le moment voulu ; on la regarde
        avant de payer la vidéo."""
        from . import ia
        from .assistant_creation import argent, compositeur, PRIX_IMAGE
        texte, ok = QInputDialog.getMultiLineText(self, _("Composer une image"), _(
            "Ce que montre l'image (en français ; nommez les personnes comme dans le tableau). Exemple : « Philippe attend près "
            "du grand yacht blanc ; la femme blonde arrive vers lui en souriant ; lumière dorée du soir »."))
        if not ok or not texte.strip():
            return
        moteur = compositeur({}, self.params)
        refs = self._refs()
        images = ([self.depart] if self.depart else []) + [r["image"] for r in refs]
        legendes = ((["the starting image: same place and light"] if self.depart else [])
                    + [L.lignes_images(False, [r])[0].split(" ", 2)[-1] for r in refs])
        place = ia.max_refs_image(self.params, moteur)
        if QMessageBox.question(self, _("Composer une image"), _(
                "Composée par {m} avec {n} image(s) de référence ; environ {p}. Continuer ?",
                m="Grok Imagine Image" if moteur == "grok" else "Gemini", n=min(place, len(images)), p=argent(PRIX_IMAGE))) \
                != QMessageBox.Yes:
            return
        from . import sequence_ia as Q
        params, fmt = self.params, self.format.currentData()
        sortie = os.path.join(L.dossier(), "images", time.strftime("%Y%m%d_%H%M%S") + ".png")
        os.makedirs(os.path.dirname(sortie), exist_ok=True)

        def travail(_t):
            en = Q._anglais(texte, True)
            octets = ia.generer_image_refs(params, en + " Photorealistic, natural proportions, everyone exactly as in their "
                                           "reference images.", images[:place], format_=fmt, legendes=legendes[:place],
                                           moteur=moteur)
            with open(sortie, "wb") as f:
                f.write(octets)
            return sortie

        self._lancer(travail, _("Composition de l'image"), lambda r: (poser(r), self.etat.setText(_(
            "Image composée : regardez-la (survol de la vignette pour le chemin) avant de payer la vidéo."))))

    # ---------------------------------------------------------------- consigne, prix
    def ecrire(self):
        from . import sequence_ia as Q
        texte, camera = self.action.toPlainText().strip(), self.camera.text().strip()
        if not texte:
            self.etat.setText(_("Écrivez d'abord ce qui se passe."))
            return
        refs, depart, cles = self._refs(), self.depart, list(self.cles)

        def travail(_t):
            return L.consigne(depart, refs, Q._anglais(texte, True), Q._anglais(camera, True) if camera else "", cles)
        self._lancer(travail, _("Traduction de la consigne"), lambda r: self.anglais.setPlainText(r))

    def _nb_images(self):
        return self.t_refs.rowCount() + len(self.cles) + (1 if self.depart else 0) + (1 if self.fin else 0)

    def _maj_prix(self):
        from .assistant_creation import argent
        p = L.prix(self.params, self.modele.currentData(), self.duree.value(), self._nb_images())
        self.b_generer.setText(_("Générer ({p})…", p=argent(p)))

    # ---------------------------------------------------------------- génération
    def generer(self):
        from .assistant_creation import argent
        refs, cles = self._refs(), [(c, t) for c, t in self.cles]
        duree = self.duree.value()
        souci = L.verifier(duree, self.depart, refs, cles, self.fin)
        if souci:
            self.etat.setText("✕ " + souci)
            return
        if any(r["role"] == "personne" for r in refs) and not self.accord.isChecked():
            self.etat.setText("✕ " + _("Cochez la case d'accord : les personnes réelles sont vous, ou d'accord."))
            return
        prompt = self.anglais.toPlainText().strip()
        if not prompt:
            self.etat.setText(_("Cliquez d'abord « Écrire la consigne anglaise » (et relisez-la)."))
            return
        ident = self.modele.currentData()
        p = L.prix(self.params, ident, duree, self._nb_images())
        if getattr(self, "_test_oui", None) is None and QMessageBox.question(self, _("Générer"), _(
                "Envoyer cet essai à Grok ? Environ {p} débités sur votre compte xAI (une vidéo de {d} s, {n} image(s)).",
                p=argent(p), d=duree, n=self._nb_images())) != QMessageBox.Yes:
            return
        quand = time.strftime("%Y%m%d_%H%M%S")
        sortie = os.path.join(L.dossier(), f"essai_{quand}.mp4")
        params, depart, fin, fmt, son = self.params, self.depart, self.fin, self.format.currentData(), self.son.isChecked()
        essai = {"quand": quand, "depart": depart, "fin": fin, "cles": cles, "refs": refs,
                 "action": self.action.toPlainText(), "camera": self.camera.text(), "anglais": prompt, "duree": duree,
                 "format": fmt, "modele": ident, "son": son, "prix": p, "video": sortie}
        L.garder_essai(essai)

        def travail(t):
            return L.generer(params, ident, prompt, sortie, duree, fmt, depart, refs, cles, fin, son, t.avancer,
                             t.arret_demande)

        def fin_(r):
            self.video = r or sortie
            self.b_ouvrir.setEnabled(True)
            self.b_importer.setEnabled(True)
            self.credit.montrer("xai") if hasattr(self.credit, "montrer") else None
            self.etat.setText(_("Vidéo prête : {f}. « Ouvrir la vidéo » pour la regarder ; l'essai est gardé dans « Essais "
                                "précédents ».", f=os.path.basename(self.video)))
            self._remplir_essais()
        self._lancer(travail, _("Vidéo Grok (Labo)"), fin_)

    def _lancer(self, travail, texte, fin):
        t = Tache(travail, _("Labo Grok"))
        self.tache = t
        suivre_en_fond(self, t, texte)
        self.etat.setText(texte + "…")
        t.progression.connect(lambda f, tx="": self.etat.setText(f"{texte} : {tx or ''} {int(f * 100)} %"), Qt.QueuedConnection)

        def fini(r, err):
            try:
                if err:
                    self.etat.setText("✕ " + texte_erreur(err)[:300])
                    return
                fin(r)
            except RuntimeError:
                pass
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()

    def _ouvrir(self):
        if self.video and os.path.exists(self.video):
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.video))

    def _importer(self):
        if not (self.video and os.path.exists(self.video)):
            return
        ed = self.fenetre.editeur_courant() if hasattr(self.fenetre, "editeur_courant") else None
        if ed is None and hasattr(self.fenetre, "_editeur_ou_nouveau"):
            ed = self.fenetre._editeur_ou_nouveau()
        if ed is not None:
            ed.importer([self.video])
            self.etat.setText(_("La vidéo est dans les médias du projet."))

    # ---------------------------------------------------------------- essais
    def _remplir_essais(self):
        self.liste_essais.clear()
        for e in L.essais():
            ok = "✓" if os.path.exists(e.get("video", "")) else "…"
            self.liste_essais.addItem(f"{ok} {e['quand'][:8]} {e['quand'][9:11]}h{e['quand'][11:13]} · "
                                      f"{(e.get('action') or '')[:70]}", e["quand"])

    def _reprendre(self):
        q = self.liste_essais.currentData()
        e = next((x for x in L.essais() if x.get("quand") == q), None)
        if not e:
            return
        self._poser("depart", e.get("depart", ""))
        self._poser("fin", e.get("fin", ""))
        self.cles = [list(c) for c in e.get("cles", [])]
        self._remplir_cles()
        self._remettre_refs(e.get("refs", []))
        self.action.setPlainText(e.get("action", ""))
        self.camera.setText(e.get("camera", ""))
        self.anglais.setPlainText(e.get("anglais", ""))
        self.duree.setValue(int(e.get("duree", L.DUREE_CONSEILLEE)))
        self.format.setCurrentIndex(max(0, self.format.findData(e.get("format", "9:16"))))
        self.modele.setCurrentIndex(max(0, self.modele.findData(e.get("modele"))))
        self.son.setChecked(bool(e.get("son")))
        self.video = e.get("video", "")
        ok = os.path.exists(self.video)
        self.b_ouvrir.setEnabled(ok)
        self.b_importer.setEnabled(ok)
        self.etat.setText(_("Essai repris : changez une chose à la fois, puis « Générer » pour comparer."))
