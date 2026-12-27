"""1.4.216 (Philippe, 27/12 : « le Blender ne met plus les personnages ») : la scène écrite par l'IA était coupée en route et prise pour bonne."""
import json, os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
from app import brouillon3d as B3, ia

MUR = {"id": "mur", "forme": "cylindre", "dims": [1, 1, 0.6], "cles": [{"t": 0, "pos": [0, 0, 0.3]}]}
QUI = [{"id": "laura", "nom": "Laura"}, {"id": "paul", "nom": "Paul"}]
ENTIERE = {"duree": 10, "camera": {"cles": [{"t": 0, "pos": [0, -6, 1.7], "vise": [0, 10, 1.5], "focale": 28}]},
           "objets": [{"id": "laura", "forme": "oeuf", "fiche": "laura", "cles": [{"t": 0, "pos": [8, 6, 0]}]},
                      {"id": "p", "forme": "oeuf", "fiche": "paul", "cles": [{"t": 0, "pos": [9, 6, 0]}]}, MUR]}


app = commun.application()


class Entier(unittest.TestCase):
    def ecrire(self, reponses):
        vus = []

        def demander(params, consigne, texte, **k):
            vus.append((texte, k["max_jetons"]))
            r, coupe = reponses[min(len(vus), len(reponses)) - 1]
            ia.dernier["coupe"] = coupe
            return json.loads(json.dumps(r))
        with mock.patch.object(ia, "demander", demander), mock.patch.object(ia, "moteurs", lambda p: []):
            return B3.ecrire({}, "Laura et Paul marchent", personnages=QUI), vus

    def test_coupee_puis_redemandee(self):
        s, vus = self.ecrire([({"duree": 10, "objets": [MUR]}, True), (ENTIERE, False)])
        self.assertEqual(len(vus), 2)
        self.assertGreater(vus[1][1], vus[0][1])
        self.assertIn("Laura, Paul", vus[1][0])
        self.assertEqual([i for i, _f in B3.personnes(s)], ["laura", "p"])
        self.assertEqual(s["camera"]["cles"][0]["pos"], [0, -6, 1.7])
        self.assertNotIn("oublies", s)

    def test_jamais_la_camera_d_office(self):
        with self.assertRaises(B3.ErreurScene) as e:
            self.ecrire([({"duree": 10, "objets": [MUR]}, False)])
        self.assertIn("en entier", str(e.exception))

    def test_une_personne_absente_est_dite(self):
        sans = dict(ENTIERE, objets=[ENTIERE["objets"][0], MUR])
        s, vus = self.ecrire([(sans, False)])
        self.assertEqual((s["oublies"], len(vus)), (["Paul"], 2))

    def test_une_scene_bonne_ne_coute_qu_une_demande(self):
        self.assertEqual(len(self.ecrire([(ENTIERE, False)])[1]), 1)


if __name__ == "__main__":
    unittest.main()
