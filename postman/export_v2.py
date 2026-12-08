#!/usr/bin/env python
"""Export the local v3 Postman collection to importable v2.1 JSON.

The Postman app imports v2.1 JSON (or OpenAPI), not the git-native v3 folder
tree that `postman init` creates. Run after editing the YAML:

    python postman/export_v2.py

Writes postman/dist/*.postman_collection.json and *.postman_environment.json.
"""
import json
import pathlib
import re
import sys

import yaml

ROOT = pathlib.Path(__file__).parent
COLL_DIR = ROOT / "collections"
ENV_DIR = ROOT / "environments"
OUT = ROOT / "dist"


def load_yaml(path):
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def headers_to_v2(h):
    """v3 allows a map; v2.1 wants an array of {key, value}."""
    if not h:
        return []
    if isinstance(h, dict):
        return [{"key": k, "value": str(v)} for k, v in h.items()]
    return [{"key": x["key"], "value": str(x.get("value", ""))} for x in h]


def body_to_v2(body):
    if not body:
        return None
    kind = body.get("type")
    content = body.get("content")
    if kind in ("json", "text", "xml", "html", "javascript"):
        return {"mode": "raw", "raw": content or "",
                "options": {"raw": {"language": "json" if kind == "json" else "text"}}}
    if kind == "urlencoded":
        pairs = content or []
        if isinstance(pairs, dict):
            pairs = [{"key": k, "value": v} for k, v in pairs.items()]
        return {"mode": "urlencoded", "urlencoded": [
            {"key": p["key"], "value": str(p.get("value", "")), "type": "text"}
            for p in pairs]}
    if kind == "formdata":
        return {"mode": "formdata", "formdata": [
            {"key": p["key"], "type": p.get("type", "text"),
             **({"src": p["src"]} if p.get("type") == "file" else {"value": str(p.get("value", ""))})}
            for p in content or []]}
    if kind == "file":
        return {"mode": "file", "file": {"src": content}}
    return {"mode": "raw", "raw": ""}


def scripts_to_events(scripts):
    events = []
    for s in scripts or []:
        listen = "prerequest" if s["type"] in ("beforeRequest", "http:beforeRequest") else "test"
        events.append({"listen": listen, "script": {
            "type": "text/javascript",
            "exec": (s.get("code") or "").splitlines()}})
    return events


def url_to_v2(raw):
    """Split a v3 url string into v2.1 {raw, host, path, query}."""
    raw = str(raw)
    base, _, query = raw.partition("?")
    m = re.match(r"^(\{\{[^}]+\}\}|https?://[^/]+)(/.*)?$", base)
    if not m:
        return {"raw": raw}
    head, path = m.group(1), (m.group(2) or "")
    if head.startswith("{{"):
        host, protocol = [head], None
    else:
        host, protocol = [head.split("://", 1)[1]], head.split("://", 1)[0]
    url = {"raw": raw, "host": host, "path": [p for p in path.split("/") if p]}
    if protocol:
        url["protocol"] = protocol
    if query:
        url["query"] = []
        for part in query.split("&"):
            k, _, v = part.partition("=")
            url["query"].append({"key": k, "value": v})
    return url


def request_to_v2(path):
    d = load_yaml(path)
    name = d.get("name") or path.name.removesuffix(".request.yaml")
    req = {"method": d.get("method", "GET"), "header": headers_to_v2(d.get("headers")),
           "url": url_to_v2(d.get("url", ""))}
    body = body_to_v2(d.get("body"))
    if body:
        req["body"] = body
    if d.get("description"):
        req["description"] = d["description"]
    item = {"name": name, "request": req}
    settings = d.get("settings") or {}
    # v2.1 carries redirect/SSL behaviour in protocolProfileBehavior, not settings.
    behaviour = {}
    if settings.get("followRedirects") is False:
        behaviour["followRedirects"] = False
    if behaviour:
        item["protocolProfileBehavior"] = behaviour
    events = scripts_to_events(d.get("scripts"))
    if events:
        item["event"] = events
    return item, d.get("order", 0)


def folder_to_v2(path):
    """Directory -> v2.1 folder item. `.resources/` holds metadata only."""
    definition = {}
    def_file = path / ".resources" / "definition.yaml"
    if def_file.is_file():
        definition = load_yaml(def_file)
    items = []
    for child in path.iterdir():
        if child.is_dir() and child.name != ".resources":
            items.append(folder_to_v2(child))
        elif child.is_file() and child.name.endswith(".request.yaml"):
            items.append(request_to_v2(child))
    items.sort(key=lambda x: x[1])
    folder = {"name": definition.get("name") or path.name,
              "item": [i[0] for i in items]}
    if definition.get("description"):
        folder["description"] = definition["description"]
    return folder, definition.get("order", 0)


def collection_to_v2(coll_dir):
    definition = load_yaml(coll_dir / ".resources" / "definition.yaml")
    items = []
    for child in coll_dir.iterdir():
        if child.is_dir() and child.name != ".resources":
            items.append(folder_to_v2(child))
        elif child.is_file() and child.name.endswith(".request.yaml"):
            items.append(request_to_v2(child))
    items.sort(key=lambda x: x[1])
    coll = {
        "info": {
            "name": definition.get("name") or coll_dir.name,
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "item": [i[0] for i in items],
    }
    if definition.get("description"):
        coll["info"]["description"] = definition["description"]
    variables = definition.get("variables") or []
    if variables:
        coll["variable"] = [{"key": v["key"], "value": v.get("value", ""),
                             **({"description": v["description"]} if v.get("description") else {})}
                            for v in variables]
    return coll


def environment_to_v2(path):
    d = load_yaml(path)
    return {"name": d.get("name") or path.name.removesuffix(".environment.yaml"),
            "values": [{"key": v["key"], "value": v.get("value", ""),
                        "enabled": v.get("enabled", True),
                        **({"type": v["type"]} if v.get("type") else {})}
                       for v in d.get("values") or []],
            "_postman_variable_scope": "environment"}


def main():
    if not COLL_DIR.is_dir():
        sys.exit("postman/collections/ tidak ada")
    OUT.mkdir(exist_ok=True)
    written = []
    for coll_dir in sorted(p for p in COLL_DIR.iterdir() if p.is_dir()):
        coll = collection_to_v2(coll_dir)
        dest = OUT / f"{coll['info']['name']}.postman_collection.json"
        dest.write_text(json.dumps(coll, indent=2, ensure_ascii=False), encoding="utf-8")
        written.append(dest)
    if ENV_DIR.is_dir():
        for env_file in sorted(ENV_DIR.glob("*.environment.yaml")):
            env = environment_to_v2(env_file)
            dest = OUT / f"{env['name']}.postman_environment.json"
            dest.write_text(json.dumps(env, indent=2, ensure_ascii=False), encoding="utf-8")
            written.append(dest)
    for w in written:
        print(w)
    print(f"\n{len(written)} file siap diimpor ke Postman.")


if __name__ == "__main__":
    main()
