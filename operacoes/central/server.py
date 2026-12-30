"""API REST e interface web local. Sem dependências de terceiros."""
import argparse
import csv
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit
from .store import Store, Invalid, Missing, Conflict

ROOT = Path(__file__).parent
MAX_BODY = 16384


def safe_csv(value):
    # Evita interpretação de fórmulas em planilhas.
    return "'" + value if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@", "\t", "\r", "\n")) else value


class Handler(BaseHTTPRequestHandler):
    def send(self, body, status=200, content_type="application/json; charset=utf-8", attachment=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
        if attachment:
            self.send_header("Content-Disposition", 'attachment; filename="chamados.csv"')
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        if self.headers.get_content_type() != "application/json":
            raise Invalid("Envie application/json.")
        if self.headers.get("Origin") not in (None, "http://" + self.headers.get("Host", "")):
            raise Invalid("Origem inválida.")
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_BODY:
                raise Invalid("Corpo vazio ou maior que 16 KB.")
            data = json.loads(self.rfile.read(length))
        except (ValueError, UnicodeError) as exc:
            raise Invalid("JSON inválido ou maior que 16 KB.") from exc
        if not isinstance(data, dict):
            raise Invalid("Envie um objeto JSON.")
        return data

    def run(self, method):
        db = self.server.store
        # Servidor local: recusa hosts externos e acessos por DNS rebinding.
        if self.headers.get("Host", "").split(":")[0] not in ("localhost", "127.0.0.1"):
            return self.send({"erro":"Host inválido."}, 403)
        parts = urlsplit(self.path)
        path = parts.path
        query = {key: val[0] for key, val in parse_qs(parts.query).items()}
        bits = path.strip("/").split("/")
        try:
            if method == "GET":
                if path in ("/", "/app.js", "/style.css"):
                    filename, mime = {"/":("app.html","text/html"),"/app.js":("app.js","text/javascript"),"/style.css":("style.css","text/css")}[path]
                    return self.send((ROOT / filename).read_bytes(), content_type=mime+"; charset=utf-8")
                if path == "/api/tickets":
                    return self.send(db.tickets(query.get("state",""),query.get("priority",""),query.get("q",""),query.get("overdue")=="1"))
                if path == "/api/assets":
                    return self.send(db.assets())
                if path == "/api/movements":
                    return self.send(db.movements())
                if path == "/api/metrics":
                    return self.send(db.metrics())
                if path == "/api/tickets.csv":
                    out = io.StringIO()
                    fields = ["id","title","category","priority","asset","requester","state","owner","opened","deadline","closed"]
                    writer = csv.DictWriter(out, fieldnames=fields)
                    writer.writeheader()
                    for row in db.tickets():
                        writer.writerow({k:safe_csv(row[k]) for k in fields})
                    return self.send(out.getvalue().encode("utf-8-sig"), content_type="text/csv; charset=utf-8", attachment=True)
                if len(bits)==3 and bits[:2]==["api","tickets"] and bits[2].isdigit():
                    return self.send(db.detail(int(bits[2])))
            elif method == "POST":
                data = self.body()
                if path == "/api/tickets":
                    return self.send(db.create(data), 201)
                if path == "/api/assets":
                    return self.send(db.asset(data), 201)
                if len(bits)==4 and bits[:2]==["api","tickets"] and bits[2].isdigit() and bits[3]=="events":
                    return self.send(db.transition(int(bits[2]), data))
                if len(bits)==4 and bits[:2]==["api","assets"] and bits[3]=="move":
                    return self.send(db.move(unquote(bits[2]),data))
            return self.send({"erro":"Rota inexistente."}, 404)
        except Missing as exc:
            return self.send({"erro":str(exc)}, 404)
        except Conflict as exc:
            return self.send({"erro":str(exc)}, 409)
        except Invalid as exc:
            return self.send({"erro":str(exc)}, 400)

    def do_GET(self):
        self.run("GET")

    def do_POST(self):
        self.run("POST")


def make_server(store, port=8080):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.store = store
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="turno.sqlite3")
    parser.add_argument("--port", default=8080, type=int)
    parser.add_argument("--demo", action="store_true", help="Insere exemplos uma vez em banco vazio")
    args = parser.parse_args()
    store = Store(args.db)
    if args.demo:
        try:
            store.seed()
        except Conflict as exc:
            parser.error(str(exc))
    with make_server(store, args.port) as server:
        print(f"Central disponível em http://127.0.0.1:{server.server_port}")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
