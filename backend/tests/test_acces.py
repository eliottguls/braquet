import json

from app.acces import parse_status

STATUS = json.dumps({"BackendState": "Running",
                     "Self": {"HostName": "pc-maison", "DNSName": "pc-maison.tail1234.ts.net.", "Online": True}})


def test_serve_on_https_port():
    serve = json.dumps({"TCP": {"443": {"HTTPS": True}},
                        "Web": {"pc-maison.tail1234.ts.net:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:8765"}}}}})
    r = parse_status(STATUS, serve)
    assert r["connecte"] and r["partage_actif"]
    assert r["machine"] == "pc-maison"
    assert r["adresse"] == "https://pc-maison.tail1234.ts.net/"


def test_serve_on_other_port_or_other_app():
    serve = json.dumps({"Web": {"pc-maison.tail1234.ts.net:8443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:8765"}}},
                                "pc-maison.tail1234.ts.net:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:3000"}}}}})
    assert parse_status(STATUS, serve)["adresse"] == "https://pc-maison.tail1234.ts.net:8443/"


def test_not_shared_or_logged_out():
    r = parse_status(STATUS, "{}")
    assert r["connecte"] and not r["partage_actif"] and r["adresse"] is None
    r = parse_status(json.dumps({"BackendState": "NeedsLogin", "Self": {}}), None)
    assert not r["connecte"] and r["machine"] is None
