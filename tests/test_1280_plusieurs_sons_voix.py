"""1.4.202 (Philippe, 25/12 : voix d'Avreil, « aurais-je dû en télécharger plusieurs ? ») : plusieurs sons d'un coup, trop peu
de voix annoncé avant de payer, pré-écoutes du moteur jamais mêlées aux vrais sons."""
import os, sys, tempfile, unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app import voix_entrainement as VE      # noqa: E402


class TestSons(unittest.TestCase):
    def _sons(self, *roles):
        d = tempfile.mkdtemp()
        f = {}
        for r in roles:
            f[r] = os.path.join(d, r + ".wav")
            open(f[r], "wb").write(b"0")
        return {"fichiers": f}

    def test_preecoute_du_moteur_ecartee(self):
        self.assertEqual([r for r, _c, _i in VE.extraits(self._sons("voix_seule", "son2", "extrait", "extrait_v1"))], ["son2", "voix_seule"])
        self.assertEqual(len(VE.extraits(self._sons("extrait"))), 1)

    def test_conseil(self):
        self.assertIn("31 s", VE.conseil({"parole": 0.0, "chant": 31.0}))
        self.assertEqual(VE.conseil({"parole": 60.0, "chant": 90.0}), "")

    def test_noms_libres(self):
        from app import dialogues_bibliotheque_creations as D
        Cl = next(c for c in vars(D).values() if isinstance(c, type) and hasattr(c, "ajouter_sons"))
        s = mock.Mock(courante={"fichiers": {"voix_seule": "v", "son2": "a"}, "donnees": {"entrainee": {"pas": 1}}})
        Cl.ajouter_sons(s, ["x", "y"])
        s.enregistrer.assert_called_once_with({"son1": "x", "son3": "y"}, {"noms_sons": {"son1": "x", "son3": "y"}, "vraie": True})
        s.decrire_auto.assert_not_called()


if __name__ == "__main__":
    unittest.main()
