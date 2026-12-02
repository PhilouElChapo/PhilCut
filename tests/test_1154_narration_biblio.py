"""1.4.34 (Philippe, 02/12) : une voix de narration gardée par la musique (timbre, avec l'accord, rôle Narration) sert aussi
à dire un texte : elle apparaît dans les voix parlées (voix off, « Continuer avec ma voix », personnage qui parle)."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun  # noqa: F401
from app import bibliotheque_creations as B, voix_familles as VF


def _wav():
    from app import moteur
    f = os.path.join(tempfile.mkdtemp(), "voix.wav")
    moteur.lancer(["-f", "lavfi", "-i", "sine=frequency=220:duration=6", f])
    return f


class TestNarrationDeLaBibliotheque(unittest.TestCase):
    def test_timbre_de_narration_dit_un_texte(self):
        params = {}
        w = _wav()
        narr = B.garder(params, "voix", "Secrétaire Voix", "", {"voix_seule": w}, {"accord": True, "role": "narration"})
        chant = B.garder(params, "voix", "Chanteur", "", {"voix_seule": w}, {"accord": True, "role": "chanteur"})
        sans = B.garder(params, "voix", "Sans accord", "", {"voix_seule": w}, {"accord": False, "role": "narration"})
        noms = [x["nom"] for x in VF.voix_parlees(params)]
        self.assertIn("Secrétaire Voix", noms)
        self.assertNotIn("Chanteur", noms, "une voix chantée ne lit pas un texte")
        self.assertNotIn("Sans accord", noms, "jamais sans l'accord de la personne")
        x = next(x for x in VF.voix_parlees(params) if x["nom"] == "Secrétaire Voix")
        self.assertTrue(os.path.exists(x["chemin"]))
        for e in (narr, chant, sans):
            import shutil
            shutil.rmtree(os.path.dirname(e["fichiers"]["voix_seule"]), ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
