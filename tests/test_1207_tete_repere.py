"""1.4.108 (Philippe, 11/12 22h11 : la 3D d'une personne déçoit ; « une pseudo boule pour montrer comment on veut orienter, et le
faire générer par Gemini ») : une tête 3D de repère, tournée à la souris, envoyée à l'IA comme guide d'angle seulement."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import atelier_image as AI, objet3d as O3
from test_1202_retours_atelier import _atelier, _attendre


class Tete(unittest.TestCase):
    def test_tete_et_mots(self):
        t = O3.tete_repere()
        face = O3.rendre(t, 0, 0, 0, taille=200)
        dos = O3.rendre(t, 180, 0, 0, taille=200)
        self.assertGreater((face[:, :, 3] > 0).mean(), 0.2)
        # de face on voit la peau, de dos les cheveux (plus sombres)
        self.assertGreater(face[face[:, :, 3] > 0, 2].mean(), dos[dos[:, :, 3] > 0, 2].mean() + 30)
        self.assertIn("facing the camera", O3.orientation_en_mots(0, 0))
        self.assertIn("left side of the image", O3.orientation_en_mots(-35, 0))
        self.assertIn("right side of the image", O3.orientation_en_mots(90, 0))
        self.assertIn("profile", O3.orientation_en_mots(90, 0))
        self.assertIn("behind", O3.orientation_en_mots(180, 0))
        self.assertIn("looking down", O3.orientation_en_mots(0, 30))
        png, sens = AI.image_repere(-35, 0)
        self.assertTrue(png.startswith(b"\x89PNG"))
        self.assertIn("three-quarters", sens)

    def test_envoye_comme_guide(self):
        vu = {}

        def retoucher(params, png, consigne, zones=None, *a, **k):
            vu.update(consigne=consigne, zones=zones)
            return AI.png(np.full((60, 40, 4), 255, np.uint8))
        obj = np.full((60, 40, 4), 200, np.uint8)
        with mock.patch("app.ia.retoucher_image", retoucher):
            AI.nouvel_angle({}, obj, "tete3d", "gemini", b"\x89PNGrepere", "in profile, the nose pointing towards the left")
        self.assertEqual(vu["zones"], b"\x89PNGrepere")
        self.assertIn("ONLY an orientation guide", vu["consigne"])
        self.assertIn("nose pointing towards the left", vu["consigne"])
        with mock.patch("app.ia.retoucher_image", retoucher):
            AI.nouvel_angle({}, obj, "gauche", "gemini")
        self.assertIsNone(vu["zones"])                                  # sans tête : comme avant

    def test_atelier(self):
        dl = _atelier()
        obj = np.full((40, 30, 4), 255, np.uint8)
        with mock.patch("app.dialogues_atelier_image.AI.lire", return_value=obj), \
                mock.patch("app.widgets.ouvrir_fichier", return_value="x.png"):
            dl.ajouter()
        dl.params["ia_confirmer_cout"] = False
        dl.c_angle.setCurrentIndex(dl.c_angle.findData("tete3d"))
        dl._test_angles_tete = (60.0, 10.0, 0.0, 0.45)
        vu = {}

        def angle(params, o, a, mot, repere=None, sens=""):
            vu.update(repere=repere, sens=sens, a=a)
            return np.full((50, 30, 4), 255, np.uint8)
        with mock.patch("app.dialogues_atelier_image.AI.nouvel_angle", angle):
            dl.nouvel_angle()
            t0 = time.time()
            while "repere" not in vu and time.time() - t0 < 20:
                app.processEvents()
                time.sleep(0.03)
            _attendre(dl)
        self.assertTrue(vu["repere"].startswith(b"\x89PNG"))
        self.assertIn("right side of the image", vu["sens"])
        self.assertEqual(len(dl.calques), 1)
        self.assertEqual(dl.calques[0].img.shape[0], 50)                # remplacé par le redessin
        dl.close()


if __name__ == "__main__":
    unittest.main()
