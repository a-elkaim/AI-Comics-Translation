"""Serve only Translation/viewer.html. Usage: serve_viewer.py [address] [port]    (default 127.0.0.1 8771: this computer only)
Give this computer's address on your home network, such as 192.168.1.20, to open the page from a phone."""
import os, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import TR


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split('?')[0] not in ('/', '/viewer.html'): return self.send_error(404)
        d = (TR / 'viewer.html').read_bytes(); self.send_response(200)
        for k, v in (('Content-Type', 'text/html; charset=utf-8'), ('Content-Length', str(len(d))), ('Cache-Control', 'no-cache')): self.send_header(k, v)
        self.end_headers(); self.wfile.write(d)


a = sys.argv[1] if len(sys.argv) > 1 else '127.0.0.1'; p = int(sys.argv[2]) if len(sys.argv) > 2 else 8771
print(f'http://{a}:{p}', flush=True); ThreadingHTTPServer((a, p), H).serve_forever()
