"""Analisa uma exportação do Turno em memória, sem dependências externas."""
import argparse
import csv
import json
import sqlite3
import sys
from contextlib import closing

HOUR = 3600000
LIMITS = {"P1": 2, "P2": 8, "P3": 24}
QUERY = """
SELECT priority, count(*), count(closed), count(*)-count(closed),
       round(100.0*sum(case when closed <= deadline then 1 else 0 end)
             /nullif(count(closed),0),1),
       round(avg(closed-opened)/60000.0,1)
FROM tickets GROUP BY priority ORDER BY priority
"""


def report(data):
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE tickets(id INTEGER PRIMARY KEY, priority TEXT, "
                   "opened INTEGER, closed INTEGER, deadline INTEGER)")
        for ticket in data["tickets"]:
            opened = ticket["opened"]
            closed = ticket.get("closed")
            priority = ticket["priority"]
            if ticket["asset"] not in data["assets"]:
                raise ValueError("Patrimônio desconhecido")
            if closed is not None and closed < opened:
                raise ValueError("Resolução anterior à abertura")
            deadline = opened + LIMITS[priority] * HOUR
            db.execute("INSERT INTO tickets VALUES(?,?,?,?,?)",
                       (ticket["id"], priority, opened, closed, deadline))
        return db.execute(QUERY).fetchall()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arquivo")
    args = parser.parse_args()
    try:
        with open(args.arquivo, encoding="utf-8") as source:
            rows = report(json.load(source))
    except (OSError, KeyError, TypeError, ValueError, sqlite3.Error) as error:
        parser.error(f"Exportação inválida ou inacessível ({error})")
    writer = csv.writer(sys.stdout, delimiter=";")
    writer.writerow(["prioridade", "total", "resolvidos", "pendentes",
                     "sla_percentual", "media_minutos"])
    writer.writerows(rows)
