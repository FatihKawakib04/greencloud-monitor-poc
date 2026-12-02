#!/usr/bin/env python3
"""PoC parser for GitHub Actions: one direct GET, parse WHMCS store HTML to JSON.

Stdlib only. Reuses the parsing + qualifying rules from the production
check_greencloud.py (same regexes, same VERIFIED definition).
No Translate / AllOrigins / jina fallback here: the PoC tests exactly
whether a plain fetch from a GitHub-hosted Ubuntu runner gets real HTML.

VERIFIED only if every parsed product has an availability count AND
an annual price. Challenge page, HTTP error, 429, or 0 products = FAILED.
Usage:
  python3 parse_greencloud.py --url <url> --out greencloud-latest.json --raw-out page.html
  python3 parse_greencloud.py --from-file sample.html --out out.json   # local validation only
"""
import argparse
import json
import re
import sys
import urllib.request
import urllib.error
from datetime import datetime, timezone

URL = "https://greencloudvps.com/billing/store/budget-kvm-sale"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"


def parse_gb(value):
    if not value:
        return None
    m = re.search(r"([\d.]+)\s*GB", value, re.I)
    if m:
        return float(m.group(1))
    m = re.search(r"([\d.]+)\s*MB", value, re.I)
    if m:
        return float(m.group(1)) / 1024
    return None


def qualifies(product):
    cpu = (product.get("cpu") or "")
    if "EPYC" not in cpu.upper():
        return False, "CPU is not AMD EPYC"
    m = re.search(r"(\d+)\s*cores?", cpu, re.I)
    cores = int(m.group(1)) if m else None
    if cores is None or cores < 2:
        return False, "fewer than 2 CPU cores"
    ram_gb = parse_gb(product.get("ram"))
    if ram_gb is None or ram_gb < 4:
        return False, "less than 4 GB RAM"
    storage_gb = parse_gb(product.get("storage"))
    if storage_gb is None or storage_gb < 35:
        return False, "less than 35 GB storage"
    price = product.get("price_annual_usd")
    if price is None or price < 10 or price > 50:
        return False, "annual price outside USD 10-50"
    if ram_gb == 4 and price > 40:
        return False, "4 GB RAM plan over USD 40/year"
    return True, None


def is_challenge(text):
    lowered = text.lower()
    return (
        "one moment, please" in lowered
        or "please wait while your request is being verified" in lowered
        or "verify you are human" in lowered
        or "turnstile" in lowered
        or "cf-challenge" in lowered
    )


def parse_html(text):
    products = []
    name_iter = list(re.finditer(r'<span id="product\d+-name">([^<]+)</span>', text))
    for idx, m in enumerate(name_iter):
        name = m.group(1).strip()
        end = name_iter[idx + 1].start() if idx + 1 < len(name_iter) else len(text)
        block = text[m.start():end]
        avail = re.search(r"(\d+)\s+Available", block)
        price = re.search(r'<span class="price">\$([\d.]+)\s*USD</span>', block)
        order = re.search(r'<a href="([^"]+)"[^>]*id="product\d+-order-button"', block)
        features = {}
        for val, label in re.findall(r'<span class="feature-value">(.*?)</span>\s*([A-Za-z /]+)', block, re.S):
            features[label.strip()] = val.strip()
        url = f"{URL}/{name.lower()}"
        if order:
            href = order.group(1)
            mm = re.search(r"(/billing/store/budget-kvm-sale/[^\"'&? ]+)", href)
            if mm:
                url = "https://greencloudvps.com" + mm.group(1)
            elif href.startswith("/"):
                url = "https://greencloudvps.com" + href
        products.append({
            "name": name,
            "availability": f"{avail.group(1)} Available" if avail else None,
            "availability_count": int(avail.group(1)) if avail else None,
            "cpu": features.get("CPU"),
            "ram": features.get("RAM"),
            "storage": features.get("Hard drive"),
            "bandwidth": features.get("Bandwidth"),
            "location": features.get("Location"),
            "price_annual_usd": float(price.group(1)) if price else None,
            "url": url,
        })
    for p in products:
        cpu = p.get("cpu") or ""
        m = re.search(r"(\d+)\s*cores?", cpu, re.I)
        p["cores"] = int(m.group(1)) if m else None
        p["ram_gb"] = parse_gb(p.get("ram"))
        p["storage_gb"] = parse_gb(p.get("storage"))
        ok, reason = qualifies(p)
        p["qualifies"] = ok
        p["reject_reason"] = reason
    return products


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=URL)
    ap.add_argument("--from-file", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--raw-out", default=None)
    args = ap.parse_args()

    http_status = None
    error = None
    if args.from_file:
        text = open(args.from_file, encoding="utf-8", errors="ignore").read()
        http_status = 200
        source = f"file:{args.from_file}"
    else:
        req = urllib.request.Request(args.url, headers={
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        })
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                http_status = resp.status
                text = resp.read().decode("utf-8", errors="ignore")
        except urllib.error.HTTPError as e:
            http_status = e.code
            text = e.read().decode("utf-8", errors="ignore") if e.fp else ""
            error = f"HTTP {e.code}"
        except Exception as e:
            error = str(e)
            text = ""

    if args.raw_out and text:
        open(args.raw_out, "w", encoding="utf-8").write(text)

    products = []
    status = "FAILED"
    if text and is_challenge(text):
        error = (error + "; " if error else "") + "challenge / bot-check page"
    elif text:
        products = parse_html(text)
        if not products:
            error = (error + "; " if error else "") + "HTTP 200 but 0 products parsed"
        else:
            with_avail = sum(1 for p in products if p.get("availability_count") is not None)
            with_price = sum(1 for p in products if p.get("price_annual_usd") is not None)
            if with_avail == len(products) and with_price == len(products):
                status = "VERIFIED"
            elif with_avail == len(products) and with_price == 0:
                status = "PARTIAL"
                error = f"{len(products)} products with availability, but 0 with prices"
            else:
                status = "PARTIAL"
                error = f"incomplete ({with_avail}/{len(products)} availability, {with_price}/{len(products)} prices)"

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    result = {
        "checked_at_utc": now,
        "source": args.from_file or args.url,
        "method": "github-actions-direct",
        "http_status": http_status,
        "status": status,
        "error": error,
        "products_count": len(products),
        "products_with_price": sum(1 for p in products if p.get("price_annual_usd") is not None),
        "products_with_availability": sum(1 for p in products if p.get("availability_count") is not None),
        "qualifying_products_count": sum(1 for p in products if p.get("qualifies")),
        "products": products,
        "qualifying_products": [p for p in products if p.get("qualifies")],
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(f"status={status} http={http_status} products={len(products)} "
          f"with_price={result['products_with_price']} qualifying={result['qualifying_products_count']} error={error}")
    return 0 if status == "VERIFIED" else 1


if __name__ == "__main__":
    sys.exit(main())
