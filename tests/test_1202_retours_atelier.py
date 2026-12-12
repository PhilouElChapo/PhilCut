"""1.4.102 (retours de Philippe, 11/12 22h11-22h13) : « Revenir » défait aussi les objets (3D, autre angle, ajout, retrait) ;
le fond derrière un objet détaché reconstitué par l'IA cloud ; tout le clic droit d'un plan aussi dans les menus ; ligne
d'état violette, en gras, plus grande."""
import os
import tempfile
import time
import unittest
from unittest import mock

import commun
app = commun.application()
import numpy as np
from app import atelier_image as AI


def _scene():
    import cv2
    f = np.zeros((180, 320, 4), np.uint8)
    f[:] = (180, 140, 90, 255)
    cv2.circle(f, (160, 90), 15, (0, 0, 255, 255), -1)
    return f


def _atelier():
    from app.dialogues_atelier_image import DialogueAtelierImage, Hote
    d = tempfile.mkdtemp()
    src = AI.ecrire(_scene(), os.path.join(d, "s.png"))
    return DialogueAtelierImage(None, src, Hote(), {})


def _attendre(dl, maxi=20):
    t0 = time.time()
    while time.time() - t0 < maxi:
        app.processEvents()
        t = getattr(dl, "tache", None)
        if t is None or not t.isRunning():
            for _ in range(10):
                app.processEvents()
            return
        time.sleep(0.03)


class Atelier(unittest.TestCase):
    def test_revenir_defait_les_objets(self):
        dl = _atelier()
        obj = np.full((40, 30, 4), 255, np.uint8)
        with mock.patch("app.dialogues_atelier_image.AI.lire", return_value=obj), \
                mock.patch("app.widgets.ouvrir_fichier", return_value="x.png"):
            dl.ajouter()
        self.assertEqual(len(dl.calques), 1)
        c = dl.calques[0]
        c.k, c.rot = 1.7, 30.0
        c.setPos(50, 60)
        dl.memoriser()                       # comme avant un objet tourné en 3D ou redessiné
        c.k, c.rot = 0.5, -10.0
        c.setPos(200, 100)
        dl.revenir()
        self.assertEqual(len(dl.calques), 1)
        n = dl.calques[0]
        self.assertAlmostEqual(n.k, 1.7)
        self.assertAlmostEqual(n.rot, 30.0)
        self.assertEqual((n.pos().x(), n.pos().y()), (50.0, 60.0))
        dl.revenir()                          # avant l'ajout : plus d'objet
        self.assertEqual(len(dl.calques), 0)
        dl.retablir()
        self.assertEqual(len(dl.calques), 1)
        dl.calques[0].setSelected(True)
        dl.retirer_calque_choisi()
        self.assertEqual(len(dl.calques), 0)
        dl.revenir()                          # le retrait se défait aussi
        self.assertEqual(len(dl.calques), 1)
        dl.close()

    def test_reconstituer_le_fond(self):
        dl = _atelier()
        dl.params["ia_confirmer_cout"] = False
        if dl.moteur.count() == 0:
            dl.moteur.addItem("Gemini", "gemini")
        from PySide6.QtGui import QColor, QPainter
        p = QPainter(dl.toile.masque)
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(145, 75, 30, 30)
        p.end()
        dl.detacher()
        self.assertEqual(len(dl.calques), 1)
        self.assertTrue(dl.b_reconstituer.isEnabled())
        propre = np.full_like(dl.img, 77)
        with mock.patch("app.dialogues_atelier_image.AI.effacer_cloud", return_value=propre) as ec:
            dl.reconstituer_fond()
            t0 = time.time()                                    # la tâche peut démarrer un peu après
            while not (ec.called and (dl.img == 77).all()) and time.time() - t0 < 20:
                app.processEvents()
                time.sleep(0.03)
            _attendre(dl)
        self.assertTrue(ec.called)
        masque = ec.call_args[0][2]
        self.assertGreater(int(masque[90, 160]), 0)            # le trou de l'objet…
        self.assertEqual(int(masque[5, 5]), 0)                 # … et seulement lui
        self.assertTrue((dl.img == 77).all())
        self.assertEqual(len(dl.calques), 1)                   # l'objet posé ne bouge pas
        self.assertFalse(dl.b_reconstituer.isEnabled())
        dl.revenir()
        self.assertFalse((dl.img == 77).all())
        dl.close()

    def test_ligne_etat_marquee(self):
        dl = _atelier()
        self.assertEqual(dl.etat.objectName(), "etat")
        self.assertTrue(dl.etat.font().bold())
        from app import theme
        self.assertIn("QLabel#etat", theme.feuille(tempfile.mkdtemp()))
        dl.close()


class Menus(unittest.TestCase):
    def setUp(self):
        from app.fenetre import Fenetre
        from app import moteur
        self.f = Fenetre()
        self.f.bienvenue = lambda *a, **k: None
        self.ed = self.f.nouveau_projet("16:9")
        d = tempfile.mkdtemp()
        v = commun.video_test(d, "v.mp4", 2)
        m = self.ed.projet.ajouter_media(v, moteur.sonder(v))
        self.clip = self.ed.projet.ajouter_clip(m["id"], "video", 0.0)
        self.ed.rafraichir()

    def _actions(self, menu, chemin=""):
        out = {}
        menu.aboutToShow.emit()
        for a in menu.actions():
            if a.menu():
                out.update(self._actions(a.menu(), chemin + a.text().replace("&", "") + " › "))
            elif a.text():
                out[chemin + a.text().replace("&", "")] = a
        return out

    def test_clic_droit_dans_les_menus(self):
        barre = {}
        for a in self.f.menuBar().actions():
            if a.menu():
                barre.update(self._actions(a.menu(), a.text().replace("&", "") + " › "))
        for attendu in ("Fabrique IA › Image › Atelier image : retoucher l'image du plan (effacer, ajouter, objets, 3D, lumière)…",
                        "Fabrique IA › Image › Visages plus nets…",
                        "Fabrique IA › Vidéo › Agrandir en haute définition (Modal, jusqu'à la 4K)…",
                        "Fabrique IA › Vidéo › Changer un objet dans ce plan (le reste intact)…",
                        "Fabrique IA › Musique › Atelier son : modifier le son du plan…",
                        "Montage › Image du plan › Couper ou remettre le son du plan (muet)"):
            self.assertIn(attendu, barre)
        appels = []
        with mock.patch.object(self.ed, "_demande_menu", side_effect=lambda i, q: appels.append((i, q))):
            self.ed.timeline.position = 0.5                 # rien de sélectionné : le plan sous la ligne rouge
            self.ed.sur_plan_choisi("atelier_image", "image")
        self.assertEqual(appels, [(self.clip["id"], "atelier_image")])

    def test_sans_plan_on_le_dit(self):
        self.ed.timeline.position = 50.0
        self.ed.timeline._scene.clearSelection()
        self.assertIsNone(self.ed.plan_choisi("image"))
        with mock.patch("app.editeur.QMessageBox.information") as info:
            self.assertIsNone(self.ed.sur_plan_choisi("atelier_image", "image"))
        self.assertTrue(info.called)
        self.assertIsNone(self.ed.plan_choisi("son") if not self.ed.projet.clips_piste("audio") else None)


class Fenetres(unittest.TestCase):
    def test_choix_dans_l_ecran(self):
        from PySide6.QtWidgets import QDialog, QWidget
        from app.widgets import choisir_element
        fen = QWidget()
        fen.resize(1000, 700)
        fen.move(100, 100)
        fen.show()
        app.processEvents()
        vus = {}

        def faux_exec(d):
            vus["geo"] = d.geometry()
            return QDialog.Accepted
        long = "Motion design IA · modifiée le 10/12 23:10 · " + "un avion à hélice cartoon " * 12
        with mock.patch.object(QDialog, "exec", faux_exec):
            t, ok = choisir_element(fen, "Reprendre une création en cours", "Création :", ["court", long], 1)
        self.assertTrue(ok)
        self.assertEqual(t, long)
        g, ecran = vus["geo"], fen.screen().availableGeometry()
        self.assertLessEqual(g.width(), 1000 * 0.8 + 1)             # un texte très long ne l'élargit pas au-delà
        self.assertGreaterEqual(g.width(), min(1000 * 0.8, ecran.width() - 40) - 40)   # 1.4.108 : assez large pour lire
        self.assertTrue(ecran.contains(g))                          # toujours entière dans l'écran
        colle = g.left() <= ecran.left() + 12 or g.right() >= ecran.right() - 12     # recadré par le bord de l'écran
        self.assertTrue(colle or abs(g.center().x() - fen.frameGeometry().center().x()) < 30)
        fen.close()


if __name__ == "__main__":
    unittest.main()
