"""1.4.123 (Philippe, 13/12 : « un vrai logo ») : le dessin de l'IA (sans lettres) en haut, le nom posé par PhilCut en vraie
police dessous ; depuis l'Atelier IA (effet logo) et dans l'atelier de logo (« Dessin par l'IA de ce poste »)."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QColor
from app import logo as LG


def dessin(d, couleur="#e0a000"):
    ch = os.path.join(d, "marque.png")
    q = QImage(300, 200, QImage.Format_ARGB32)
    q.fill(QColor("#ffffff"))
    for x in range(60, 240):
        for y in range(40, 160):
            q.setPixelColor(x, y, QColor(couleur))
    q.save(ch)
    return ch


class VraiLogo(unittest.TestCase):
    def test_marque_et_nom(self):
        d = tempfile.mkdtemp()
        lg = LG.avec_marque("Phimax Airlines", dessin(d))
        types = [e["type"] for e in lg["elements"]]
        self.assertEqual(types, ["image", "texte"])
        img, txt = lg["elements"]
        self.assertEqual(txt["texte"], "Phimax Airlines")
        self.assertGreater(txt["y"], img["y"] + img["h"] / 2 - 1)          # le nom sous le dessin
        self.assertNotEqual(txt["couleur"], "#222222")                     # couleur tirée du dessin (orangé)
        self.assertFalse(LG.rendre(lg).isNull())

    def test_dessin_local_sans_lettres(self):
        from app import creatif as C, traduction_recherche as TR
        vu = {}
        with mock.patch.object(C, "image", lambda p, s, params=None, negatif="", **k: vu.update(p=p, n=negatif)), \
                mock.patch.object(TR, "phrase_en_anglais", lambda t: ("yellow cartoon plane", "service", [])):
            LG.image_locale({}, "un avion jaune", "/tmp/x.png")
        self.assertIn("NO text", vu["p"])
        self.assertIn("yellow cartoon plane", vu["p"])
        self.assertIn("letters", vu["n"])

    def test_atelier_vers_logo(self):
        from app.fenetre import Fenetre
        from app.dialogues_creatif import DialogueAtelierIA
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        d = tempfile.mkdtemp()
        dl = DialogueAtelierIA(ed, "logo")
        dl.resultat = dessin(d)
        dl._test_logo = True
        lg = dl._finir_logo("Phimax")
        self.assertEqual([e["type"] for e in lg.logo["elements"]], ["image", "texte"])
        self.assertEqual(lg.logo["elements"][1]["texte"], "Phimax")
        lg.close()

    def test_atelier_logo_dessin_local(self):
        from app.dialogues_logo import DialogueLogo
        d = tempfile.mkdtemp()
        dl = DialogueLogo(None, {}, nom="Phimax", dessin=dessin(d))
        neuf = dessin(tempfile.mkdtemp(), "#2050c0")
        with mock.patch.object(LG, "image_locale", lambda params, c, s, *a, **k: neuf):
            t = dl._image_locale("un avion")
            fin = time.time() + 10
            while t.isRunning() and time.time() < fin:
                QApplication.processEvents()
                time.sleep(0.02)
            for _i in range(20):
                QApplication.processEvents()
        self.assertEqual(dl.logo["elements"][0]["chemin"], neuf)          # le dessin change, le nom reste
        self.assertEqual(dl.logo["elements"][1]["texte"], "Phimax")
        dl.close()


if __name__ == "__main__":
    unittest.main()
