"""1.4.240 (Philippe, 01/01/2027 : « HappyWan à intégrer ») : HappyWan par fal.ai, d'après la page API relevée le 01/01/2027
(« alibaba/happy-wan/reference-to-video »). Pas de vraie clef ici : on vérifie la demande qui partirait."""
import os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
commun.application()
from app import generateurs_video as GV, moteur, sequence_ia as Q

ENVOI = lambda ch: "u:" + os.path.basename(ch)         # noqa: E731


class Base(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        from PIL import Image
        self.img = os.path.join(self.d, "fiche.png")
        Image.new("RGB", (600, 600), (90, 40, 20)).save(self.img)
        self.son = os.path.join(self.d, "voix.wav")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=6", self.son])


class TestDemande(Base):
    def test_fiches_et_voix_citees_sans_arobase(self):
        m = GV.modele("happywan-ref")
        c = GV.corps_happywan("k", m, "Avril walks to the window.", 7.4, "9:16", self.img, [("Avril", [self.img, self.img])],
                              [("Avril", self.son)], envoyer=ENVOI)
        self.assertEqual((c["duration"], c["resolution"], c["aspect_ratio"], c["audio"]), (8, "720p", "9:16", True))
        self.assertEqual(len(c["reference_image_urls"]), 2)          # départ, puis la fiche (la même image n'est envoyée qu'une fois)
        self.assertEqual(len(c["reference_audio_urls"]), 1)
        p = c["prompt"]
        self.assertIn("Image 1 is the first frame", p)
        self.assertIn("Image 2 is the reference sheet of Avril", p)
        self.assertIn("Avril speaks with the voice of Audio 1", p)
        self.assertNotIn("@", p)

    def test_plusieurs_plans_dans_la_consigne(self):
        m = GV.modele("happywan-ref")
        c = GV.corps_happywan("k", m, "ignored", 5, "16:9", multi=[("She opens the door.", 4), ("She smiles at the camera.", 6.2)],
                              envoyer=ENVOI)
        self.assertIn("Shot 1 (0-4 s): She opens the door.", c["prompt"])
        self.assertIn("Shot 2 (4-10 s): She smiles at the camera.", c["prompt"])
        self.assertEqual(c["duration"], 10)
        self.assertFalse(c["audio"])
        self.assertNotIn("reference_image_urls", c)

    def test_format_inconnu_et_duree_bornee(self):
        m = GV.modele("happywan")
        c = GV.corps_happywan("k", m, "A plane lands.", 60, "2:1", envoyer=ENVOI)
        self.assertEqual((c["duration"], c["aspect_ratio"]), (45, "16:9"))

    def test_la_demande_part_au_bon_endroit(self):
        vu = {}

        def attendre(cle, point, corps, sortie, *a, **k):
            vu.update(point=point, corps=corps)
            return sortie
        with mock.patch.object(GV, "attendre_fal", attendre), mock.patch.object(GV, "televerser", lambda cle, ch: "u:" + os.path.basename(ch)):
            GV.generer({"clef_fal": "a:b"}, "happywan", "Un avion atterrit au soleil couchant.", os.path.join(self.d, "v.mp4"), 6,
                       "16:9", self.img)
        self.assertEqual(vu["point"], "alibaba/happy-wan/reference-to-video")
        self.assertEqual(vu["corps"]["duration"], 6)
        self.assertEqual(vu["corps"]["reference_image_urls"], ["u:fiche.png"])
        self.assertIn("Image 1 is the first frame", vu["corps"]["prompt"])


class TestPrix(unittest.TestCase):
    def test_prix_annonce(self):
        self.assertAlmostEqual(GV.prix(GV.modele("happywan"), 10), 1.00, places=2)
        self.assertAlmostEqual(GV.prix(GV.modele("happywan-ref"), 45), 4.50, places=2)
        self.assertAlmostEqual(GV.prix(dict(GV.modele("happywan"), prix_s=GV.modele("happywan")["prix_petit"]["480p"]), 10), 0.50, places=2)

    def test_liste_avec_la_clef_fal(self):
        ids = [m["id"] for m in GV.disponibles({"clef_fal": "a:b"})]
        self.assertIn("happywan", ids)
        self.assertIn("happywan-ref", ids)
        self.assertNotIn("happywan", [m["id"] for m in GV.disponibles({"clef_gemini": "x"})])


class TestSequence(unittest.TestCase):
    def test_un_calcul_jusqu_a_45_s(self):
        plans = [Q.plan(f"Plan {n}", []) for n in range(6)]
        for p in plans:
            p["duree"] = 7
        seq = {"plans": plans, "continu": True}
        self.assertEqual(Q.groupe_continu(seq, 0, list(range(6)), "happywan-ref", {"clef_fal": "a:b"}), [0, 1, 2, 3, 4, 5])
        self.assertEqual(Q.groupe_continu(seq, 0, list(range(6)), "kling-o3-ref", {"clef_fal": "a:b"}), [0, 1])


if __name__ == "__main__":
    unittest.main()
