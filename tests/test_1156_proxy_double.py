"""1.4.39 (Philippe, 02/12 21h58) : « Préparation » → WinError 2 « ….mp4.part.mp4 » → « ….mp4 ». Deux préparations du même
rush en même temps écrivaient le même fichier temporaire ; la seconde ne le trouvait plus au moment de le renommer."""
import os
import tempfile
import threading
import unittest

import commun  # noqa: F401
from app import moteur


class TestProxyDouble(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.rush = os.path.join(self.d, "rush.mp4")
        moteur.lancer(["-y", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=2", "-f", "lavfi", "-i",
                       "sine=duration=2", "-shortest", "-c:v", "libx264", "-c:a", "aac", self.rush])
        self.params = {"dossier_proxys": os.path.join(self.d, "proxys")}

    def test_deux_preparations_en_meme_temps(self):
        resultats, erreurs = [], []

        def un():
            try:
                resultats.append(moteur.proxy(self.rush, self.params))
            except Exception as e:      # noqa: BLE001
                erreurs.append(e)
        fils = [threading.Thread(target=un) for _k in range(3)]
        for f in fils:
            f.start()
        for f in fils:
            f.join(120)
        self.assertEqual(erreurs, [])
        self.assertEqual(len(set(resultats)), 1)
        self.assertTrue(os.path.getsize(resultats[0]) > 0)
        reste = [n for n in os.listdir(self.params["dossier_proxys"]) if ".part" in n]
        self.assertEqual(reste, [], "aucun fichier temporaire laissé")

    def test_fichier_temporaire_disparu(self):
        """ffmpeg a fini mais le temporaire n'est plus là (antivirus, autre PhilCut) : message clair, pas WinError 2."""
        anc = moteur.lancer
        moteur.lancer = lambda *a, **k: ""
        try:
            with self.assertRaises(moteur.ErreurMoteur):
                moteur.proxy(self.rush, self.params)
        finally:
            moteur.lancer = anc


if __name__ == "__main__":
    unittest.main()
