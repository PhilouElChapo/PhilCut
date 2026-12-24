"""1.4.116 (Philippe, 13/12 20h21) : « c quoi ce full fr » (réponse de l'IA coupée, plan 3D gardé avec 7 lettres) ; « Pilote
Maxime, Pilote Maxime » (le 2e pilote lié à la même fiche) ; la phrase des effets de l'Atelier IA dans sa langue."""
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import ia, motion_pro as MP, effets_ia as E


class PlanCoupe(unittest.TestCase):
    def test_plan_coupe_refuse(self):
        self.assertFalse(MP.plan3d_complet("Full-fr"))
        self.assertTrue(MP.plan3d_complet("Wide shot, a yellow cartoon plane descends from the top left to the runway"))
        d = {"images": [], "plans3d": [{"id": "avion", "en": "Full-fr", "duree": 5}]}
        self.assertEqual(MP.lire_preparation(d, set(), True, True, set(), set(), True)["plans3d"], [])

    def test_reponse_coupee_redemandee(self):
        appels = []

        def faux(params, consigne, texte, json_attendu=False, max_jetons=0, **k):
            appels.append(max_jetons)
            ia.dernier["coupe"] = len(appels) == 1
            return {"ok": len(appels)}
        with mock.patch.object(ia, "demander", faux):
            self.assertEqual(MP.demander_entier({}, "c", "t", 6000), {"ok": 2})
        self.assertEqual(appels, [6000, 12000])

    def test_coupee_deux_fois(self):
        def faux(*a, **k):
            ia.dernier["coupe"] = True
            return {}
        with mock.patch.object(ia, "demander", faux):
            with self.assertRaises(ia.ErreurIA):
                MP.demander_entier({}, "c", "t", 100)
        ia.dernier["coupe"] = False

    def test_preparer_assez_de_place(self):
        vu = {}

        def faux(params, consigne, texte, json_attendu=False, max_jetons=0, **k):
            vu["max"] = max_jetons
            ia.dernier["coupe"] = False
            return {"complexite": 1}
        with mock.patch.object(ia, "demander", faux):
            MP.preparer({}, {"description": "un avion"})
        self.assertGreaterEqual(vu["max"], 5000)


class DeuxPilotes(unittest.TestCase):
    def test_second_pilote_pas_lie(self):
        b = [{"id": "pilote_maxime", "fiche": {}, "nom": "Pilote Maxime", "genre": "personnage"}]
        p = {"images": [{"id": "pilote_maxime"}, {"id": "pilote_maxime_2"}, {"id": "pilote_maxime_bras"},
                        {"id": "pilote_maxime_copilot"}]}
        r = {i["id"]: i.get("nom_biblio") for i in MP.lier_biblio(p, b)["images"]}
        self.assertEqual(r, {"pilote_maxime": "Pilote Maxime", "pilote_maxime_2": None, "pilote_maxime_bras": "Pilote Maxime",
                             "pilote_maxime_copilot": None})


class PhraseDansMaLangue(unittest.TestCase):
    def test_effets_livres(self):
        t = {x["id"]: x for x in E.tous({})}
        self.assertIn("badge de club", t["ia_badge_retro"]["phrase_montree"])
        self.assertIn("mascotte", t["logo_mascotte"]["phrase_montree"])
        perso = {x["id"]: x for x in E.tous({"effets_ia_perso": {"logo_mascotte": {"prompt": "ma phrase"}}})}
        self.assertEqual(perso["logo_mascotte"]["phrase_montree"], "ma phrase")

    def test_atelier(self):
        from app.fenetre import Fenetre
        from app.dialogues_creatif import DialogueAtelierIA
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        d = DialogueAtelierIA(ed, "logo")
        for i in range(d.liste.count()):
            e = d.liste.item(i).data(0x0100)
            if e and e["id"] == "logo_mascotte":
                d.liste.setCurrentRow(i)
                break
        self.assertTrue(d.prompt.toPlainText().startswith("mascotte cartoon"))
        en, manque = d._anglais_de(d.prompt.toPlainText())
        self.assertTrue(en.startswith("cute cartoon mascot"))           # l'anglais d'origine, sans réseau
        self.assertEqual(manque, [])
        d.close()


class BruitagesDansLeFilm(unittest.TestCase):
    def test_film_fabrique_avec_ses_sons(self):
        import tempfile
        from app import moteur
        from app.fenetre import Fenetre
        from app.dialogues_motion_libre import DialogueMotionLibre
        from app.dialogues_motion import ResultatAnimation
        from app import bruitages
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        d = tempfile.mkdtemp()
        v = commun.video_test(d, "a.mp4", duree=2, son=False)
        ident = next(iter(bruitages.SONS))
        if not os.path.exists(bruitages.chemin(ident)):
            self.skipTest("sons livrés absents")
        a = {"genre": "libre", "bruitages": True, "libre": {"sons": [(0.5, ident)]}, "duree": 2}
        dl = DialogueMotionLibre(ed)
        r = dl._sons_dans_le_film(a, v)
        self.assertTrue(r.endswith("_son.mp4"))
        self.assertTrue(moteur.sonder(r)["audio"])
        self.assertTrue(a["sons_dans_fichier"])
        ra = ResultatAnimation(ed, r, a)
        ra.sons_a_part.setChecked(False)                               # 1.4.193 : tout dans un seul clip, au choix
        self.assertEqual(ra._poser_bruitages(0), 0)                    # pas en double
        self.assertEqual(ra.chemin_avec_sons(), r)


class StylesGraphiques(unittest.TestCase):
    def test_logo_saul_bass(self):
        from app import styles_ia as S
        tr = S.transposer("logo d'une compagnie aérienne, à la manière de Saul Bass", "logo", {})
        self.assertIn("cut-paper", tr["ajout"])
        self.assertNotIn("Saul", tr["ajout"])
        self.assertEqual(S.genre("bauhaus"), "graphisme")

    def test_liste_logo(self):
        from app.dialogues_creatif import choisir_style
        from PySide6.QtWidgets import QWidget
        w = QWidget()
        vu = {}

        def essai(d):
            items = [d._arbre.topLevelItem(i).text(0) for i in range(d._arbre.topLevelItemCount())]
            vu["items"] = items
        w._test_style = essai
        choisir_style(w, {}, "logo")
        self.assertIn("Saul Bass", vu["items"])
        self.assertNotIn("Debussy", vu["items"])
        self.assertNotIn("Tim Burton", vu["items"])


if __name__ == "__main__":
    unittest.main()
