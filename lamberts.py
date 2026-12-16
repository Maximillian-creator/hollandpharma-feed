"""
Lamberts — verrijking van de Holland Pharma add-feed (16-12-2026)
=================================================================
Holland Pharma is de Nederlandse distributeur van Lamberts en staat als zodanig op
lamberts.nl. Het artikelnummer ('sku') op lamberts.nl IS het artikelnummer van Holland
Pharma: op 16-12-2026 kwamen 199 van de 211 artikelen exact overeen.

Verdeling van de bronnen:
  Holland Pharma   welke artikelen er zijn, prijs (AVP), voorraad, EAN, inhoud, btw
  lamberts.nl      samenstelling, ingrediënten, gebruik + waarschuwingen, bewaren, foto's

Waarom twee bronnen: op Holland Pharma ontbreekt bij 127 van de 217 artikelen de
ingrediëntenlijst; op lamberts.nl staat hij bij 210 van de 211. Een product zonder
ingrediëntenlijst mag de winkel niet in (EU 1169/2011 art. 14, zie add_scraper.py).

De prijs van lamberts.nl gebruiken we niet: die wijkt bij 142 van de 199 af van de
adviesprijs van Holland Pharma.

lamberts.nl is WooCommerce; de productlijst (Store API) is openbaar, zonder inlog.
"""
from __future__ import annotations

import html
import re
import time

API = "https://lamberts.nl/wp-json/wc/store/v1/products"
MERK = "Lamberts"
MIN_ARTIKELEN = 150          # 211 op 16-12-2026; een halve lijst mag geen half etiket opleveren

# Zelfde product in een andere maat, waarvan lamberts.nl alleen de andere maat toont:
# {artikelnr Holland Pharma: artikelnr met hetzelfde etiket}. Alleen met de hand, na controle.
ZELFDE_ETIKET: dict[str, str] = {}

# Handwerk van 16-12-2026: alle 199 etiketten en potfoto's naast elkaar gelegd.
# Voorkant op lamberts.nl hoort bij een oude formule of verpakking (artisjok 8250 in plaats van
# 7425 mg, CalAsorb zonder D3, glucosamine nog mét chondroïtine): de foto van Holland Pharma gaat voor.
# Bij 946820, 814502 en 946826 is de pot op lamberts.nl vergeeld gefotografeerd.
FOTO_HP = {"281217", "812628", "949315", "946820", "814502", "946826"}
# Van de extra foto's blijven alleen de twee etiketkanten (…_A7N1, …_A8N1). De barcodekant toont soms
# een verlopen houdbaarheidsdatum (groene thee: 12/2023) en dubbele voorkanten zijn oude verpakkingen.
_ETIKETFOTO = re.compile(r"_A[78]N1", re.I)
# Fouten in de gegevens van Holland Pharma (op de pot staat het goed).
OMSCHRIJVING = {"814502": "Paardenkastanje complex (Aescine, Horse Chestnut)",
                "283459": "Glucosamine QCV vegan"}
INHOUD = {"226120": "30 Capsules"}
# lamberts.nl schrijft 'tablet' bij een capsule of andersom: {artikelnr: (fout, goed)}.
EENHEID = {"915436": ("1 tablet", "1 capsule"), "283973": ("1 tablet", "1 capsule"),
           "222225": ("1 tablet", "1 capsule"), "795152": ("1 capsule", "1 tablet"),
           "779402": ("2 capsules", "2 tabletten")}
# Staat op het etiket (foto …_A8N1 op lamberts.nl), maar in geen van beide webteksten.
VAN_HET_ETIKET = {"778516": "Bevat van nature cafeïne (25 mg tot 40 mg per tablet). Niet aanbevolen voor kinderen."}
# lamberts.nl noemt hier een strengere leeftijdsgrens dan Holland Pharma; de strengste geldt.
GEEN_HP_WAARSCHUWING = {"283255"}

_WAARSCHUWING = re.compile(r"niet (gebruiken|geschikt|consumeren)|let op|allergi|zwanger|borstvoeding|raadpleeg|"
                           r"overleg|medicijn|geneesmiddel|antistolling|epilep|\barts\b", re.I)
_DIERLIJK = re.compile(r"gelatine|visolie|lanoline|levertraan|schaaldier", re.I)
_VEGA_ZIN = re.compile(r"\s*(?:ook )?geschikt voor (?:vegetari[eë]rs|veganisten)[^.\n]*\.?", re.I)

_KOPPEN = {"samenstelling": "samenstelling", "ingrediënten": "ingredienten", "gebruik": "gebruik",
           "bewaarvoorschrift": "bewaren", "fabrikant / distributeur": "fabrikant"}
_KOP_RE = re.compile(r"<(b|strong)>\s*(" + "|".join(re.escape(k) for k in _KOPPEN) + r")\s*:?\s*</\1>", re.I)


def _regels(fragment: str) -> list[str]:
    """HTML → schone regels; <br>, </p> en </tr> zijn regeleinden."""
    f = re.sub(r"\s+", " ", fragment)
    f = re.sub(r"<br\s*/?>|</p>|</tr>|</li>", "\n", f, flags=re.I)
    f = html.unescape(re.sub(r"<[^>]+>", " ", f)).replace("\xa0", " ")
    return [r for r in (re.sub(r"\s+", " ", x).strip() for x in f.split("\n")) if r]


def _tabel(fragment: str) -> list[list[str]]:
    """De samenstellingstabel als rijen van cellen. Een rij met <br>-regels in elke cel wordt
    per regel gesplitst ('EPA / DHA' naast '1065 mg / 711 mg'), maar alleen als de aantallen
    kloppen: liever één brede rij dan een getal achter de verkeerde stof."""
    m = re.search(r"<table.*?</table>", fragment, re.S | re.I)
    if not m:
        return []
    uit = []
    for rij in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(0), re.S | re.I):
        cellen = [_regels(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", rij, re.S | re.I)]
        if not any(cellen):
            continue
        gevuld = {len(c) for c in cellen if c}
        n = max(gevuld)
        if n > 1 and gevuld == {n}:
            uit += [[c[i] if c else "" for c in cellen] for i in range(n)]
        else:
            uit.append(["\n".join(c) for c in cellen])
    return uit


def lees(item: dict) -> dict:
    """Eén artikel uit de Store API → etiketvelden (ruwe tekst, letterlijk van de bron)."""
    oms = item.get("description") or ""
    koppen = list(_KOP_RE.finditer(oms))
    p: dict = {"artikel": (item.get("sku") or "").strip(), "naam": html.unescape(item.get("name") or "")}
    # alles vóór de eerste bekende kop = omschrijving; de eerste regel herhaalt 'Lamberts <naam>'
    intro = _regels(oms[:koppen[0].start()] if koppen else "")
    p["intro"] = [r for r in intro if r.lower().strip(". ") != f"lamberts {p['naam']}".lower().strip(". ")]
    for i, k in enumerate(koppen):
        veld = _KOPPEN[k.group(2).lower()]
        blok = oms[k.end():koppen[i + 1].start() if i + 1 < len(koppen) else len(oms)]
        if veld == "samenstelling":
            p.setdefault("samenstelling", _tabel(blok))
            los = _regels(re.sub(r"<table.*?</table>", "", blok, flags=re.S | re.I))
            if los and not p["samenstelling"]:
                p["samenstelling"] = [[r] for r in los]
        elif veld == "ingredienten":
            p.setdefault(veld, " ".join(_regels(blok)))
        elif veld == "fabrikant":
            regels = _regels(blok)                # adres, daarna de wettelijke standaardzinnen
            s = next((j for j, r in enumerate(regels) if r.lower().startswith("dit product is")), len(regels))
            p["verantwoordelijk"] = re.sub(r"\s*,\s*", ", ", " ".join(regels[:s])).replace(":,", ":").strip(" ,")
            p["standaard"] = regels[s:]
        else:
            p.setdefault(veld, "\n".join(_regels(blok)))
    fotos = []
    for f in item.get("images") or []:
        src = f.get("src") or ""
        if src and src not in fotos:              # de hoofdfoto staat dubbel in de galerij
            fotos.append(src)
    p["fotos"] = fotos
    p["dieet"] = [t["name"] for a in item.get("attributes") or [] if a.get("taxonomy") == "pa_dieten"
                  for t in a.get("terms") or []]
    return p


def haal_alles(s) -> dict[str, dict]:
    """{artikelnr: etiket}. STOP bij een onvolledige lijst: dan blijft de vorige add-feed staan."""
    items, pagina, paginas, totaal = [], 1, 1, None
    while pagina <= paginas:
        r = s.get(API, params={"per_page": 100, "page": pagina}, timeout=60)
        r.raise_for_status()
        paginas = int(r.headers.get("X-WP-TotalPages") or 1)
        totaal = int(r.headers.get("X-WP-Total") or 0)
        items += r.json()
        pagina += 1
        time.sleep(0.6)
    if len(items) != totaal or len(items) < MIN_ARTIKELEN:
        raise SystemExit(f"STOP: lamberts.nl gaf {len(items)} artikelen, noemt er zelf {totaal} "
                         f"(ondergrens {MIN_ARTIKELEN}). Vorige add-feed blijft staan.")
    return {p["artikel"]: p for p in map(lees, items) if p["artikel"]}


def _zinnen(tekst: str) -> list[str]:
    """Losse zinnen; herstelt afgebroken regels en plakzinnen ('…middelenGeschikt voor …')."""
    t = re.sub(r"\s+", " ", tekst or "").replace("menborstvoeding", "men borstvoeding")
    grens = r"(?<=[.!])\s*(?=[A-Z])|(?<=[a-zë])(?=[A-Z][a-z])|(?<=veganisten)\s+(?=[A-Z])"
    return [z.strip() for z in re.split(grens, t) if z.strip()]


def _woorden(tekst: str) -> set[str]:
    return set(re.findall(r"[a-zë]{4,}", tekst.lower()))


def extra_waarschuwingen(hp_gebruik: str, lnl_tekst: str) -> list[str]:
    """Waarschuwingen die Holland Pharma wél noemt en lamberts.nl niet (o.a. notenallergie bij
    Night time). Een waarschuwing weglaten mag nooit; dubbel noemen hoeft niet."""
    bekend = _woorden(lnl_tekst)
    return [z if z.endswith((".", "!")) else z + "." for z in _zinnen(hp_gebruik)
            if _WAARSCHUWING.search(z) and _woorden(z) - bekend]


def verrijk(p: dict, bron: dict[str, dict]) -> dict:
    """Holland Pharma-product + etiket van lamberts.nl. Prijs, voorraad, EAN en inhoud blijven van
    Holland Pharma. Geen artikel met dit nummer op lamberts.nl → het product blijft zoals het was."""
    e = bron.get(p["artikel"]) or bron.get(ZELFDE_ETIKET.get(p["artikel"], ""))
    if not e:
        return p
    uit = dict(p)
    uit["omschrijving"] = OMSCHRIJVING.get(p["artikel"], p["omschrijving"])
    uit["inhoud"] = INHOUD.get(p["artikel"], p["inhoud"])
    for veld in ("ingredienten", "gebruik", "bewaren", "verantwoordelijk"):
        if e.get(veld):
            uit[veld] = e[veld]
    for veld in ("intro", "samenstelling", "standaard", "dieet"):
        uit[veld] = e.get(veld) or []
    if p["artikel"] in EENHEID:
        fout, goed = EENHEID[p["artikel"]]
        uit["gebruik"] = uit["gebruik"].replace(fout, goed)
        uit["samenstelling"] = [[c.replace(fout, goed) for c in r] for r in uit["samenstelling"]]
    # lamberts.nl zet soms een waarschuwing onder 'Bewaren' (notenallergie bij Night time): naar Gebruik.
    bewaar = uit.get("bewaren", "").split("\n")
    verhuist = [r for r in bewaar if _WAARSCHUWING.search(r)]
    uit["bewaren"] = "\n".join(r for r in bewaar if r not in verhuist)
    uit["gebruik"] = "\n".join([r for r in [uit.get("gebruik", "")] if r] +
                               [r for r in verhuist if r not in uit.get("gebruik", "")])
    if p["artikel"] not in GEEN_HP_WAARSCHUWING:
        bekend = " ".join([uit.get("gebruik", "")] + uit["standaard"])
        extra = extra_waarschuwingen(p.get("gebruik", ""), bekend)
        uit["gebruik"] = "\n".join([r for r in [uit.get("gebruik", "")] if r] + extra)
    if p["artikel"] in VAN_HET_ETIKET:
        uit["gebruik"] += "\n" + VAN_HET_ETIKET[p["artikel"]]
    if _DIERLIJK.search(uit["ingredienten"]):     # 'vegan' naast gelatine: dat beweren we niet
        uit["dieet"] = [d for d in uit["dieet"] if not d.lower().startswith("veg")]
        uit["gebruik"] = _VEGA_ZIN.sub("", uit["gebruik"]).strip()
        uit["standaard"] = [r for r in uit["standaard"] if not _VEGA_ZIN.match(r)]
    hp_foto = [p["foto"]] if p.get("foto") else []
    voorkant = hp_foto if p["artikel"] in FOTO_HP and hp_foto else (e["fotos"][:1] or hp_foto)
    uit["fotos"] = voorkant + [f for f in e["fotos"][1:] if _ETIKETFOTO.search(f)]
    uit["verrijkt"] = True
    return uit


def beschrijving(p: dict) -> str:
    """De omschrijving voor een verrijkt product; alles letterlijk van lamberts.nl."""
    e = html.escape
    br = lambda t: e(t).replace("\n", "<br>")  # noqa: E731
    delen = [f"<p>{e(p['merk'])} {e(p['omschrijving'])}, {e(p['inhoud'].lower())}.</p>"]
    delen += [f"<p>{e(r)}</p>" for r in p["intro"]]
    if p["samenstelling"]:
        breedte = max(len(r) for r in p["samenstelling"])
        rijen = "".join("<tr>" + "".join(f"<td>{br(c)}</td>" for c in r + [""] * (breedte - len(r))) + "</tr>"
                        for r in p["samenstelling"])
        delen.append(f"<p><strong>Samenstelling</strong></p><table><tbody>{rijen}</tbody></table>")
    delen.append(f"<p><strong>Ingrediënten:</strong> {e(p['ingredienten'])}</p>")
    if p.get("gebruik"):
        delen.append(f"<p><strong>Gebruik:</strong> {br(p['gebruik'])}</p>")
    if p.get("bewaren"):
        delen.append(f"<p><strong>Bewaren:</strong> {br(p['bewaren'])}</p>")
    if p.get("dieet"):
        delen.append(f"<p><strong>Geschikt voor:</strong> {e(', '.join(p['dieet']).lower())}</p>")
    if p["standaard"]:
        delen.append(f"<p>{'<br>'.join(e(r) for r in p['standaard'])}</p>")
    if p.get("verantwoordelijk"):
        delen.append(f"<p><strong>In de handel gebracht door:</strong> {e(p['verantwoordelijk'])}</p>")
    return "\n".join(delen)
