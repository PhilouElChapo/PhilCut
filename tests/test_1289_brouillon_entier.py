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


class QuiEstQui(unittest.TestCase):
    def scene(self, *couleurs):
        r = json.loads(json.dumps(ENTIERE))
        for o, c in zip(r["objets"], couleurs):
            o["couleur"] = c
        return B3.valider(B3.distinguer(r))

    def test_une_couleur_chacun(self):
        for cs in (("#2f6fd0", "#3070cc"), ("#777777", "#808080"), ("#2f6fd0", None)):
            noms = [en for _i, _f, en, _a in B3.couleurs_personnes(self.scene(*cs))]
            self.assertEqual(len(set(noms)), 2, cs)
            self.assertTrue(all(noms))
        self.assertEqual([x[2] for x in B3.couleurs_personnes(self.scene("#20a040", "#d02020"))], ["green", "red"])       # déjà distinctes : gardées

    def test_dit_au_modele_video(self):
        t = B3.qui_est_qui(self.scene("#20a040", "#d02020"), ["the REAL SET", "laura: Laura, in a black suit", "laura_face1: the face", "paul: Paul"])
        self.assertIn("the green figure in @Video1 is laura, the person of @Image2", t)
        self.assertIn("the red figure in @Video1 is paul, the person of @Image4", t)
        with mock.patch.object(ia, "demander", lambda *a, **k: "0-2 s: she walks."):
            self.assertTrue(B3.consigne_video({}, self.scene("#20a040", "#d02020"), "x", ["laura: a", "paul: b"]).startswith("WHO IS WHO"))
        self.assertEqual(B3.qui_est_qui(self.scene(None, None), []), "")


if __name__ == "__main__":
    unittest.main()
