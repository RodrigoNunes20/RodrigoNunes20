import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from checkup import collect,disk_check,main,network_checks,validate_host


class CheckupTests(unittest.TestCase):
    def test_threshold_and_disk_error(self):
        with patch("shutil.disk_usage",return_value=(100,90,10)):
            self.assertEqual(disk_check(".",15).status,"ALERTA")
            self.assertEqual(disk_check(".",10).status,"OK")
        with patch("shutil.disk_usage",side_effect=OSError):
            self.assertEqual(disk_check(".",15).status,"ERRO")

    def test_network_local_success(self):
        with socket.socket() as listener:
            listener.bind(("127.0.0.1",0))
            listener.listen(1)
            checks=network_checks("127.0.0.1",listener.getsockname()[1],1)
            self.assertEqual([c.status for c in checks],["OK","OK"])

    def test_dns_failure(self):
        with patch("socket.getaddrinfo",side_effect=socket.gaierror(-2,"not found")):
            checks=network_checks("test.invalid",443,1)
        self.assertEqual([c.status for c in checks],["ALERTA","IGNORADO"])

    def test_refused_connection(self):
        with patch("socket.socket") as factory:
            factory.return_value.__enter__.return_value.connect.side_effect=ConnectionRefusedError
            checks=network_checks("127.0.0.1",443,1)
        self.assertEqual(checks[1].status,"ALERTA")

    def test_invalid_host(self):
        for host in ["https://example.com","host;cmd","foo..bar","-host"]:
            with self.assertRaises(ValueError):
                validate_host(host)
        self.assertEqual(validate_host("::1"),"::1")

    def test_json_no_network_without_explicit_host(self):
        with patch("socket.getaddrinfo") as dns, tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/"report.json"
            self.assertEqual(main(["--threshold","0","--format","json","-o",str(target)]),0)
            first=target.read_bytes()
            report=json.loads(first)
            self.assertEqual(len(report["checks"]),1)
            self.assertEqual(main(["-o",str(target)]),2)
            self.assertEqual(target.read_bytes(),first)
            dns.assert_not_called()


if __name__=="__main__":
    unittest.main()
