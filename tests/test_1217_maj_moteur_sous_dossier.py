"""1.4.123 (Philippe, 13/12 21h37 : « archive incomplète » à chaque mise à jour du moteur « motion ») : le programme du
moteur est dans un sous-dossier (node/node.exe) ; la mise à jour le cherchait à la racine et refusait une archive complète."""
import os, sys, tempfile, unittest, zipfile
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import maj_ia as MJ, packs_ia as P


class MajMoteurSousDossier(unittest.TestCase):
    def _essai(self, genre):
        d = tempfile.mkdtemp()
        rel = os.path.relpath(P.executable(genre), P.dossier_moteur(genre)) if False else None
        with mock.patch.object(P, "dossier", lambda: d):
            rel = os.path.relpath(P.executable(genre), P.dossier_moteur(genre))
            zp = os.path.join(d, "src.zip")
            with zipfile.ZipFile(zp, "w") as z:
                z.writestr(rel.replace(os.sep, "/"), b"exe")
                z.writestr("lisez-moi.txt", b"x")

            def tele(url, cible, *a, **k):
                os.makedirs(os.path.dirname(cible), exist_ok=True)
                import shutil
                shutil.copy(zp, cible)
            with mock.patch.object(P, "moteur_info", lambda g: {"fichier": "m.zip", "url": "https://x/m.zip"}), \
                    mock.patch.object(P, "_telecharger", tele), mock.patch.object(P, "manifeste", lambda: {}):
                MJ._maj_moteur(genre, None, lambda: False)
            self.assertTrue(os.path.exists(P.executable(genre)))

    def test_motion(self):
        self._essai("motion")

    def test_levres(self):
        self._essai("levres")

    def test_racine_toujours(self):
        self._essai("whisper")

    def test_vraiment_incomplete(self):
        d = tempfile.mkdtemp()
        with mock.patch.object(P, "dossier", lambda: d):
            zp = os.path.join(d, "src.zip")
            with zipfile.ZipFile(zp, "w") as z:
                z.writestr("autre.txt", b"x")
            with mock.patch.object(P, "moteur_info", lambda g: {"fichier": "m.zip", "url": "https://x/m.zip"}), \
                    mock.patch.object(P, "_telecharger", lambda url, cible, *a, **k: __import__("shutil").copy(zp, cible)
                                      if os.makedirs(os.path.dirname(cible), exist_ok=True) is None else None):
                with self.assertRaises(P.ErreurIA):
                    MJ._maj_moteur("motion", None, lambda: False)


if __name__ == "__main__":
    unittest.main()
