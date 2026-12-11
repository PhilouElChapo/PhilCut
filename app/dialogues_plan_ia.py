"""1.4.78 : « Effet sur un objet qui bouge… » et « Mise au point après coup… » : on clique sur une image du passage, on
calcule, on regarde, puis on remplace le plan (Annuler pour revenir). Même déroulé que « Effacer un objet de ce plan »."""
import os
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QSlider, QVBoxLayout)

from . import effacer_video as EV, personnages as PE, plan_ia as PI
from .dialogues_effacer_video import ImageClics
from .langue import _
from .taches import Tache, texte_erreur


class _DialoguePlan(QDialog):
    TITRE = ""
    AIDE = ""
    SUFFIXE = "retouche"
    DUREE = EV.DUREE_MAX

    def __init__(self, editeur, clip):
        super().__init__(editeur)
        self.ed, self.clip = editeur, clip
        self.params = editeur.params
        m = editeur.projet.media(clip["media"]) or {}
        self.video = m.get("chemin")
        self.image_seule = m.get("genre") == "image"            # 1.4.82 : une photo (image de départ, de fin de rush)
        v_ = float(clip.get("vitesse", 1.0) or 1.0)
        t = editeur.timeline.position
        a = clip["src_debut"]
        if clip["src_fin"] - clip["src_debut"] > self.DUREE and clip["debut"] <= t < clip["debut"] + (clip["src_fin"] - a) / v_:
            a = clip["src_debut"] + (t - clip["debut"]) * v_
        self.debut, self.fin = a, min(clip["src_fin"], a + self.DUREE)
        self.travail = EV.nouveau_travail()
        self.taches, self.tache, self.resultat = [], None, None
        self.points, self.n, self.ips = [], 0, 25.0
        self.setWindowTitle(self.TITRE)
        self.resize(780, 760)
        v = QVBoxLayout(self)
        aide = QLabel(self.AIDE)
        aide.setWordWrap(True)
        v.addWidget(aide)
        if not self.image_seule and (self.fin < clip["src_fin"] - 0.05 or self.debut > clip["src_debut"] + 0.05):
            n = QLabel(_("Passage traité : {a} s à {b} s de la source ({d} s au plus à la fois).", a=round(self.debut, 1),
                         b=round(self.fin, 1), d=int(self.DUREE)))
            n.setStyleSheet("color:#d9a040")
            n.setWordWrap(True)
            v.addWidget(n)
        self.image = ImageClics()
        self.image.clic.connect(self.ajouter_clic)
        v.addWidget(self.image, 1)
        h = QHBoxLayout()
        self.curseur = QSlider(Qt.Horizontal)
        self.curseur.setRange(0, 0)
        self.curseur.valueChanged.connect(self.montrer)
        h.addWidget(self.curseur, 1)
        self.l_image = QLabel("")
        h.addWidget(self.l_image)
        b = QPushButton(_("Retirer les clics"))
        b.clicked.connect(self.retirer_clics)
        h.addWidget(b)
        v.addLayout(h)
        self.reglages(v)
        self.manque = QLabel()
        self.manque.setWordWrap(True)
        self.manque.setStyleSheet("color:#c77")
        v.addWidget(self.manque)
        self.b_pref = QPushButton(_("Ouvrir Préférences › IA locale"))
        self.b_pref.clicked.connect(self._preferences)
        v.addWidget(self.b_pref)
        from .dialogues_creatif import ApercuCreation
        self.apercu = ApercuCreation(self)
        self.apercu.hide()
        v.addWidget(self.apercu)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.hide()
        v.addWidget(self.barre)
        self.etat = QLabel()
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        hb = QHBoxLayout()
        self.b_arreter = QPushButton(_("Arrêter"))
        self.b_arreter.clicked.connect(lambda: self.tache and self.tache.stopper())
        self.b_arreter.hide()
        hb.addWidget(self.b_arreter)
        hb.addStretch(1)
        self.b_remplacer = QPushButton(_("Remplacer le plan"))
        self.b_remplacer.setEnabled(False)
        self.b_remplacer.clicked.connect(self.remplacer)
        hb.addWidget(self.b_remplacer)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        hb.addWidget(b)
        v.addLayout(hb)
        self._lancer(lambda t: self._extraire(), _("Lecture des images du passage…"), self._extrait)

    def _extraire(self):
        d = os.path.join(self.travail, "images")
        if self.image_seule:                                   # une photo : une seule image
            import cv2
            os.makedirs(d, exist_ok=True)
            img = cv2.imread(self.video)
            if img is None:
                raise RuntimeError(_("Image illisible."))
            cv2.imwrite(os.path.join(d, "00000.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 97])
            return 1, 25.0
        return EV.extraire(self.video, self.debut, self.fin, d)

    # ------------------------------------------------------------------ à compléter
    def reglages(self, v):
        pass

    def manque_texte(self):
        return ""

    def pret(self):
        return False

    def calcul(self):
        """(fonction(tache, dossier_sortie), titre)"""
        raise NotImplementedError

    # ------------------------------------------------------------------ outils
    def _lancer(self, f, titre, fin):
        self.tache = Tache(f, titre)
        self.taches.append(self.tache)
        self.tache.lier(self)
        self._t0 = time.monotonic()
        self.tache.progression.connect(self._avance)
        self.tache.fini.connect(lambda r, e: self._fini(r, e, fin))
        self.barre.setValue(0)
        self.barre.show()
        self.b_arreter.show()
        self.etat.setText(titre)
        self.tache.start()
        self._maj()

    def _avance(self, f, txt):
        self.barre.setValue(int(f * 1000))
        e = time.monotonic() - self._t0
        reste = " · " + _("reste environ {r} s", r=int(e / f - e)) if 0.05 < f < 0.99 else ""
        self.etat.setText(f"{txt} — {_('écoulé {e} s', e=int(e))}{reste}")

    def _fini(self, r, err, fin):
        self.barre.hide()
        self.b_arreter.hide()
        if err:
            self.etat.setText(_("Calcul arrêté.") if isinstance(err, InterruptedError) else _("✕ {e}", e=texte_erreur(err)[:600]))
        else:
            fin(r)
        self._maj()

    def _preferences(self):
        f = self.ed.window()
        if hasattr(f, "preferences"):
            f.preferences(_("IA locale"))
        self._maj()

    def occupe(self):
        return self.tache is not None and self.tache.isRunning()

    def _maj(self):
        import sys
        m = self.manque_texte()
        self.manque.setText(m)
        self.manque.setVisible(bool(m))
        self.b_pref.setVisible(bool(m) and sys.platform == "win32")
        self.maj_boutons()

    def maj_boutons(self):
        pass

    # ------------------------------------------------------------------ étapes
    def _extrait(self, r):
        self.n, self.ips = r
        self.curseur.setRange(0, self.n - 1)
        self.etat.setText(_("{n} images. Cliquez sur l'image.", n=self.n))
        self.montrer(0)

    def image_vue(self, i):
        return EV.apercu(os.path.join(self.travail, "images"), None, i)

    def montrer(self, i):
        self.l_image.setText(f"{i + 1} / {self.n}")
        img = self.image_vue(i)
        self.image.montrer(img, [(x, y, l) for x, y, l, k in self.points if k == i])

    def ajouter_clic(self, x, y, l):
        self.points.append((x, y, l, self.curseur.value()))
        self.clics_changes()
        self.montrer(self.curseur.value())
        self._maj()

    def clics_changes(self):
        pass

    def retirer_clics(self):
        self.points = []
        self.clics_changes()
        self.montrer(self.curseur.value())
        self._maj()

    def appliquer(self):
        f, titre = self.calcul()
        base = os.path.splitext(os.path.basename(self.video))[0][:40]
        sortie = os.path.join(EV.dossier_sorties(), f"{base} {self.SUFFIXE} {int(time.time())}.mp4")
        a, b, ips, video = self.debut, self.fin, self.ips, self.video
        d = os.path.join(self.travail, "resultat")

        seule = self.image_seule
        if seule:
            sortie = os.path.splitext(sortie)[0] + ".png"

        def travail(t):
            import shutil
            shutil.rmtree(d, ignore_errors=True)
            f(t, d)
            if seule:                                          # une photo : l'image retouchée, en PNG
                import cv2
                cv2.imwrite(sortie, cv2.imread(os.path.join(d, "00000.jpg")))
                return sortie
            t.avancer(0.97, _("Montage de la vidéo…"))
            return PI.remonter(d, ips, video, a, b, sortie)

        def fin(r):
            self.resultat = r
            self.apercu.show()
            self.apercu.charger(r, video=not seule)
            self.b_remplacer.setEnabled(True)
            self.etat.setText(_("Regardez le résultat, puis « Remplacer le plan ». Edition › Annuler pour revenir ensuite."))
        self._lancer(travail, titre, fin)

    def remplacer(self):
        """Le passage traité devient le plan (coupé avant et après s'il ne couvrait pas tout le plan). Annulable."""
        if not self.resultat:
            return
        self.apercu.arreter()
        ed, p = self.ed, self.ed.projet
        c = p.clip(self.clip["id"])
        if c is None:
            return
        if self.image_seule:                                   # une photo : le plan prend l'image retouchée
            ed.remplacer_media_clip(c["id"], self.resultat)
            self.etat.setText(_("✓ Plan remplacé. Edition › Annuler pour revenir."))
            self.b_remplacer.setEnabled(False)
            return
        v_ = float(c.get("vitesse", 1.0) or 1.0)
        t_a = c["debut"] + (self.debut - c["src_debut"]) / v_
        t_b = c["debut"] + (self.fin - c["src_debut"]) / v_
        p.marquer()
        cible = c
        if t_a > c["debut"] + 0.02:
            p.couper(c["id"], t_a)
            cible = p.clip_a(t_a + 0.01, c["piste"])
        from .projet import fin_clip
        if cible and t_b < fin_clip(cible) - 0.02:
            p.couper(cible["id"], t_b)
            cible = p.clip_a(t_b - 0.01, c["piste"])
        if cible is None:
            return
        ed.remplacer_media_clip(cible["id"], self.resultat, {"src_debut": 0.0, "src_fin": self.fin - self.debut}, marquer=False)
        self.etat.setText(_("✓ Plan remplacé. Edition › Annuler pour revenir."))
        self.b_remplacer.setEnabled(False)

    def closeEvent(self, e):
        self.apercu.arreter()
        for t in self.taches:
            t.stopper()
        super().closeEvent(e)


class DialogueEffetObjet(_DialoguePlan):
    """Un effet posé sur un objet (ou autour) et qui le suit."""
    TITRE = _("Effet sur un objet qui bouge")
    AIDE = _("1. Cliquez l'objet (clic droit : ce qui n'en fait pas partie). 2. « Suivre l'objet » : il est repéré sur tout le "
             "passage, en rouge. 3. Choisissez l'effet, sur l'objet ou autour, « Appliquer », regardez, puis remplacez le plan.")
    SUFFIXE = "effet objet"
    suivi_fait = False

    def __init__(self, editeur, clip, effet=None):
        super().__init__(editeur, clip)
        if effet:
            self.effet.setCurrentIndex(max(0, self.effet.findData(effet)))

    def reglages(self, v):
        h = QHBoxLayout()
        self.b_suivre = QPushButton(_("Suivre l'objet sur le passage"))
        self.b_suivre.clicked.connect(self.suivre)
        h.addWidget(self.b_suivre)
        self.effet = QComboBox()
        for k, lib in PI.EFFETS_OBJET:
            self.effet.addItem(lib, k)
        h.addWidget(self.effet, 1)
        self.ou = QComboBox()
        for k, lib in PI.OU:
            self.ou.addItem(lib, k)
        h.addWidget(self.ou, 1)
        v.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Force")))
        self.force = QSlider(Qt.Horizontal)
        self.force.setRange(5, 100)
        self.force.setValue(70)
        h.addWidget(self.force, 1)
        h.addWidget(QLabel(_("Bord adouci")))
        self.douceur = QSlider(Qt.Horizontal)
        self.douceur.setRange(0, 100)
        self.douceur.setValue(50)
        h.addWidget(self.douceur, 1)
        self.b_essai = QPushButton(_("Voir sur cette image"))
        self.b_essai.setToolTip(_("L'effet sur l'image affichée, tout de suite (après le suivi)"))
        self.b_essai.clicked.connect(self.essai)
        h.addWidget(self.b_essai)
        self.b_go = QPushButton(_("Appliquer au passage"))
        self.b_go.clicked.connect(self.appliquer)
        h.addWidget(self.b_go)
        v.addLayout(h)

    def manque_texte(self):
        return EV.manque("rapide")

    def maj_boutons(self):
        occ = self.occupe()
        m = bool(self.manque_texte())
        self.b_suivre.setEnabled(not occ and bool(self.n) and any(l for *_xy, l, _k in self.points) and not m)
        self.b_go.setEnabled(not occ and self.suivi_fait)
        self.b_essai.setEnabled(not occ and self.suivi_fait)

    def ajouter_clic(self, x, y, l):
        i = self.curseur.value()
        self.points = [p for p in self.points if p[3] == i]          # les clics valent pour une seule image
        super().ajouter_clic(x, y, l)

    def clics_changes(self):
        if self.suivi_fait:
            self.suivi_fait = False
            self.b_remplacer.setEnabled(False)

    def image_vue(self, i):
        mk = os.path.join(self.travail, "masques") if self.suivi_fait else None
        return EV.apercu(os.path.join(self.travail, "images"), mk, i)

    def suivre(self):
        import shutil
        k = self.points[0][3]
        clics = [(x, y, l) for x, y, l, _k in self.points]
        mk = os.path.join(self.travail, "masques")
        shutil.rmtree(mk, ignore_errors=True)
        im = os.path.join(self.travail, "images")

        def fin(boites):
            self.suivi_fait = True
            perdu = sum(1 for b in boites if not b)
            self.etat.setText(_("Objet suivi : vérifiez avec le curseur (en rouge). Puis choisissez l'effet et « Appliquer ».")
                              + (" " + _("Perdu sur {n} image(s) : ajoutez un clic sur une de ces images et suivez à nouveau.", n=perdu)
                                 if perdu else ""))
            self.montrer(self.curseur.value())
        self._lancer(lambda t: EV.suivre(im, clics, k, mk, t.avancer, lambda: t.arret), _("Suivi de l'objet…"), fin)

    def _valeurs(self):
        return self.effet.currentData(), self.ou.currentData(), self.force.value() / 100, self.douceur.value() / 100

    def essai(self):
        import cv2
        i = self.curseur.value()
        im = os.path.join(self.travail, "images")
        noms = sorted(x for x in os.listdir(im) if x.endswith(".jpg"))
        if not noms:
            return
        nom = noms[max(0, min(len(noms) - 1, i))]
        img = cv2.imread(os.path.join(im, nom))
        e, ou, f, d = self._valeurs()
        self.image.montrer(PI.appliquer_objet(img, EV.masque(os.path.join(self.travail, "masques"), nom), e, ou, f, d))

    def calcul(self):
        e, ou, f, d = self._valeurs()
        im, mk = os.path.join(self.travail, "images"), os.path.join(self.travail, "masques")
        return (lambda t, sortie: PI.traiter_objet(im, mk, sortie, e, ou, f, d, t.avancer, lambda: t.arret)), _("Effet sur l'objet…")


class DialogueMiseAuPoint(_DialoguePlan):
    """La netteté choisie après coup : un clic = ce qui doit être net ; deux clics à deux moments = bascule de point."""
    TITRE = _("Mise au point après coup")
    AIDE = _("Cliquez ce qui doit être net : tout ce qui est à la même distance reste net, le reste se floute comme avec un "
             "objectif ouvert. Pour une bascule de point, allez plus loin avec le curseur et cliquez un second sujet : la "
             "netteté glisse de l'un à l'autre entre ces deux moments.")
    SUFFIXE = "mise au point"

    def reglages(self, v):
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Flou")))
        self.force = QSlider(Qt.Horizontal)
        self.force.setRange(5, 100)
        self.force.setValue(55)
        h.addWidget(self.force, 1)
        self.b_essai = QPushButton(_("Voir sur cette image"))
        self.b_essai.clicked.connect(self.essai)
        h.addWidget(self.b_essai)
        self.b_go = QPushButton(_("Appliquer au passage"))
        self.b_go.clicked.connect(self.appliquer)
        h.addWidget(self.b_go)
        v.addLayout(h)
        self.l_points = QLabel()
        self.l_points.setStyleSheet("color:#9ab")
        v.addWidget(self.l_points)

    def manque_texte(self):
        return PI.manque_profondeur(self.params)

    def maj_boutons(self):
        occ = self.occupe()
        ok = bool(self.points) and not self.manque_texte()
        self.b_go.setEnabled(not occ and ok)
        self.b_essai.setEnabled(not occ and ok)
        n = len(self.points)
        self.l_points.setText("" if not n else (_("Net : le point cliqué.") if n == 1 else
                                                _("Bascule de point entre {n} moments.", n=n)))

    def ajouter_clic(self, x, y, l):
        if not l:
            return
        i = self.curseur.value()
        self.points = [p for p in self.points if p[3] != i]           # un seul point par image
        super().ajouter_clic(x, y, 1)

    def _points(self):
        return [(k, x, y) for x, y, _l, k in self.points]

    def essai(self):
        import cv2
        from . import creatif as CR
        i = self.curseur.value()
        im = os.path.join(self.travail, "images")
        noms = sorted(x for x in os.listdir(im) if x.endswith(".jpg"))
        if not noms:
            return
        cache = {}

        def carte(k):
            if k not in cache:
                cache[k] = CR.profondeur(cv2.imread(os.path.join(im, noms[k])), params=self.params)
            return cache[k]
        cible = PI.cibles(self._points(), len(noms), carte)[min(i, len(noms) - 1)]
        img = cv2.imread(os.path.join(im, noms[min(i, len(noms) - 1)]))
        self.image.montrer(PI.flou_profondeur(img, carte(min(i, len(noms) - 1)), cible, self.force.value() / 100))

    def calcul(self):
        im, pts, f, params = os.path.join(self.travail, "images"), self._points(), self.force.value() / 100, self.params
        return (lambda t, sortie: PI.traiter_mise_au_point(im, sortie, pts, f, params, t.avancer, lambda: t.arret)), _("Mise au point…")


class _DialoguePersonnages(_DialoguePlan):
    """1.4.82 : améliorer les personnages. « nets » : visages plus nets sur tout un plan ; « beaute » et « silhouette » : sur
    une photo (image de départ, de fin de rush) ou un passage court."""
    SUFFIXE = "personnages"
    MODE = "nets"
    PE = PE

    def reglages(self, v):
        from PySide6.QtWidgets import QGridLayout
        self.curseurs = {}
        g = QGridLayout()
        if self.MODE == "nets":
            liste = (("force", _("Force"), 80),)
        elif self.MODE == "beaute":
            liste = tuple((k, lib, 50) for k, lib in self.PE.REGLAGES_BEAUTE)
        else:
            liste = (("affiner", _("Affiner"), 50), ("jambes", _("Jambes plus longues"), 40))
        for i, (k, lib, val) in enumerate(liste):
            g.addWidget(QLabel(lib), i // 2, (i % 2) * 2)
            c = QSlider(Qt.Horizontal)
            c.setRange(0, 100)
            c.setValue(val)
            g.addWidget(c, i // 2, (i % 2) * 2 + 1)
            self.curseurs[k] = c
        v.addLayout(g)
        h = QHBoxLayout()
        self.b_essai = QPushButton(_("Voir sur cette image"))
        self.b_essai.clicked.connect(self.essai)
        h.addWidget(self.b_essai)
        self.b_garder = QPushButton(_("Garder cette image dans les médias"))
        self.b_garder.setToolTip(_("L'image affichée, retouchée, rejoint les médias du projet (image de départ ou d'arrivée d'un "
                                   "plan IA, par exemple)"))
        self.b_garder.clicked.connect(self.garder_image)
        h.addWidget(self.b_garder)
        h.addStretch(1)
        self.b_go = QPushButton(_("Appliquer") if self.image_seule else _("Appliquer au passage"))
        self.b_go.clicked.connect(self.appliquer)
        h.addWidget(self.b_go)
        v.addLayout(h)

    def manque_texte(self):
        if self.MODE == "silhouette":
            return ""
        return self.PE.manque(self.params)

    def maj_boutons(self):
        occ = self.occupe()
        ok = bool(self.n) and not self.manque_texte()
        for b in (self.b_go, self.b_essai, self.b_garder):
            b.setEnabled(not occ and ok)

    def ajouter_clic(self, x, y, l):
        pass                                     # pas de clic : tous les visages, toute la personne

    def _valeurs(self):
        return {k: c.value() / 100 for k, c in self.curseurs.items()}

    def _image(self):
        import cv2
        im = os.path.join(self.travail, "images")
        noms = sorted(x for x in os.listdir(im) if x.endswith(".jpg"))
        if not noms:
            return None
        return cv2.imread(os.path.join(im, noms[max(0, min(len(noms) - 1, self.curseur.value()))]))

    def _retouche(self, img):
        r = self._valeurs()
        if self.MODE == "nets":
            return self.PE.visages_nets(img, r["force"], self.params)
        if self.MODE == "beaute":
            return self.PE.beaute_image(img, r, self.params)
        return self.PE.silhouette(img, self.PE.masque_personne(img), r["affiner"], r["jambes"])

    def essai(self):
        img = self._image()
        if img is None:
            return
        try:
            out = self._retouche(img)
        except Exception as e:      # noqa: BLE001
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)[:400]))
            return
        if self.MODE != "silhouette" and not self.PE.visages(img, self.params):
            self.etat.setText(_("Aucun visage trouvé sur cette image : essayez une autre image du passage."))
        self.image.montrer(out)

    def garder_image(self):
        import cv2
        img = self._image()
        if img is None:
            return
        out = self._retouche(img)
        base = os.path.splitext(os.path.basename(self.video))[0][:40]
        chemin = os.path.join(EV.dossier_sorties(), f"{base} {self.SUFFIXE} {int(time.time())}.png")
        cv2.imwrite(chemin, out)
        from . import moteur
        p = self.ed.projet
        p.marquer()
        m = p.ajouter_media(chemin, moteur.sonder(chemin))
        self.ed.biblio.remplir(p)
        self.etat.setText(_("✓ Image gardée dans les médias : « {n} ».", n=m.get("nom", "")))

    def calcul(self):
        im, mode, r, params = os.path.join(self.travail, "images"), self.MODE, self._valeurs(), self.params
        PE = self.PE
        return (lambda t, sortie: PE.traiter(im, sortie, mode, r, params, t.avancer, lambda: t.arret)), self.TITRE + "…"


class DialogueVisagesNets(_DialoguePersonnages):
    MODE = "nets"
    TITRE = _("Visages plus nets")
    AIDE = _("Chaque visage est repéré, refait net puis recollé, sur tout le passage (sur ce poste, gratuit). « Force » mélange "
             "avec l'original : trop fort, un visage peut perdre un peu de ressemblance. « Voir sur cette image » d'abord.")


class DialogueBeaute(_DialoguePersonnages):
    MODE = "beaute"
    DUREE = 6.0
    TITRE = _("Retouche beauté")
    AIDE = _("Yeux, dents, visage, maquillage léger : à doser, sur une photo (image de départ, de fin de rush) ou un passage "
             "court. « Voir sur cette image » d'abord.")


class DialogueSilhouette(_DialoguePersonnages):
    MODE = "silhouette"
    DUREE = 6.0
    TITRE = _("Silhouette")
    AIDE = _("La personne un peu affinée, les jambes un peu allongées (le sol sous les pieds se tasse d'autant). Sur une photo ou "
             "un passage court ; les lignes droites tout près de la personne peuvent se courber.")


def DialoguePersonnages(editeur, clip, mode="nets"):
    return {"nets": DialogueVisagesNets, "beaute": DialogueBeaute, "silhouette": DialogueSilhouette}[mode](editeur, clip)
