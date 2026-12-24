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


def test_tells_which_phone_is_offline_and_stale_address():
    st = {"BackendState": "Running", "Self": {"HostName": "pc", "DNSName": "nouveau.tail1.ts.net.", "Online": True, "UserID": 1},
          "Peer": {"a": {"HostName": "localhost", "DNSName": "iphone.tail1.ts.net.", "OS": "iOS", "Online": False, "UserID": 1, "LastSeen": "2026-12-20T10:00:00Z"},
                   "b": {"HostName": "autre", "OS": "android", "Online": True, "UserID": 2},
                   "c": {"HostName": "serveur", "OS": "linux", "Online": True, "UserID": 1}}}
    serve = lambda h: json.dumps({"Web": {f"{h}.tail1.ts.net:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:8765"}}}}})  # noqa: E731
    r = parse_status(json.dumps(st), serve("ancien"))
    assert r["ancienne_adresse"] and r["telephones"] == [{"nom": "iphone", "en_ligne": False, "vu": "2026-12-20T10:00:00Z"}]
    assert not parse_status(json.dumps(st), serve("nouveau"))["ancienne_adresse"]
