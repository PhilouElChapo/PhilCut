"""1.4.111 (Philippe, 13/12 01h02, « Chanter avec ma voix ») : la voix peut venir de la bibliothèque ; une vidéo muette n'est pas
prise comme morceau (PhilCut propose la Fabrique IA › Musique) ; la voix de l'enregistrement est isolée avant d'en prendre le
timbre."""
import os, sys, tempfile, time, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app.dialogues_chant import DialogueChanter


class Chanter(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.dl = DialogueChanter(None, {})

    def tearDown(self):
        self.dl.close()

    def test_video_muette(self):
        v = commun.video_test(self.d, "muette.mp4", duree=1, son=False)
        self.assertIsNone(self.dl.choisir_morceau(v))
        self.assertIsNone(self.dl.morceau)
        self.assertIn("n'a pas de son", self.dl.etat.text())
        m = commun.musique_test(self.d, "m.mp3", duree=2)
        self.assertEqual(self.dl.choisir_morceau(m), m)

    def test_voix_de_la_bibliotheque(self):
        voix = commun.musique_test(self.d, "voix.wav", duree=2)
        e = {"nom": "Ma voix", "genre": "voix", "fichiers": {"voix_seule": voix}, "donnees": {"accord": True}}
        self.dl.isoler.setChecked(True)
        self.assertEqual(self.dl.choisir_voix_biblio(e), voix)
        self.assertEqual(self.dl.reference, voix)
        self.assertTrue(self.dl.accord.isChecked())
        self.assertFalse(self.dl.isoler.isChecked())                     # déjà seule
        self.assertIsNone(self.dl.choisir_voix_biblio({"nom": "Décrite", "fichiers": {}}))

    def test_isoler_avant_le_timbre(self):
        m = commun.musique_test(self.d, "m.mp3", duree=2)
        voix = commun.musique_test(self.d, "v.mp3", duree=2)
        self.dl.morceau, self.dl.reference = m, voix
        self.dl.isoler.setEnabled(True)
        self.dl.isoler.setChecked(True)
        vu = {}
        with mock.patch("app.levres.isoler_voix", lambda ref, params, *a, **k: vu.setdefault("isole", ref) and "/tmp/voix_seule.wav"), \
                mock.patch("app.labo_local.chanter_avec_ma_voix", lambda src, ref, *a, **k: vu.setdefault("ref", ref)):
            self.dl.lancer(essai=False)
            self.dl.tache.wait(10000)
            t0 = time.time()
            while "ref" not in vu and time.time() - t0 < 10:
                app.processEvents()
                time.sleep(0.03)
        self.assertEqual(vu["isole"], voix)
        self.assertEqual(vu["ref"], "/tmp/voix_seule.wav")


if __name__ == "__main__":
    unittest.main()
