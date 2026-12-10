from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from urllib.parse import parse_qs, urlsplit

ROUTES = (
    '/healthz', '/routes', '/weather-windows', '/compare', '/advisory', '/patrol-agenda',
)


def query(app, raw):
    url = urlsplit(raw)
    fields = parse_qs(url.query)
    values = {name: value[0] for name, value in fields.items()}
    try:
        if url.path in ('/healthz', '/routes'):
            return 200, {'ok': True} if url.path == '/healthz' else {'routes': list(ROUTES)}
        if url.path == '/weather-windows':
            return 200, app.windows(values.get('line'))
        if url.path == '/compare':
            return 200, app.score(values['line'], values['reference'], values['observed'], int(values.get('minimum', 2)))
        if url.path == '/advisory':
            return 200, app.active(values['line'])
        if url.path == '/patrol-agenda':
            return 200, app.agenda(values['team'])
    except KeyError as error:
        return 400, {'error': 'missing required field', 'field': error.args[0]}
    except ValueError as error:
        return 422, {'error': str(error)}
    return 404, {'error': 'unknown endpoint'}


def serve(app, host, port):
    class ReadOnlyHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            status, result = query(app, self.path)
            output = json.dumps(result).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(output)))
            self.end_headers()
            self.wfile.write(output)

    with ThreadingHTTPServer((host, port), ReadOnlyHandler) as server:
        server.serve_forever()
