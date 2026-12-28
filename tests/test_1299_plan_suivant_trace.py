"""1.4.228 (Philippe, 28/12 23h33) : plan 2 filmé d'après son tracé sans avoir « gardé » le plan 1 : il repartait dans ses prises, le plan 3 était
bloqué, l'aperçu montrait toujours la même vidéo, le bureau changeait, « 1,9 s » se lisait « 1 min 9 s »."""
import os, subprocess, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import brouillon3d as B3, generateurs_video as GV, moteur, motion_pro as MP, pas_a_pas as PAP, sequence_ia as Q, trace_plan as T
from test_1276_trace_deplacements import image

TMP = tempfile.mkdtemp(prefix="philcut-t1299-")


def video(nom, couleur="red"):
    ch = os.path.join(TMP, nom + ".mp4")
    subprocess.run([moteur.ffmpeg(), "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=s=320x180:r=24:d=2,drawbox=c={couleur}:t=8", "-pix_fmt", "yuv420p", ch], check=True)
    return ch


class Fin(unittest.TestCase):
    def test_quatre_images(self):
        c = PAP.dernieres_images(video("fin"), TMP, "p")
        self.assertEqual(len(c), 4)
        with mock.patch.object(moteur, "version_majeure", lambda: 99):
            self.assertEqual(moteur.args_images_telles(), ["-fps_mode", "passthrough"])
        for f in os.listdir(os.path.join(os.path.dirname(T.__file__))):
            if f.endswith(".py") and f != "moteur.py":
                with open(os.path.join(os.path.dirname(T.__file__), f), encoding="utf-8") as h:
                    self.assertNotIn('"-vsync"', h.read(), f)


class Histoire(unittest.TestCase):
    def setUp(self):
        from app.dialogues_assistant_creation import DialogueAssistant
        from app.fenetre import Fenetre as F
        f = F()
        f.bienvenue = lambda *a, **k: None
        self.f = f
        dl = self.dl = DialogueAssistant(f.nouveau_projet("16:9"), None)
        dl._test_oui = True
        self.bureau, self.depart = image(), image()
        dl.seq["personnages"] = [dict(Q.personnage("Secrétaire", "x"), genre="personne", planche=image())]
        dl.seq["plans"] = [dict(Q.plan("La Secrétaire regarde la mer.", ["Secrétaire"]), image=self.bureau, fichier=video("un"), lieu="Bureau"),
                           dict(Q.plan("La Secrétaire s'assoit.", ["Secrétaire"]), lieu="Bureau"), dict(Q.plan("Elle téléphone.", ["Secrétaire"]), lieu="Bureau")]
        PAP.activer(dl.seq)
        dl._remplir_video()
        dl._voir_plan(0)

    def filmer(self, sur_gris=None):
        dl, vu = self.dl, {}

        def trace(d):
            d.tracer([(0, 0), (1.0, 5.0)])
            return True

        def gris(d):
            vu["dialogue"] = d
            if sur_gris:
                sur_gris(d)
            return True

        def filmer(params, plan, b, images, dossier, *a):
            vu.update(plan=dict(plan), images=dict(images), b=b)
            return {"chemin": video("deux", "blue")}
        dl._test_trace, dl._test_gris = trace, gris
        dl._lancer = lambda travail, titre, fin: fin(travail(mock.Mock(arret=False)), None)
        dl.l_plans.setCurrentRow(1)
        with mock.patch("app.blender.trouver", return_value="b"), mock.patch.object(Q, "_anglais", lambda t, x: "EN " + t), \
                mock.patch("app.brouillon3d.fabriquer", lambda s, sortie, *a, **k: {"video": video("gris"), "scene": s, "positions": {}}), \
                mock.patch.object(MP, "filmer_plan3d", filmer):
            dl.regler_deplacements(1)
        return vu

    def test_le_plan_2_reste_et_le_3_s_ouvre(self):
        dl = self.dl
        vu = self.filmer()
        p = dl.seq["plans"]
        self.assertTrue(p[0]["garde"])
        self.assertTrue(os.path.exists(p[1]["fichier"]))
        PAP.regler(dl.seq)                                                     # page rouverte, plans relus
        self.assertTrue(os.path.exists(p[1]["fichier"]))
        self.assertEqual(PAP.etape(dl.seq), {"plan": 1, "quoi": "regarder"})
        dl._test_fin = (0, "")
        dl.garder_plan()
        self.assertEqual(PAP.etape(dl.seq), {"plan": 2, "quoi": "fabriquer"})
        self.assertTrue(PAP.peut_fabriquer(dl.seq, 2)[0])
        # le bureau du plan 1 est parti, et se voyait
        self.assertIn(self.bureau, [vu["images"][i]["chemin"] for i in vu["plan"]["refs"]])
        self.assertIn("decor1", vu["dialogue"].c_images)
        self.assertIn("EN La Secrétaire s'assoit.", vu["plan"]["en"])
        self.assertRegex(vu["plan"]["en"], r"arriving at \d+\.\d seconds")
        self.assertNotRegex(vu["plan"]["en"], r"\d\.\ds\b")

    def test_choisir_les_images(self):
        def regler(d):
            d.brouillon["consigne"] = "@Image3"
            d.c_images["decor1"].setChecked(False)
            self.assertNotIn("consigne", d.brouillon)
            d.ajouter_decor(self.depart)
            self.assertIn("decor2", d.c_images)
        vu = self.filmer(regler)
        envoyees = [vu["images"][i]["chemin"] for i in vu["plan"]["refs"]]
        self.assertIn(self.depart, envoyees)
        self.assertNotIn(self.bureau, envoyees)

    def test_l_apercu_suit_le_plan(self):
        dl = self.dl
        self.assertTrue(dl.apercu.chemin.endswith("un.mp4"))
        dl.l_plans.setCurrentRow(2)
        dl._voir_plan(2)
        self.assertIsNone(dl.apercu.chemin)
        dl._voir_plan(0)
        self.assertTrue(dl.apercu.chemin.endswith("un.mp4"))

    def test_reprendre_la_prise_deja_payee(self):
        """Sa création de ce soir : la vidéo du plan 2 est dans ses prises, seule."""
        dl = self.dl
        v = video("deux", "blue")
        dl.seq["plans"][1]["prises"] = [v]
        dl.l_plans.setCurrentRow(1)
        dl._voir_plan(1)
        self.assertFalse(dl.c_prise.isHidden())
        self.assertIn("gratuit", dl.c_prise.currentText())
        dl.c_prise.setCurrentIndex(1)
        p = dl.seq["plans"]
        self.assertEqual(p[1]["fichier"], v)
        self.assertTrue(p[0]["garde"])
        PAP.regler(dl.seq)
        self.assertEqual(p[1]["fichier"], v)
        self.assertEqual(PAP.etape(dl.seq), {"plan": 1, "quoi": "regarder"})


    def test_la_tenue_est_ecrite(self):
        """29/12 : « cuir ou lin, comment le moteur vidéo le sait ? »"""
        tenue = image()
        self.dl.seq["personnages"][0]["tenue"] = {"id": "biblio:x", "description": "pantalon en cuir crème", "image": tenue}
        vu = self.filmer()
        self.assertIn("wearing EN pantalon en cuir crème", vu["images"]["secretaire"]["en"])
        chemins, legendes = MP.references_plan(vu["plan"], vu["images"], GV.guide("muse-guide"), vu["b"])
        self.assertTrue(any("cuir crème" in x for x in legendes))
        self.assertIn(tenue, chemins)
        self.dl.seq["personnages"][0]["planche_tenue"] = "biblio:x"            # fiche faite avec elle : elle suffit
        self.assertNotIn("secretaire_tenue", T.preparer(self.dl.seq, 1, self.dl.seq["plans"][1]["trace"], self.depart, (1280, 720))[1])

    def test_elle_s_assoit(self):
        """29/12 : « il aurait été bien qu'il sache s'asseoir » : la phrase le dit, le tracé l'oubliait et passait devant elle."""
        vu = self.filmer()
        tr = self.dl.seq["plans"][1]["trace"]
        self.assertEqual(tr["sujets"][0]["points"][-1]["geste"], "assis")
        self.assertIn("sits down on the seat", vu["plan"]["en"])
        sc = B3.valider(T.scene(tr, (1280, 720)))
        siege = next(o for o in sc["objets"] if o["id"].startswith("siege_"))
        fin = tr["sujets"][0]["points"][-1]
        self.assertEqual(siege["cles"][0]["pos"][:2], [fin["x"], fin["y"]])
        self.assertEqual(sc["principal"], "secretaire")
        self.assertLess(T.horaires(tr["sujets"][0], tr["duree"])[-1][0], tr["duree"] - 1.4)      # le temps de s'asseoir
        self.assertTrue(T.sassoit("Elle prend place derrière le bureau"))
        self.assertFalse(T.sassoit("Elle traverse la terrasse"))


class Camera(unittest.TestCase):
    def test_plan_large(self):
        c = T.Camera((1280, 720)).cles("recule_large", 7.0)
        self.assertAlmostEqual(c[-1]["pos"][1], -3.5, 2)
        self.assertIn("WIDE SHOT", T.en_mots({"duree": 7, "camera": "recule_large", "sujets": []}, (1280, 720)))


if __name__ == "__main__":
    unittest.main(exit=False)
    sys.stdout.flush()
    os._exit(0)
