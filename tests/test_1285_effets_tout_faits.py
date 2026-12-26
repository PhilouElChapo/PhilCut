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


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
