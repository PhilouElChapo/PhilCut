"""1.4.65 (Philippe, 08/12) : ambiance sonore d'après l'image : scènes, fond par scène, bruitages ponctuels, fabriqués sur
ce poste ; posés sur la piste « Ambiance » ; l'IA peut décrire les scènes."""
import os
import tempfile
import unittest
from unittest import mock

import commun
commun.application()
from app import ambiance as A, atelier_son as S, moteur
from app.projet import Projet


class TestAmbiance(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.p = Projet()
        v1 = commun.video_test(self.d, "plage.mp4", duree=3)
        v2 = commun.video_test(self.d, "rue.mp4", duree=3)
        self.m1 = self.p.ajouter_media(v1, moteur.sonder(v1))
        self.m1["ia_locale"] = {"nom": "Balade sur la plage", "lieux_objets": ["mer", "vagues", "bateau"]}
        self.m2 = self.p.ajouter_media(v2, moteur.sonder(v2))
        self.m2["ia_locale"] = {"nom": "Rue animée", "lieux_objets": ["ville", "voiture"]}
        self.p.ajouter_clip(self.m1["id"], "video", 0, 0, 2)
        self.p.ajouter_clip(self.m1["id"], "video", 2, 1, 3)
        self.p.ajouter_clip(self.m2["id"], "video", 4, 0, 3)

    def test_scenes_et_fonds(self):
        sc = A.scenes(self.p)
        self.assertEqual(len(sc), 2)
        self.assertEqual((sc[0]["fond"], sc[1]["fond"]), ("mer", "ville"))
        self.assertEqual(len(sc[0]["plans"]), 2)
        self.assertIn("moteur", [x["son"] for x in A.ponctuels(self.p, sc[1])])

    def test_tous_les_fonds_se_fabriquent(self):
        for k in A.FONDS:
            f = A.fabriquer(k, 3.0, os.path.join(self.d, k + ".wav"))
            self.assertAlmostEqual(float(moteur.sonder(f)["duree"]), 3.0, delta=0.15, msg=k)
            self.assertGreater(S.mesurer_crete(f), -60, k)

    def test_poser(self):
        sc = A.scenes(self.p)
        n = A.poser(self.p, [{"debut": s["debut"], "fin": s["fin"], "fond": s["fond"], "ponctuels": A.ponctuels(self.p, s)} for s in sc])
        self.assertGreaterEqual(n, 3)
        p_amb = A.piste_ambiance(self.p)
        self.assertEqual(self.p.nom_piste(p_amb), "Ambiance")
        self.assertEqual(len(self.p.clips_piste(p_amb)), 2)

    def test_ia_decrit(self):
        sc = A.scenes(self.p)
        with mock.patch("app.ia.demander", return_value={"scenes": [{"scene": 1, "fond": "vent", "ponctuels": [{"plan": 2, "son": "impact"}]}]}), \
                mock.patch("app.ia.moteurs_pilote", return_value=[("claude", "x")]):
            A.decrire_par_ia(self.p, {}, sc)
        self.assertEqual(sc[0]["fond"], "vent")
        self.assertEqual(sc[0]["ponctuels_ia"][0]["son"], "impact")

    def test_fenetre_et_commande(self):
        from app.dialogues_ambiance import DialogueAmbiance

        class Ed:
            projet, params = self.p, {}
        d = DialogueAmbiance.__new__(DialogueAmbiance)
        from app import commandes as K
        self.assertIn("ambiance_auto", K.REGISTRE)
        ctx = type("C", (), {"projet": self.p})()
        self.assertTrue(K.REGISTRE["ambiance_auto"].faire(ctx, {}))


if __name__ == "__main__":
    unittest.main()
