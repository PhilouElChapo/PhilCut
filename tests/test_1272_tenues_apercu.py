"""1.4.195 (Philippe, 24/12 22h27 et 22h35) : les tenues en images, une tenue créée sur place ; les photos en grand après la bulle."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from PySide6.QtCore import QEvent, QPoint, QRect, QSize
from PySide6.QtGui import QHelpEvent
from PySide6.QtWidgets import QLabel, QListWidget, QListWidgetItem
from app import bibliotheque_creations as B, grand_apercu as G, tenues as T


def photo(d, nom, l=300, h=400):
    ch = os.path.join(d, nom)
    cv2.imwrite(ch, np.full((h, l, 3), 90, np.uint8))
    return ch


def attendre(cond, s=4):
    t = time.time()
    while not cond() and time.time() - t < s:
        app.processEvents()
        time.sleep(0.01)
    return cond()


class Apercu(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1272-")
        self.g = G.installer(app)
        self.assertIs(G.installer(app), self.g)
        self.g.cacher()

    def tearDown(self):
        self.g.cacher()

    def test_bulle_puis_photo(self):
        ch = photo(self.d, "a.png")
        lb = QLabel("x")
        lb.resize(80, 80)
        lb.setToolTip("Clic : en faire la vignette")
        G.avec_image(lb, ch)
        lb.show()
        dedans = lb.mapToGlobal(QPoint(10, 10))
        with mock.patch.object(G.QCursor, "pos", return_value=dedans):
            app.sendEvent(lb, QHelpEvent(QEvent.ToolTip, QPoint(10, 10), dedans))
            self.assertIsNone(self.g.fenetre)                                    # la bulle d'abord
            self.assertGreater(self.g.attente.interval(), 1200)
            self.g.attente.start(1)
            self.assertTrue(attendre(lambda: self.g.fenetre is not None))
            self.assertFalse(self.g.fenetre.geometry().contains(dedans))
        with mock.patch.object(G.QCursor, "pos", return_value=dedans + QPoint(900, 900)):
            self.assertTrue(attendre(lambda: self.g.fenetre is None))              # la souris partie, elle s'en va

    def test_ligne_de_liste(self):
        ch = photo(self.d, "b.png")
        l = QListWidget()
        for n, c in (("un", ch), ("deux", "")):
            l.addItem(G.avec_image(QListWidgetItem(n), c))
        l.resize(200, 200)
        l.show()
        app.processEvents()
        p = l.visualItemRect(l.item(0)).center()
        self.assertEqual(self.g._sous(l.viewport(), p)[2], ch)
        self.assertIsNone(self.g._sous(l.viewport(), l.visualItemRect(l.item(1)).center()))

    def test_place_et_taille(self):
        z = QRect(0, 0, 1024, 768)
        for p in (QPoint(5, 5), QPoint(1000, 700), QPoint(500, 10)):
            r = QRect(self.g.place(QSize(430, 470), p, z), QSize(430, 470))
            self.assertTrue(z.contains(r) and not r.contains(p), p)
        self.assertLessEqual(G.charger(photo(self.d, "c.png", 30, 40), QSize(400, 400)).width(), 60)
        self.assertTrue(G.charger(os.path.join(self.d, "rien.png"), QSize(9, 9)).isNull())
        self.assertLess(G.temps_de_lecture(""), G.temps_de_lecture("Clic : en faire la vignette"))
        self.assertLessEqual(G.temps_de_lecture("x" * 900), 3500)


class Tenues(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1272-")
        self.params = {"dossier_bibliotheque_creations": self.d}
        self.p = mock.patch.object(B, "dossier", lambda *_a, **_k: self.d) if hasattr(B, "dossier") else mock.patch("os.getpid")
        self.p.start()

    def tearDown(self):
        self.p.stop()

    def test_nouvelle_puis_mise(self):
        from app import dialogues_tenues as DT
        vus = []
        c = DT.ChoixTenue(self.params, "", "Celle des photos", "", vus.append)
        self.assertTrue(c.image.isHidden())
        f = photo(self.d, "veste.png")

        def faire(dlg):
            dlg.nom.setText("Veste d'accueil T1272")
            self.assertFalse(dlg.b_garder.isEnabled())
            dlg.desc.setPlainText("veste verte, pantalon crème")
            dlg.choisir_image(f)
            self.assertLess(dlg.minimumSizeHint().width(), 1000)
            dlg.garder()
            return dlg.result()
        with mock.patch.object(DT.DialogueNouvelleTenue, "exec", faire):
            c.neuve()
        t = T.trouver(self.params, c.currentData())
        self.assertEqual((t["nom"], t["source"]), ("Veste d'accueil T1272", "biblio"))
        self.assertTrue(os.path.isfile(t["vue"]))
        self.assertEqual(vus, [t["id"]])
        self.assertFalse(c.image.isHidden())
        self.assertIn("veste verte", c.dit.text())
        self.assertEqual(c.image.property(G.PROPRIETE), t["vue"])
        B.retirer(self.params, B.lire(self.params, "tenue", t["id"][7:]))

    def test_fenetre_des_tenues(self):
        from app import dialogues_tenues as DT, ia
        d = DT.DialogueTenues(None, self.params, "pret:smoking")
        self.assertGreater(d.liste.count(), 20)
        self.assertEqual(d.courante()["id"], "pret:smoking")
        self.assertLess(d.minimumSizeHint().width(), 1000)
        self.assertFalse(d.b_image.isHidden())                                    # sans image : on peut la faire dessiner
        self.assertIn("0,04", d.b_image.text())
        d.cherche.setText("smoking noir")
        self.assertEqual(d.liste.count(), 1)
        octets = open(photo(self.d, "s.png"), "rb").read()
        with mock.patch.object(ia, "generer_image", return_value=octets) as g:
            d.dessiner()
            self.assertTrue(attendre(lambda: d.tache is None))
        self.assertIn("tuxedo", g.call_args[0][1])
        t = d.courante()
        self.assertEqual((t["source"], t["en"][:5]), ("biblio", "black"))
        d.prendre()
        self.assertEqual(d.choisie, t["id"])
        B.retirer(self.params, B.lire(self.params, "tenue", t["id"][7:]))

    def test_fiche_personnage(self):
        from app import dialogues_bibliotheque_creations as DB
        from test_garde_fous import _fenetre
        f, ed = _fenetre()
        cl = next(getattr(DB, n) for n in dir(DB) if n.startswith("Dialogue") and hasattr(getattr(DB, n), "_bande_photos"))
        e = B.garder(self.params, "personnage", "Essai T1272", "x", {"image1": photo(self.d, "p.png")}, {"tenue": {"id": "pret:smoking"}})
        try:
            w = cl(f, self.params)
        except TypeError:
            w = cl(ed)
            w.params = self.params
        w.remplir(e["id"])
        self.assertEqual(w.extra["tenue"].currentData(), "pret:smoking")
        self.assertEqual(w._donnees()["tenue"]["nom"], T.trouver(self.params, "pret:smoking")["nom"])
        self.assertTrue(any(x.property(G.PROPRIETE) for x in w.findChildren(QLabel)))
        B.retirer(self.params, B.lire(self.params, "personnage", e["id"]))


if __name__ == "__main__":
    unittest.main()
