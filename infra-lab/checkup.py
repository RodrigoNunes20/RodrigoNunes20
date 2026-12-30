"""Coleta evidências de suporte N1 sem alterar configurações do sistema."""
import argparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import ipaddress
import json
import platform
import re
import shutil
import socket
import sys
import time
from pathlib import Path


@dataclass
class Check:
    name: str
    status: str
    detail: str
    next_step: str
    elapsed_ms: int = 0


def disk_check(path, threshold):
    try:
        total, _, free = shutil.disk_usage(path)
        if total <= 0:
            raise OSError("capacidade indisponível")
    except OSError as exc:
        return Check("Disco", "ERRO", type(exc).__name__, "Valide se a unidade está acessível.")
    pct = free/total*100
    return Check("Disco", "ALERTA" if pct < threshold else "OK",
                 f"{free/2**30:.2f} GiB livres ({pct:.1f}%)",
                 "Verifique consumo no volume; não exclua arquivos sem autorização." if pct < threshold else "Espaço acima do limite informado.")


def validate_host(host):
    if not host or len(host)>253:
        raise ValueError("Host inválido.")
    try:
        ipaddress.ip_address(host)
        return host
    except ValueError:
        pass
    # Só nomes/IPs, sem URLs ou comandos.
    labels = host.rstrip(".").split(".")
    if not all(re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", p) for p in labels):
        raise ValueError("Informe um nome DNS ou IP válido, sem URL.")
    return host


def network_checks(host, port, timeout):
    start = time.monotonic()
    elapsed = lambda: round((time.monotonic()-start)*1000)
    try:
        addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        return [
            Check("DNS", "ALERTA", f"Falha de resolução ({exc.errno})",
                  "Confira o nome, os servidores DNS e o alcance da falha.",elapsed()),
            Check("TCP", "IGNORADO", "Nenhum endereço resolvido", "Resolva a etapa de DNS antes de testar a porta.")]
    if not addresses:
        return [Check("DNS","ALERTA","Nenhum endereço retornado","Verifique o resolvedor."),
                Check("TCP","IGNORADO","Sem endereço","Investigue DNS.")]
    dns = Check("DNS", "OK", f"{len({a[4][0] for a in addresses})} endereço(s) resolvido(s)",
                "Resolução concluída; verifique a conectividade da aplicação.",elapsed())
    start = time.monotonic()
    deadline = start + timeout
    last = "tempo limite"
    # Usa os endereços já resolvidos, dentro do mesmo orçamento de tempo.
    for family, socktype, proto, _, sockaddr in addresses:
        remaining = deadline-time.monotonic()
        if remaining <= 0:
            break
        try:
            with socket.socket(family,socktype,proto) as conn:
                conn.settimeout(remaining)
                conn.connect(sockaddr)
            return [dns,Check("TCP","OK",f"Conexão aberta na porta {port}",
                "Conectividade TCP confirmada; isso não comprova a saúde da aplicação.",elapsed())]
        except OSError as exc:
            last = type(exc).__name__
    return [dns,Check("TCP","ALERTA",f"Falha na porta {port} ({last})",
        "Confira serviço, porta, rota e firewall com a equipe responsável.",elapsed())]


def collect(path, threshold, host=None, port=443, timeout=3.0):
    checks = [disk_check(path, threshold)]
    if host:
        checks.extend(network_checks(validate_host(host), port, timeout))
    return {"created_utc":datetime.now(timezone.utc).isoformat(),
            "os":platform.system(),"release":platform.release(),
            "checks":[asdict(check) for check in checks],
            "target":host, "port":port if host else None,
            "disk_threshold_pct":threshold}


def markdown(report):
    # O texto de status/detalhes é gerado pela ferramenta, e o host é validado.
    lines = ["# Evidências de suporte N1", "", f"Coleta UTC: {report['created_utc']}",
             f"Sistema: {report['os']} {report['release']}"]
    if report["target"]:
        lines.append(f"Destino autorizado: {report['target']}:{report['port']}")
    for check in report["checks"]:
        lines += ["",f"## {check['name']} — {check['status']}",check["detail"],
                  f"Próximo passo: {check['next_step']}"]
    return "\n".join(lines)+"\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--disk",default=".",help="Pasta ou unidade a verificar")
    parser.add_argument("--threshold",type=float,default=15,help="Percentual mínimo livre")
    parser.add_argument("--host",help="Opcional: destino conhecido e autorizado")
    parser.add_argument("--port",type=int,default=443)
    parser.add_argument("--timeout",type=float,default=3,help="Orçamento TCP em segundos após DNS")
    parser.add_argument("--format",choices=("json","md"),default="md")
    parser.add_argument("-o","--output",type=Path,help="Grava novo arquivo, sem sobrescrever")
    args = parser.parse_args(argv)
    if not 0 <= args.threshold <= 100 or not 0.1 <= args.timeout <= 30 or not 1 <= args.port <= 65535:
        parser.error("Limites, porta ou timeout inválidos.")
    try:
        report = collect(args.disk,args.threshold,args.host,args.port,args.timeout)
        output = json.dumps(report,ensure_ascii=False,indent=2)+"\n" if args.format=="json" else markdown(report)
        if args.output:
            with args.output.open("x",encoding="utf-8") as stream:
                stream.write(output)
        else:
            print(output,end="")
    except (OSError,ValueError) as exc:
        print(f"Erro de entrada/saída: {exc}",file=sys.stderr)
        return 2
    statuses = {check["status"] for check in report["checks"]}
    return 2 if "ERRO" in statuses else 1 if "ALERTA" in statuses else 0


if __name__ == "__main__":
    raise SystemExit(main())
