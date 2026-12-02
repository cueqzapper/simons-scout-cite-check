#!/usr/bin/env python3
"""cite-check: open the https links of a text and report which of its numbers appear in them.

Standard library only (PDF text needs the optional `pdftotext` program).
A hit means "this number occurs in that page", NOT that the claim is true.
"""
import argparse, html, ipaddress, json, re, shutil, socket, subprocess, sys
import urllib.request
from urllib.parse import urlsplit

MAX_BYTES = 5_000_000
UA = "cite-check/0.2 (reads cited sources)"
URL_RE = re.compile(r"https://[^\s<>\"'\]\)]+")
# challenge pages answer 200/403 with a little text; they are not the cited page
WALL_RE = re.compile(r"validating your request|verifying your connection|protected by anubis|just a moment\.\.\.|"
                     r"checking your browser|enable javascript and cookies|verify you are (a )?human", re.I)


def bot_wall(text):
    return len(text) < 5000 and bool(WALL_RE.search(text))


NUM_RE = re.compile(r"(?<![\w.,])\d{1,3}(?:[,.'   ]\d{3})+(?![\d])|(?<![\w.,])\d+(?:[.,]\d+)?(?![\d])")


def urls_in(text):
    seen = []
    for u in URL_RE.findall(text):
        u = u.rstrip(".,;:")
        if u not in seen:
            seen.append(u)
    return seen


def canon(token):
    """'7,500' '7.500' '7 500' -> '7500'; '2,5' '2.50' -> '2.5'."""
    t = token.strip()
    if re.fullmatch(r"[1-9]\d{0,2}(?:[,.'   ]\d{3})+", t):
        return re.sub(r"\D", "", t)
    t = t.replace(",", ".")
    if "." in t:
        t = t.rstrip("0").rstrip(".")
    return t


def numbers_in(text, min_value=10.0):
    text = URL_RE.sub(" ", text)
    out = []
    for m in NUM_RE.finditer(text):
        c = canon(m.group(0))
        try:
            v = float(c)
        except ValueError:
            continue
        # decimals are always interesting; small integers are mostly list numbers
        if (v >= min_value or "." in c) and c not in out:
            out.append(c)
    return out


def public_https(url):
    """Refuse anything that is not https to a public address (cited URLs are untrusted)."""
    p = urlsplit(url)
    if p.scheme != "https" or not p.hostname:
        raise ValueError("only https links are opened")
    for info in socket.getaddrinfo(p.hostname, p.port or 443, proto=socket.IPPROTO_TCP):
        if not ipaddress.ip_address(info[4][0].split("%")[0]).is_global:
            raise ValueError("host resolves to a non-public address")


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        public_https(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def to_text(raw, content_type=""):
    if raw[:5] == b"%PDF-":
        if not shutil.which("pdftotext"):
            raise ValueError("PDF: install pdftotext to read it")
        r = subprocess.run(["pdftotext", "-q", "-layout", "-", "-"], input=raw,
                           capture_output=True, timeout=60)
        return r.stdout.decode("utf-8", "replace")
    s = raw.decode("utf-8", "replace")
    if "html" in content_type or s.lstrip()[:15].lower().startswith(("<!doctype html", "<html")):
        s = re.sub(r"(?is)<(script|style|svg|noscript)\b.*?</\1\s*>", " ", s)
        s = html.unescape(re.sub(r"<[^>]+>", " ", s))
    return s


def fetch(url, timeout=25):
    """-> (status, text, note). Never raises."""
    try:
        public_https(url)
        opener = urllib.request.build_opener(_Redirects)
        with opener.open(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout) as r:
            raw = r.read(MAX_BYTES + 1)
            note = "cut at 5 MB" if len(raw) > MAX_BYTES else ""
            text = to_text(raw[:MAX_BYTES], r.headers.get("content-type", ""))
            if bot_wall(text):
                return r.status, "", "bot wall page, source NOT read"
            if r.status != 200 or len(text.strip()) < 200:
                note = (note + " little or no text (bot wall or script-only page?)").strip()
            return r.status, text, note
    except Exception as e:  # a report line, not a crash
        return getattr(e, "code", None), "", f"{type(e).__name__}: {e}"[:160]


def market_calc(customers, wtp, cost):
    """The sizing formula for market research: yearly margin at 3 / 10 / 25 % share, in USD."""
    return {"size_usd_year": customers * wtp * 12,
            **{f"margin_{p}pct_usd_year": round(p / 100 * customers * (wtp - cost) * 12, 2) for p in (3, 10, 25)}}


def check(text, urls, fetcher=fetch, min_value=10.0):
    sources = []
    found = {n: [] for n in numbers_in(text, min_value)}
    for i, u in enumerate(urls, 1):
        status, body, note = fetcher(u)
        sources.append({"n": i, "url": u, "status": status, "chars": len(body), "note": note})
        have = set(numbers_in(body, 0))
        for n in found:
            if n in have:
                found[n].append(i)
    return {"sources": sources, "numbers": found,
            "not_found": [n for n, s in found.items() if not s]}


def load(path):
    """Markdown/plain text, or JSON (research or review body): all strings and numbers are checked."""
    raw = sys.stdin.read() if path == "-" else open(path, encoding="utf-8").read()
    try:
        data = json.loads(raw)
    except ValueError:
        return raw, urls_in(raw), None
    parts, urls, flat = [], [], {}

    def walk(x, key=""):
        if isinstance(x, dict):
            for k, v in x.items():
                if k not in ("lease_token", "lease_id", "id", "title"):
                    walk(v, k)
        elif isinstance(x, list):
            for v in x:
                walk(v, key)
        elif isinstance(x, str):
            for u in urls_in(x):
                if u not in urls:
                    urls.append(u)
            parts.append(x)
        elif isinstance(x, (int, float)) and not isinstance(x, bool):
            flat[key] = x
            parts.append(str(x))

    walk(data)
    calc = None
    if all(k in flat for k in ("customers", "wtp_usd_month", "cost_usd_month")):
        calc = market_calc(flat["customers"], flat["wtp_usd_month"], flat["cost_usd_month"])
    return "\n".join(parts), urls, calc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("file", help="markdown, text or JSON file; '-' for stdin")
    ap.add_argument("--min", type=float, default=10.0, help="ignore whole numbers below this")
    ap.add_argument("--max-sources", type=int, default=20)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    text, urls, calc = load(a.file)
    r = check(text, urls[: a.max_sources], min_value=a.min)
    r["skipped_sources"] = urls[a.max_sources:]
    if calc:
        r["calc"] = calc
    if a.json:
        print(json.dumps(r, indent=1))
    else:
        for s in r["sources"]:
            print(f"[{s['n']}] {s['status']} {s['chars']:>7} chars  {s['url']}  {s['note']}".rstrip())
        for n, where in r["numbers"].items():
            print(f"{n:>12}  " + (",".join(f"[{i}]" for i in where) if where else "NOT FOUND in any source"))
        for u in r["skipped_sources"]:
            print("skipped (over --max-sources):", u)
        if calc:
            print("calc:", calc)
        print(f"{len(r['not_found'])} of {len(r['numbers'])} numbers not found. "
              "Not found can be derived or assumed; found is not proof.")
    return 0 if urls else 2


if __name__ == "__main__":
    sys.exit(main())
