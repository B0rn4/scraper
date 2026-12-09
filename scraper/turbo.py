"""Podaci stranice React Routera ("single fetch", turbo-stream) – index.hr/oglasi od 9. 12. 2026.

Stranica podatke šalje u <script>: window.__reactRouterContext.streamController.enqueue("…").
Tekst je JSON niz vrijednosti: objekt {"_<i>": <j>} znači ključ = vrijednost[i], a vrijednost =
vrijednost[j]; niz [i, j, …] su elementi na tim mjestima; negativan broj je posebna vrijednost
(-5 null, -7 undefined). Korijen je vrijednost[0]. Odgođeni dijelovi (obećanja, retci
"P<n>:…") ovdje se ne čitaju: popis oglasa i oglas stižu odmah."""

import json
import re

_ENQUEUE = re.compile(r'streamController\.enqueue\(("(?:[^"\\]|\\.)*")\)')
_SPECIAL = {-1: None, -2: float("nan"), -3: float("-inf"), -4: -0.0, -5: None, -6: float("inf"), -7: None}


def payload(html: str) -> str:
    """Tekst turbo-streama iz stranice (svi dijelovi enqueue, redom)."""
    return "".join(json.loads(chunk) for chunk in _ENQUEUE.findall(html or ""))


def decode(text: str):
    """Prvi redak turbo-streama kao Python vrijednost (dict, list, str, broj, None)."""
    first = next((line for line in (text or "").split("\n") if line.strip()), "")
    if not first:
        raise ValueError("turbo-stream: na stranici nema podataka")
    values = json.loads(first)
    if not isinstance(values, list) or not values:
        raise ValueError("turbo-stream: neočekivan oblik podataka")
    memo: dict[int, object] = {}

    def value(i):
        if isinstance(i, int) and i < 0:
            return _SPECIAL.get(i)
        if i in memo:
            return memo[i]
        item = values[i]
        if isinstance(item, dict):
            out = memo[i] = {}
            for key, j in item.items():
                name = values[int(key[1:])] if key.startswith("_") and key[1:].isdigit() else key
                if not isinstance(name, str):
                    raise ValueError("turbo-stream: neočekivan ključ (promjena oblika podataka?)")
                out[name] = value(j)
            return out
        if isinstance(item, list):
            if item and isinstance(item[0], str):      # posebne vrste: ["D", ms] datum, ["P", n] obećanje…
                return item[1] if item[0] == "D" and len(item) > 1 else None
            out = memo[i] = []
            out.extend(value(j) for j in item)
            return out
        return item

    return value(0)


def loader_data(html: str) -> dict:
    """Podaci ruta stranice: {"root": …, "routes/…": …}."""
    root = decode(payload(html))
    if not isinstance(root, dict) or not isinstance(root.get("loaderData"), dict):
        raise ValueError("turbo-stream: u podacima stranice nema loaderData")
    return root["loaderData"]


def encode(value) -> str:
    """Obrnuto od decode (za testove): Python vrijednost kao prvi redak turbo-streama."""
    values: list = []

    def add(v) -> int:
        if v is None:
            return -5
        index = len(values)
        values.append(None)
        if isinstance(v, dict):
            values[index] = {f"_{add(str(k))}": add(x) for k, x in v.items()}
        elif isinstance(v, list):
            values[index] = [add(x) for x in v]
        else:
            values[index] = v
        return index

    add(value)
    return json.dumps(values, ensure_ascii=False)


def page(value) -> str:
    """Stranica s podacima kao što je šalje React Router (za testove)."""
    chunk = json.dumps(encode({"loaderData": value, "actionData": None, "errors": None}) + "\n")
    return f"<html><body><script>window.__reactRouterContext.streamController.enqueue({chunk});</script></body></html>"
