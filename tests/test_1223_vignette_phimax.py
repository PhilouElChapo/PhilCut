"""1.4.127 (Philippe, 14/12 : le cas PhiMax, « tout faire par PhilCut ») : têtes des pilotes en logo cartoon de profil (un seul
passage), image retournée (miroir), vignette composée avec mes images dans l'atelier de logo (16:9) et utilisée comme
vignette de la vidéo, styles « cartoon années 60 », guides pour l'aide et l'assistante."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
import cv2
from PySide6.QtWidgets import QApplication
from app import atelier_image as AI, logo as LG, styles_ia as S, bibliotheque_creations as B


def photo(d):
    img = np.full((360, 640, 3), 200, np.uint8)
    cv2.rectangle(img, (40, 100), (200, 300), (30, 30, 200), -1)          # à gauche : rouge
    ch = os.path.join(d, "photo.png")
    cv2.imwrite(ch, img)
    return ch


class Atelier(unittest.TestCase):
    def test_miroir(self):
        img = cv2.imread(photo(tempfile.mkdtemp()))
        m = AI.miroir(img)
        self.assertEqual(tuple(m[200, 500]), (30, 30, 200))               # le rouge est passé à droite

    def test_tete_logo_un_seul_passage(self):
        vu = []
        with mock.patch.object(AI, "styliser_zone", lambda *a, **k: vu.append(a) or np.zeros((10, 10, 4), np.uint8)):
            AI.tete_logo({}, np.zeros((10, 10, 3), np.uint8), None, "droite", "cartoon60")
        self.assertEqual(len(vu), 1)
        params, img, masque, style, libre, transparent = vu[0][:6]
        self.assertEqual(style, "cartoon60")
        self.assertIn("facing to the RIGHT", libre)
        self.assertTrue(transparent)
        self.assertIn("1960s", AI.consigne_style("cartoon60"))

    def test_fenetre(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        d0 = tempfile.mkdtemp()
        dl = DialogueAtelierImage(None, photo(d0), params={})
        dl.retourner_image()
        self.assertEqual(tuple(dl.img[200, 500][:3]), (30, 30, 200))
        dl.revenir()
        self.assertEqual(tuple(dl.img[200, 40][:3]), (30, 30, 200))
        m = np.zeros(dl.img.shape[:2], np.uint8)
        m[100:300, 40:200] = 255
        dl._masque = lambda obligatoire=True: m
        dl._confirmer = lambda *a, **k: True
        tete = np.zeros((120, 100, 4), np.uint8)
        tete[20:100, 20:80] = (0, 200, 255, 255)
        with mock.patch.object(AI, "tete_logo", lambda *a, **k: tete):
            t = dl.tete_logo("droite")
            fin = time.time() + 10
            while t.isRunning() and time.time() < fin:
                QApplication.processEvents()
                time.sleep(0.02)
            for _i in range(20):
                QApplication.processEvents()
        self.assertTrue(dl.calques)
        self.assertFalse(dl.b_tete_biblio.isHidden())
        params = {}
        dl.params = params
        e = dl.tete_vers_biblio("Pilote 1223")
        self.addCleanup(lambda: B.retirer(params, e))
        self.assertEqual(e["genre"], "logo")
        dl.close()


class VignetteMesImages(unittest.TestCase):
    def test_atelier_de_logo_vignette(self):
        from app.fenetre import Fenetre
        from app.dialogues_logo import DialogueLogo
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        d0 = tempfile.mkdtemp()
        tete = os.path.join(d0, "tete.png")
        im = np.zeros((100, 80, 4), np.uint8)
        im[:, :40] = (0, 0, 255, 255)                                       # moitié gauche rouge
        cv2.imwrite(tete, im)
        e = B.garder(ed.params, "logo", "Tête 1223", "", {"image": tete})
        self.addCleanup(lambda: B.retirer(ed.params, e))
        dl = DialogueLogo(None, ed.params, nom="PhiMax", projet=ed.projet, vignette=True)
        self.assertEqual((dl.logo["largeur"], dl.logo["hauteur"]), (1280, 720))
        self.assertEqual(dl.logo["elements"][0]["texte"], "PhiMax")
        dl._ajouter_biblio(e["id"])
        el = dl.logo["elements"][-1]
        el.update(x=200, y=200, l=200, h=250)
        q0 = LG.rendre(dl.logo)
        el["miroir"] = True
        q1 = LG.rendre(dl.logo)
        self.assertNotEqual(q0.pixelColor(150, 200).name(), q1.pixelColor(150, 200).name())   # retournée
        jpg = dl.utiliser_comme_vignette()
        self.assertTrue(os.path.exists(jpg))
        self.assertEqual(ed.projet.d["vignette_image"], jpg)
        dl.close()
        ed.projet.modifie = False

    def test_depuis_la_fenetre_vignette(self):
        from app.fenetre import Fenetre
        from app.dialogues_vignette import DialogueVignette
        import app.vignette as V
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        dv = DialogueVignette(ed, V.nouvelle_recette("youtube"), usage="vignette")
        dv._test_logo = True
        dl = dv.avec_mes_images()
        self.assertEqual((dl.logo["largeur"], dl.logo["hauteur"]), (1280, 720))
        dl.close(), dv.close()
        ed.projet.modifie = False


class StylesEtGuides(unittest.TestCase):
    def test_style_annees_60(self):
        tr = S.transposer("une tête à la manière du cartoon américain années 60", "image", {})
        self.assertIn("1960s", tr["ajout"])
        self.assertEqual(S.genre("cartoon américain années 60"), "graphisme")

    def test_guides(self):
        from app import guides as G
        ids = {g.get("id") for g in G.guides()}
        self.assertTrue({"personnage_logo", "vignette_chaine"} <= ids)


if __name__ == "__main__":
    unittest.main()
