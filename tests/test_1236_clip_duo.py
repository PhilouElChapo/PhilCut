"""1.4.140 (Philippe, 14/12 23h18 : « les chansons où il y a un duo, comment gérer » ; réponses : PhilCut devine, je corrige ;
les deux ensemble : plan large sans lèvres ; une fiche par chanteur)."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import clip_groupe as CG, atelier_son as S


def voix_duo(d):
    """0-4 s : voix grave (130 Hz) ; 4-8 s : voix aiguë (330 Hz) ; 8-12 s : les deux ensemble."""
    sr = 48000
    t = np.arange(sr * 4) / sr
    def ton(f):
        return sum(0.3 / k * np.sin(2 * np.pi * f * k * t) for k in range(1, 5)) * (1 + 0.05 * np.sin(2 * np.pi * 5 * t))
    x = np.concatenate([ton(130), ton(330), 0.6 * ton(130) + 0.6 * ton(317)]).astype(np.float32) * 0.5
    return S.ecrire_wav(np.stack([x, x], 1), os.path.join(d, "voix.wav"))


class Duo(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1236-")
        self.clip = {"analyse": {"voix": voix_duo(self.d), "chante": True},
                     "groupe": [{"role": "chant", "nom": "Marc", "description": "homme, voix grave"},
                                {"role": "chant2", "nom": "Lisa", "description": "chanteuse, cheveux noirs"},
                                {"role": "guitare", "nom": "Guitare", "description": ""}],
                     "plans": [{"debut": 0.0, "fin": 4.0, "qui": ["chant"], "chant": True, "action": "x", "action_en": "x"},
                               {"debut": 4.0, "fin": 8.0, "qui": ["chant"], "chant": True, "action": "x", "action_en": "x"},
                               {"debut": 8.0, "fin": 12.0, "qui": ["chant", "guitare"], "chant": True, "action": "x",
                                "action_en": "x"}]}

    def test_qui_chante(self):
        self.assertTrue(CG.est_duo(self.clip))
        self.assertEqual(CG.voix_aigue(self.clip), "chant2")
        self.assertEqual(CG.qui_chante(self.clip, 0.2, 3.8), "chant")
        self.assertEqual(CG.qui_chante(self.clip, 4.2, 7.8), "chant2")
        self.assertEqual(CG.qui_chante(self.clip, 8.2, 11.8), "les_deux")

    def test_regler(self):
        pl = CG.regler_voix(self.clip, 2, "les_deux")
        self.assertEqual((pl["qui"], pl["chant"]), (["chant", "chant2", "guitare"], False))
        self.assertIn("wide shot of both", pl["action_en"])
        pl = CG.regler_voix(self.clip, 2, "chant2")
        self.assertEqual((pl["qui"], pl["chant"]), (["chant2", "guitare"], True))
        self.assertNotIn("Les deux", pl["action"])
        pl = CG.regler_voix(self.clip, 0, "")
        self.assertFalse(pl["chant"])
        self.assertFalse(CG.est_duo({"groupe": [{"role": "chant"}]}))



class PartChantee(unittest.TestCase):
    def test_part(self):
        d = tempfile.mkdtemp(prefix="philcut-t1236-")
        sr = 48000
        t = np.arange(sr * 8) / sr
        x = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
        x[sr * 4:] = 0.0                                          # chanté de 0 à 4 s, muet ensuite
        clip = {"analyse": {"voix": S.ecrire_wav(np.stack([x, x], 1), os.path.join(d, "v.wav")), "chante": True},
                "groupe": [{"role": "chant"}], "plans": []}
        self.assertGreater(CG.part_chantee(clip, 0.0, 4.0), 0.9)
        self.assertLess(CG.part_chantee(clip, 4.5, 8.0), 0.1)
        self.assertIsNone(CG.part_chantee({"analyse": {}}, 0, 4))


if __name__ == "__main__":
    unittest.main()
