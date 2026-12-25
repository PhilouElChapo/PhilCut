"""1.4.203 (Philippe, 25/12 21h52 : « pas clair du tout ») : la fiche d'une voix en trois étapes."""
import os, shutil, sys, tempfile, unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import numpy as np                                                      # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QRadioButton, QToolButton, QWidget      # noqa: E402

app = QApplication.instance() or QApplication([])
from app import atelier_son as S, bibliotheque_creations as B, fiche_voix as FV, voix_entrainement as VE      # noqa: E402
from app.dialogues_bibliotheque_creations import DialogueBibliothequeCreations      # noqa: E402


def chanson(f, silence=8.0, voix=30.0):
    n = VE.TAUX
    t = np.arange(int(voix * n)) / n
    y = 0.4 * np.sin(2 * np.pi * 220 * t) * (np.sin(2 * np.pi * 0.2 * t) > -0.8)
    y = np.concatenate([np.zeros(int(silence * n)), y]).astype(np.float32)
    S.ecrire_wav(np.stack([y, y], 1), f, n)
    return f


class TestFiche(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.params = {}

    def dlg(self, e):
        self.addCleanup(lambda: B.retirer(self.params, B.lire(self.params, "voix", e["id"]) or e))
        self.ed = QWidget()
        self.ed.params = self.params
        d = DialogueBibliothequeCreations(self.ed)
        d._test_oui = True
        d.ecouter = lambda ch: d.etat.setText("▶ " + ch)
        d.remplir(e["id"])
        return d

    def textes(self, d, *cl):
        return [w.text() for c in (cl or (QPushButton, QLabel, QToolButton)) for w in d.findChildren(c)]

    def test_vraie_personne(self):
        f = [chanson(os.path.join(self.d, f"m{k}.wav"), 1, 5) for k in range(3)]
        e = B.garder(self.params, "voix", "Avreil 1281", "", None, {"accord": True})
        d = self.dlg(e)
        self.assertFalse(d.b_apprendre.isEnabled())
        with mock.patch.object(d, "decrire_auto"):
            d.ajouter_sons(f)
        t = self.textes(d)
        for x in ("m0.wav", "m1.wav", "m2.wav", "<b>1. Ses sons</b>", "<b>2. Apprendre sa voix</b>", "<b>3. Ecouter le résultat</b>"):
            self.assertIn(x, t)
        self.assertNotIn("Garder son timbre…", t)
        self.assertEqual(t.count("✂"), 3)
        self.assertTrue(d.b_apprendre.isEnabled())
        self.assertIn("Pas encore apprise", d.l_apprise.text())
        # apprise sur deux des trois : le troisième est signalé
        modele = os.path.join(self.d, "modele_entraine.pth")
        open(modele, "wb").write(b"x")
        x = d.courante
        x = B.garder(self.params, "voix", x["nom"], "", {"modele_entraine": modele},
                     {"entrainee": {"date": "2026-12-25", "chant_s": 200, "parole_s": 0,
                                    "sons": [VE.marque(x["fichiers"][r]) for r in ("son1", "son2")]}}, x["id"])
        d.remplir(x["id"])
        t = self.textes(d)
        self.assertEqual((t.count("✓ a servi"), t.count("pas encore appris")), (2, 1))
        self.assertIn("1 son(s) ajouté(s) depuis", d.l_apprise.text())
        d.resize(1000, 700)
        d.show()
        app.processEvents()
        if os.environ.get("PHILCUT_IMAGES"):
            d.grab().save(os.path.join(os.environ["PHILCUT_IMAGES"], "fiche_voix.png"))
        self.assertLessEqual(d.width(), 1024)
        d.hide()

    def test_voix_inventee(self):
        e = B.garder(self.params, "voix", "Inventée 1281", "voix claire et jeune", None, {})
        d = self.dlg(e)
        t = self.textes(d)
        self.assertTrue(any("rien à entraîner" in x for x in t))
        self.assertNotIn("Apprendre sa voix…", t)
        self.assertEqual([r.isChecked() for r in d.findChildren(QRadioButton) if "voix" in r.text() or "personne" in r.text()], [False, True])

    def test_reference_sans_introduction(self):
        """Le timbre vient d'où l'on chante, pas des 8 s muettes du début ; la fiche le garde sans le compter comme un son."""
        f = chanson(os.path.join(self.d, "c.wav"))
        e = B.garder(self.params, "voix", "Réf 1281", "", {"son1": f}, {"accord": True})
        self.addCleanup(lambda: B.retirer(self.params, B.lire(self.params, "voix", e["id"])))
        vu = []

        def separer(ch, tmp, params=None, progression=None, arret=None):
            vu.append(ch)
            return {"voix": ch}
        x = VE.assurer_reference(e, self.params, isoler=separer)
        y = S.lire_tableau(x["fichiers"]["voix_seule"], VE.TAUX)[:, 0]
        self.assertLessEqual(len(y) / VE.TAUX, VE.REFERENCE_S + 0.5)
        self.assertGreater(float(np.sqrt(np.mean(y[:VE.TAUX] ** 2))), 0.05)
        self.assertEqual([r for r, _c, _i in VE.extraits(x)], ["son1"])
        VE.isoler_son(x, self.params, x["fichiers"]["son1"], separer=separer)
        self.assertEqual(len(vu), 1)                         # déjà isolée : pas refaite

    def test_ne_garder_qu_un_passage(self):
        e = B.garder(self.params, "voix", "Duo 1281", "", {"son1": chanson(os.path.join(self.d, "duo.wav"))},
                     {"accord": True, "noms_sons": {"son1": "duo.wav"}})
        d = self.dlg(e)
        with mock.patch("app.dialogues_musique_ia.choisir_passage", return_value=(10.0, 20.0)):
            FV.garder_passage(d, "son1", d.courante["fichiers"]["son1"])
        self.assertAlmostEqual(FV._duree(d.courante["fichiers"]["son1"]), 10.0, delta=0.3)
        self.assertIn("duo.wav ✂ 0:10-0:20", self.textes(d))


if __name__ == "__main__":
    unittest.main()
