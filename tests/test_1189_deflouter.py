"""1.4.82 : déflouter une photo (Atelier image › Effacer). NAFNet est remplacé ici par de fausses sessions (le vrai modèle est
essayé par outils_dev/essai_atelier_image.py) ; sans modèle, OpenCV accentue les détails."""
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from app import atelier_image as AI


class FauxModele:
    """Rend l'image reçue (identité) ; note les tailles vues."""
    def __init__(self, forme):
        self.forme, self.vues = forme, []

    def get_inputs(self):
        return [type("I", (), {"name": "x", "shape": self.forme})]

    def get_outputs(self):
        return [type("O", (), {"name": "y"})]

    def run(self, _n, d):
        x = d["x"]
        self.vues.append(x.shape[2:])
        if isinstance(self.forme[2], int):
            assert x.shape[2:] == tuple(self.forme[2:]), x.shape
        return [x]


def scene():
    img = np.full((300, 700, 3), 230, np.uint8)
    cv2.putText(img, "Deflouter 1.4.82", (20, 160), cv2.FONT_HERSHEY_SIMPLEX, 2, (20, 20, 20), 3, cv2.LINE_AA)
    return np.dstack([img, np.full(img.shape[:2], 255, np.uint8)])


class Deflouter(unittest.TestCase):
    def test_opencv_sans_modele(self):
        img = scene()
        floue = img.copy()
        floue[:, :, :3] = cv2.GaussianBlur(img[:, :, :3], (0, 0), 2)
        with mock.patch.object(AI, "modele_labo", lambda g, p=None: None):
            r, meth = AI.deflouter(floue, 1.0)
            r0, _m = AI.deflouter(floue, 0.0)
        self.assertEqual(meth, "opencv")
        lap = lambda a: cv2.Laplacian(cv2.cvtColor(a[:, :, :3], cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
        self.assertGreater(lap(r), 1.5 * lap(floue))
        self.assertTrue((r0 == floue).all())
        self.assertTrue((r[:, :, 3] == 255).all())

    def test_nafnet_par_tuiles(self):
        img = scene()
        for forme in ([1, 3, "h", "w"], [1, 3, 256, 256]):
            s = FauxModele(forme)
            with mock.patch.object(AI, "modele_labo", lambda g, p=None: "deflouter_nafnet"), \
                    mock.patch.object(AI, "_session", lambda c, r, p=None: s):
                out, meth = AI.deflouter(img, 1.0)
            self.assertEqual(meth, "nafnet")
            self.assertLessEqual(int(np.abs(out.astype(int) - img.astype(int)).max()), 1)   # identité : rien ne bouge
            self.assertTrue(s.vues)

    def test_bouton_visible(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        from PySide6.QtWidgets import QPushButton
        import inspect
        self.assertIn("deflouter", inspect.getsource(DialogueAtelierImage))
        self.assertTrue(hasattr(DialogueAtelierImage, "deflouter"))
        self.assertTrue(QPushButton)


if __name__ == "__main__":
    unittest.main()
