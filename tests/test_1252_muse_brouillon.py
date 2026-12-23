"""1.4.162 (Philippe, 19/12) : le brouillon 3D (Blender) suivi par Muse Video 2 (« the camera, positions and timing of
@Video1 », guide Meta), avec une première image rendue réelle ; l'explosion 3D refaite en vraie matière par Muse."""
import os, shutil, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import eclate_3d as E3, generateurs_video as GV, ia, moteur, motion_pro as MP


def video(ch, d=3.0):
    moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", f"testsrc=s=640x360:d={d}:r=25", "-pix_fmt", "yuv420p", ch])
    return ch


class Muse(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1252-")
        self.v = video(os.path.join(self.d, "brouillon.mp4"))
        self.img = os.path.join(self.d, "pilote.png")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=512x512", "-frames:v", "1", self.img])
        self.vus = []

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def faux(self, cle, point, corps, sortie, progression=None, arret=None, attente=300.0):
        self.vus.append((point, corps))
        shutil.copy(self.v, sortie)
        return sortie

    def test_guide_muse(self):
        params = {"clef_fal": "f"}
        m = GV.guides(params)[0]
        self.assertEqual(m["id"], "seedance-guide")          # 1.4.187 : la méthode Blender ; Muse reste au choix
        self.assertEqual(GV.prix_guide(GV.guide("muse-guide"), 3), round(0.16 * 4 + 0.04, 2))
        with mock.patch.object(GV, "attendre_fal", self.faux), mock.patch.object(GV, "televerser", lambda c, ch: "u"):
            GV.generer_guide(params, "muse-guide", self.v, [self.img], "@Image1 is the pilot. 0-2 s: he walks, no text.",
                             os.path.join(self.d, "o.mp4"), 3, depart=self.img)
        point, corps = self.vus[0]
        self.assertEqual(point, GV.MUSE_RETOUCHE)
        p = corps["prompt"]
        self.assertTrue(p.startswith("Restyle @Video1 into a live-action shot, do not continue it: keep exactly the camera"))
        self.assertIn("@Image2 is the first frame of the shot", p)
        self.assertIn("No speech, no music.", p)
        self.assertEqual(GV.negations(p), [])
        self.assertEqual(len(corps["reference_image_urls"]), 2)

    def test_depart_reel(self):
        vus = []
        png = open(self.img, "rb").read()
        with mock.patch.object(ia, "generer_image_refs", lambda prm, c, refs, **k: vus.append((c, refs, k)) or png):
            f = MP.depart_reel({"clef_gemini": "g"}, self.v, [self.img], ["pilot (fiche)"], "a pilot walks", self.d)
        self.assertTrue(os.path.exists(f))
        c, refs, k = vus[0]
        self.assertIn("exactly the same camera angle", c)
        self.assertEqual(len(refs), 2)
        self.assertTrue(k["legendes"][0].startswith("the layout"))

    def test_explosion_reelle(self):
        photo = np.zeros((200, 200, 3), np.uint8)
        with mock.patch.object(GV, "attendre_fal", self.faux), mock.patch.object(GV, "televerser", lambda c, ch: "u"):
            E3.video_reelle({"clef_fal": "f"}, self.v, photo, os.path.join(self.d, "r.mp4"))
        p = self.vus[0][1]["prompt"]
        self.assertIn("@Image1 is the reference photo of the real object", p)
        self.assertEqual(GV.negations(p), [])
        self.assertEqual(E3.prix_video_reelle(self.v), 0.64)
        self.assertEqual(GV.negations(E3.CONSIGNE_REEL), [])


if __name__ == "__main__":
    unittest.main()
