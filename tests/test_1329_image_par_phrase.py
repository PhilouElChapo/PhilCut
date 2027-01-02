"""1.4.252 (Philippe, 02/01/2027 : « relie pour images », « je peux rajouter des photos pour dire de modifier ou de s'inspirer comme dans le web ») :
une seule fenêtre de création d'image, reliée partout où l'on ajoute une image."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import commun                                                   # noqa: E402

app_ = commun.application()
import cv2                                                      # noqa: E402
import numpy as np                                              # noqa: E402
from PySide6.QtCore import QMimeData, QUrl                      # noqa: E402
from PySide6.QtGui import QImage                                # noqa: E402
from PySide6.QtWidgets import QLabel, QWidget                   # noqa: E402
from app import dialogues_images_film as DI, ia, images_film as IF, sequence_ia as Q      # noqa: E402

D = tempfile.mkdtemp(prefix="philcut-t1329-")
P = {"clef_gemini": "x", "clef_xai": "y"}


def image(nom="p.png"):
    im = np.full((240, 320, 3), 205, np.uint8)
    cv2.circle(im, (160, 120), 60, (20, 60, 200), -1)
    f = os.path.join(D, nom)
    cv2.imwrite(f, im)
    return f


OCTETS = open(image(), "rb").read()


def demande(**k):
    return {"texte": "un burger", "images": [], "moteur": "gemini", "nom": "", "role": "lieu", "usage": "phrase", "seul": False, "format": "1:1", **k}


class Base(unittest.TestCase):
    def setUp(self):
        self.appels = []
        self.dos = tempfile.mkdtemp(dir=D)

        def faux(params, consigne, images, delai=240, format_=None, legendes=None, moteur="gemini"):
            self.appels.append({"c": consigne, "i": images, "f": format_, "l": legendes, "m": moteur})
            return OCTETS
        for p in (mock.patch.object(ia, "generer_image_refs", faux), mock.patch.object(Q, "_anglais", lambda t, *_a: t),
                  mock.patch.object(IF, "dossier_creees", lambda: self.dos)):
            p.start()
            self.addCleanup(p.stop)


class Creation(Base):
    def test_sans_photo_et_objet_seul(self):
        f = IF.creer_seule(P, demande(seul=True, texte="un burger / géant"))
        im = cv2.imread(f, cv2.IMREAD_UNCHANGED)
        self.assertEqual(im.shape[2], 4)
        self.assertLess(im.shape[1], 200)                       # recadrée au sujet
        self.assertEqual(os.path.basename(f), "un_burger_géant.png")
        self.assertEqual(self.appels[0]["l"], [])
        g = IF.creer_seule(P, demande(texte="un burger / géant"))
        self.assertNotEqual(f, g)                               # jamais l'une sur l'autre
        self.assertEqual(len(IF.creees()), 2)

    def test_chaque_usage_dit_autre_chose(self):
        a, b = image("a.png"), image("b.png")
        for u, mot in (("phrase", "the way the description asks"), ("modifier", "Edit photo 1"), ("inspirer", "Take inspiration"), ("telles", "exactly as they are")):
            IF.creer_seule(P, demande(images=[a, b], usage=u, format=""))
            x = self.appels[-1]
            self.assertIn(mot, x["c"])
            self.assertEqual(x["i"], [a, b])
            self.assertIn("photo 2", x["l"][1])
            self.assertIsNone(x["f"])                           # la forme de la photo
            self.assertEqual("photorealistic by default" in x["c"], u == "telles")

    def test_fond_non_retire_l_image_payee_reste(self):
        with mock.patch("app.fond.retirer_fond", side_effect=RuntimeError("non")):
            self.assertTrue(os.path.exists(IF.creer_seule(P, demande(seul=True))))

    def test_le_film_garde_sa_consigne(self):
        s = {"format": "9:16"}
        with mock.patch.object(Q, "dossier", lambda _s: self.dos):
            IF.creer(P, s, "une entrée", [image("c.png")])
            self.assertIn("film still", self.appels[-1]["c"])
            self.assertIn("exactly as they are", self.appels[-1]["c"])
            self.assertEqual(self.appels[-1]["f"], "9:16")
            IF.creer(P, s, "une entrée", [image("c.png")], usage="inspirer")
            self.assertIn("Take inspiration", self.appels[-1]["c"])


class Fenetre(Base):
    def ouvrir(self, **k):
        w = QWidget()
        self.addCleanup(w.deleteLater)
        d = DI.DialogueCreerImage(w, P, None, phrase="un burger", seul=True, format_="1:1", **k)
        d.show()
        app_.processEvents()
        self.addCleanup(d.hide)
        return d

    def test_photos_accord_format(self):
        d = self.ouvrir()
        self.assertTrue(d.b_ok.isEnabled())
        self.assertTrue(d.usage.isHidden() and d.accord.isHidden() and d.role.isHidden())
        d.joindre([image("a.png"), image("b.png")])
        self.assertFalse(d.b_ok.isEnabled())                    # l'accord d'abord
        d.accord.setChecked(True)
        self.assertTrue(d.b_ok.isEnabled())
        q = d.demande()
        self.assertEqual((q["usage"], q["format"], q["seul"]), ("phrase", "", False))
        app_.processEvents()
        if os.environ.get("PHILCUT_VUE"):
            d.grab().save(os.environ["PHILCUT_VUE"])
        self.assertLessEqual(d.width(), 1024)
        d.retirer(0)
        self.assertEqual(d.l_jointes.item(0).text(), "photo 1")
        d.retirer(0)
        self.assertTrue(d.demande()["format"])

    def test_coller_et_glisser(self):
        d = self.ouvrir()
        m = QMimeData()
        m.setUrls([QUrl.fromLocalFile(image("a.png"))])
        d.t.insertFromMimeData(m)
        m = QMimeData()
        m.setImageData(QImage(image("b.png")))
        d.t.insertFromMimeData(m)
        m = QMimeData()
        m.setText(" géant")
        d.t.insertFromMimeData(m)
        self.assertEqual(len(d.jointes), 2)
        self.assertIn("géant", d.t.toPlainText())

    def test_reprendre_gratuit_ou_modifier(self):
        f = IF.creer_seule(P, demande())
        for k in (0, 1):
            d = self.ouvrir()
            d._test_reprise = k
            with mock.patch.object(DI, "choisir_element", lambda *a, **_k: (a[3][0], True)):
                d.reprendre()
            self.assertEqual((d.choisie, d.jointes), ((f, []) if k == 0 else ("", [f])))

    def test_sans_clef(self):
        d = DI.DialogueCreerImage(None, {}, None, phrase="x")
        self.assertFalse(d.b_ok.isEnabled())


class Relie(Base):
    def attendre(self, parent):
        for t in parent.taches:
            t.wait(20000)
        for _i in range(10):
            app_.processEvents()

    def test_le_resultat_arrive_et_l_etat_le_dit(self):
        w = QWidget()
        w.etat = QLabel("")
        w._test_creer = lambda d: True
        recu = []
        DI.par_phrase(w, P, recu.append, "un burger")
        self.attendre(w)
        self.assertEqual(len(recu), 1)
        self.assertIn("✓", w.etat.text())
        w._test_creer = lambda d: False                         # annulé : rien ne part
        n = len(self.appels)
        self.assertIsNone(DI.par_phrase(w, P, recu.append, "un burger"))
        self.assertEqual(len(self.appels), n)

    def test_l_eclate_recoit_la_photo(self):
        from app.dialogues_eclate import DialogueEclate
        d = DialogueEclate(None, dict(P))
        self.assertEqual(len(d.b_photo.menu().actions()), 2)
        d._test_creer = lambda x: True
        d.t.setPlainText("un burger")
        d.creer_photo()
        self.attendre(d)
        self.assertTrue(os.path.exists(d.projet["photo"]))

    def test_les_cinq_entrees(self):
        racine = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app")
        for f in ("atelier_image", "motion_libre", "eclate", "image_depart", "video_libre"):
            with open(os.path.join(racine, f"dialogues_{f}.py"), encoding="utf-8") as x:
                self.assertIn("par_phrase(self", x.read(), f)


if __name__ == "__main__":
    unittest.main()
