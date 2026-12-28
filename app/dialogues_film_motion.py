"""1.4.192 : fenêtre « Motion long, comme un film » : un seul texte, découpé en plans par l'IA, fabriqués un par un.

Chaque plan se lit, se corrige et se refait seul ; le suivant repart de la dernière image. Le prix est sur le bouton, et rien ne part sans
clic. L'état (plans, vidéos déjà payées) est gardé à chaque changement : « Fabrique IA › Reprendre une création en cours »."""
import os

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QProgressBar, QPushButton, QScrollArea, QSpinBox, QSplitter, QVBoxLayout, QWidget)

from . import film_motion as F
from .grand_apercu import avec_image
from .langue import _
from .taches import Tache, texte_erreur
from .widgets import CaseLongue, FluxLayout, choisir_clair, marquer_etat


def _prix(p):
    return f"{p:.2f}".replace(".", ",")


class DialogueFilmMotion(QDialog):
    def __init__(self, ed, film):
        super().__init__(ed)
        from .dialogues_creatif import ApercuCreation
        self.ed, self.params, self.film = ed, ed.params, film
        self.tache, self.taches, self._charge, self._motion, self._suite_auto = None, [], False, None, False
        self.nouvelle = None                    # pas de « Repartir de zéro » : il rouvrirait le même film ; on redécoupe depuis Motion design
        self.setWindowTitle(_("Motion long, comme un film : plan par plan"))
        v = QVBoxLayout(self)
        self.resume = QLabel("")
        self.resume.setWordWrap(True)
        v.addWidget(self.resume)
        self.avis = QLabel("")
        self.avis.setWordWrap(True)
        self.avis.setStyleSheet("color:#e0a030")
        v.addWidget(self.avis)
        partage = QSplitter(Qt.Horizontal)
        partage.setChildrenCollapsible(False)
        g = QWidget()
        vg = QVBoxLayout(g)
        vg.setContentsMargins(0, 0, 0, 0)
        self.liste = QListWidget()
        self.liste.setAccessibleName(_("Les plans du film"))
        self.liste.setIconSize(QSize(112, 63))
        self.liste.setWordWrap(True)
        self.liste.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.liste.setMinimumWidth(280)
        self.liste.currentRowChanged.connect(self._choisi)
        vg.addWidget(self.liste, 1)
        self.b_retirer = QPushButton(_("Retirer ce plan"))
        self.b_retirer.clicked.connect(lambda: self.retirer())
        vg.addWidget(self.b_retirer, 0, Qt.AlignLeft)
        from .credit_ia import LignesCredit
        self.credits = LignesCredit(self.params, ["fal"], self)
        partage.addWidget(g)
        d = QWidget()
        vd = QVBoxLayout(d)
        self.apercu = ApercuCreation(self)
        vd.addWidget(self.apercu)
        vd.addWidget(QLabel(_("Ce qui se passe dans ce plan (modifiable) :")))
        self.texte = QPlainTextEdit()
        self.texte.setAccessibleName(_("Ce qui se passe dans ce plan"))
        self.texte.setMinimumHeight(110)
        self.texte.textChanged.connect(self._texte_change)
        vd.addWidget(self.texte, 1)
        from .surbrillance import Surligneur
        self.surligneur = Surligneur(self.texte)
        self.l_qui = QLabel("")
        self.l_qui.setWordWrap(True)
        vd.addWidget(self.l_qui)
        self.zone_envois = QWidget()                     # 1.4.196 (Philippe : « qu'est-ce qui a été envoyé ») : montré avant de payer
        self.v_envois = FluxLayout(self.zone_envois, marge=0, espace=8)
        vd.addWidget(self.zone_envois)
        self.b_refus = QPushButton(_("Refusé : voir les images envoyées…"))
        self.b_refus.setToolTip(_("Pour changer celles qui ont pu gêner le contrôle de contenu"))
        self.b_refus.clicked.connect(lambda: self.images_refusees())
        self.b_refus.hide()
        vd.addWidget(self.b_refus, 0, Qt.AlignLeft)
        self.l_alerte = QLabel("")
        self.l_alerte.setWordWrap(True)
        self.l_alerte.setStyleSheet("color:#e0a030")
        vd.addWidget(self.l_alerte)
        f = QFormLayout()
        self.genre = QComboBox()
        self.genre.addItem(_("IA vidéo (personnes et caméra qui bougent)"), "filme")
        self.genre.addItem(_("Motion design (titres, portraits, éclaté)"), "motion")
        self.genre.activated.connect(lambda _i: self._regle("genre", self.genre.currentData()))
        f.addRow(_("Fait par"), self.genre)
        self.depart = QComboBox()
        self.depart.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.depart.setMinimumContentsLength(20)
        self.depart.activated.connect(lambda _i: self._depart_change())
        self.l_depart = QLabel(_("Part de"))
        f.addRow(self.l_depart, self.depart)
        self.modele = QComboBox()
        self.modele.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.modele.setMinimumContentsLength(20)
        self.modele.setToolTip(_("Sans brouillon Blender. Seuls les modèles qui reçoivent vos fiches sont proposés ; Muse est celui des essais "
                                 "réussis."))
        self.modele.activated.connect(lambda _i: self._regle("modele", self.modele.currentData()))
        self.l_modele = QLabel(_("IA vidéo"))
        f.addRow(self.l_modele, self.modele)
        self.duree = QSpinBox()
        self.duree.setSuffix(" s")
        self.duree.valueChanged.connect(lambda n: self._regle("duree", n))
        f.addRow(_("Durée"), self.duree)
        vd.addLayout(f)
        self.blender = CaseLongue(_("Brouillon Blender d'abord : il fixe la caméra et les places ; vous le regardez avant de payer"))
        self.blender.toggled.connect(lambda on: self._regle("blender", bool(on)))
        vd.addWidget(self.blender)
        self.vers = CaseLongue(_("Finir sur la photo du plan suivant (raccord d'un lieu à l'autre)"))
        self.vers.toggled.connect(lambda on: self._regle("vers_suivant", bool(on)))
        vd.addWidget(self.vers)
        self.b_neuf = QPushButton(_("Refaire un brouillon neuf (quelques centimes)"))
        self.b_neuf.clicked.connect(lambda: self._brouillon_neuf())
        vd.addWidget(self.b_neuf, 0, Qt.AlignLeft)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QScrollArea.NoFrame)
        zone.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        zone.setWidget(d)
        zone.setMinimumWidth(self.apercu.minimumSizeHint().width() + zone.verticalScrollBar().sizeHint().width() + 30)
        partage.addWidget(zone)
        partage.setStretchFactor(1, 1)
        v.addWidget(partage, 1)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.hide()
        v.addWidget(self.barre)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        marquer_etat(self.etat)
        v.addWidget(self.etat)
        self.credits.surveiller(self.etat)
        v.addWidget(self.credits)
        self.enchainer = QCheckBox(_("Enchaîner les plans sans m'attendre (seuls les brouillons et les plans motion m'arrêtent)"))
        v.addWidget(self.enchainer)
        h = QHBoxLayout()
        self.b_faire = QPushButton("")
        self.b_faire.setStyleSheet("font-weight:600")
        self.b_faire.clicked.connect(lambda: self.faire())
        h.addWidget(self.b_faire)
        self.b_arreter = QPushButton(_("Arrêter"))
        self.b_arreter.clicked.connect(lambda: self.arreter())
        self.b_arreter.hide()
        h.addWidget(self.b_arreter)
        self.b_texte = QPushButton(_("‹ Mon texte et mes images"))
        self.b_texte.setToolTip(_("Revient à la fenêtre Motion design avec le texte et les images de ce film ; les plans déjà faits restent ici"))
        self.b_texte.clicked.connect(lambda: self.revenir_au_texte())
        h.addWidget(self.b_texte)
        h.addStretch(1)
        self.b_poser = QPushButton(_("Poser le film à la ligne rouge"))
        self.b_poser.clicked.connect(lambda: self.poser())
        h.addWidget(self.b_poser)
        self.b_reduire = QPushButton(_("Réduire"))
        h.addWidget(self.b_reduire)
        b_fermer = QPushButton(_("Fermer"))
        b_fermer.setToolTip(_("Le film reste gardé : Fabrique IA › Reprendre une création en cours"))
        b_fermer.clicked.connect(self.close)
        h.addWidget(b_fermer)
        v.addLayout(h)
        ecr = self.screen().availableGeometry() if self.screen() else None
        self.resize(min(1300, int(ecr.width() * 0.9)) if ecr else 1000, min(900, int(ecr.height() * 0.88)) if ecr else 700)
        self._attente = QTimer(self)
        self._attente.setSingleShot(True)
        self._attente.setInterval(500)
        self._attente.timeout.connect(self._maj)
        self._remplir(F.suivant(film) or 0)
        from . import en_cours as EC
        EC.suivre(self, "film_motion", lambda: {"film": self.film}, lambda: self.film.get("titre") or self.film.get("texte", "")[:60])

    # ------------------------------------------------------------------ ce qui se voit
    def a_garder(self):
        return bool(self.film.get("plans"))

    def rang(self):
        return self.liste.currentRow()

    def plan(self):
        k = self.rang()
        return self.film["plans"][k] if 0 <= k < len(self.film["plans"]) else None

    def _ligne(self, k):
        p = self.film["plans"][k]
        etat = (_("⚠ le plan d'avant a changé : à refaire") if p.get("perime") else _("✓ fait")) if os.path.isfile(p.get("chemin") or "") \
            else _("environ {p} $", p=_prix(F.prix(self.params, p)))
        return f"{k + 1}. {p['titre']}\n{p['duree']} s · " + (_("motion") if p["genre"] == "motion" else _("IA vidéo")) + f" · {etat}"

    def _vignette(self, k):
        p = self.film["plans"][k]
        ch = p.get("chemin") or ""
        if os.path.isfile(ch):
            v = os.path.splitext(ch)[0] + "_vignette.jpg"
            if not os.path.exists(v):
                try:
                    from . import moteur
                    moteur.lancer(["-y", "-v", "error", "-ss", "1", "-i", ch, "-frames:v", "1", "-vf", "scale=960:-2", v])
                except Exception:      # noqa: BLE001 : la vignette est un plus
                    return QPixmap()
            return QPixmap(v).scaled(112, 63, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        lieu = F.image(self.film, p.get("lieu"))
        return QPixmap(lieu).scaled(112, 63, Qt.KeepAspectRatio, Qt.SmoothTransformation) if lieu else QPixmap()

    def _remplir(self, choisi=None):
        k = self.rang() if choisi is None else choisi
        self.liste.blockSignals(True)
        self.liste.clear()
        for n in range(len(self.film["plans"])):
            it = QListWidgetItem(self._ligne(n))
            pix = self._vignette(n)
            if not pix.isNull():
                it.setIcon(QIcon(pix))
                ch = self.film["plans"][n].get("chemin") or ""
                v = os.path.splitext(ch)[0] + "_vignette.jpg"
                avec_image(it, v if ch and os.path.isfile(v) else F.image(self.film, self.film["plans"][n].get("lieu")))
            self.liste.addItem(it)
        self.liste.setCurrentRow(max(0, min(k, len(self.film["plans"]) - 1)))
        self.liste.blockSignals(False)
        self._choisi(self.rang())

    def _choisi(self, k):
        p = self.plan()
        self._charge = True
        try:
            if p is not None:
                self.texte.setPlainText(p["texte"])
                self.genre.setCurrentIndex(self.genre.findData(p["genre"]))
                self._remplir_depart(k, p)
                self._remplir_modeles(p)
                self.vers.setChecked(bool(p.get("vers_suivant")))
                self.duree.setRange(F.DUREES[p["genre"]][0], F.duree_max(self.params, p))
                self.duree.setValue(int(p["duree"]))
                self.blender.setChecked(bool(p.get("blender")))
                ch = p.get("chemin") or ""
                self.apercu.arreter()
                if os.path.isfile(ch):
                    self.apercu.charger(ch, video=True)
                    self.apercu.titre.setText(_("Le plan fabriqué :"))
                    for w in (self.apercu.debut, self.apercu.fin):      # le plan entier sera posé : rien à couper ici
                        w.setEnabled(False)
                else:
                    self.apercu.hide()
        finally:
            self._charge = False
        self._maj()

    def _remplir_modeles(self, p):
        from . import generateurs_video as GV
        self.modele.clear()
        for i in F.MODELES:
            m = GV.modele(i, self.params)
            if m and GV.clef(self.params, m["fournisseur"]):
                self.modele.addItem(_("{m}, {p} $ la seconde", m=m["nom"].split(" :")[0], p=_prix(m["prix_s"])), i)
        self.modele.setCurrentIndex(max(0, self.modele.findData((F.modele_de(self.params, p) or {}).get("id"))))

    def _montrer_envois(self, k, p):
        """Les images qui partiront, chacune avec ce qu'elle est ; en grand au survol. Et ce qui manque."""
        from . import surbrillance as SB
        while self.v_envois.count():
            w = self.v_envois.takeAt(0).widget()
            if w is not None:
                w.deleteLater()
        for nom, ch in F.envois(self.params, self.film, k):
            c = QWidget()
            vc = QVBoxLayout(c)
            vc.setContentsMargins(0, 0, 0, 0)
            im = QLabel()
            im.setPixmap(QPixmap(ch).scaled(96, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            im.setToolTip(nom)
            avec_image(im, ch)
            vc.addWidget(im, 0, Qt.AlignHCenter)
            lb = QLabel(nom[:26])
            lb.setAlignment(Qt.AlignHCenter)
            vc.addWidget(lb)
            self.v_envois.addWidget(c)
        gens = F.qui(self.params, p)
        for b in gens:                                    # 1.4.224 (Philippe, 28/12) : on harmonise ici, là où il le faut, sans changer de fenêtre
            if b.get("video") in ("a_faire", "ancienne") and len(b.get("gros_plans") or []) != 0 and not b.get("invente") and not p.get("sans"):
                bt = QPushButton(_("Harmoniser « {n} »…", n=b["nom"]) if b["video"] == "a_faire" else _("« {n} » a changé : harmoniser…", n=b["nom"]))
                bt.setToolTip(_("Ses gros plans viennent de photos différentes : trois vues qui vont ensemble gardent mieux son visage"))
                bt.setAutoDefault(False)
                bt.setEnabled(self.tache is None)
                bt.clicked.connect(lambda _c=False, x=b: self.harmoniser(x))
                self.v_envois.addWidget(bt)
        images = [m for m in self.film.get("mes_images") or []]
        _cites, sans = self.surligneur.regler([list(b.get("mots") or [b["nom"]]) for b in gens]
                                              + [[SB.plat(m["id"]).replace("_", " ")] + list(m.get("alias") or []) for m in images])
        alertes = []
        if sans:
            alertes.append(_("Sans image ni fiche, l'IA les inventera : {l}.", l=", ".join(sans)))
        for b in gens:
            if b["genre"] in ("personnage", "musicien") and b.get("faite") is False:
                alertes.append(_("« {n} » n'a pas encore de fiche (en pied) : seul son portrait part, sa tenue sera inventée. Bibliothèque › « Faire "
                                 "sa fiche ».", n=b["nom"]))
        self.l_alerte.setText("\n".join("⚠ " + a for a in alertes))
        self.l_alerte.setVisible(bool(alertes))

    def harmoniser(self, b):
        from . import bibliotheque_creations as B
        from .dialogues_harmoniser import DialogueHarmoniser
        e = B.lire(self.params, b["genre"], b["entree"])
        if e is None or self.tache is not None:
            return
        d = DialogueHarmoniser(self, self.params, e)
        self._test_harmonie(d) if hasattr(self, "_test_harmonie") else d.exec()
        if d.entree:
            self._remplir(self.rang())
            self.etat.setText(_("✓ « {n} » : les trois vues partiront avec sa fiche.", n=b["nom"]))

    def images_refusees(self):
        """1.4.221 (Philippe, 27/12 : « erreur de génération, on clique sur ce bouton, ça met les photos envoyées ») : rien ne part d'ici."""
        from .dialogues_refus import DialogueRefus
        k = self.rang()
        if self.tache is not None or self.plan() is None:
            return
        d = DialogueRefus(self, self.params, self.film, k)
        self._test_refus(d) if hasattr(self, "_test_refus") else d.exec()
        if d.change:
            self._suivi_en_cours.maintenant()
            self._remplir(k)
            self.etat.setText(_("✓ Images changées pour le plan {n}. Vérifiez-les ci-dessus, puis relancez-le.", n=k + 1))

    def _brouillon_neuf(self):
        p = self.plan()
        if p is not None and self.tache is None:
            p.pop("brouillon", None)
            self.faire(self.rang())

    def revenir_au_texte(self):
        """La fenêtre Motion design, avec le texte et les images de ce film s'il n'y a rien d'écrit dedans."""
        d = self.ed.animation_libre()
        if d is not None and not d.description.toPlainText().strip():
            d.film_long.setChecked(True)
            d._mes_images = [dict(m) for m in self.film.get("mes_images") or []]
            d.description.setPlainText(self.film.get("texte", ""))
            d._montrer_mes_images()
        return d

    def _remplir_depart(self, k, p):
        self.depart.clear()
        if k > 0 and self.film["plans"][k - 1]["genre"] == "filme":
            self.depart.addItem(_("La dernière image du plan {n}", n=k), "suite")
        for m in self.film.get("mes_images") or []:
            self.depart.addItem(_("Mon image : {n}", n=m["id"]), m["id"])
        self.depart.addItem(_("Rien : l'IA imagine le lieu"), "")
        self.depart.setCurrentIndex(max(0, self.depart.findData("suite" if p.get("suite") else p.get("lieu") or "")))

    def _depart_change(self):
        p, x = self.plan(), self.depart.currentData()
        if p is None or self._charge:
            return
        p["suite"] = x == "suite"
        if x != "suite":
            p["lieu"] = x or ""
        self._maj()

    def _texte_change(self):
        p = self.plan()
        if p is None or self._charge:
            return
        p["texte"], p["en"] = self.texte.toPlainText(), ""          # la consigne anglaise sera réécrite d'après ce texte
        p.pop("anim", None)
        self._attente.start()                                        # les fiches sont relues quand on a fini de taper

    def _regle(self, cle, valeur):
        p = self.plan()
        if p is None or self._charge:
            return
        p[cle] = valeur
        if cle == "genre":
            a, b = F.DUREES[valeur][0], F.duree_max(self.params, p)
            p["duree"] = max(a, min(b, p["duree"]))
            if valeur == "motion":
                p["suite"] = p["blender"] = False
            self._choisi(self.rang())
        elif cle in ("modele", "blender"):
            p["duree"] = min(p["duree"], F.duree_max(self.params, p))
            self._choisi(self.rang())
            return
        elif cle == "duree":
            p.pop("anim", None)
            p["en"] = ""                                             # ses secondes ne sont plus les bonnes
        self._maj()

    def _maj(self):
        occupe = bool(self.tache and self.tache.isRunning())
        plans, p, k = self.film["plans"], self.plan(), self.rang()
        reste = [x for x in plans if not os.path.isfile(x.get("chemin") or "")]
        self.resume.setText(_("« {t} » : {n} plans, {d} s en tout ; {f} fait(s). Pour les plans qui restent : environ {p} $ au plus.",
                              t=self.film.get("titre") or _("Mon film"), n=len(plans), d=sum(x["duree"] for x in plans), f=len(plans) - len(reste),
                              p=_prix(sum(F.prix(self.params, x) for x in reste))))
        lignes = []
        from . import motion_pro as MP
        absents = [a for a in self.film.get("absents") or [] if not MP.bibliotheque_citee(self.params, a)]      # une fiche ajoutée depuis compte
        if absents:
            lignes.append(_("Pas de fiche dans votre bibliothèque pour : {l}. L'IA inventera leur visage.", l=", ".join(absents)))
        lignes += self.film.get("remarques") or []
        self.avis.setText("\n".join("⚠ " + x for x in lignes))
        self.avis.setVisible(bool(lignes))
        if p is None:
            return
        gens = F.qui(self.params, p)
        self.l_qui.setText(_("Fiches envoyées : {l}", l=", ".join(b["nom"] for b in gens)) if gens else
                           _("Aucune fiche reconnue : écrivez les noms comme dans votre bibliothèque."))
        filme = p["genre"] == "filme"
        for w in (self.l_depart, self.depart, self.blender):
            w.setVisible(filme)
        for w in (self.l_modele, self.modele):
            w.setVisible(filme and not p.get("blender"))
        self.vers.setVisible(filme and bool(F.photo_suivante(self.film, k)))
        garde = filme and p.get("blender") and F.brouillon_garde(self.params, self.film, k) is not None
        self.b_neuf.setVisible(bool(garde))
        self.b_neuf.setEnabled(not occupe)
        from . import refus_images
        self.b_refus.setVisible(filme and (bool(p.get("refus")) or refus_images.changees(p)))
        self.b_refus.setText(_("Refusé : voir les images envoyées…") if p.get("refus") else _("Images changées pour ce film…"))
        self.b_refus.setEnabled(not occupe)
        self._montrer_envois(k, p)
        self.credits.regler(["fal", "google", "anthropic"] if not filme or p.get("blender") else
                            [(F.modele_de(self.params, p) or {}).get("fournisseur"), "anthropic"])
        self.liste.item(k).setText(self._ligne(k))
        fait = os.path.isfile(p.get("chemin") or "")
        manque = F.manque(self.params, self.film, k)
        suite = F.suivant(self.film)
        if fait and not p.get("perime") and suite is not None and suite != k:
            self.b_faire.setText(_("C'est bon : fabriquer le plan {n} (environ {p} $)", n=suite + 1, p=_prix(F.prix(self.params, plans[suite]))))
            manque = F.manque(self.params, self.film, suite)
        else:
            self.b_faire.setText((_("▶ Revoir le brouillon du plan {n}, puis filmer (environ {p} $)") if garde and not fait else
                                  _("Refaire le plan {n} (environ {p} $)") if fait else _("▶ Fabriquer le plan {n} (environ {p} $)"))
                                 .format(n=k + 1, p=_prix(F.prix(self.params, p))))
        if not hasattr(self, "b_refaire"):
            self.b_refaire = QPushButton("")
            self.b_refaire.clicked.connect(lambda: self.faire(self.rang()))
            self.layout().itemAt(self.layout().count() - 1).layout().insertWidget(1, self.b_refaire)
        self.b_refaire.setText(_("Refaire le {n}", n=k + 1))
        self.b_refaire.setVisible(fait and suite is not None and suite != k and not p.get("perime"))
        self.b_refaire.setEnabled(not occupe)
        self.b_faire.setEnabled(not occupe and not manque)
        self.b_faire.setToolTip(manque)
        if manque and not occupe:
            self.etat.setText(manque)
        elif not occupe and self.etat.text() and not self.etat.text().startswith(("✕", "✓")):
            self.etat.setText("")
        self.b_retirer.setEnabled(not occupe and len(plans) > 1)
        self.b_poser.setEnabled(not occupe and any(os.path.isfile(x.get("chemin") or "") for x in plans))
        for w in (self.texte, self.genre, self.depart, self.duree, self.blender, self.modele, self.vers):
            w.setEnabled(not occupe)
        self.b_arreter.setVisible(occupe)

    def retirer(self):
        k = self.rang()
        if len(self.film["plans"]) < 2:
            return
        if self.film["plans"][k].get("chemin") and not getattr(self, "_test_oui", False) and choisir_clair(
                self, self.windowTitle(), _("Ce plan est déjà fabriqué. Le retirer du film ? (la vidéo reste sur votre disque)"),
                [_("Retirer"), _("Garder")], defaut=1, annuler=False) != 0:
            return
        self.film["plans"].pop(k)
        for n, p in enumerate(self.film["plans"]):              # une suite sans plan filmé avant elle part de son lieu
            if p.get("suite") and (n == 0 or self.film["plans"][n - 1]["genre"] != "filme"):
                p["suite"] = False
        self._remplir(min(k, len(self.film["plans"]) - 1))

    # ------------------------------------------------------------------ fabriquer
    def _lancer(self, travail, titre, fin):
        from .journal import noter_motion
        noter_motion("── " + titre)
        k = getattr(self, "_plan_filme", None)
        self.tache = Tache(travail, titre)
        self.taches.append(self.tache)
        self.ed.encart.suivre(self.tache, titre)
        self.barre.setValue(0)
        self.barre.show()
        self.tache.progression.connect(lambda f, t: (self.barre.setValue(int(f * 1000)), t and self.etat.setText(t)), Qt.QueuedConnection)

        def fini(r, e):
            noter_motion("   " + ("✕ " + texte_erreur(e) if e else "✓"))
            try:
                self.barre.hide()
                self.tache = None
                if e or r is None:
                    self._suite_auto = False
                    from .generateurs_video import ContenuRefuse
                    if isinstance(e, ContenuRefuse) and k is not None and k < len(self.film["plans"]):      # 1.4.221 : seulement après un refus
                        from . import refus_images
                        refus_images.noter_refus(self.film, k)
                        self._suivi_en_cours.maintenant()
                    self._maj()
                    self.etat.setText("✕ " + (texte_erreur(e)[:500] if e else _("Arrêté.")))
                    return
                fin(r)
            except RuntimeError:
                pass
        self.tache.fini.connect(fini, Qt.QueuedConnection)
        self.tache.start()
        self._maj()

    def arreter(self):
        self._suite_auto = False
        if self.tache is not None:
            self.tache.arret = True
            self.etat.setText(_("Arrêt demandé…"))

    def faire(self, k=None):
        """Le plan affiché, ou le suivant à faire quand celui-ci est bon. Le prix est sur le bouton : le clic vaut accord."""
        if self.tache is not None:
            return
        if k is None:
            k = self.rang()
            p, s = self.film["plans"][k], F.suivant(self.film)
            if os.path.isfile(p.get("chemin") or "") and not p.get("perime") and s is not None and s != k:
                k = s
        reste = [x for x in self.film["plans"] if not os.path.isfile(x.get("chemin") or "")]
        if self.enchainer.isChecked() and not self._suite_auto and len(reste) > 1:
            if not getattr(self, "_test_oui", False) and choisir_clair(
                    self, self.windowTitle(), _("{n} plans vont être fabriqués à la suite : environ {p} $ au plus en tout.", n=len(reste),
                                                p=_prix(sum(F.prix(self.params, x) for x in reste))),
                    [_("Lancer les {n} plans", n=len(reste)), _("Seulement celui-ci")], annuler=False) != 0:
                self.enchainer.setChecked(False)
            else:
                self._suite_auto = True
        manque = F.manque(self.params, self.film, k)
        if manque:
            self._suite_auto = False
            self.liste.setCurrentRow(k)
            self.etat.setText(manque)
            return
        self.liste.setCurrentRow(k)
        p = self.film["plans"][k]
        if p["genre"] == "motion":
            self._plan_motion(k)
        elif p.get("blender"):
            self._plan_blender(k)
        else:
            self._plan_direct(k)

    def _plan_direct(self, k):
        self._plan_filme = k
        self._lancer(lambda t: F.filmer(self.params, self.film, k, lambda f, x="": t.avancer(f, _("Plan {n} : {t}", n=k + 1, t=x) if x else ""),
                                        t.arret_demande), _("Film, plan {n} : l'IA vidéo filme", n=k + 1), lambda ch: self._fait(k, ch))

    def _plan_blender(self, k):
        def fin(r):
            plan, images, b = r
            from . import generateurs_video as GV
            from .dialogues_brouillon3d import DialogueBrouillon3D
            d = DialogueBrouillon3D(self, self.params, b, plan["en"], GV.guide(F.GUIDE), plan["duree"], self.film["dossier"])
            if b.get("modele_guide") and GV.guide(b["modele_guide"]):
                d.modele = GV.guide(b["modele_guide"])
            d.b_sans.setText(_("Filmer sans ce brouillon (environ {p} $)", p=_prix(F.prix(self.params, dict(self.film["plans"][k], blender=False)))))
            d.regler(plan, images)
            ok = self._test_brouillon(d) if hasattr(self, "_test_brouillon") else d.exec() == QDialog.Accepted
            if not ok:
                if d.sans:
                    self._plan_direct(k)
                    return
                self._suite_auto = False
                self._maj()
                self.etat.setText(_("Brouillon laissé de côté : rien n'a été filmé."))
                return
            plan["en"] = d.description()
            F.garder_brouillon(self.film, k, plan, d.brouillon, images)       # corrigé dans sa fenêtre : c'est celui-là qui revient en cas de refus
            self._suivi_en_cours.maintenant()
            self._plan_filme = k
            self._lancer(lambda t: F.filmer_guide(self.params, self.film, k, plan, images, d.brouillon, t.avancer, t.arret_demande),
                         _("Film, plan {n} : l'IA vidéo suit le brouillon", n=k + 1), lambda ch: self._fait(k, ch))
        garde = F.brouillon_garde(self.params, self.film, k)
        if garde is not None:                                    # déjà fait : on y revient, rien n'est recalculé
            fin(garde)
            return
        self._lancer(lambda t: F.brouillon(self.params, self.film, k, t.avancer, t.arret_demande),
                     _("Film, plan {n} : brouillon Blender", n=k + 1), fin)

    def _plan_motion(self, k):
        """La fenêtre Motion design habituelle, remplie ; « Garder ce plan dans le film » le rend ici."""
        from .dialogues_motion_libre import DialogueMotionLibre
        d = DialogueMotionLibre(self.ed)
        self._motion = d
        p = self.film["plans"][k]
        deja = p.get("anim")                         # déjà construite : elle revient telle quelle, on y change ce qu'on veut sans tout repayer

        def rendre(ch, anim):
            p["anim"] = anim
            self._fait(k, ch)
        d.pour_film(deja or F.anim_du_plan(self.params, self.film, k), _("Plan {n} : {t}", n=k + 1, t=p["titre"]), rendre)
        self.etat.setText(_("Le plan {n} se construit dans la fenêtre Motion design ; « Garder ce plan dans le film » le ramène ici.", n=k + 1))
        if not getattr(self, "_test_oui", False):
            d.show()
            d.raise_()
            if not deja:
                d.creer()

    def _fait(self, k, chemin):
        court = F.duree_recue(self.film, k, chemin) if self.film["plans"][k]["genre"] == "filme" else None
        F.fait(self.film, k, chemin)
        from . import refus_images
        refus_images.oublier(self.film, k)
        self._remplir(k)
        self.etat.setText(_("✓ Plan {n} fabriqué : regardez-le, puis passez au suivant ou refaites-le.", n=k + 1))
        self._suivi_en_cours.maintenant()
        if court:                                          # 1.4.220 : jamais un plan raccourci sans le dire ; la suite partirait de lui
            self._suite_auto = False
            self.etat.setText(_("⚠ Plan {n} : la vidéo reçue dure {a} s, vous en vouliez {b}. Gardez-la, ou refaites-la (payant).", n=k + 1,
                                a=f"{court[0]:.1f}".replace(".", ","), b=f"{court[1]:g}".replace(".", ",")))
            return
        s = F.suivant(self.film)
        if self._suite_auto and s is not None:
            self.faire(s)
            return
        self._suite_auto = False
        if s is None:
            self.etat.setText(_("✓ Tous les plans sont faits : « Poser le film à la ligne rouge »."))

    def poser(self):
        reste = [str(k + 1) for k, p in enumerate(self.film["plans"]) if not os.path.isfile(p.get("chemin") or "")]
        if reste and not getattr(self, "_test_oui", False) and choisir_clair(
                self, self.windowTitle(), _("Plans pas encore fabriqués : {l}. Poser les autres maintenant ?", l=", ".join(reste)),
                [_("Poser les autres"), _("Attendre")], annuler=False) != 0:
            return []
        self.apercu.arreter()
        p = self.ed.projet
        p.marquer()
        clips = F.poser(p, self.film, self.ed.timeline.position)
        self.ed.biblio.remplir(p)
        self.ed.rafraichir()
        self.etat.setText(_("✓ Film posé : {n} plans à la suite. Un clic droit sur une coupe met une transition.", n=len(clips)))
        return clips

    def done(self, r):
        from .widgets import calcul_en_cours, garder_calcul
        if garder_calcul(self, calcul_en_cours(self)):
            return
        self.apercu.arreter()
        self._suivi_en_cours.maintenant()
        super().done(r)
