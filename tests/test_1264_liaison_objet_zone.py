"""1.4.185 (Philippe, 22/12 23h24) : zone rouge gardée ou inversée, damier visible ; plan de liaison entre deux images d'un objet
(éclaté, caméra fixe) et retour à l'envers."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import cv2
import numpy as np
from app import atelier_image as AI, liaison as L, moteur
from app.projet import Projet, fin_clip


class Zone(unittest.TestCase):
    def setUp(self):
        from app.dialogues_atelier_image import DialogueAtelierImage
        d = tempfile.mkdtemp(prefix="philcut-t1264-")
        img = np.full((120, 200, 4), 255, np.uint8)
        img[:, :, :3] = (40, 160, 40)
        self.at = DialogueAtelierImage(None, AI.ecrire(img, os.path.join(d, "a.png")))
        self.m = np.zeros((120, 200), np.uint8)
        self.m[30:90, 60:140] = 255
        self.at.toile.poser_masque(self.m)

    def test_garder_le_rouge_et_damier(self):
        at = self.at
        at.x_recadrer_sujet.setChecked(False)
        at.show()
        at.b_garder_zone.click()
        app.processEvents()
        self.assertEqual((int(at.img[5, 5, 3]), int(at.img[60, 100, 3])), (0, 255))
        vue = at.toile.viewport().grab().toImage()
        ici = [vue.pixelColor(at.toile.mapFromScene(x, 10)).getRgb()[:3] for x in range(5, 195)]
        self.assertGreater(len({c for c in ici}), 1)                       # deux gris : le damier se voit
        self.assertTrue(all(abs(c[0] - c[1]) < 6 and abs(c[1] - c[2]) < 6 for c in ici))
        at.hide()

    def test_inverser_puis_enlever(self):
        at = self.at
        at.b_inverser_zone.click()
        n = at.toile.masque_np()
        self.assertEqual((int(n[5, 5]), int(n[60, 100])), (255, 0))
        at.b_enlever_zone.click()
        self.assertEqual((int(at.img[5, 5, 3]), int(at.img[60, 100, 3])), (0, 255))
        at.revenir()
        at.revenir()
        self.assertEqual(int(at.toile.masque_np()[60, 100]), 255)           # la zone d'avant est revenue


class Recettes(unittest.TestCase):
    def test_eclate_avion_et_decor_vide(self):
        c = {k: (lib, t) for k, lib, t in AI.RECETTES}
        self.assertIn("same camera", AI.consigne_recette(c["eclate_engin"][0]))
        self.assertIn("empty", AI.consigne_recette(c["decor_seul"][0]))


class Liaison(unittest.TestCase):
    def setUp(self):
        self.d = d = tempfile.mkdtemp(prefix="philcut-t1264-")
        self.p = p = Projet("t", "16:9")
        self.c = []
        for k, coul in enumerate(((0, 0, 200), (200, 0, 0), (0, 200, 0))):
            f = os.path.join(d, f"i{k}.png")
            cv2.imwrite(f, np.full((180, 320, 3), coul, np.uint8))
            m = p.ajouter_media(f, moteur.sonder(f))
            self.c.append(p.ajouter_clip(m["id"], piste="video", debut=3.0 * k, src_debut=0.0, src_fin=3.0))

    def test_deux_photos_proposent_l_eclate(self):
        a, b, _c = self.c
        self.assertTrue(L.deux_photos(self.p, a, b))
        props = L.propositions_regles({"photos": True})
        self.assertIn("éclate", props[0]["titre"])
        self.assertNotIn("éclate", L.propositions_regles({})[0]["titre"])
        self.assertTrue(L.camera_fixe(props[0]["consigne"]))

    def test_grok_camera_fixe(self):
        from app import generateurs_video as V
        vu = []
        with mock.patch.object(V, "clef", lambda *a: "k"), mock.patch.object(V, "generer", lambda *a, **k: vu.append((a[2], k)) or "x"):
            L.fabriquer("grok", "a.png", "b.png", L.PROPOSITIONS_OBJET[0][2], "s.mp4", 5, {})
            L.fabriquer("grok", "a.png", "b.png", "The camera rises", "s.mp4", 5, {})
        self.assertNotIn("camera move", vu[0][0])
        self.assertIn("camera move", vu[1][0])
        self.assertEqual((vu[0][1]["image"], vu[0][1]["image_fin"]), ("a.png", "b.png"))

    def test_retour_a_l_envers(self):
        a, b, c = self.c
        film = os.path.join(self.d, "f.mp4")
        moteur.lancer(["-y", "-f", "lavfi", "-i", "color=red:s=320x180:d=1:r=24", "-f", "lavfi", "-i", "color=blue:s=320x180:d=1:r=24",
                       "-filter_complex", "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]", "-pix_fmt", "yuv420p", film])
        pose = L.poser(self.p, a, b, film)
        env = L.a_l_envers(film, os.path.join(self.d, "r.mp4"))
        cap = cv2.VideoCapture(env)
        px = cap.read()[1][90, 160]
        self.assertGreater(int(px[0]), int(px[2]))                          # commence par le bleu
        r = L.poser_retour(self.p, b, pose, env)
        self.assertAlmostEqual(r["debut"], fin_clip(b), 2)
        self.assertGreaterEqual(c["debut"], fin_clip(r) - 0.01)             # la suite est décalée, rien n'est recouvert


if __name__ == "__main__":
    unittest.main()
