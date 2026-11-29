"""1.4.15 (Philippe, 29/11) : copier, couper, coller des plans dans la timeline, aussi d'un projet ouvert à l'autre ;
plusieurs plans sélectionnés se déplacent ensemble."""
import os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from PySide6.QtCore import QEvent, Qt, QPointF
from PySide6.QtWidgets import QGraphicsSceneMouseEvent
from app import taches
from app.projet import Projet
from app.timeline import Timeline, MARGE_G


class T:
    arret = False

    @staticmethod
    def avancer(fr, t=""):
        pass


def _projet(d):
    v = commun.video_test(d, "a.mp4", duree=3)
    p = Projet()
    m = p.ajouter_media(v, taches.importer_media(T, v, {}, avec_proxy=False)["fiche"])
    a = p.ajouter_clip(m["id"])
    b = p.ajouter_clip(m["id"])
    a["effets"] = [{"type": "noir_blanc"}]
    return p, a, b


class TestCopierColler(unittest.TestCase):
    def test_vers_un_autre_projet(self):
        d = tempfile.mkdtemp()
        p1, a, b = _projet(d)
        tl1 = Timeline(p1)
        tl1.reconstruire()
        tl1.items_clips[a["id"]].setSelected(True)
        tl1.items_clips[b["id"]].setSelected(True)
        self.assertEqual(tl1.copier_selection(), 2)
        p2 = Projet()
        tl2 = Timeline(p2)
        tl2.reconstruire()
        tl2.aller_a(0.0)
        ids = tl2.coller()
        self.assertEqual(len(ids), 2)
        self.assertEqual(len(p2.medias), 1)                       # le média vient avec
        c = sorted(p2.clips, key=lambda c: c["debut"])
        self.assertAlmostEqual(c[1]["debut"] - c[0]["debut"], b["debut"] - a["debut"], places=2)
        self.assertEqual(c[0]["effets"], [{"type": "noir_blanc"}])
        self.assertNotIn(c[0]["id"], (a["id"], b["id"]))

    def test_couper_et_coller_dans_le_meme(self):
        p, a, b = _projet(tempfile.mkdtemp())
        tl = Timeline(p)
        tl.reconstruire()
        tl.selectionner(a["id"])
        tl.copier_selection(couper=True)
        self.assertEqual(len(p.clips), 1)
        tl.coller(10.0)
        self.assertEqual(len(p.clips), 2)

    def test_deplacer_plusieurs(self):
        p, a, b = _projet(tempfile.mkdtemp())
        p.ajouter_piste("video")
        c = p.ajouter_clip(p.medias[0]["id"], "video2", 1.0)
        tl = Timeline(p)
        tl.reconstruire()
        ia, ic = tl.items_clips[a["id"]], tl.items_clips[c["id"]]
        ia.setSelected(True)
        ic.setSelected(True)
        ia.mode = "deplacer"
        ia.setPos(MARGE_G + 2.0 * tl.pps, ia.pos().y())
        ev = QGraphicsSceneMouseEvent(QEvent.GraphicsSceneMouseRelease)
        ev.setButton(Qt.LeftButton)
        ia.mouseReleaseEvent(ev)
        self.assertAlmostEqual(p.clip(c["id"])["debut"], 3.0, places=2)    # 1,0 + 2,0 : même écart


if __name__ == "__main__":
    unittest.main()
