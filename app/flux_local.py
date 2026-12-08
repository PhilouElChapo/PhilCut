"""1.4.71 (Philippe, 09/12 00h14 : « tu fais à la méthode SmartTube, cela évitera du téléchargement… streamer sans consommer de
data ») : lecture en continu d'une vidéo ou d'un son en ligne, sans le télécharger.

yt-dlp donne l'adresse du flux et les en-têtes qu'il faut présenter au serveur (ceux du client qu'il a choisi). Le lecteur de
PhilCut ne sait pas envoyer ces en-têtes : un petit relais, sur ce poste seulement (127.0.0.1), les ajoute. Il ne transmet que
les morceaux demandés par le lecteur (« Range ») : on ne reçoit que ce qu'on écoute, et rien n'est écrit sur le disque."""
import http.server
import socketserver
import threading
import urllib.request

_SERVEUR = None
_FLUX = {}                  # clef -> (adresse, en-têtes)
_VERROU = threading.Lock()
MORCEAU = 4 * 1024 * 1024   # une demande au serveur ne dépasse pas 4 Mo (YouTube freine les grosses demandes)


class _Relais(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *_a):
        pass

    def _demande(self, adresse, entetes, a, b, methode="GET"):
        return urllib.request.urlopen(urllib.request.Request(adresse, headers=dict(entetes, Range=f"bytes={a}-{b}"), method=methode),
                                      timeout=30)

    def _repondre(self, tete_seule=False):
        """Le lecteur demande une plage (souvent « tout depuis tel octet ») ; le relais la sert d'un seul tenant, en la
        demandant au serveur par morceaux de 4 Mo au fil de la lecture (rien n'est demandé d'avance au-delà)."""
        cle = self.path.strip("/").split("/")[-1].split("?")[0]
        with _VERROU:
            flux = _FLUX.get(cle)
        if not flux:
            self.send_error(404)
            return
        adresse, entetes = flux
        plage = (self.headers.get("Range") or "bytes=0-").replace("bytes=", "")
        try:
            a, _sep, b = plage.partition("-")
            debut = int(a or 0)
            fin_voulue = int(b) if b.strip() else None
        except ValueError:
            debut, fin_voulue = 0, None
        try:
            r = self._demande(adresse, entetes, debut, debut + MORCEAU - 1)
        except urllib.error.HTTPError as e:
            self.send_response(416 if e.code == 416 else 502)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        except Exception:      # noqa: BLE001
            self.send_response(502)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        cr = r.headers.get("Content-Range") or ""
        try:
            total = int(cr.rsplit("/", 1)[1])
        except (IndexError, ValueError):
            total = debut + int(r.headers.get("Content-Length") or 0)
        fin = min(total - 1, fin_voulue if fin_voulue is not None else total - 1)
        self.send_response(206)
        self.send_header("Content-Type", r.headers.get("Content-Type") or "application/octet-stream")
        self.send_header("Content-Length", str(max(0, fin - debut + 1)))
        self.send_header("Content-Range", f"bytes {debut}-{fin}/{total}")
        self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        if tete_seule:
            r.close()
            return
        pos = debut
        try:
            while pos <= fin:
                while pos <= fin:
                    bloc = r.read(min(65536, fin - pos + 1))
                    if not bloc:
                        break
                    self.wfile.write(bloc)
                    pos += len(bloc)
                r.close()
                if pos <= fin:
                    r = self._demande(adresse, entetes, pos, min(fin, pos + MORCEAU - 1))
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass                                       # le lecteur a cherché ailleurs : demande abandonnée
        except Exception:      # noqa: BLE001
            pass
        finally:
            try:
                r.close()
            except Exception:      # noqa: BLE001
                pass

    def do_GET(self):
        self._repondre()

    def do_HEAD(self):
        self._repondre(tete_seule=True)


class _Serveur(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _serveur():
    global _SERVEUR
    if _SERVEUR is None:
        _SERVEUR = _Serveur(("127.0.0.1", 0), _Relais)
        threading.Thread(target=_SERVEUR.serve_forever, daemon=True).start()
    return _SERVEUR


def ouvrir(adresse, entetes=None):
    """L'adresse locale (http://127.0.0.1:port/…) que le lecteur lit ; le relais y ajoute les en-têtes du flux."""
    import hashlib
    cle = hashlib.sha1(adresse.encode("utf-8")).hexdigest()[:16]
    with _VERROU:
        _FLUX[cle] = (adresse, dict(entetes or {}))
    s = _serveur()
    return f"http://127.0.0.1:{s.server_address[1]}/flux/{cle}"


def fermer():
    global _SERVEUR
    with _VERROU:
        _FLUX.clear()
    if _SERVEUR is not None:
        _SERVEUR.shutdown()
        _SERVEUR.server_close()
        _SERVEUR = None
