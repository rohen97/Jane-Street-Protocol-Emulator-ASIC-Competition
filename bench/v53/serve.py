"""Serve only the lab and bounded numeric replay requests on loopback."""
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlsplit, parse_qs
import json
from lab import Lab, HERE

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url=urlsplit(self.path)
        if url.path=='/':
            body=(HERE/'index.html').read_bytes()
            mime='text/html'
        elif url.path=='/run':
            try:
                q=parse_qs(url.query)
                args=[int(q[key][0]) for key in ['half','gap','cut','word','phase']]
                if not all(lo<=v<=hi for v,(lo,hi) in zip(args,[(80,520),(5,1000),(1,15),(0,65535),(1,19)])):
                    raise ValueError()
            except (KeyError,ValueError):
                return self.send_error(400)
            body=json.dumps(self.server.lab.pair(*args)).encode()
            mime='application/json'
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(body)

if __name__=='__main__':
    with HTTPServer(('127.0.0.1',8053),Handler) as server:
        server.lab=Lab()
        print('Open http://127.0.0.1:8053',flush=True)
        server.serve_forever()
