"""1.4.203 (Philippe, 25/12 21h52 : « pas clair du tout ») : la fiche d'une voix en trois étapes."""
import os, shutil, sys, tempfile, time, unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import numpy as np                                                      # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QToolButton, QWidget      # noqa: E402

app = QApplication.instance() or QApplication([])
from app import atelier_son as S, bibliotheque_creations as B, fiche_voix as FV, voix_entrainement as VE      # noqa: E402
from app.langue import _                                              # noqa: E402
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
        for x in ("m0.wav", "m1.wav", "m2.wav", *(f"<b>{_(x)}</b>" for x in ("1. Ses sons", "2. Apprendre sa voix", "3. Ecouter le résultat"))):
            self.assertIn(x, t)
        self.assertNotIn("Garder son timbre…", t)
        self.assertEqual(t.count("✂"), 3)
        self.assertTrue(d.b_apprendre.isEnabled())
        self.assertIn(_("Pas encore apprise : pour l'instant, PhilCut ne fait qu'approcher son timbre."), d.l_apprise.text())
        # apprise sur deux des trois : le troisième est signalé
        modele = os.path.join(self.d, "modele_entraine.pth")
        open(modele, "wb").write(b"x")
        x = d.courante
        x = B.garder(self.params, "voix", x["nom"], "", {"modele_entraine": modele},
                     {"entrainee": {"date": "2026-12-25", "chant_s": 200, "parole_s": 0,
                                    "sons": [VE.marque(x["fichiers"][r]) for r in ("son1", "son2")]}}, x["id"])
        d.remplir(x["id"])
        t = self.textes(d)
        self.assertEqual((t.count(_("✓ a servi")), t.count(_("pas encore appris"))), (2, 1))
        self.assertIn(_("⚠ {n} son(s) ajouté(s) depuis : apprenez-la de nouveau pour qu'ils comptent.", n=1), d.l_apprise.text())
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
        self.assertTrue(_("Rien à entraîner : l'IA chante d'après la description.") in t)
        self.assertNotIn(_("Apprendre sa voix…"), t)
        self.assertEqual([r.isChecked() for r in d._groupe_voix.buttons()], [False, True])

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

    def attendre(self, d, cond):
        fin = time.time() + 30
        while time.time() < fin and not cond():
            app.processEvents()
            time.sleep(0.02)

    def test_isolee_des_l_ajout_et_decrite(self):
        """Philippe, 25/12 21h59 : un fichier de l'ordinateur est isolé comme un morceau venu d'Internet."""
        f = [chanson(os.path.join(self.d, f"a{k}.wav"), 1, 5) for k in range(2)]
        vu = []

        def separer(ch, tmp, **k):
            vu.append(ch)
            return {"voix": ch}
        from app import separation as SEP
        with mock.patch("app.creatif.separation_manquante", lambda p: None), mock.patch.object(SEP, "manquant", lambda p=None: None), \
                mock.patch.object(SEP, "separer", separer), \
                mock.patch("app.musique_ia.decrire_voix", lambda *a, **k: {"fr": "voix claire", "en": "clear voice"}):
            d = self.dlg(B.garder(self.params, "voix", "Isolée 1281", "", None, {"accord": True}))
            d.ajouter_sons(f)
            self.attendre(d, lambda: "✓" in d.etat.text() and "2" in d.etat.text() and d.desc.texte())
            self.assertEqual(len(vu), 2)
            self.assertTrue(all(os.path.exists(VE.voix_seule_gardee(d.courante, c)) for _r, c, _i in VE.vrais_sons(d.courante)))
            self.assertEqual(d.desc.texte(), "voix claire")
            i = self.dlg(B.garder(self.params, "voix", "Manière 1281", "ancienne", None, {}))
            FV.decrire_fichiers(i, f)
            self.attendre(i, lambda: i.desc.texte() == "voix claire")
            self.assertEqual(i.desc.texte(), "voix claire")
            self.assertFalse(FV.vraie(i.courante))
            self.assertEqual(i.courante["fichiers"], {})

    def test_telecharges_a_la_suite(self):
        """Philippe, 25/12 22h22 : chaque morceau trouvé en ligne s'ajoute ; avant, chacun écrasait le précédent."""
        f = [chanson(os.path.join(self.d, f"titre{k}.wav"), 1, 5) for k in range(3)]
        d = self.dlg(B.garder(self.params, "voix", "En ligne 1281", "x", {"voix_seule": chanson(os.path.join(self.d, "v.wav"), 0, 4)},
                              {"accord": True, "voix_decrite": {"fr": "x"}}))

        class EnLigne:                                    # la vraie fenêtre, sans Internet : trois morceaux l'un après l'autre
            def __init__(self, parent, params, utiliser=None, **k):
                self.utiliser = utiliser

            def exec(self):
                for x in f:
                    self.utiliser(x)
        with mock.patch("app.dialogues_musique_ia.DialogueMusiqueEnLigne", EnLigne):
            d.chercher_en_ligne("timbre")
        x = B.lire(self.params, "voix", d.courante["id"])
        self.assertEqual([r for r, _c, _i in VE.vrais_sons(x)], ["son1", "son2", "son3", "voix_seule"])
        self.assertEqual(sorted(x["donnees"]["noms_sons"].values()), ["titre0.wav", "titre1.wav", "titre2.wav"])

    def test_fenetre_en_ligne_reste_ouverte(self):
        from app.dialogues_musique_ia import DialogueMusiqueEnLigne
        pris = []
        f = [os.path.join(self.d, x) for x in ("a.mp3", "b.mp3")]
        d = DialogueMusiqueEnLigne(None, {}, utiliser=pris.append, rester=True)
        d.show()
        for x in (f[0], f[1], f[0]):
            d._utiliser(x)
        self.assertEqual(pris, f)                         # le même morceau n'est pas ajouté deux fois
        self.assertTrue(d.isVisible())
        self.assertFalse(d.b_telecharger.isVisible())
        d.reject()

    def test_ajoute_pendant_un_calcul(self):
        """Un deuxième morceau ajouté pendant que le premier est isolé : il est isolé ensuite, tout seul."""
        f = [chanson(os.path.join(self.d, f"s{k}.wav"), 1, 5) for k in range(2)]
        vu = []

        def separer(ch, tmp, **k):
            time.sleep(0.4)
            vu.append(ch)
            return {"voix": ch}
        from app import separation as SEP
        with mock.patch("app.creatif.separation_manquante", lambda p: None), mock.patch.object(SEP, "manquant", lambda p=None: None), \
                mock.patch.object(SEP, "separer", separer):
            d = self.dlg(B.garder(self.params, "voix", "Suite 1281", "x", None, {"accord": True, "voix_decrite": {"fr": "x"}}))
            d.ajouter_sons(f[:1])
            d.ajouter_sons(f[1:])
            self.attendre(d, lambda: len(vu) == 2 and not d._en_calcul())
        self.assertEqual(len(vu), 2)


if __name__ == "__main__":
    unittest.main()
