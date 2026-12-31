"""1.4.208 : les effets tout faits, chacun montré en mouvement sur l'image du film ; ceux pour les objets, jamais sur une personne."""
import os, re, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
import numpy as np
from app import apercu_effets as A, catalogue_ligne as CL, effets_ia as EI
import test_1284_tenue_et_fonte as T84

PERSONNE, OBJET = CL._livre("exemples/pilote.jpg"), CL._livre("exemples/montgolfiere.jpg")


class Catalogue(unittest.TestCase):
    def test_complet(self):
        es = CL.charger("effets_tout_faits.json")["effets"]
        self.assertGreaterEqual(len(es), 30)
        for e in es:
            self.assertEqual({"fr", "en", "de", "es", "it"}, set(e["nom"]) & set(e["phrase"]), e["id"])
            self.assertIn(e["groupe"], EI.GROUPES)
            self.assertTrue(hasattr(A.Scene, "_" + e["apercu"]), e["id"])
            self.assertIn(e["moteur"], ("grok_image", "grok_video"))
            self.assertIsNone(re.search(r"\b(no|not|without|never|don't)\b", e["prompt"], re.I), e["id"])       # par l'affirmative

    def test_ranges_et_prix(self):
        tous = [e for e in EI.tous({}) if e["famille"] == "video"]
        self.assertGreaterEqual(len(tous), 50)
        for e in tous:
            self.assertIn(e["groupe"], EI.GROUPES, e["id"])
            self.assertTrue(e["apercu"] in ("", "tenue") or hasattr(A.Scene, "_" + e["apercu"]), e["id"])
            self.assertEqual(EI.prix(e) > 0, e["moteur"] in ("grok_image", "grok_video", "tenue"), e["id"])
            self.assertFalse(EI.nom_court(e).startswith("Grok"))
        noms = [EI.nom_court(e) for e in tous]
        self.assertEqual(len(noms), len(set(noms)))


class Apercus(unittest.TestCase):
    def _tout(self, source):
        out = {}
        A.tout_dessiner(source, [e for e in EI.tous({}) if e["famille"] == "video"], lambda i, ims, quoi: out.update({i: (ims, quoi)}))
        return out

    def test_chaque_effet_bouge(self):
        with mock.patch.object(A, "deja_crees", dict), mock.patch.object(A, "vrai_exemple", lambda i: []):
            r = self._tout(OBJET)
        for e in (e for e in EI.tous({}) if e["famille"] == "video"):
            ims, _q = r[e["id"]]
            self.assertTrue(all(i.shape == (A.H, A.L, 3) and i.dtype == np.uint8 for i in ims), e["id"])
            if e["apercu"]:
                self.assertGreater(max(np.abs(ims[0].astype(int) - i).mean() for i in ims[1:]), 0.4, e["id"])

    def test_objets_jamais_sur_une_personne(self):
        with mock.patch.object(A, "deja_crees", dict), mock.patch.object(A, "vrai_exemple", lambda i: []):
            r = self._tout(PERSONNE)
        self.assertEqual(r["etf_explose"][1], "exemple")
        self.assertEqual(r["g_fond_cire"][1], "exemple")
        self.assertEqual(r["etf_aurore"][1], "idee")

    def test_un_vrai_clip_remplace_le_dessin(self):
        d = tempfile.mkdtemp()
        v = T84.video(os.path.join(d, "c.mp4"), "360x640", 1, son=False)
        with mock.patch.object(A, "deja_crees", lambda: {"etf_or": v}):
            r = self._tout(OBJET)
        self.assertEqual(r["etf_or"][1], "clip")
        self.assertEqual(r["etf_or"][0][0].shape, (A.H, A.L, 3))


    def test_vrais_exemples_livres(self):
        images = [np.full((A.H, A.L, 3), 5 * i, np.uint8) for i in range(40)]
        p = A.planche(images)
        self.assertEqual(p.shape, (A.H * A.LIGNES, A.L * A.COLONNES, 3))
        self.assertEqual((int(p[0, 0, 0]), int(p[-1, -1, 0])), (0, 195))
        with mock.patch.object(A, "deja_crees", dict), mock.patch.object(A, "vrai_exemple", lambda i: images if i == "etf_or" else []):
            self.assertEqual(self._tout(OBJET)["etf_or"][1], "vrai")
        d = CL._livre("apercus")
        for n in os.listdir(d) if os.path.isdir(d) else []:
            self.assertEqual(len(A.vrai_exemple(n[:-4])), 16, n)


class Fenetre(unittest.TestCase):
    def test_retirer_mon_clip_et_effet_retire(self):
        """1.4.237 (Philippe, 31/12) : l'effet Wan n'est plus proposé ; un vieux clip s'enlève de la vignette sans être effacé."""
        from app import creations
        from app.dialogues_creatif import DialogueAtelierIA
        d = tempfile.mkdtemp()
        v = T84.video(os.path.join(d, "c.mp4"), "360x640", 1, son=False)
        creations.ecrire(v, {"famille": "video", "effet": "etf_or", "prompt": "x"})
        T84.Fenetres.setUpClass()
        with mock.patch.object(creations, "dossier", return_value=d):
            self.assertEqual(A.deja_crees(), {"etf_or": v})
            dl = DialogueAtelierIA(T84.Fenetres.ed, "video")
            dl._dessiner_apercus = lambda: None
            ids = lambda: [dl.liste.item(k).data(256)["id"] for k in range(dl.liste.count())]      # noqa: E731
            self.assertNotIn("v_animer", ids())
            dl._test_menu = True
            it = dl.liste.item(ids().index("etf_or"))
            dl.liste.scrollToItem(it)
            pos = dl.liste.visualItemRect(it).center()
            dl._boucles = {}
            self.assertIsNone(dl._menu_vignette(pos))                       # pas un de mes clips : pas de menu
            dl._boucles = {"etf_or": ([], [], "clip")}
            dl._menu_vignette(pos).actions()[0].trigger()
            self.assertEqual(A.deja_crees(), {})
            self.assertTrue(os.path.exists(v))
            dl._boucles = {}
            dl.reprendre({"famille": "video", "effet": "v_animer", "prompt": "la mer bouge"})       # une ancienne création se rouvre
            self.assertEqual(dl.effet()["id"], "v_animer")
            dl.close()

    def test_vignettes_themes_et_personne(self):
        from app.dialogues_creatif import DialogueAtelierIA
        from app.widgets import debordements
        T84.Fenetres.setUpClass()
        ed = T84.Fenetres.ed
        dl = DialogueAtelierIA(ed, "video")
        dl.show()
        app.processEvents()
        self.assertTrue(dl._dessin.wait(120000))
        dl._animer()
        self.assertEqual(len(dl._boucles), dl.liste.count())
        self.assertFalse(dl.img_resultat.pixmap().isNull())
        self.assertEqual(debordements(dl), [])
        n = dl.liste.count()
        dl.groupe.setCurrentIndex(dl.groupe.findData("objet"))
        self.assertTrue(0 < dl.liste.count() < n)
        self.assertTrue(all(dl.liste.item(i).data(0x0100)["groupe"] == "objet" for i in range(dl.liste.count())))
        rang = next(i for i in range(dl.liste.count()) if dl.liste.item(i).data(0x0100)["id"] == "etf_explose")
        dl.liste.setCurrentRow(rang)
        dl.source = PERSONNE
        with mock.patch.object(dl, "_disponible", lambda e: (True, "")):
            dl.creer()
        self.assertIsNone(dl.tache)                                  # rien n'est parti
        self.assertTrue(dl.info.text().startswith("⚠"))
        dl.groupe.setCurrentIndex(0)
        dl.famille.setCurrentIndex(dl.famille.findData("image"))
        self.assertTrue(dl.groupe.isHidden())
        dl.close()
        self.assertFalse(dl._battement.isActive())


class BisouCalin(unittest.TestCase):
    """1.4.212 (Philippe, 26/12 13h42) : bisou et câlin ; deux adultes vérifiés par l'IA sur l'image, sinon rien ne part chez Grok."""
    def test_dans_le_catalogue(self):
        es = {e["id"]: e for e in EI.tous({}) if e["famille"] == "video"}
        for i in ("etf_bisou", "etf_calin"):
            self.assertTrue(es[i]["deux_personnes"])
            self.assertEqual(es[i]["groupe"], "personne")
            self.assertFalse(es[i].get("objet"))
        images = A.Scene(np.full((360, 640, 3), 120, np.uint8)).rendre("coeurs")
        self.assertGreater(len(images), 5)
        self.assertGreater(float(np.abs(images[-1].astype(int) - 120).mean()), 0.5)

    def test_verification(self):
        from app import dialogues_creatif as DC, ia
        for rep, ok in (({"personnes": 2, "adultes": True}, True), ({"personnes": 2, "adultes": False, "raison": "un enfant"}, False),
                        ({"personnes": 1, "adultes": True}, False), ({"personnes": "deux"}, False), ("texte", False)):
            with mock.patch.object(ia, "demander", lambda *a, **k: rep):
                if ok:
                    self.assertTrue(DC.verifier_deux_adultes({}, PERSONNE))
                else:
                    with self.assertRaises(ValueError):
                        DC.verifier_deux_adultes({}, PERSONNE)


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
