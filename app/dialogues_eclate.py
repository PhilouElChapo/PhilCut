"""1.4.250 : la fenêtre « Eclaté par Blender » (voir eclate_recette.py) : une phrase ou une photo, l'IA invente les pièces, Blender les écarte, puis l'IA
habille les images et la vidéo. Ouverte depuis la Fabrique IA et depuis l'Atelier image."""
import copy
import os
import shutil
import time

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                               QPlainTextEdit, QPushButton, QScrollArea, QSlider, QSpinBox, QVBoxLayout, QWidget)

from . import eclate_recette as E
from .cartes_assistant import aide
from .langue import _
from .taches import Tache, texte_erreur
from .widgets import ouvrir_fichier, suivre_en_fond

LIGNE = {"fond": "#000000", "ecart": 1.0, "penche": None, "hauteur": 18.0, "duree": 7, "remonter": True, "ratio": [9, 16], "niveau": "normal",
         "effets": False, "noms": False, "coupe": False, "mode": ""}


def _p(x):
    return f"{x:.2f}".replace(".", ",") + " $"


class DialogueEclate(QDialog):
    def __init__(self, parent, params, hote=None, photo=""):
        super().__init__(parent)
        self.params, self.hote, self.tache, self.taches, self.secondes = params, hote, None, [], None
        self.projet = {"texte": "", "photo": "", "reglages": dict(LIGNE), "recette": None, "images": [], "videos": []}
        self.setWindowTitle(_("Eclaté par Blender : une phrase ou une photo"))
        self.resize(980, 690)
        racine = QVBoxLayout(self)
        corps = QHBoxLayout()
        racine.addLayout(corps, 1)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        zone.setFixedWidth(430)
        w = QWidget()
        v = QVBoxLayout(w)
        zone.setWidget(w)
        corps.addWidget(zone)
        d = QVBoxLayout()
        corps.addLayout(d, 1)

        v.addWidget(self._titre(_("1. L'objet et ses pièces")))
        self.t = QPlainTextEdit()
        self.t.setAccessibleName(_("L'objet à éclater"))
        self.t.setPlaceholderText(_("ex. : une montre automatique noire et or rose, mouvement visible, engrenages, ponts, vis, rubis, spiral bleu"))
        self.t.setFixedHeight(104)
        self.t.textChanged.connect(self._maj)
        v.addWidget(self.t)
        h = QHBoxLayout()
        self.b_photo = QPushButton(_("D'après une photo…"))
        from .dialogues_images_film import menu_image
        menu_image(self.b_photo, lambda: self.choisir_photo(), lambda: self.creer_photo())
        h.addWidget(self.b_photo)
        self.vg_photo = QLabel("")
        h.addWidget(self.vg_photo)
        self.b_sans_photo = QPushButton(_("Retirer"))
        self.b_sans_photo.clicked.connect(lambda: self.mettre_photo(""))
        h.addWidget(self.b_sans_photo)
        h.addStretch(1)
        v.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Détails")))
        self.niveau = QComboBox()
        self.niveau.setAccessibleName(_("Nombre de détails"))
        for k, lib, _n in E.NIVEAUX:
            self.niveau.addItem(lib, k)
        self.niveau.setToolTip(_("Plus il y a de pièces, plus c'est convaincant ; l'IA coûte un peu plus et Blender est un peu plus long"))
        self.niveau.currentIndexChanged.connect(lambda _i: self._maj())
        h.addWidget(self.niveau, 1)
        v.addLayout(h)
        self.b_ameliorer = QPushButton(_("✨ Améliorer la phrase par l'IA ({p})", p=_p(E.PRIX_AMELIORER)))
        self.b_ameliorer.clicked.connect(lambda: self.ameliorer())
        v.addWidget(self.b_ameliorer)
        self.b_inventer = QPushButton("")
        self.b_inventer.setStyleSheet("font-weight:600")
        self.b_inventer.clicked.connect(lambda: self.inventer())
        v.addWidget(self.b_inventer)
        self.l_pieces = aide("")
        v.addWidget(self.l_pieces)
        self.remarque = QLineEdit()
        self.remarque.setPlaceholderText(_("A changer : « ajoute du bacon », « engrenages plus gros »"))
        self.remarque.setAccessibleName(_("Ce qui doit changer"))
        self.remarque.returnPressed.connect(lambda: self.corriger())
        v.addWidget(self.remarque)
        self.b_corriger = QPushButton("")
        self.b_corriger.clicked.connect(lambda: self.corriger())
        v.addWidget(self.b_corriger)
        self.b_avant = QPushButton(_("‹ Les pièces d'avant"))
        self.b_avant.setToolTip(_("Revient aux pièces d'avant la dernière demande (gratuit)"))
        self.b_avant.clicked.connect(lambda: self.revenir())
        v.addWidget(self.b_avant)

        v.addWidget(self._titre(_("2. Le mouvement (gratuit, sur ce poste)")))
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Format")))
        self.format = QComboBox()
        self.format.setAccessibleName(_("Format"))
        for lib, r in E.FORMATS:
            self.format.addItem(lib, list(r))
        h.addWidget(self.format, 1)
        h.addWidget(QLabel(_("Durée")))
        self.duree = QSpinBox()
        self.duree.setRange(4, 15)
        self.duree.setSuffix(" s")
        h.addWidget(self.duree)
        v.addLayout(h)
        self.s_ecart = self._curseur(v, _("Ecart"), 30, 200, 100, _("A gauche : les pièces serrées ; à droite : très écartées"))
        self.s_penche = self._curseur(v, _("Inclinaison"), -85, 85, -20, _("La file de pièces : au milieu elle est droite, de côté elle se couche"))
        self.s_hauteur = self._curseur(v, _("Vue"), -40, 70, 18, _("A gauche : vu d'en bas ; à droite : vu d'en haut"))
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Les pièces partent")))
        self.sens = QComboBox()
        self.sens.setAccessibleName(_("Les pièces partent"))
        for lib, k in ((_("au choix de l'IA"), ""), (_("vers le haut, en pile"), "pile"), (_("tout autour"), "autour")):
            self.sens.addItem(lib, k)
        self.sens.setToolTip(_("En pile pour un hamburger ou une montre ; tout autour pour un avion ou un moteur : les ailes de côté, l'hélice devant"))
        h.addWidget(self.sens, 1)
        v.addLayout(h)
        h = QHBoxLayout()
        self.remonter = QCheckBox(_("Il se remonte à la fin"))
        h.addWidget(self.remonter)
        self.effets = QCheckBox(_("Poussière et étincelles"))
        h.addWidget(self.effets)
        h.addStretch(1)
        v.addLayout(h)
        h = QHBoxLayout()
        self.noms = QCheckBox(_("Noms des pièces"))
        h.addWidget(self.noms)
        self.coupe = QCheckBox(_("Vue en coupe"))
        self.coupe.setToolTip(_("La moitié avant est retirée : on voit l'intérieur de chaque pièce"))
        h.addWidget(self.coupe)
        h.addStretch(1)
        self.b_fond = QPushButton(_("Couleur du fond…"))
        self.b_fond.clicked.connect(lambda: self.choisir_fond())
        h.addWidget(self.b_fond)
        v.addLayout(h)
        self.b_apercu = QPushButton(_("Aperçu : monté et ouvert"))
        self.b_apercu.clicked.connect(lambda: self.apercu())
        v.addWidget(self.b_apercu)
        v.addStretch(1)

        self.grand = QLabel(_("L'aperçu s'affichera ici."))
        self.grand.setAlignment(Qt.AlignCenter)
        self.grand.setWordWrap(True)
        self.grand.setMinimumSize(300, 220)
        self.grand.setStyleSheet("background:#000;color:#999;border-radius:6px")
        d.addWidget(self.grand, 1)
        from .dialogues_creatif import ApercuCreation
        self.lecteur = ApercuCreation(self, compact=True)
        self.lecteur.b_passage.hide()
        self.lecteur.zone_video.setFixedHeight(260)
        self.lecteur.hide()
        d.addWidget(self.lecteur, 1)
        self.liste = QListWidget()
        self.liste.setViewMode(QListWidget.IconMode)
        self.liste.setIconSize(QSize(92, 92))
        self.liste.setFixedHeight(138)
        self.liste.setWrapping(False)
        self.liste.setMovement(QListWidget.Static)
        self.liste.setAccessibleName(_("Images et vidéos de l'éclaté"))
        self.liste.currentRowChanged.connect(lambda _r: self._voir())
        d.addWidget(self.liste)

        d.addWidget(self._titre(_("3. Les images et la vidéo")))
        h = QHBoxLayout()
        self.b_images = QPushButton(_("Huit belles images (gratuit)"))
        self.b_images.setToolTip(_("Monté, il s'ouvre, ouvert, serré, vu d'en haut, vu d'en bas, en coupe, et avec les noms des pièces"))
        self.b_images.clicked.connect(lambda: self.six_images())
        h.addWidget(self.b_images)
        self.b_video = QPushButton(_("La vidéo (gratuit)"))
        self.b_video.clicked.connect(lambda: self.video())
        h.addWidget(self.b_video)
        self.qualite = QComboBox()
        self.qualite.setAccessibleName(_("Qualité de la vidéo"))
        self.qualite.addItem(_("Rapide, pour juger"), False)
        self.qualite.addItem(_("Belle, 1280 px"), True)
        self.qualite.currentIndexChanged.connect(lambda _i: self._maj())
        h.addWidget(self.qualite, 1)
        d.addLayout(h)
        self.l_temps = aide("")
        d.addWidget(self.l_temps)
        h = QHBoxLayout()
        self.b_habiller = QPushButton("")
        self.b_habiller.setStyleSheet("font-weight:600")
        self.b_habiller.clicked.connect(lambda: self.habiller())
        h.addWidget(self.b_habiller, 1)
        self.moteur = QComboBox()
        self.moteur.setAccessibleName(_("L'IA qui habille l'image"))
        for k, lib, clefs in (("nano3", "Nano Banana 3", ("clef_fal", "clef_gemini")), ("gemini", "Gemini", ("clef_gemini",)), ("grok", "Grok", ("clef_xai",))):
            if any((params.get(c) or "").strip() for c in clefs):
                self.moteur.addItem(lib, k)
        h.addWidget(self.moteur)
        d.addLayout(h)
        h = QHBoxLayout()
        self.b_poser = QPushButton(_("Ajouter à mon film"))
        self.b_poser.setToolTip(_("L'image ou la vidéo choisie arrive dans les médias du projet"))
        self.b_poser.clicked.connect(lambda: self.poser())
        h.addWidget(self.b_poser)
        self.b_noms = QPushButton(_("Ajouter les noms"))
        self.b_noms.setToolTip(_("Les noms des pièces, avec leurs traits, sur une copie de l'image ou de la vidéo choisie (gratuit)"))
        self.b_noms.clicked.connect(lambda: self.nommer())
        h.addWidget(self.b_noms)
        self.b_sous = QPushButton(_("Enregistrer sous…"))
        self.b_sous.clicked.connect(lambda: self.enregistrer_sous())
        h.addWidget(self.b_sous)
        h.addStretch(1)
        d.addLayout(h)

        h = QHBoxLayout()
        self.deja = QComboBox()
        self.deja.setAccessibleName(_("Mes éclatés"))
        self.deja.activated.connect(lambda i: self.reprendre(self.deja.itemData(i)))
        h.addWidget(self.deja)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        h.addWidget(self.etat, 1)
        self.b_arreter = QPushButton(_("Arrêter"))
        self.b_arreter.clicked.connect(lambda: self.tache and self.tache.stopper())
        h.addWidget(self.b_arreter)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        h.addWidget(b)
        racine.addLayout(h)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        self.duree.valueChanged.connect(lambda _v: self._maj())
        self.format.currentIndexChanged.connect(lambda _i: self.s_penche.setValue(-58 if self.format.currentIndex() == 2 else -20))
        self._montrer_projet()
        self._liste_deja()
        if photo:
            self.mettre_photo(photo)

    # ---- petites choses
    def _titre(self, t):
        lb = QLabel(t)
        lb.setStyleSheet("font-size:14px;font-weight:600;padding-top:4px")
        lb.setWordWrap(True)
        return lb

    def _curseur(self, v, nom, mini, maxi, val, bulle):
        h = QHBoxLayout()
        lb = QLabel(nom)
        lb.setMinimumWidth(76)
        h.addWidget(lb)
        s = QSlider(Qt.Horizontal)
        s.setRange(mini, maxi)
        s.setValue(val)
        s.setToolTip(bulle)
        s.setAccessibleName(nom)
        h.addWidget(s, 1)
        v.addLayout(h)
        return s

    def reglages(self):
        r = self.projet["reglages"]
        r.update(ecart=self.s_ecart.value() / 100.0, penche=float(self.s_penche.value()), hauteur=float(self.s_hauteur.value()), duree=self.duree.value(),
                 remonter=self.remonter.isChecked(), effets=self.effets.isChecked(), noms=self.noms.isChecked(),
                 coupe=self.coupe.isChecked(), mode=self.sens.currentData(), photo=self.projet.get("objet") or "", ratio=self.format.currentData(), niveau=self.niveau.currentData())
        return dict(r)

    def _montrer_projet(self):
        p = self.projet
        r = dict(LIGNE, **(p.get("reglages") or {}))
        p["reglages"] = r
        for w in (self.format, self.s_penche):
            w.blockSignals(True)
        self.t.setPlainText(p.get("texte") or "")
        self.niveau.setCurrentIndex(max(0, self.niveau.findData(r["niveau"])))
        self.format.setCurrentIndex(next((i for i in range(self.format.count()) if list(self.format.itemData(i)) == list(r["ratio"])), 0))
        self.s_ecart.setValue(round(100 * r["ecart"]))
        self.s_penche.setValue(round(r["penche"] if r["penche"] is not None else -20))
        self.s_hauteur.setValue(round(r["hauteur"]))
        for w in (self.format, self.s_penche):
            w.blockSignals(False)
        self.duree.setValue(int(r["duree"]))
        self.remonter.setChecked(bool(r["remonter"]))
        for w, k in ((self.effets, "effets"), (self.noms, "noms"), (self.coupe, "coupe")):
            w.setChecked(bool(r[k]))
        self.sens.setCurrentIndex(max(0, self.sens.findData(r["mode"])))
        self.mettre_photo(p.get("photo") or "")
        self._remplir()

    def _liste_deja(self):
        self.deja.clear()
        self.deja.addItem(_("Mes éclatés…"), None)
        self.deja.addItem(_("+ Nouvel éclaté"), "neuf")
        for p in E.mes_eclates()[:40]:
            titre = (p.get("recette") or {}).get("titre") or (p.get("texte") or "")[:40] or _("sans nom")
            self.deja.addItem(titre, p)
        self.deja.setCurrentIndex(0)

    def reprendre(self, p):
        self.deja.setCurrentIndex(0)
        if p is None or self.tache is not None:
            return
        self._garder()
        self.projet = {"texte": "", "photo": "", "reglages": dict(LIGNE), "recette": None, "images": [], "videos": []} if p == "neuf" else copy.deepcopy(p)
        self._montrer_projet()
        self.etat.setText("")

    def _garder(self):
        if self.projet.get("recette"):
            self.projet["texte"] = self.t.toPlainText()
            self.reglages()
            E.garder(self.projet)

    def choisir_photo(self, chemin=None):
        f = chemin or ouvrir_fichier(self, _("La photo de l'objet"), _("Images (*.png *.jpg *.jpeg *.webp)"), "images", self.params)
        if f:
            self.mettre_photo(f)

    def creer_photo(self):
        """1.4.252 : la photo de l'objet créée d'après la phrase, puis éclatée telle quelle."""
        from .dialogues_images_film import par_phrase
        return par_phrase(self, self.params, self.mettre_photo, self.t.toPlainText().strip(), True, "1:1")

    def mettre_photo(self, f):
        f = f if f and os.path.isfile(f) else ""
        if f != self.projet.get("photo"):
            self.projet["objet"] = ""                          # l'objet détouré sera refait
        self.projet["photo"] = f
        px = QPixmap(f) if f else QPixmap()
        self.vg_photo.setPixmap(px.scaled(90, 60, Qt.KeepAspectRatio, Qt.SmoothTransformation) if not px.isNull() else QPixmap())
        self.vg_photo.setVisible(bool(f))
        self.b_sans_photo.setVisible(bool(f))
        self._maj()

    def choisir_fond(self, couleur=None):
        c = couleur or QColorDialog.getColor(QColor(self.projet["reglages"].get("fond") or "#000000"), self, _("Couleur du fond"))
        if c and QColor(c).isValid():
            self.projet["reglages"]["fond"] = QColor(c).name()
            if self.projet.get("recette"):
                self.projet["recette"]["fond"] = QColor(c).name()
            self._maj()

    def _maj(self):
        if not hasattr(self, "b_arreter"):
            return
        libre, r = self.tache is None, self.projet.get("recette")
        n = self.niveau.currentData()
        self.b_inventer.setText((_("Réinventer les pièces ({p})") if r else _("Inventer les pièces ({p})")).format(p=_("environ {p}", p=_p(E.PRIX_ECRIRE[n]))))
        self.b_corriger.setText(_("Changer ({p})", p=_("environ {p}", p=_p(E.PRIX_ECRIRE[n] / 2))))
        quoi = bool(self.t.toPlainText().strip() or self.projet.get("photo"))
        self.b_inventer.setEnabled(libre and quoi)
        self.b_ameliorer.setEnabled(libre and quoi)
        for w in (self.remarque, self.b_corriger):
            w.setVisible(bool(r))
            w.setEnabled(libre)
        self.b_avant.setVisible(bool(self.projet.get("avant")))
        self.b_avant.setEnabled(libre)
        self.l_pieces.setVisible(bool(r))
        if r:
            noms = list(dict.fromkeys(p["nom"] for p in sorted(r["pieces"], key=lambda p: p["etage"])))
            self.l_pieces.setText(_("« {t} » : {n} pièces, de bas en haut : {l}.", t=r.get("titre") or _("objet"), n=len(r["pieces"]), l=", ".join(noms)))
            self.b_fond.setStyleSheet(f"border-left:14px solid {r.get('fond')}")
        for b in (self.b_apercu, self.b_images, self.b_video):
            b.setEnabled(libre and bool(r))
        self.b_arreter.setVisible(not libre)
        self.deja.setEnabled(libre)
        belle, k = bool(self.qualite.currentData()), E.nombre_images({"duree": self.duree.value()}, bool(self.qualite.currentData()))
        t = _("{k} images à rendre.", k=k)
        if self.secondes:                                     # mesuré sur l'aperçu : 560 px, 10 passes
            s = self.secondes * k * ((1280 / 560) ** 2 * 2.0 if belle else 1.25)
            t += " " + _("Sur ce poste : environ {m} min.", m=max(1, round(s / 60)))
        self.l_temps.setText(t)
        e = self.choisi()
        est_video = bool(e and e["genre"] == "video")
        if est_video:
            self.b_habiller.setText(_("Habiller la vidéo par l'IA, Muse ({p})", p=_("environ {p}", p=_p(E.prix_video(float(e.get("duree") or 7))
                                                                                                     + (0 if self._habillee() else E.PRIX_HABILLER)))))
            self.b_habiller.setToolTip(_("Les formes et le mouvement de Blender, l'aspect de l'image habillée (faite d'abord si elle manque)"))
        else:
            self.b_habiller.setText(_("Habiller l'image par l'IA ({p})", p=_("environ {p}", p=_p(E.PRIX_HABILLER))))
            self.b_habiller.setToolTip(_("L'image choisie devient une vraie photo ; chaque pièce garde sa place"))
        self.b_habiller.setEnabled(libre and bool(e and r) and not e.get("habille") and self.moteur.count() > 0)
        self.moteur.setVisible(self.moteur.count() > 0)
        self.b_poser.setVisible(bool(self.hote and getattr(self.hote, "ajouter", None)))
        self.b_poser.setEnabled(libre and bool(e))
        self.b_sous.setEnabled(libre and bool(e))
        self.b_noms.setEnabled(libre and bool(r and e) and not (e or {}).get("noms") and bool((e or {}).get("places") or (e or {}).get("donnees")))

    # ---- images et vidéos
    def _remplir(self, choisir=None):
        self.liste.blockSignals(True)
        self.liste.clear()
        for genre in ("images", "videos"):
            self.projet[genre] = [e for e in self.projet.get(genre) or [] if os.path.isfile(e["fichier"])]
            for e in self.projet[genre]:
                it = QListWidgetItem(QIcon(e.get("vignette") or e["fichier"]), e["nom"])
                it.setData(Qt.UserRole, e)
                it.setToolTip(e["nom"])
                self.liste.addItem(it)
        r = next((i for i in range(self.liste.count()) if self.liste.item(i).data(Qt.UserRole)["fichier"] == choisir), self.liste.count() - 1)
        self.liste.setCurrentRow(r)
        self.liste.blockSignals(False)
        self._voir()

    def choisi(self):
        it = self.liste.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _habillee(self):
        """L'image ouverte déjà habillée des pièces actuelles : elle sert d'aspect à la vidéo (gratuit)."""
        e = self.choisi()
        voulu = (e or {}).get("vignette")
        return next((x["fichier"] for x in reversed(self.projet["images"]) if x.get("habille") and x.get("source") == voulu), "") if voulu else ""

    def _voir(self):
        e = self.choisi()
        est_video = bool(e and e["genre"] == "video")
        self.lecteur.setVisible(est_video)
        self.grand.setVisible(not est_video)
        if est_video and not getattr(self, "_test_sans_lecteur", False):
            self.lecteur.charger(e["fichier"], video=True)
        elif not est_video:
            self._arreter_lecture()
            if e:
                self._poser_image(e["fichier"])
            else:
                self.grand.setPixmap(QPixmap())
                self.grand.setText(_("L'aperçu s'affichera ici."))
        self._maj()

    def _poser_image(self, f):
        px = QPixmap(f)
        if not px.isNull():
            self.grand.setPixmap(px.scaled(self.grand.size() - QSize(8, 8), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        e = self.choisi() if hasattr(self, "liste") else None
        if e and e["genre"] == "image":
            self._poser_image(e["fichier"])

    # ---- calculs
    def _lancer(self, travail, texte, fin):
        if self.tache is not None:
            return None
        t = self.tache = Tache(travail, _("Eclaté par Blender"))
        self.taches.append(t)
        suivre_en_fond(self, t, texte)
        self.etat.setText(texte + "…")
        t.progression.connect(lambda f, tx="": self.etat.setText(f"{texte} : {tx or ''} {int(f * 100)} %"), Qt.QueuedConnection)

        def fini(r, err):
            try:
                self.tache = None
                if err or r is None:
                    arret = t.arret or isinstance(err, InterruptedError)
                    self.etat.setText(_("Arrêté.") if arret or not err else "✕ " + texte_erreur(err)[:400])
                else:
                    self.etat.setText("")
                    fin(r)
                self._maj()
            except RuntimeError:                              # la fenêtre n'existe plus
                pass
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()
        self._maj()
        return t

    def _blender(self):
        from . import blender as BL
        if BL.trouver(self.params) or getattr(self, "_test_oui", False):
            return True
        return QMessageBox.question(self, _("Blender"), _("Blender n'est pas encore sur ce poste. L'installer maintenant depuis "
                                                          "blender.org (gratuit, environ {t} Mo) ?", t=BL.TAILLE_MO)) == QMessageBox.Yes

    def _avec_blender(self, faire):
        """Le calcul, Blender installé d'abord s'il manque (accord déjà donné)."""
        params = self.params

        def travail(t):
            from . import blender as BL
            if not BL.trouver(params):
                BL.installer(lambda f, tx="": t.avancer(0.5 * f, tx), lambda: t.arret)
            return faire(t)
        return travail

    def ameliorer(self):
        texte, n, photo, params = self.t.toPlainText(), self.niveau.currentData(), self.projet.get("photo"), self.params
        self._lancer(lambda t: E.ameliorer(params, texte, n, photo), _("L'IA précise l'objet et ses pièces"), self._proposer)

    def _proposer(self, neuf):
        from .cartes_assistant import choisir_proposition
        choix = self._test_choix(neuf) if hasattr(self, "_test_choix") else choisir_proposition(self, self.t.toPlainText(), neuf)
        if choix is not None:
            self.t.setPlainText(choix)

    def _recue(self, r):
        if self.projet.get("recette"):
            self.projet["avant"] = (self.projet.get("avant") or [])[-8:] + [self.projet["recette"]]
            r["fond"] = self.projet["recette"].get("fond") or r["fond"]
        self.projet["recette"] = r
        self._suivre(r.get("reglages") or {}, r.get("vue"))
        self._garder()
        self._maj()
        self.apercu()

    def _suivre(self, regl, vue=None):
        """Ce que la phrase demandait (noms, poussière, sens…) et l'angle de la photo se retrouvent dans les réglages."""
        if vue is not None and "hauteur" not in regl and self.projet.get("objet"):
            regl = dict(regl, hauteur=vue)
        for k, w in (("effets", self.effets), ("noms", self.noms), ("coupe", self.coupe), ("remonter", self.remonter)):
            if k in regl:
                w.setChecked(bool(regl[k]))
        for k, w, f in (("ecart", self.s_ecart, 100), ("penche", self.s_penche, 1), ("hauteur", self.s_hauteur, 1)):
            if k in regl:
                w.setValue(round(regl[k] * f))
        if "duree" in regl:
            self.duree.setValue(max(4, int(regl["duree"])))
        if "penche" not in regl and self.projet["recette"].get("mode") == "autour":
            self.s_penche.setValue(0)

    def _recette(self):
        """Les pièces actuelles, avec le sens choisi ici."""
        r = self.projet["recette"]
        return dict(r, mode=self.sens.currentData()) if self.sens.currentData() else r

    def inventer(self):
        if not self._blender():
            return
        texte, n, photo, params = self.t.toPlainText(), self.niveau.currentData(), self.projet.get("photo"), self.params
        objet = self.projet.get("objet")

        def travail(t):
            o = objet if objet and os.path.isfile(objet) else ""
            if photo and not o:
                t.avancer(0.1, _("L'objet est détouré (gratuit)…"))
                o = E.detourer(photo, E.dossier_eclates())
            t.avancer(0.2, _("L'IA écrit chaque pièce…"))
            return o, E.ecrire(params, texte, n, o or None)

        def fin(x):
            self.projet["objet"] = x[0]
            self._recue(x[1])
        self._lancer(travail, _("L'IA invente les pièces"), fin)

    def corriger(self):
        rem, r = self.remarque.text().strip(), self.projet.get("recette")
        if not rem or not r:
            return
        n, photo, params = self.niveau.currentData(), self.projet.get("objet") or None, self.params

        def fin(neuve):
            self.remarque.clear()
            self._recue(neuve)
        self._lancer(lambda t: E.corriger(params, r, rem, n, photo), _("L'IA change les pièces"), fin)

    def revenir(self):
        if self.projet.get("avant") and self.tache is None:
            self.projet["recette"] = self.projet["avant"].pop()
            self._garder()
            self.apercu()

    def _images(self, belles):
        r = self.projet.get("recette")
        if not r or not self._blender():
            return
        from .creations import dossier
        r = self._recette()
        regl, params, d, t0 = self.reglages(), self.params, dossier(), time.time()

        def fin(im):
            if not belles:
                self.secondes = max(0.2, (time.time() - t0 - 4) / 2)
                self.projet["images"] = [e for e in self.projet["images"] if not e.get("apercu")]
            neuves = [{"genre": "image", "nom": nom, "fichier": f, "apercu": not belles, "places": p,
                       "noms": nom == _("Ouvert, avec les noms") or bool(not belles and regl["noms"] and nom == _("Ouvert"))} for nom, f, p in im]
            self.projet["images"] += neuves
            self._garder()
            self._remplir(neuves[min(2, len(neuves) - 1)]["fichier"] if belles else neuves[-1]["fichier"])
            self.etat.setText(_("✓ Aperçu prêt. Réglez l'écart, l'inclinaison et la vue, puis refaites-le : c'est gratuit.") if not belles else
                              _("✓ Huit images prêtes."))
        self._lancer(self._avec_blender(lambda t: E.images(params, r, regl, d, belles, t.avancer, lambda: t.arret)),
                     _("Blender rend les images") if belles else _("Blender prépare l'aperçu"), fin)

    def apercu(self):
        self._images(False)

    def six_images(self):
        self._images(True)

    def video(self):
        r = self.projet.get("recette")
        if not r or not self._blender():
            return
        from .creations import dossier
        regl, params, belle = self.reglages(), self.params, bool(self.qualite.currentData())
        r = self._recette()
        sortie = os.path.join(dossier(), f"eclate_{int(time.time() * 1000)}.mp4")

        def fin(rv):
            f, ouverte = rv["fichier"], rv["ouverte"]
            n = sum(1 for e in self.projet["videos"]) + 1
            self.projet["videos"].append({"genre": "video", "nom": _("Vidéo {n}", n=n), "fichier": f, "vignette": ouverte, "duree": regl["duree"],
                                          "nu": rv["nu"], "donnees": rv["donnees"], "noms": bool(regl["noms"])})
            self._garder()
            self._remplir(f)
            self.etat.setText(_("✓ Vidéo prête."))
        self._lancer(self._avec_blender(lambda t: E.video(params, r, regl, sortie, belle, t.avancer, lambda: t.arret)), _("Blender filme l'éclaté"), fin)

    def _accord(self, texte):
        if getattr(self, "_test_oui", False):
            return True
        return QMessageBox.question(self, _("Habiller par l'IA"), texte) == QMessageBox.Yes

    def habiller(self):
        e, r = self.choisi(), self.projet.get("recette")
        if not e or not r or self.tache is not None:
            return
        from .creations import dossier
        r = self._recette()
        photo, params, mot, d, n = self.projet.get("objet") or self.projet.get("photo"), self.params, self.moteur.currentData(), dossier(), int(time.time() * 1000)
        if e["genre"] == "image":
            if not self._accord(_("« {n} » devient une vraie photo avec {m}, environ {p}. Continuer ?", n=e["nom"], m=self.moteur.currentText(),
                                  p=_p(E.PRIX_HABILLER))):
                return
            self._lancer(lambda t: E.habiller_image(params, r, e["fichier"], os.path.join(d, f"eclate_reel_{n}.png"), photo, mot),
                         _("L'IA habille l'image"), lambda f: self._image_habillee(f, e))
            return
        if not (params.get("clef_fal") or "").strip():
            self.etat.setText(_("Il faut une clef fal.ai : Edition › Préférences › IA."))
            return
        deja = self._habillee()
        total = E.prix_video(float(e.get("duree") or 7)) + (0 if deja else E.PRIX_HABILLER)
        if not self._accord(_("Muse Video 2 refait cette vidéo en vraie matière : les formes et le mouvement de Blender, l'aspect de l'image habillée. "
                              "Environ {p}. Continuer ?", p=_p(total))):
            return

        def travail(t):
            habillee = deja
            if not habillee:
                t.avancer(0.03, _("D'abord l'image ouverte…"))
                habillee = E.habiller_image(params, r, e["vignette"], os.path.join(d, f"eclate_reel_{n}.png"), photo, mot)
            f = E.habiller_video(params, r, e.get("nu") or e["fichier"], habillee, os.path.join(d, f"eclate_reel_{n}.mp4"), photo,
                                 lambda fr, tx="": t.avancer(0.1 + 0.8 * fr, tx), lambda: t.arret)
            if e.get("noms") and os.path.isfile(e.get("donnees") or ""):          # les noms se posent après l'IA, jamais avant
                f = E.nommer(f, e["donnees"], r, os.path.splitext(f)[0] + "_noms.mp4", lambda fr, tx="": t.avancer(0.9 + 0.1 * fr, tx), lambda: t.arret)
            return habillee, f

        def fin(rv):
            habillee, f = rv
            if not deja:
                self._noter_habillee(habillee, {"fichier": e["vignette"], "nom": _("Ouvert")})
            self.projet["videos"].append(dict(e, nom=e["nom"] + " ✨", fichier=f, habille=True))
            self._garder()
            self._remplir(f)
            self.etat.setText(_("✓ Vidéo habillée. Celle de Blender reste à côté."))
        self._lancer(travail, _("Muse habille la vidéo"), fin)

    def _noter_habillee(self, f, e):
        self.projet["images"].append({"genre": "image", "nom": e["nom"] + " ✨", "fichier": f, "habille": True, "source": e["fichier"],
                                      **({"places": e["places"]} if e.get("places") else {})})

    def _image_habillee(self, f, e):
        self._noter_habillee(f, e)
        self._garder()
        self._remplir(f)
        self.etat.setText(_("✓ Image habillée. Celle de Blender reste à côté."))

    def nommer(self):
        """Une copie avec les noms des pièces ; l'original reste."""
        from . import effets_eclate as EE
        e, r = self.choisi(), self.projet.get("recette")
        if not e or not r or self.tache is not None:
            return
        base, ext = os.path.splitext(e["fichier"])
        sortie = f"{base}_noms{ext}"
        if e["genre"] == "image":
            travail = lambda t: EE.nommer_image(e["fichier"], e["places"], r, sortie)      # noqa: E731
        else:
            travail = lambda t: E.nommer(e["fichier"], e["donnees"], r, sortie, t.avancer, lambda: t.arret)      # noqa: E731

        def fin(f):
            self.projet["images" if e["genre"] == "image" else "videos"].append(dict(e, nom=e["nom"] + " " + _("(noms)"), fichier=f, noms=True, apercu=False))
            self._garder()
            self._remplir(f)
        self._lancer(travail, _("Les noms des pièces"), fin)

    # ---- sorties
    def poser(self):
        e = self.choisi()
        if e and self.hote and getattr(self.hote, "ajouter", None):
            self.hote.ajouter(e["fichier"])
            self.etat.setText(_("✓ « {n} » est dans les médias du projet.", n=e["nom"]))

    def enregistrer_sous(self, chemin=None):
        from .widgets import enregistrer_fichier
        e = self.choisi()
        if not e:
            return
        ext = os.path.splitext(e["fichier"])[1]
        f = chemin or enregistrer_fichier(self, _("Enregistrer sous"), _("éclaté") + ext, f"*{ext}", "images", self.params)
        if f:
            shutil.copy2(e["fichier"], f)
            self.etat.setText(_("✓ Enregistré : {f}", f=f))

    def _arreter_lecture(self):
        try:
            self.lecteur.arreter()
        except (AttributeError, RuntimeError):
            pass

    def closeEvent(self, ev):
        from .widgets import garder_calcul
        self._arreter_lecture()
        self._garder()
        if garder_calcul(self, self.tache is not None):
            ev.ignore()
            return
        super().closeEvent(ev)
