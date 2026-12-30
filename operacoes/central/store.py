"""Persistência e regras de negócio da central de suporte."""
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import re
import sqlite3
import time

SLA = {"P1": 2*3600, "P2": 8*3600, "P3": 24*3600}
CATEGORIES = ("Redes", "Acessos", "Software", "Hardware", "Outros")
STATES = ("Aberto", "Em atendimento", "Resolvido")


class Invalid(ValueError):
    pass


class Missing(LookupError):
    pass


class Conflict(ValueError):
    pass


def clean(value, field, limit=160):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
        raise Invalid(f"{field}: informe de 1 a {limit} caracteres.")
    return value.strip()


class Store:
    def __init__(self, path, clock=time.time):
        self.path = Path(path)
        self.clock = clock
        with self.connect() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS assets(
                code TEXT PRIMARY KEY, team TEXT NOT NULL, kind TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS tickets(
                id INTEGER PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL,
                priority TEXT NOT NULL CHECK(priority IN ('P1','P2','P3')),
                asset TEXT NOT NULL REFERENCES assets(code),
                requester TEXT NOT NULL, description TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'Aberto' CHECK(state IN ('Aberto','Em atendimento','Resolvido')),
                owner TEXT, opened INTEGER NOT NULL, deadline INTEGER NOT NULL, closed INTEGER,
                CHECK(closed IS NULL OR closed>=opened));
            CREATE TABLE IF NOT EXISTS events(
                id INTEGER PRIMARY KEY, ticket INTEGER NOT NULL REFERENCES tickets(id),
                at INTEGER NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, note TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS movements(
                id INTEGER PRIMARY KEY, asset TEXT NOT NULL REFERENCES assets(code),
                at INTEGER NOT NULL, previous TEXT NOT NULL, next TEXT NOT NULL, actor TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS by_state_due ON tickets(state,deadline);
            CREATE INDEX IF NOT EXISTS by_ticket ON events(ticket,id);
            """)

    @contextmanager
    def connect(self, write=False):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            if write:
                db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def now(self):
        return int(self.clock())

    def asset(self, data):
        code = clean(data.get("code"), "Patrimônio", 30).upper()
        if not re.fullmatch(r"[A-Z0-9-]+", code):
            raise Invalid("Patrimônio: use letras, números e hífens.")
        team = clean(data.get("team"), "Setor")
        kind = clean(data.get("kind"), "Tipo")
        with self.connect(True) as db:
            if db.execute("SELECT 1 FROM assets WHERE code=?", (code,)).fetchone():
                raise Conflict("Patrimônio já cadastrado.")
            db.execute("INSERT INTO assets VALUES (?,?,?)", (code, team, kind))
        return {"code": code, "team": team, "kind": kind}

    def assets(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute("""
                SELECT a.*, (SELECT count(*) FROM tickets t
                WHERE t.asset=a.code AND t.closed IS NULL) AS pending
                FROM assets a ORDER BY code""")]

    def move(self, code, data):
        team = clean(data.get("team"), "Novo setor")
        actor = clean(data.get("actor"), "Responsável")
        with self.connect(True) as db:
            row = db.execute("SELECT team FROM assets WHERE code=?", (code,)).fetchone()
            if not row:
                raise Missing("Patrimônio inexistente.")
            if row["team"] == team:
                raise Conflict("O equipamento já está neste setor.")
            db.execute("UPDATE assets SET team=? WHERE code=?", (team, code))
            db.execute("INSERT INTO movements(asset,at,previous,next,actor) VALUES(?,?,?,?,?)",
                       (code, self.now(), row["team"], team, actor))
        return {"code": code, "team": team}

    def movements(self):
        with self.connect() as db:
            return [dict(r) for r in db.execute("SELECT * FROM movements ORDER BY id DESC")]

    def create(self, data):
        title = clean(data.get("title"), "Título")
        description = clean(data.get("description"), "Descrição", 2000)
        asset = clean(data.get("asset"), "Patrimônio", 30).upper()
        requester = clean(data.get("requester"), "Solicitante")
        priority = data.get("priority")
        category = data.get("category")
        if not isinstance(priority, str) or priority not in SLA or category not in CATEGORIES:
            raise Invalid("Prioridade ou categoria inválida.")
        now = self.now()
        with self.connect(True) as db:
            if not db.execute("SELECT 1 FROM assets WHERE code=?", (asset,)).fetchone():
                raise Missing("Patrimônio inexistente.")
            cursor = db.execute("""INSERT INTO tickets(title,description,asset,requester,priority,
                category,opened,deadline) VALUES(?,?,?,?,?,?,?,?)""",
                (title, description, asset, requester, priority, category, now, now+SLA[priority]))
            ticket = cursor.lastrowid
            db.execute("INSERT INTO events(ticket,at,actor,action,note) VALUES(?,?,?,?,?)",
                       (ticket, now, requester, "Abertura", description))
        return self.detail(ticket)

    def detail(self, ticket):
        with self.connect() as db:
            row = db.execute("SELECT * FROM tickets WHERE id=?", (ticket,)).fetchone()
            if not row:
                raise Missing("Chamado inexistente.")
            return dict(row, events=[dict(r) for r in db.execute(
                "SELECT * FROM events WHERE ticket=? ORDER BY id", (ticket,))])

    def transition(self, ticket, data):
        action = data.get("action")
        if action not in ("assume", "note", "resolve"):
            raise Invalid("Ação inválida.")
        actor = clean(data.get("actor"), "Técnico")
        note = clean(data.get("note"), "Registro", 2000)
        with self.connect(True) as db:
            row = db.execute("SELECT * FROM tickets WHERE id=?", (ticket,)).fetchone()
            if not row:
                raise Missing("Chamado inexistente.")
            now = max(self.now(), row["opened"])
            if action == "assume" and row["state"] == "Aberto":
                db.execute("UPDATE tickets SET owner=?,state='Em atendimento' WHERE id=?", (actor, ticket))
            elif action == "resolve" and row["state"] == "Em atendimento" and row["owner"] == actor:
                db.execute("UPDATE tickets SET state='Resolvido',closed=? WHERE id=?", (now, ticket))
            elif action == "note" and row["state"] != "Resolvido":
                pass
            else:
                raise Conflict("Transição não permitida. Apenas o técnico responsável pode resolver um chamado assumido.")
            db.execute("INSERT INTO events(ticket,at,actor,action,note) VALUES(?,?,?,?,?)",
                       (ticket, now, actor, {"assume":"Assumido","note":"Nota","resolve":"Resolvido"}[action], note))
        return self.detail(ticket)

    def tickets(self, state="", priority="", search="", overdue=False):
        if state and state not in STATES:
            raise Invalid("Estado inválido.")
        if priority and priority not in SLA:
            raise Invalid("Prioridade inválida.")
        query = "SELECT *, (closed IS NULL AND deadline<?) AS overdue FROM tickets WHERE 1=1"
        params = [self.now()]
        if state:
            query += " AND state=?"
            params.append(state)
        if priority:
            query += " AND priority=?"
            params.append(priority)
        if search:
            query += " AND (instr(lower(title),lower(?))>0 OR instr(lower(asset),lower(?))>0)"
            params.extend([search, search])
        if overdue:
            query += " AND closed IS NULL AND deadline<?"
            params.append(self.now())
        query += " ORDER BY (closed IS NOT NULL),deadline,id"
        with self.connect() as db:
            return [dict(r) for r in db.execute(query, params)]

    def metrics(self):
        with self.connect() as db:
            row = db.execute("""
                SELECT count(*) total, count(closed) resolved,
                count(*)-count(closed) pending,
                coalesce(sum(closed IS NULL AND deadline<?),0) overdue,
                round(100.0*sum(closed<=deadline)/nullif(count(closed),0),1) sla,
                round(avg(closed-opened)/60.0,1) avg_minutes FROM tickets
                """, (self.now(),)).fetchone()
            return dict(row)

    def seed(self):
        # Executar explicitamente em uma base nova; não mistura com dados reais.
        with self.connect() as db:
            if db.execute("SELECT count(*) FROM assets").fetchone()[0]:
                raise Conflict("A base já tem equipamentos.")
        for data in (
            {"code":"AP-02", "team":"Recepção", "kind":"Access point"},
            {"code":"PC-03", "team":"Vendas", "kind":"Desktop"},
            {"code":"NB-01", "team":"Financeiro", "kind":"Notebook"}):
            self.asset(data)
        for asset, priority, category, title, age in (
            ("AP-02","P1","Redes","Wi-Fi indisponível no térreo",3),
            ("PC-03","P2","Software","ERP fecha ao emitir pedido",4),
            ("NB-01","P3","Hardware","Sem áudio em reuniões",1)):
            ticket = self.create(dict(asset=asset, priority=priority, category=category,
                title=title, requester="Usuário de demonstração", description="Incidente fictício para treinamento."))
            delta = age * 3600
            with self.connect(True) as db:
                db.execute("UPDATE tickets SET opened=opened-?, deadline=deadline-? WHERE id=?", (delta,delta,ticket["id"]))
                db.execute("UPDATE events SET at=at-? WHERE ticket=?", (delta,ticket["id"]))
