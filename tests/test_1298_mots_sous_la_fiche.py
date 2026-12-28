"""1.4.227 (Philippe, 28/12 22h48) : « Gemini marque en dessous les vues de trois quarts etc., c'est dommage »."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from app import bibliotheque_creations as B, ia, mots_fiche as M, sequence_ia as Q

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fiche(mots=True):
    img = np.full((600, 1000, 3), 208, np.uint8)
    for k, t in enumerate(("FRONT VIEW", "THREE-QUARTER VIEW", "SIDE PROFILE", "BACK VIEW")):
        x = 125 + 250 * k
        cv2.rectangle(img, (x - 30, 60), (x - 6, 565), (40, 40, 90), -1)
        cv2.rectangle(img, (x + 6, 60), (x + 30, 565), (40, 40, 90), -1)
        if mots:
            cv2.putText(img, t, (x - 5 * len(t), 588), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (70, 70, 70), 1, cv2.LINE_AA)
    p = os.path.join(tempfile.mkdtemp(prefix="philcut-t1298-"), "planche.png")
    cv2.imwrite(p, img)
    return p


class Mots(unittest.TestCase):
    def test_effaces_et_rien_d_autre(self):
        p, sans = fiche(), fiche(False)
        self.assertTrue(M.effacer(p))
        a, b = cv2.imread(p).astype(int), cv2.imread(sans).astype(int)
        self.assertLess(np.abs(a - b).max(), 12)
        self.assertFalse(M.effacer(p))
        avant = open(sans, "rb").read()
        self.assertFalse(M.effacer(sans))
        self.assertEqual(open(sans, "rb").read(), avant)

    def test_aucune_photo_livree_touchee(self):
        d = os.path.join(RACINE, "catalogue", "exemples")
        self.assertEqual([n for n in os.listdir(d) if n.endswith(".jpg") and M.a_des_mots(os.path.join(d, n))], [])

    def test_fiche_neuve_et_ancienne(self):
        vu = []
        octets = open(fiche(), "rb").read()
        with mock.patch.object(ia, "generer_image", lambda p, c, **k: (vu.append(c), octets)[1]), mock.patch.object(Q, "_anglais", lambda t, x: t):
            r = Q.planche_personnage(Q.nouvelle(), {"nom": "Eva", "description": "une femme", "images": []}, {"clef_gemini": "x"})
        self.assertFalse(M.a_des_mots(r))
        from PySide6.QtWidgets import QPushButton, QWidget
        from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations
        d = tempfile.mkdtemp(prefix="philcut-t1298-")
        with mock.patch.object(B, "dossier", lambda p: d):
            e = B.garder({}, "personnage", "Eva", "une femme", {"planche": fiche()}, {"mode": "invente"})
            ed = QWidget()
            ed.params = {}
            f = DialogueBibliothequeCreations(ed)
            f.remplir(e["id"])
            b = next(b for b in f.findChildren(QPushButton) if b.text().startswith("Effacer les mots"))
            b.click()
            self.assertFalse(M.a_des_mots(B.lire({}, "personnage", e["id"])["fichiers"]["planche"]))
            self.assertTrue(M.a_des_mots(os.path.join(e["dossier"], ".planche.png.avec_mots")))


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
