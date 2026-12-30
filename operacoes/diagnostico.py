"""Coleta local mínima para anexar a um chamado de desempenho."""
import argparse
import json
import platform
import shutil


def check(path, threshold):
    disk = shutil.disk_usage(path)
    if not disk.total:
        raise ValueError("Volume sem capacidade informada")
    free = disk.free * 100 / disk.total
    return {"sistema": platform.system(), "versao": platform.release(),
            "livre_gib": round(disk.free / 2**30, 2),
            "livre_percentual": round(free, 2), "limite": threshold,
            "alerta": free < threshold}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pasta", nargs="?", default=".")
    parser.add_argument("--limite", type=int, default=15)
    args = parser.parse_args()
    if not 0 <= args.limite <= 100:
        parser.error("Limite fora de 0 a 100")
    try:
        result = check(args.pasta, args.limite)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2))
    raise SystemExit(int(result["alerta"]))
