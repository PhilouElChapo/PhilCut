"""1.4.113 (Philippe, 13/12 01h19 : « lecture en continu refusée » sur YouTube Music) : le relais local passe la plage dans
l'adresse (« &range= ») pour les serveurs de YouTube ; second recours, yt-dlp envoie lui-même le son au lecteur."""
import http.server, os, sys, threading, unittest, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commun
app = commun.application()
from app import flux_local as FL

DONNEES = bytes(range(256)) * 4096          # 1 Mo


class FauxYoutube(http.server.BaseHTTPRequestHandler):
    """Refuse l'en-tête Range (403) ; sert la plage donnée par « range=a-b » dans l'adresse, en 200 sans Content-Range."""
    def log_message(self, *a):
        pass

    def do_GET(self):
        q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        if self.headers.get("Range") or "range" not in q:
            self.send_response(403)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        a, b = (int(x) for x in q["range"][0].split("-"))
        bloc = DONNEES[a:b + 1]
        self.send_response(200)
        self.send_header("Content-Type", "audio/mp4")
        self.send_header("Content-Length", str(len(bloc)))
        self.end_headers()
        self.wfile.write(bloc)


class Relais(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FauxYoutube)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.srv.server_address[1]}/videoplayback?id=1&clen={len(DONNEES)}"

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def test_plage_dans_l_adresse(self):
        local = FL.ouvrir(self.url, {"User-Agent": "x"}, par_parametre=True)
        r = urllib.request.urlopen(urllib.request.Request(local, headers={"Range": "bytes=1000-"}), timeout=10)
        self.assertEqual(r.status, 206)
        self.assertEqual(r.headers["Content-Range"], f"bytes 1000-{len(DONNEES) - 1}/{len(DONNEES)}")
        self.assertEqual(r.read(), DONNEES[1000:])

    def test_googlevideo_par_defaut(self):
        FL.ouvrir("https://rr1---sn-x.googlevideo.com/videoplayback?clen=5", {})
        self.assertTrue(any(v[2] == "parametre" for v in FL._FLUX.values()))

    def test_par_processus(self):
        cmd = [sys.executable, "-c", "import sys; sys.stdout.buffer.write(b'ABC' * 1000)"]
        local = FL.ouvrir_processus(cmd)
        self.assertEqual(urllib.request.urlopen(local, timeout=10).read(), b"ABC" * 1000)


if __name__ == "__main__":
    unittest.main()
