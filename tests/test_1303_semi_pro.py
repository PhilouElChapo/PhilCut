"""1.4.234 (Philippe, 30/12, option C, « un truc en plus, ce qui existe peut continuer ») : le mode semi pro d'un plan. Trois mises en scène
grises, un essai en petite définition, le final par le même modèle ; le plan ne change que si une vidéo est gardée."""
import copy, os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtWidgets import QDialog
from app import brouillon3d as B3, generateurs_video as GV, ia, motion_pro as MP, pas_a_pas as PAP, semi_pro as SP, sequence_ia as Q, \
    trace_plan as T
from test_1276_trace_deplacements import TAILLE, image
from test_1299_plan_suivant_trace import video

CLEFS = {"clef_fal": "f", "clef_xai": "x", "clef_gemini": "g"}


def seq():
    return {"id": "t1303", "titre": "t", "format": "16:9", "style": "", "moteur": "", "continuite": "", "lieux": [], "depenses": [],
            "personnages": [dict(Q.personnage("Secrétaire", "x"), genre="personne", planche=image())],
            "plans": [dict(Q.plan("La Secrétaire s'assoit.", ["Secrétaire"]), image=image())]}


def faux_blender():
    return mock.patch.multiple(B3, fabriquer=lambda s, sortie, *a, **k: {"video": video("gris"), "scene": s, "positions": {}})


class Regles(unittest.TestCase):
    def setUp(self):
        self.s = seq()
        self.depart = self.s["plans"][0]["image"]
        self.t, self.devine = SP.trace_de_base(self.s, 0, self.depart, TAILLE)

    def test_trajet_devine_puis_garde(self):
        self.assertTrue(self.devine)
        qui = next(x for x in self.t["sujets"] if x["genre"] != "objet")
        self.assertEqual(qui["points"][-1]["geste"], "assis")
        self.s["plans"][0]["trace"] = self.t
        self.assertFalse(SP.trace_de_base(self.s, 0, self.depart, TAILLE)[1])

    def test_trois_mises_seule_la_camera_change(self):
        ms = SP.mises(self.t)
        self.assertEqual(len({m[3]["camera"] for m in ms}), 3)
        for m in ms:
            self.assertEqual(dict(m[3], camera=0), dict(self.t, camera=0))
            sc = B3.valider(T.scene(m[3], TAILLE))
            self.assertTrue(sc["camera"]["cles"])

    def test_cameras_partent_du_cadre(self):
        fixe = B3.valider(T.scene(dict(self.t, camera="fixe"), TAILLE))["camera"]["cles"][0]
        for c in T.VISEES:
            k = B3.valider(T.scene(dict(self.t, camera=c), TAILLE))["camera"]["cles"]
            for a, b in zip(k[0]["pos"], fixe["pos"]):
                self.assertAlmostEqual(a, b, 2, c)
            self.assertNotEqual(k[0]["pos"], k[-1]["pos"])

    def test_cote_a_cote(self):
        ch = os.path.join(SP.dossier(self.s, 0), "trois.mp4")
        SP.cote_a_cote([video("a"), video("b"), video("c")], ch)
        self.assertGreater(os.path.getsize(ch), 1000)

    def test_prix_et_modeles(self):
        self.assertEqual({m[1] for m in SP.modeles(CLEFS)}, {"muse", "seedance", "kling", "grok"})
        self.assertEqual({m[1] for m in SP.modeles({"clef_xai": "x"})}, {"grok"})
        p = lambda i, f: SP.prix(CLEFS, self.s, 0, i, self.t, self.depart, f)      # noqa: E731
        for i in ("seedance-guide", "grok-15-ref"):
            self.assertLess(p(i, False), p(i, True))
        self.assertEqual(p("muse-guide", False), p("muse-guide", True))              # Muse n'a pas de petite définition : on ne le cache pas
        self.assertEqual(SP.petite_definition("muse-guide"), "")

    def test_conseil(self):
        self.s["plans"][0]["action"] = "La Secrétaire regarde la mer."
        self.assertEqual(SP.conseille(CLEFS, self.s, 0, self.t)[0], "grok-15-ref")   # simple : Grok garde sa place
        self.assertEqual(SP.conseille({}, self.s, 0, self.t)[0], "")

    def test_controle(self):
        faux = [t for ok, t in SP.controle(self.s, 0, self.depart) if not ok]
        self.assertTrue(any("gros plan" in t for t in faux))

    def _faire(self, ident, final, essais=()):
        vu = {}
        self.s["plans"][0]["semi_pro"] = dict(SP.donnees(self.s["plans"][0]), essais=list(essais))

        def generer(params, i, consigne, sortie, duree, format_, depart, *a, **k):
            vu.update(k, ident=i, consigne=consigne)
            open(sortie, "wb").write(b"v")

        def filmer(params, plan, b, images, dossier, *a):
            vu.update(b=b, plan=plan)
            ch = os.path.join(dossier, "vid_x.mp4")
            open(ch, "wb").write(b"v")
            return {"chemin": ch, "consigne": b.get("consigne") or "CONSIGNE"}
        self.images = mock.Mock(return_value=b"png")
        with faux_blender(), mock.patch.object(Q, "_anglais", lambda t, x=True: "EN " + t), mock.patch.object(GV, "generer", generer), \
                mock.patch.object(MP, "filmer_plan3d", filmer), mock.patch("app.blender.trouver", return_value="b"), \
                mock.patch.object(ia, "generer_image_refs", self.images):
            e = SP.fabriquer(CLEFS, self.s, 0, ident, self.t, TAILLE, self.depart, final)
        self.assertTrue(os.path.isfile(e["fichier"]))
        return e, vu

    def test_seedance_petit_puis_final_meme_consigne(self):
        e, vu = self._faire("seedance-guide", False)
        self.assertEqual((vu["b"]["resolution"], vu["b"]["modele_guide"], e["definition"]), ("480p", "seedance-guide", "480p"))
        f, vu = self._faire("seedance-guide", True, [e])
        self.assertNotIn("resolution", vu["b"])
        self.assertEqual((vu["b"]["consigne"], f["definition"]), (e["consigne"], "720p"))

    def test_grok_images_imposees_payees_une_fois(self):
        e, vu = self._faire("grok-15-ref", False)
        self.assertEqual(vu["resolution"], "480p")
        self.assertTrue(vu["image_fin"] and vu["instants"] and vu["references"])
        self.assertIn("EXACT BLOCKING", vu["consigne"])
        self.assertNotIn("Secrétaire", vu["consigne"].split("BLOCKING")[1])
        self.assertEqual(self.images.call_count, 2)
        _f, vu = self._faire("grok-15-ref", True, [e])
        self.assertNotIn("resolution", vu)
        self.assertEqual(self.images.call_count, 0)

    def test_placer_par_ia(self):
        r = {"sujets": [{"nom": "secrétaire", "points": [{"u": .2, "v": .9, "geste": ""}, {"u": "?", "v": 1}, {"u": .6, "v": .8, "geste": "vole"}]}]}
        with mock.patch.object(ia, "demander", return_value=r):
            t = SP.placer_par_ia({}, self.t, TAILLE, self.depart, "x")
        self.assertEqual([p["geste"] for p in t["sujets"][0]["points"]], ["", ""])
        with mock.patch.object(ia, "demander", return_value=[]), self.assertRaises(ValueError):
            SP.placer_par_ia({}, self.t, TAILLE, self.depart, "x")


class Fenetre(unittest.TestCase):
    def setUp(self):
        from app.dialogues_assistant_creation import DialogueAssistant
        from app.fenetre import Fenetre as F
        f = self.f = F()
        f.bienvenue = lambda *a, **k: None
        dl = self.dl = DialogueAssistant(f.nouveau_projet("16:9"), None)
        dl._test_oui = True
        dl.params.update(CLEFS)
        self.vieux = video("vieux")
        dl.seq["personnages"] = [dict(Q.personnage("Secrétaire", "x"), genre="personne", planche=image())]
        dl.seq["plans"] = [dict(Q.plan("La Secrétaire s'assoit.", ["Secrétaire"]), image=image(), fichier=self.vieux),
                           Q.plan("Elle téléphone.", ["Secrétaire"])]
        PAP.activer(dl.seq)
        dl._remplir_video()
        dl.l_plans.setCurrentRow(0)
        d = self.d = dl.semi_pro(0)
        d._test_oui = d._test_sans_lecteur = True
        d._lancer = lambda travail, _t, fin: (fin(travail(mock.Mock(arret_demande=lambda: False))), d._maj())
        dl.apercu.charger = lambda *a, **k: None

    def tearDown(self):
        self.d.hide()
        self.dl.hide()

    def test_rien_ne_change_avant_de_garder(self):
        d, pl = self.d, self.dl.seq["plans"][0]
        avant = {k: copy.deepcopy(v) for k, v in pl.items() if k != "semi_pro"}
        with mock.patch.object(SP, "trois_mises", lambda p, s, i, t, *a: {"mises": SP.mises(t), "video": self.vieux}):
            d.trois()
        d.g_mises.button(2).click()
        self.assertEqual(d.trace["camera"], "vers_visage")
        d.t.setPlainText("La Secrétaire s'assoit et sourit.")
        d.modele.setCurrentIndex(d.modele.findData("seedance-guide"))
        essai = {"fichier": video("essai"), "modele": "seedance-guide", "trace": copy.deepcopy(d.trace), "phrase": SP.phrase(pl), "consigne": "c",
                 "final": False, "definition": "480p", "duree": 6.0, "quand": 0}
        with mock.patch("app.blender.trouver", return_value="b"), mock.patch.object(SP, "fabriquer", return_value=essai):
            d.fabriquer(False)
        self.assertEqual({k: v for k, v in pl.items() if k != "semi_pro"}, avant)
        self.assertFalse(d.l_change.isVisibleTo(d))
        self.assertIn("480p", d.b_essai.text())
        d.t.setPlainText("La Secrétaire s'assoit puis rit.")
        self.assertTrue(d.l_change.isVisibleTo(d))                                  # réglage changé : c'est dit
        d.garder()
        self.assertEqual(pl["fichier"], essai["fichier"])
        self.assertIn(self.vieux, pl["prises"])
        self.assertEqual(pl["action"], "La Secrétaire s'assoit et sourit.")
        self.assertEqual(pl["trace"]["camera"], "vers_visage")

    def test_sans_clef(self):
        self.d.close()
        with mock.patch.object(SP, "modeles", return_value=[]):
            d = self.dl.semi_pro(0)
        self.assertFalse(d.b_essai.isEnabled())
        self.assertTrue(d.b_mises.isEnabled())                                     # le gris reste gratuit et ouvert
        self.assertIn("fal", d.l_avis.text())
        d.hide()

    def test_vue(self):
        d = self.d
        self.assertLessEqual(d.width(), 1024)
        self.assertEqual(d.result(), QDialog.Rejected)
        commun.app.processEvents() if hasattr(commun, "app") else app.processEvents()
        if os.environ.get("PHILCUT_VUE"):
            d.apercu.show()
            app.processEvents()
            d.grab().save(os.environ["PHILCUT_VUE"])


if __name__ == "__main__":
    unittest.main()
