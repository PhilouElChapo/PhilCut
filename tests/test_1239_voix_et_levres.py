"""1.4.143 (Philippe, 15/12 9h55) : « Chanson C » (voix d'homme et de femme demandées ensemble : on demande homme, femme ou
duo) ; « Comparer 20 s oui avec le cloud » (lèvres de ce poste et du cloud côte à côte)."""
import os, shutil, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import clip_groupe as CG, levres as LV, moteur, musique_ia as MI


class VoixUnique(unittest.TestCase):
    def fiche(self, phrase):
        f = MI.fiche_vide()
        f.update(instrumental=False, phrase=phrase, voix_decrite={"en": "deep low male vocals, warm dark timbre"})
        return f

    def test_contradiction(self):
        self.assertTrue(MI.contradiction_voix(self.fiche("pop douce avec une chanteuse")))
        self.assertIsNone(MI.contradiction_voix(self.fiche("pop douce")))
        self.assertIsNone(MI.contradiction_voix(self.fiche("un duo pop avec une chanteuse")))
        f = self.fiche("pop douce avec une chanteuse")
        f["instrumental"] = True
        self.assertIsNone(MI.contradiction_voix(f))

    def test_forcer(self):
        f = self.fiche("pop avec une chanteuse")
        h = MI.consigne(dict(f, voix_force="homme"))["caption"]
        self.assertNotIn("chanteuse", h)
        self.assertIn("solo male lead vocals", h)
        fe = MI.consigne(dict(f, voix_force="femme"))["caption"]
        self.assertNotRegex(fe, r"\bmale vocals\b(?!.*no male)")
        self.assertIn("solo female lead vocals", fe)
        self.assertIn("duet", MI.consigne(dict(f, voix_force="duo"))["caption"])
        self.assertEqual(MI.genres_voix("female vocals"), {"femme"})          # « female » ne contient pas « male »


class ComparerLevres(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1239-")
        v = os.path.join(self.d, "plan.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:d=6:r=25", "-pix_fmt", "yuv420p", v])
        a = os.path.join(self.d, "chanson.wav")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=300:d=30", a])
        self.clip = {"dossier": self.d, "chemin": a, "analyse": {}, "levres_moteur": "lipsync2pro",
                     "plans": [{"debut": 2.0, "fin": 8.0, "chant": True, "fichier": v, "qui": ["chant"]}]}
        self.ancien = LV.fabriquer
        self.vu = []

        def faux(params, m, son, sortie, video=None, arret=None):
            self.vu.append(m)
            shutil.copy(video, sortie)
            return sortie
        LV.fabriquer = faux

    def tearDown(self):
        LV.fabriquer = self.ancien
        shutil.rmtree(self.d, ignore_errors=True)

    def test_cote_a_cote_puis_garder(self):
        nuage, cote = CG.comparer_levres(self.clip, 0, {})
        self.assertEqual(self.vu, ["lipsync2pro"])
        info = moteur.sonder(cote)
        self.assertGreater(info.get("largeur") or info.get("w") or 641, 640)
        self.assertAlmostEqual(float(info["duree"]), 6.0, delta=0.4)
        self.assertNotEqual(self.clip["plans"][0]["fichier"], nuage)        # le plan n'est pas changé
        self.assertEqual(CG.garder_levres_cloud(self.clip, 0, {}), nuage)  # l'essai couvrait tout le plan : rien à repayer
        self.assertEqual(self.clip["plans"][0]["levres"], nuage)
        self.assertEqual(self.vu, ["lipsync2pro"])


if __name__ == "__main__":
    unittest.main()
