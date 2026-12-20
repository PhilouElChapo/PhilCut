"""1.4.164 (Philippe, 20/12, essais sur le site de Muse) : consigne courte en français avec les noms des fiches (« @Image2 est
Pilote Maxime »), fiches au format visage et corps pour tous les moteurs, plan d'ouverture qui part de la vraie photo (Muse
« image ») avant la scène faite avec les fiches, plus d'image composée ni d'image du plan suivant imposée à Muse."""
import os, shutil, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import generateurs_video as GV, moteur, sequence_ia as Q


class MuseSimple(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="philcut-t1254-")
        self.params = {"clef_fal": "f", "clef_xai": "x"}

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def _img(self, nom):
        f = os.path.join(self.d, nom)
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=640x360", "-frames:v", "1", f])
        return f

    def _seq(self):
        persos = []
        for k, n in enumerate(["Femme brune", "Hôtesse", "Pilote Maxime"]):
            persos.append(dict(Q.personnage(n), planche=self._img(f"planche_{k}.png")))
        seq = {"titre": "t", "dossier": self.d, "format": "16:9", "moteur": "muse-2-ref", "personnages": persos,
               "image_auto": True, "image_fin_auto": True,
               "plans": [Q.plan("La femme brune rejoint l'avion ; l'hôtesse et le pilote Maxime l'accueillent.",
                                ["Femme brune", "Hôtesse", "Pilote Maxime"], duree=12),
                         Q.plan("L'avion décolle.", [], duree=8)]}
        seq["plans"][0]["image"] = self._img("WhatsApp Image selfie.png")
        seq["plans"][0]["entrent"] = ["Hôtesse", "Pilote Maxime"]
        return seq

    def test_consigne_et_noms(self):
        seq = self._seq()
        c = Q.consigne_muse(seq, seq["plans"][0])
        self.assertIn("La femme brune rejoint l'avion ; l'hôtesse et le pilote Maxime l'accueillent.", c)
        self.assertNotIn("Character", c)
        self.assertEqual(Q.nom_muse(seq, "Character C"), "Pilote Maxime")
        self.assertEqual(Q.nom_muse(seq, "The place"), "The place")
        t = GV.texte_muse(c, [("Hôtesse", "fiche"), ("Pilote Maxime", "fiche")], True)
        self.assertIn("@Image2 est Hôtesse.", t)
        self.assertIn("@Image3 est Pilote Maxime.", t)
        self.assertIn("Hôtesse, Pilote Maxime gardent exactement le visage", t)
        self.assertIn("@Image1 est l'image de départ", t)

    def test_ouverture_depuis_la_photo(self):
        seq = self._seq()
        photo = seq["plans"][0]["image"]
        self.assertTrue(Q.ouverture_possible(seq, 0, self.params, "muse-2-ref"))
        self.assertFalse(Q.ouverture_possible(seq, 0, self.params, "grok-15-ref"))     # Grok part vraiment de l'image
        o = Q.ajouter_ouverture(seq, 0)
        self.assertEqual(len(seq["plans"]), 3)
        self.assertIs(seq["plans"][0], o)
        self.assertEqual((o["image"], o["moteur"], o["duree"]), (photo, "muse-2", 5))
        self.assertEqual(o["personnages"], ["Femme brune"])                 # ceux qui sont sur la photo
        self.assertIn("Femme brune sourit comme sur la photo", o["action"])
        suite = seq["plans"][1]
        self.assertEqual((suite["image"], suite["photo_ref"]), ("", photo))
        self.assertFalse(Q.ouverture_possible(seq, 1, self.params, "muse-2-ref"))      # la question n'est pas reposée
        vus = []

        def gen(params, ident, texte, sortie, duree, format_, image=None, *a, **k):
            vus.append({"ident": ident, "image": image, "references": k.get("references"), "fin": k.get("image_fin"),
                        "texte": texte})
            shutil.copy(self._video, sortie)
            return sortie
        self._video = os.path.join(self.d, "v.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x180:d=1:r=24", "-pix_fmt", "yuv420p", self._video])
        with mock.patch.object(GV, "generer", gen), mock.patch.object(Q, "image_depart") as compose, \
                mock.patch.object(Q, "image_arrivee") as arrivee, mock.patch.object(Q, "depart_enchaine", lambda s, i: None):
            Q.fabriquer_plan(seq, 0, dict(self.params, clef_gemini="g"), "muse-2-ref")
            Q.fabriquer_plan(seq, 1, dict(self.params, clef_gemini="g"), "muse-2-ref")
        self.assertEqual(vus[0]["ident"], "muse-2")                         # l'ouverture : Muse « image », depuis la photo
        self.assertEqual(vus[0]["image"], photo)
        self.assertIsNone(vus[0]["references"])
        self.assertEqual(vus[1]["ident"], "muse-2-ref")                     # la suite : les fiches, nommées
        self.assertEqual(vus[1]["image"], photo)                            # la photo, simple référence
        self.assertEqual([n for n, _i in vus[1]["references"]], ["Femme brune", "Hôtesse", "Pilote Maxime"])
        self.assertIsNone(vus[1]["fin"])
        compose.assert_not_called()                                         # pas d'image composée pour Muse avec fiches
        arrivee.assert_not_called()

    def test_photo_en_reference(self):
        seq = self._seq()
        photo = seq["plans"][0]["image"]
        Q.photo_en_reference(seq, 0)
        self.assertEqual((seq["plans"][0]["image"], seq["plans"][0]["photo_ref"], len(seq["plans"])), ("", photo, 2))

    def test_assistant(self):
        from app.fenetre import Fenetre
        f = Fenetre()
        f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        ed.params.update(self.params)
        video = os.path.join(self.d, "c.mp4")
        moteur.lancer(["-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=320x240:d=2:r=24", "-pix_fmt", "yuv420p", video])
        m = ed.projet.ajouter_media(video, moteur.sonder(video))
        dl = ed.assistant_creation(ed.projet.ajouter_clip(m["id"], "video", 0.0))
        seq = self._seq()
        dl.seq.update(personnages=seq["personnages"], plans=seq["plans"], moteur="muse-2-ref")
        k = dl.moteur.findData("muse-2-ref")
        self.assertGreaterEqual(k, 0)
        dl.moteur.blockSignals(True)
        dl.moteur.setCurrentIndex(k)
        dl.moteur.blockSignals(False)
        with mock.patch.object(Q, "enregistrer", lambda s: None):
            dl._test_ouverture = "ouverture"
            self.assertTrue(dl._ouverture_photo())                          # la liste a changé : on relit avant de payer
            self.assertEqual(len(dl.seq["plans"]), 3)
            self.assertTrue(dl.seq["plans"][0].get("ouverture"))
            self.assertFalse(dl._ouverture_photo())                         # pas de seconde question
        self.assertFalse(dl._sans_depart_exact(0))                          # l'ouverture part vraiment de la photo
        self.assertTrue(dl._sans_depart_exact(1))
        # fiches au format 3 cases : le lien pour les remettre
        p = dl.seq["personnages"][0]
        p["planche_format"] = "muse"
        dl._maj_conseil_moteur()
        self.assertIn("href='fiches'", dl.l_conseil_moteur.text())
        dl.close()


if __name__ == "__main__":
    unittest.main()
