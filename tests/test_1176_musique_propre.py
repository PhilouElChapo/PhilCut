"""1.4.68 (Philippe, 08/12 23h : « je ne trouve plus mes recherches sur les musiques libres… remettons ça propre ») : Fabrique
musique avec le morceau en tête, trois sources visibles, case « à moi ou libre » visible, voix de référence avec sa case
d'accord, morceaux récents ; assistant musique sans rien de la vidéo en page 1."""
import os
import tempfile
import unittest
from unittest import mock

import commun
commun.application()
from app import morceaux_recents as MR


class TestRecents(unittest.TestCase):
    def test_liste(self):
        d = tempfile.mkdtemp()
        with mock.patch.object(MR, "dossier_donnees", return_value=d):
            fs = []
            for k in range(MR.MAX + 3):
                f = os.path.join(d, f"m{k}.mp3")
                open(f, "wb").close()
                fs.append(f)
                MR.noter(f, "en_ligne" if k % 2 else "poste")
            l = MR.liste()
            self.assertEqual(len(l), MR.MAX)
            self.assertEqual(l[0]["chemin"], fs[-1], "le plus récent d'abord")
            MR.noter(fs[-5], "poste")
            self.assertEqual(MR.liste()[0]["chemin"], fs[-5], "pas de doublon, remonté en tête")
            os.remove(fs[-5])
            self.assertNotIn(fs[-5], [x["chemin"] for x in MR.liste()], "un fichier disparu n'est plus proposé")


class TestFabrique(unittest.TestCase):
    def test_ordre_et_cases(self):
        from app.dialogues_musique_ia import DialogueFabriqueMusique
        d = DialogueFabriqueMusique(None, {})
        vc = d.g_inspiration.parentWidget().layout()
        self.assertIs(vc.itemAt(0).widget(), d.g_inspiration, "« S'inspirer d'un morceau » en premier")
        self.assertTrue(d.a_moi.isVisibleTo(d) or not d.a_moi.isHidden(), "la case « à moi ou libre » est là, sans bouton caché")
        self.assertFalse(d.a_moi.isEnabled(), "grisée tant qu'aucun morceau n'est choisi")
        f = os.path.join(tempfile.mkdtemp(), "voix.wav")
        open(f, "wb").close()
        d.accord_ref.setChecked(True)
        with mock.patch("app.musique_ia.declarer") as dec:
            self.assertTrue(d._accord_voix(f), "la case cochée vaut déclaration, sans fenêtre")
        self.assertTrue(dec.call_args.kwargs.get("voix_accord"))
        d.close()


class TestAssistantMusique(unittest.TestCase):
    def test_page1_sans_video(self):
        from app.config import Parametres
        pa = Parametres()
        pa.update(bienvenue_vue=True, maj_auto=False, synchro=False)
        pa.enregistrer()
        from app.fenetre import Fenetre
        f = Fenetre()
        ed = f.nouveau_projet("16:9")
        d = ed.assistant_creation(musique=True)
        self.assertTrue(d.r_musique.isChecked())
        self.assertTrue(d.w_style_visuel.isHidden(), "pas de style visuel pour une musique")
        self.assertTrue(d.c_realisateur.isHidden())
        self.assertFalse(d.l_musique.isHidden(), "l'aide dit où sont le morceau et la voix")
        self.assertIn("Les paroles", d.fil.text())
        self.assertNotIn("Les plans", d.fil.text())
        d.r_scene.setChecked(True)
        self.assertFalse(d.w_style_visuel.isHidden())
        self.assertIn("Les plans", d.fil.text())
        d.close()
        ed.projet.modifie = False


class TestEcoute(unittest.TestCase):
    def test_copie_locale(self):
        """1.4.69 : YouTube refuse la lecture directe ; on écoute une copie locale du son (une seule fois par titre)."""
        from app import videos_en_ligne as VL
        f = os.path.join(tempfile.mkdtemp(), "son.m4a")
        open(f, "wb").close()
        VL._COPIES.clear()
        with mock.patch.object(VL, "telecharger", return_value=f) as t:
            self.assertEqual(VL.copie_lecture("https://music.youtube.com/watch?v=x", video=False), f)
            self.assertEqual(VL.copie_lecture("https://music.youtube.com/watch?v=x", video=False), f)
        self.assertEqual(t.call_count, 1)
        self.assertTrue(t.call_args.kwargs["audio_seul"])


class TestVoixEtMenage(unittest.TestCase):
    def test_voix_reference_dans_la_ligne_voix(self):
        from app.dialogues_musique_ia import DialogueFabriqueMusique
        d = DialogueFabriqueMusique(None, {})
        d.reference = "/tmp/ma_voix.wav"
        d._maj()
        self.assertEqual(d.voix.currentData(), "__reference__", "la ligne Voix dit que la voix de référence est prise")
        self.assertFalse(d.instrumental.isChecked(), "une voix de référence demande des paroles")
        self.assertFalse(d.voix.isEnabled())
        d.reference = None
        d._maj()
        self.assertEqual(d.voix.findData("__reference__"), -1)
        d.close()

    def test_menage(self):
        from app import videos_en_ligne as VL
        d = tempfile.mkdtemp()
        with mock.patch.object(VL, "dossier_ecoute", return_value=d):
            import time
            for k in range(6):
                f = os.path.join(d, f"{k}.m4a")
                open(f, "wb").close()
                os.utime(f, (time.time() + k, time.time() + k))
            VL.vider_ecoute(garder=4)
            self.assertEqual(sorted(os.listdir(d)), ["2.m4a", "3.m4a", "4.m4a", "5.m4a"])
            VL.vider_ecoute()
            self.assertEqual(os.listdir(d), [])


if __name__ == "__main__":
    unittest.main()
