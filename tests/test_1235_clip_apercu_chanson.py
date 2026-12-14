"""1.4.139 (Philippe, 14/12 23h18) : regarder un plan du clip avec son passage de la chanson, pour juger les lèvres."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import clip_groupe as CG, moteur


class Apercu(unittest.TestCase):
    def test_plan_avec_la_chanson(self):
        d = tempfile.mkdtemp(prefix="philcut-t1235-")
        chanson = commun.musique_test(d, "chanson.mp3", duree=8)
        video = commun.video_test(d, "plan.mp4", duree=3)
        clip = {"chemin": chanson, "dossier": d, "plans": [
            {"debut": 2.0, "fin": 5.0, "fichier": video, "reprend": None},
            {"debut": 5.0, "fin": 8.0, "fichier": "", "reprend": 0},
            {"debut": 0.0, "fin": 2.0, "fichier": "", "reprend": None}]}
        CG.dossier = (lambda vrai: (lambda c: d))(CG.dossier)
        a = CG.apercu_avec_chanson(clip, 0)
        s = moteur.sonder(a)
        self.assertTrue(s.get("audio") or s.get("canaux") or "audio" in str(s).lower())
        self.assertAlmostEqual(float(s["duree"]), 3.0, delta=0.3)
        self.assertEqual(CG.apercu_avec_chanson(clip, 0), a)          # gardé, pas refait
        self.assertTrue(CG.apercu_avec_chanson(clip, 1))               # plan qui en reprend un autre
        self.assertIsNone(CG.apercu_avec_chanson(clip, 2))             # pas encore de vidéo


if __name__ == "__main__":
    unittest.main()
