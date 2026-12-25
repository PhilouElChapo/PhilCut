"""1.4.204 (Philippe, 25/12 22h23 : « reprends dans la bibliothèque toutes ces erreurs ») : ajouter ne remplace jamais."""
import os, shutil, sys, tempfile, time, unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication, QPushButton, QWidget      # noqa: E402

app = QApplication.instance() or QApplication([])
from app import bibliotheque_creations as B, musique_ia as MI, widgets      # noqa: E402
from app.langue import _      # noqa: E402
from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations, morceaux_du_style, nom_du_fichier      # noqa: E402


class TestRienEcrase(unittest.TestCase):
    def setUp(self):
        self.d, self.params = tempfile.mkdtemp(), {}
        self.addCleanup(shutil.rmtree, self.d, True)

    def fichier(self, nom):
        p = os.path.join(self.d, nom)
        if nom.endswith(".png"):
            from PIL import Image
            Image.new("RGB", (64, 48), (len(nom) * 9 % 255, 20, 60)).save(p)
        else:
            with open(p, "wb") as f:
                f.write(nom.encode() * 20)
        return p

    def dlg(self, genre):
        e = B.garder(self.params, genre, "Essai 1282 " + genre, "x", None, {"accord": True})
        self.addCleanup(lambda: B.retirer(self.params, B.lire(self.params, genre, e["id"])))
        self.ed = QWidget()
        self.ed.params = self.params
        d = DialogueBibliothequeCreations(self.ed)
        d._test_oui = True
        d.remplir(e["id"])
        return d

    def test_ajouter_retirer_ajouter(self):
        for genre in B.GENRES:
            if genre in ("groupe", "modele_musique", "voix", "style_musical"):
                continue
            ext = ".mp3" if genre == "musique" else ".png"
            d = self.dlg(genre)
            with mock.patch.object(widgets, "ouvrir_fichiers", lambda *a, **k: [self.fichier(x + ext) for x in ("a", "bb", "ccc")]):
                d.ajouter_fichier()
            d.retirer_fichier(sorted(d.courante["fichiers"])[0])
            with mock.patch.object(widgets, "ouvrir_fichiers", lambda *a, **k: [self.fichier("dddd" + ext)]):
                d.ajouter_fichier()
            f = d.courante["fichiers"]
            self.assertEqual(sorted(nom_du_fichier(d.courante, r, c) for r, c in f.items()), ["bb" + ext, "ccc" + ext, "dddd" + ext], genre)

    def _en_ligne(self, d, quoi, noms):
        f = [self.fichier(n) for n in noms]
        vu = {}

        class EnLigne:
            def __init__(self, *a, utiliser=None, rester=False, **k):
                self.utiliser = utiliser
                vu["rester"] = rester

            def exec(self):
                for x in f:
                    self.utiliser(x)
        with mock.patch("app.dialogues_musique_ia.DialogueMusiqueEnLigne", EnLigne):
            d.chercher_en_ligne(quoi)
        self.assertTrue(vu["rester"])
        return f

    def test_musiques_en_ligne(self):
        d = self.dlg("musique")
        from app import voix_entrainement as VE
        with mock.patch.object(VE, "isoler_son", side_effect=AssertionError("une musique reste entière")):
            f = self._en_ligne(d, "musique", ["a.mp3", "bb.mp3", "ccc.mp3"])
        self.assertEqual(sorted(d.courante["fichiers"]), ["morceau", "morceau2", "morceau3"])
        self.assertEqual(os.path.getsize(d.courante["fichiers"]["morceau3"]), os.path.getsize(f[2]))

    def test_style_fait_de_tous_les_morceaux(self):
        d = self.dlg("style_musical")

        def analyser(ch, params=None, prog=None, arret=None):
            time.sleep(0.1)
            return {"caption_en": "country, fiddle", "resume": "country", "bpm": 120, "tonalite": "do", "mesure": "4/4"}
        with mock.patch.object(MI, "analyser", analyser), mock.patch.object(MI, "rediger_style", lambda *a: ""):
            self._en_ligne(d, "style_musical", ["a.mp3", "bb.mp3", "ccc.mp3"])           # les suivants attendent leur tour
            fin = time.time() + 20
            while time.time() < fin and len(morceaux_du_style(d.courante)) < 3:
                app.processEvents()
                time.sleep(0.02)
        self.assertEqual(sorted(m["fichier"] for m in morceaux_du_style(d.courante)), ["a.mp3", "bb.mp3", "ccc.mp3"])
        # un fichier ajouté par l'ancien bouton, jamais écouté : proposé
        d.enregistrer({"son4": self.fichier("oublie.mp3")})
        self.assertIn(_("Compter {n} fichier(s) jamais écouté(s)", n=1), [b.text() for b in d.findChildren(QPushButton)])


if __name__ == "__main__":
    unittest.main()
