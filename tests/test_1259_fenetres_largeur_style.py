"""1.4.173 (Philippe, 21/12, soir) : une fenêtre qui devient plus large que l'écran après son affichage est ramenée dans
l'écran ; le style « cartoon années 60 » n'est plus envoyé deux fois au moteur local (« manière de » sans « à la » compris) ;
« Proposition de l'IA » : la longueur permise suit celle du texte."""
import os, sys, unittest
from unittest import mock
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtWidgets import QApplication, QDialog, QVBoxLayout, QPushButton, QWidget
from app import ecran, styles_ia as S, assistant_idee as I, assistant_creation as A


class Fenetres(unittest.TestCase):
    def test_largeur_reprise_apres_affichage(self):
        ecran.installer(app)
        dispo = QApplication.primaryScreen().availableGeometry()
        d = QDialog()
        v = QVBoxLayout(d)
        v.addWidget(QPushButton("ok"))
        d.show(); app.processEvents()
        large = QWidget()
        large.setMinimumWidth(dispo.width() + 400)         # un contenu qui apparaît après coup, plus large que l'écran
        v.addWidget(large)
        d.resize(dispo.width() + 400, 300)
        for _ in range(6):
            app.processEvents()
        g = d.frameGeometry()
        self.assertLessEqual(g.width(), dispo.width())
        self.assertGreaterEqual(g.left(), dispo.left())
        d.close()


class Style(unittest.TestCase):
    def test_style_une_seule_fois(self):
        r = S.transposer("Avion jaune type piper manière de Cartoon Américain Années 60", "image")
        self.assertEqual(r["texte"], "Avion jaune type piper")
        self.assertEqual(r["ajout"].count("thick black ink outlines"), 1)
        self.assertEqual(r["ajout"].count("classic 1960s American theatrical cartoon style"), 1)
        self.assertIn("simple shapes", r["ajout"])
        self.assertIn("painted backgrounds", r["ajout"])


class Longueur(unittest.TestCase):
    def test_jetons_suivent_le_texte(self):
        vus = []
        with mock.patch.object(A, "demander", lambda p, c, t, im=(), niveau="claude", max_jetons=3000: (vus.append(max_jetons), {"texte": "x y", "pourquoi": "z"})[1]):
            I.ameliorer_texte({}, "a" * 3000, "la description d'une animation")
            I.ameliorer_texte({}, "court texte", "idee")
        self.assertGreaterEqual(vus[0], 3000)
        self.assertLess(vus[1], 800)


class Etapes(unittest.TestCase):
    def test_liste_des_etapes_prend_la_place(self):
        from app.fenetre import Fenetre
        from app.dialogues_motion_libre import DialogueMotionLibre
        f = Fenetre(); f.bienvenue = lambda *a, **k: None
        d = DialogueMotionLibre(f.nouveau_projet("16:9"))
        d.show(); app.processEvents()
        d.etapes.addItems([f"{k}. 0-1 s : une étape assez longue pour passer à la ligne dans la liste du plan" for k in range(1, 7)])
        d.g_etapes.show()
        for _ in range(5):
            app.processEvents()
        self.assertGreater(d.etapes.height(), 190)          # avant : 170 au plus, avec de la place vide dessous
        d.close(); f.close()


class Son(unittest.TestCase):
    def test_clip_pose_au_dessus_garde_son_si_demande(self):
        import subprocess, tempfile
        from app.fenetre import Fenetre
        d = tempfile.mkdtemp()
        v = os.path.join(d, "anim.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=blue:s=320x180:d=1:r=10",
                        "-f", "lavfi", "-i", "sine=f=440:d=1", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", v],
                       check=True)
        f = Fenetre(); f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        c1 = ed.poser_au_dessus(v, 0.0, "a", 1.0)
        self.assertTrue(c1["muet"])                            # comportement d'avant : un effet posé sur le film est muet
        c2 = ed.poser_au_dessus(v, 5.0, "b", 1.0, avec_son=True)
        self.assertFalse(c2.get("muet"))                       # une animation qui porte son son le garde
        import inspect
        from app.dialogues_motion import ResultatAnimation
        self.assertIn("avec_son=True", inspect.getsource(ResultatAnimation.dessus))


class ExportSurPisteVide(unittest.TestCase):
    def test_animation_posee_sur_une_piste_video_1_vide(self):
        """22/12 : l'export (et la lecture, tranche par tranche) durait 1 s noir : la durée ne comptait que la piste Vidéo 1."""
        import subprocess, tempfile
        from app.fenetre import Fenetre
        from app import export, moteur
        d = tempfile.mkdtemp()
        v = os.path.join(d, "anim.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=320x180:d=6:r=10", "-f", "lavfi", "-i",
                        "sine=f=440:d=6", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", v], check=True)
        f = Fenetre(); f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        ed.poser_au_dessus(v, 0.0, "anim", 6.0, avec_son=True)
        sortie = os.path.join(d, "out.mp4")
        ex = export.Exportateur(ed.projet, sortie, "whatsapp", qualite="allegee", encodeur="libx264", params=ed.params)
        ex.lancer(progression=lambda f_: None, arret=lambda: False, sous_titres=[])
        ex.nettoyer()
        self.assertAlmostEqual(moteur.sonder(sortie)["duree"], 6.0, delta=0.3)
        tr = os.path.join(d, "tr.mp4")                               # une tranche de lecture (4 s) du même projet
        ex = export.Exportateur(export.extrait(ed.projet, 2.0, 6.0), tr, "whatsapp", qualite="allegee", encodeur="libx264", params=ed.params)
        ex.lancer(progression=lambda f_: None, arret=lambda: False, sous_titres=[])
        ex.nettoyer()
        self.assertAlmostEqual(moteur.sonder(tr)["duree"], 4.0, delta=0.3)
        self.assertTrue(moteur.sonder(tr)["audio"])


class BaseLibre(unittest.TestCase):
    def test_animation_pleine_image_sans_film_dessous_va_sur_video_1(self):
        import subprocess, tempfile
        from app.fenetre import Fenetre
        from app.dialogues_motion import base_libre
        d = tempfile.mkdtemp()
        v = os.path.join(d, "a.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=160x90:d=4:r=10", "-c:v", "libx264",
                        "-pix_fmt", "yuv420p", v], check=True)
        f = Fenetre(); f.bienvenue = lambda *a, **k: None
        ed = f.nouveau_projet("16:9")
        self.assertTrue(base_libre(ed.projet, 0.0, 4.0))               # projet vide : rien à recouvrir
        from app import moteur
        m = ed.projet.ajouter_media(v, moteur.sonder(v))
        ed.projet.ajouter_clip(m["id"], "video", 0.0, 0.0, 4.0)
        self.assertFalse(base_libre(ed.projet, 1.0, 2.0))              # un plan est dessous : poser au-dessus a un sens
        self.assertTrue(base_libre(ed.projet, 5.0, 2.0))               # après le film : rien dessous


class SansFond(unittest.TestCase):
    def test_proposition_de_retirer_le_fond(self):
        import tempfile, cv2, numpy as np
        from app.fenetre import Fenetre
        from app.dialogues_motion_libre import DialogueMotionLibre
        from app import fond as F
        d = tempfile.mkdtemp()
        img = np.full((200, 300, 3), (200, 230, 180), np.uint8)               # fond uni : un rectangle de ciel
        cv2.circle(img, (150, 100), 50, (0, 0, 220), -1)
        chemin = os.path.join(d, "piper.jpg")
        cv2.imwrite(chemin, img)
        f = Fenetre(); f.bienvenue = lambda *a, **k: None
        dl = DialogueMotionLibre(f.nouveau_projet("16:9"))
        dl._test_fond = False
        self.assertEqual(dl._proposer_sans_fond(chemin, "piper"), chemin)      # refusé : l'image reste entière
        dl._test_fond = True
        neuf = dl._proposer_sans_fond(chemin, "piper")
        self.assertNotEqual(neuf, chemin)
        self.assertTrue(neuf.endswith("_sans_fond.png"))
        self.assertTrue(F.a_deja_transparence(F.lire(neuf)))
        self.assertTrue(os.path.isfile(chemin))                                # l'original n'est pas touché
        self.assertEqual(dl._proposer_sans_fond(neuf, "piper"), neuf)          # déjà transparente : aucune question
        dl._test_fond = None                                                    # réglage mémorisé : aucune question posée
        dl.choix_fond.setCurrentIndex(dl.choix_fond.findData("oui"))
        self.assertEqual(dl.params["motion_fond_images"], "oui")
        self.assertNotEqual(dl._proposer_sans_fond(chemin, "piper"), chemin)
        dl.choix_fond.setCurrentIndex(dl.choix_fond.findData("non"))
        self.assertEqual(dl._proposer_sans_fond(chemin, "piper"), chemin)
        dl.close(); f.close()


class Decor(unittest.TestCase):
    def test_decor_garde_entier_et_dit_a_l_ia(self):
        import tempfile, cv2, numpy as np
        from app.fenetre import Fenetre
        from app.dialogues_motion_libre import DialogueMotionLibre
        from app import motion_pro as MP
        d = tempfile.mkdtemp()
        img = np.full((200, 300, 3), (200, 230, 180), np.uint8)
        cv2.circle(img, (150, 100), 50, (0, 0, 220), -1)
        ch = os.path.join(d, "tarmac.jpg")
        cv2.imwrite(ch, img)
        f = Fenetre(); f.bienvenue = lambda *a, **k: None
        dl = DialogueMotionLibre(f.nouveau_projet("16:9"))
        dl._test_role = "decor"
        dl._test_fond = True                                   # même si on acceptait de retirer le fond : un décor reste entier
        m = dl.ajouter_mon_image(ch)
        self.assertEqual((m["role"], m["chemin"], m.get("decor")), ("telle", ch, True))
        t = MP._texte_mes_images(dl._mes_images)
        self.assertIn("BACKDROP", t)
        dl._test_role = "telle"
        m2 = dl.ajouter_mon_image(ch)                          # objet à animer : fond retiré, pas de mention décor
        self.assertNotEqual(m2["chemin"], ch)
        self.assertNotIn("decor", m2)
        t2 = MP._texte_mes_images([m2])
        self.assertNotIn("BACKDROP", t2)
        self.assertIn("EXACTLY as it is", t2)                  # consigne des objets inchangée
        dl.close(); f.close()


class Avertissements(unittest.TestCase):
    def test_remotion_et_plaquer_sont_signales_avant_de_payer(self):
        from app.fenetre import Fenetre
        from app.dialogues_motion_libre import DialogueMotionLibre
        from app import motion_pro as MP
        f = Fenetre(); f.bienvenue = lambda *a, **k: None
        dl = DialogueMotionLibre(f.nouveau_projet("16:9"))
        dl.moteur_libre.setCurrentIndex(dl.moteur_libre.findData("remotion"))
        dl.pro_blocs.setChecked(True)
        dl.pro_habiller.setChecked(True)
        dl._test_oui = True
        prep = MP.lire_preparation({"complexite": 2, "blocs": ["x"], "pourquoi": "p"}, {"x"})
        prep["plans3d"] = [{"id": "piper_eclate", "duree": 5}]
        vus = []
        dl._accord = lambda t, p: (vus.append(t), False)[1]
        with mock.patch("app.blender.trouver", return_value="/blender"):          # Blender présent
            dl._apres_preparation(dl.lire(), prep, None)
        self.assertTrue(vus)
        self.assertIn("HyperFrames donne en général mieux", vus[0])
        self.assertIn("Plaquer les dessins", vus[0])
        dl.close(); f.close()


if __name__ == "__main__":
    unittest.main()
