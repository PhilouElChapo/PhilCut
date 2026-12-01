"""1.4.32 (Philippe, 02/12 00h36 : « quand je fais play, le système scintille », l'export étant bon) : un plan dont le début
a été coupé (src_debut > 0) faisait clignoter l'aperçu. Le lecteur met un instant à sauter au début voulu ; pendant ce temps
sa position, plus petite que src_debut, donnait un instant AVANT le plan : l'aperçu repassait au plan d'avant (ou au vide,
compteur « -1:60.0 »), puis revenait, en boucle."""
import unittest

import commun  # noqa: F401
from app import apercu as AP


class TestDebutCoupe(unittest.TestCase):
    def test_jamais_avant_le_debut_du_plan(self):
        premier = {"debut": 0.0, "src_debut": 0.3, "vitesse": 1.0}
        self.assertGreaterEqual(AP.instant_lu(premier, 0.0, 0.02), 0.0, "pas d'instant négatif")
        suivant = {"debut": 5.0, "src_debut": 0.3, "vitesse": 1.0}
        self.assertGreaterEqual(AP.instant_lu(suivant, 0.0, 5.02), 5.0, "on ne retombe pas dans le plan d'avant")
        self.assertGreaterEqual(AP.instant_lu(suivant, 0.25, 5.1), 5.0)

    def test_la_lecture_normale_ne_change_pas(self):
        c = {"debut": 5.0, "src_debut": 0.3, "vitesse": 1.0}
        self.assertAlmostEqual(AP.instant_lu(c, 1.3, 6.0), 6.0)
        self.assertAlmostEqual(AP.instant_lu(c, 1.3, 6.2), 6.0, msg="le lecteur fait foi quand il est proche de l'horloge")
        self.assertAlmostEqual(AP.instant_lu(c, 9.0, 6.0), 6.0, msg="l'horloge reprend la main si le lecteur s'égare")
        v = {"debut": 2.0, "src_debut": 1.0, "vitesse": 2.0}
        self.assertAlmostEqual(AP.instant_lu(v, 3.0, 3.0), 3.0)


if __name__ == "__main__":
    unittest.main()
