"""1.4.64 (Philippe, 08/12) : PhilCut piloté par l'IA préférée (Claude par défaut, Gemini, Grok ; secours), avec les
vignettes des plans ; les commandes de décembre pilotables ; Mes enchaînements (variables, catalogue, gestes)."""
import os
import tempfile
import unittest
from unittest import mock

import commun
commun.application()
from app import ia, commande_ia as C, commandes as K, enchainements as EN, moteur
from app.projet import Projet


class FauxEd:
    def __init__(self, p, params=None):
        self.projet, self.params = p, params or {}

        class TL:
            position = 0.0

            def poser_reglage(self_, t, piste, duree=5.0):
                from app.timeline import Timeline
                return Timeline(p).poser_reglage(t, piste, duree)
        self.timeline = TL()

    def _clip_selectionne(self):
        return None


class TestPilote(unittest.TestCase):
    def test_ordre_et_secours(self):
        p = {"clef_claude": "a", "clef_gemini": "b", "clef_xai": "c"}
        self.assertEqual([m for m, _k in ia.moteurs_pilote(p)], ["claude", "gemini", "grok"])
        self.assertEqual([m for m, _k in ia.moteurs_pilote(dict(p, ia_pilote="grok"))], ["grok", "claude", "gemini"])
        self.assertEqual([m for m, _k in ia.moteurs_pilote({"clef_xai": "c"})], ["grok"])

    def test_grok_repond_et_secours_si_panne(self):
        rep = {"choices": [{"message": {"content": '{"actions": []}'}, "finish_reason": "stop"}]}
        vus = []

        def http(url, corps=None, entetes=None, methode=None, delai=None):
            vus.append(url)
            if url.endswith("/models"):
                return {"data": [{"id": "grok-4"}, {"id": "grok-imagine-video-1.5"}, {"id": "grok-5-fast"}]}
            if "anthropic" in url:
                e = ia.ErreurIA("panne")
                e.code = 500
                raise e
            return rep
        ia._modeles_trouves.pop("grok", None)
        with mock.patch("app.ia._http", side_effect=http):
            r = ia.demander({"clef_claude": "a", "clef_xai": "c"}, "c", "t", json_attendu=True,
                            moteurs_choisis=ia.moteurs_pilote({"clef_claude": "a", "clef_xai": "c"}))
        self.assertEqual(r, {"actions": []})
        self.assertEqual(ia.dernier.get("moteur"), "grok", "Claude en panne : Grok prend le relais")
        self.assertEqual(ia._modeles_trouves["grok"], "grok-5-fast", "la version la plus récente, jamais un modèle vidéo")

    def test_vignettes_et_commandes(self):
        d = tempfile.mkdtemp()
        p = Projet()
        v = commun.video_test(d, "a.mp4", duree=2)
        m = p.ajouter_media(v, moteur.sonder(v))
        p.ajouter_clip(m["id"], "video", 0, 0, 2)
        p.ajouter_clip(m["id"], "video", 2, 0, 2)
        imgs, noms = C.vignettes_plans(p)
        self.assertEqual(len(imgs), 2)
        self.assertTrue(imgs[0][:3] == b"\xff\xd8\xff" or imgs[0][:4] == b"\x89PNG")
        for nom in ("titre_modele", "transformer_plan", "fusion_plan", "plan_reglage", "mixer_piste", "mixage_general",
                    "aplatir_plan", "lancer_enchainement"):
            self.assertIn(nom, K.REGISTRE)
            self.assertIn(nom, K.consigne())
        ed = FauxEd(p)
        n = C.appliquer([{"action": "titre_modele", "modele": "chapitre", "texte": "La suite", "texte2": "Chapitre 2", "duree": 3},
                         {"action": "transformer_plan", "plans": [1], "rotation": 12, "echelle": 0.8},
                         {"action": "mixer_piste", "piste": "video", "volume_db": -4},
                         {"action": "mixage_general", "norme_youtube": True},
                         {"action": "plan_reglage", "debut": 0.5, "duree": 1, "effets": ["noir_blanc"]}], ed)
        self.assertEqual(n, 5)
        self.assertEqual(p.titres[-1]["modele"], "chapitre")
        self.assertEqual(p.clips_piste("video")[0]["incrust"]["rotation"], 12)
        self.assertEqual(p.d["mixage"]["video"]["volume_db"], -4)
        self.assertTrue(p.d["mixage"]["general"]["norme_youtube"])
        self.assertTrue(any(c.get("effets") for c in p.clips_piste("video2")))


class TestEnchainements(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.p = mock.patch("app.enchainements.dossier", return_value=self.d)
        self.p.start()
        self.addCleanup(self.p.stop)

    def test_variables_et_deplier(self):
        e = {"nom": "Essai", "etapes": [{"action": "titre_modele", "modele": "grand_titre", "texte": "{{titre}}", "duree": "{{d}}"},
                                        {"action": "texte", "texte": "Bonjour {{qui}}"}]}
        self.assertEqual([v["clef"] for v in EN.variables(e)], ["titre", "d", "qui"])
        a = EN.etapes_a_faire(e, {"titre": "Mon film", "d": 5, "qui": "tous"})
        self.assertEqual((a[0]["texte"], a[0]["duree"], a[1]["texte"]), ("Mon film", 5, "Bonjour tous"))
        EN.enregistrer({}, e)
        self.assertTrue(EN.trouver({}, "essai"))
        acts = C.deplier([{"action": "lancer_enchainement", "nom": "Essai", "valeurs": {"titre": "X"}}, {"action": "couper", "t": 1}], {})
        self.assertEqual([x["action"] for x in acts], ["titre_modele", "texte", "couper"])
        self.assertTrue(EN.supprimer({}, "Essai"))

    def test_catalogue(self):
        noms = [e["nom"] for e in EN.liste({}) if e.get("catalogue")]
        self.assertGreaterEqual(len(noms), 3)
        for e in EN.liste({}):
            for a in e["etapes"]:
                self.assertIn(a["action"], C.connues(), (e["nom"], a))

    def test_enregistrer_mes_gestes(self):
        EN.Enregistreur.demarrer()
        d = tempfile.mkdtemp()
        p = Projet()
        v = commun.video_test(d, "a.mp4", duree=2)
        m = p.ajouter_media(v, moteur.sonder(v))
        p.ajouter_clip(m["id"], "video", 0, 0, 2)
        C.appliquer([{"action": "mixage_general", "limiteur": True}], FauxEd(p))
        etapes = EN.Enregistreur.arreter()
        self.assertEqual(etapes, [{"action": "mixage_general", "limiteur": True}])
        self.assertIsNone(EN.Enregistreur.actif)

    def test_fenetres(self):
        from app.dialogues_enchainements import DialogueEnregistrer, DialogueValeurs
        e = {"nom": "", "etapes": [{"action": "titre_modele", "modele": "grand_titre", "texte": "Bonjour"}]}
        d = DialogueEnregistrer(None, e)
        d.nom.setText("Avec titre")
        d.demandes[0][2].setChecked(True)
        r = d.resultat()
        self.assertEqual(r["etapes"][0]["texte"], "{{texte_1}}")
        self.assertEqual(EN.variables(r)[0]["defaut"], "Bonjour")
        dv = DialogueValeurs(None, r)
        self.assertIn("texte_1", dv.champs)


if __name__ == "__main__":
    unittest.main()
