"""Tests op echte (uitgelogde) Holland Pharma-pagina's in testdata/. Geen netwerk."""
from __future__ import annotations

import json
import os
import re
import xml.etree.ElementTree as ET

import add_scraper
import hp
import lamberts
import nutergia
import scraper

HIER = os.path.dirname(os.path.abspath(__file__))


def pagina(artikel: str) -> str:
    with open(os.path.join(HIER, "testdata", f"{artikel}_uitgelogd.html"), "rb") as f:
        return hp.decodeer(f.read())


def test_decodeer_mengt_utf8_en_cp1252():
    assert hp.decodeer("Ingrediënten ".encode("utf-8") + b"Ingredi\xebnten 12-25\xb0C") == \
        "Ingrediënten Ingrediënten 12-25°C"


def test_klepper_velden():
    p = hp.lees_product(pagina("932561"), "932561")
    assert p["merk"] == "Klepper & Klepper"
    assert p["omschrijving"] == "De beste drop ooit honing"
    assert p["ean"] == "8719326064444"
    assert p["avp"] == 4.25
    assert p["balk"] == 3 and hp.beschikbaar(p) == (True, 2)
    assert hp.btw_tag(p) == "vat-low"
    assert p["foto"].endswith("/photos/932561/photo.jpg")
    assert p["ingredienten"].startswith("Suiker, glucosestroop")
    assert "honing (12%)" in p["ingredienten"]
    assert "hoge bloeddruk" in p["gebruik"]
    assert p["bewaren"] == "Droog, afgesloten en koel (12-25°C) bewaren."
    assert p["verantwoordelijk"] == "Klepper & Klepper"


def test_voedingswaarde_per_regel_gesplitst():
    p = hp.lees_product(pagina("932561"), "932561")
    w = dict(p["voedingswaarde"])
    assert w[""] == "Voedingswaarde per 100 gram"
    assert w["Energie"] == "1471 kJ / 346 kcal"
    assert w["- waarvan suikers"] == "58 gram"
    assert w["Koolhydraten"] == "85 gram"
    assert w["Zout"] == "0,14 gram"


def test_barkleys_ruim_voorraad():
    p = hp.lees_product(pagina("910213"), "910213")
    assert p["merk"] == "Barkleys" and p["avp"] == 1.99
    assert hp.beschikbaar(p) == (True, 20)
    assert p["ean"] == "87313260"


def test_verkeerd_artikel_geeft_leeg():
    assert hp.lees_product(pagina("932561"), "910213") == {}


def test_titel_en_handle():
    p = hp.lees_product(pagina("932561"), "932561")
    assert hp.titel(p) == "De beste drop ooit honing - 200 gram"
    assert hp.handle(p) == "klepper-klepper-de-beste-drop-ooit-honing-200-gram"
    assert hp.sku(p) == "HP-932561"


def test_voorraadbalk():
    for balk, verwacht in ((6, (True, 20)), (5, (True, 10)), (4, (True, 5)), (3, (True, 2)),
                           (2, (False, 0)), (1, (False, 0)), (None, (False, 0))):
        assert hp.beschikbaar({"balk": balk}) == verwacht


def test_witte_lijst_geldig():
    merken, los, weg = hp.lees_witte_lijst(os.path.join(HIER, "witte_lijst.txt"))
    assert merken == ["Klepper&Klepper", "Barkleys", "Pukka", "Yogi Tea", "Piramide", "Lamberts", "Nutergia"]
    assert all(a.isdigit() for a in los) and all(a.isdigit() for a in weg)


def test_witte_lijst_vormen(tmp_path):
    pad = tmp_path / "wl.txt"
    pad.write_text("merk: Yogi Tea  # thee\n932561\n-290647\n\n# commentaar\n", encoding="utf-8")
    assert hp.lees_witte_lijst(str(pad)) == (["Yogi Tea"], ["932561"], {"290647"})
    pad.write_text("Yogi Tea\n", encoding="utf-8")
    import pytest
    with pytest.raises(SystemExit):
        hp.lees_witte_lijst(str(pad))


def test_witte_lijst_bijwerken_alleen_in_de_update_feed(tmp_path):
    """23-11: Nutribites staat al in de winkel (SKU NB180xxx). De add-feed zou op SKU HP-… niets
    vinden en 15 dubbelen aanmaken; daarom 'bijwerken:' = alleen de update-feed."""
    pad = tmp_path / "wl.txt"
    pad.write_text("merk: Pukka\nbijwerken: Nutribites\n-1\n", encoding="utf-8")
    assert hp.lees_witte_lijst(str(pad)) == (["Pukka"], [], {"1"})
    assert hp.lees_witte_lijst(str(pad), bijwerken=True) == (["Pukka", "Nutribites"], [], {"1"})
    pad.write_text("merk: Nutribites\nbijwerken: Nutribites\n", encoding="utf-8")
    import pytest
    with pytest.raises(SystemExit):
        hp.lees_witte_lijst(str(pad))
    merken, _, _ = hp.lees_witte_lijst(os.path.join(HIER, "witte_lijst.txt"), bijwerken=True)
    assert merken[-1] == "Nutribites"


def test_zoekpagina():
    with open(os.path.join(HIER, "testdata", "zoek_pukka_p1.html"), "rb") as f:
        tot, ids = hp.lees_zoekpagina(hp.decodeer(f.read()))
    assert tot == 28 and len(ids) == 25 and ids[0] == "932166"
    with open(os.path.join(HIER, "testdata", "zoek_pukka_p2.html"), "rb") as f:
        tot2, ids2 = hp.lees_zoekpagina(hp.decodeer(f.read()))
    assert tot2 == 28 and len(ids2) == 3 and not set(ids) & set(ids2)


class _Nep:
    """Nep-sessie die de twee opgeslagen Pukka-pagina's teruggeeft."""
    def __init__(self, paginas):
        self.paginas = paginas

    def get(self, url, params=None, timeout=None):
        class R:
            pass
        r = R()
        r.content = self.paginas.get(params["page"], b"")
        r.raise_for_status = lambda: None
        return r


def test_zoek_merk_alle_paginas_en_stop_bij_half():
    import pytest
    p = {}
    for n in (1, 2):
        with open(os.path.join(HIER, "testdata", f"zoek_pukka_p{n}.html"), "rb") as f:
            p[n] = f.read()
    hp.PAUZE_S = 0
    assert len(hp.zoek_merk(_Nep(p), "Pukka")) == 28
    with pytest.raises(SystemExit):
        hp.zoek_merk(_Nep({1: p[1]}), "Pukka")       # pagina 2 weg → 25 van 28 → STOP


def test_update_feed_houdt_onleesbare_regel_vast():
    vorig_root = ET.fromstring("<products><product><sku>HP-910213</sku><price>1.99</price></product></products>")
    vorig = {"HP-910213": vorig_root[0]}
    gelezen = {"932561": hp.lees_product(pagina("932561"), "932561"), "910213": {}}
    root = scraper.bouw(["932561", "910213"], gelezen, vorig)
    skus = [el.findtext("sku") for el in root.iter("product")]
    assert skus == ["HP-932561", "HP-910213"]
    eerste = root.find("product")
    assert eerste.findtext("price") == "4.25" and eerste.findtext("available") == "true"
    assert eerste.findtext("quantity") == "2"


def test_rem_stopt_bij_te_veel_onleesbaar():
    import pytest
    with pytest.raises(SystemExit):
        hp.rem({"1": {}, "2": {}, "3": {"x": 1}})
    hp.rem({str(i): {"x": 1} for i in range(9)} | {"9": {}})   # 10% mag


def test_add_feed_bevat_etiket_en_geen_inkoop():
    gelezen = {a: hp.lees_product(pagina(a), a) for a in ("932561", "910213")}
    root, zonder, niet = add_scraper.bouw(["932561", "910213"], gelezen)
    assert len(root.findall("product")) == 2 and zonder == [] and niet == []
    k = root.find("product")
    assert k.findtext("published") == "false"
    assert "drempelvuller" in k.findtext("tags")
    oms = k.findtext("description")
    assert "<strong>Ingrediënten:</strong> Suiker" in oms
    assert "<li>Energie: 1471 kJ / 346 kcal</li>" in oms
    assert "In de handel gebracht door" in oms
    xml = ET.tostring(root, encoding="unicode").lower()
    assert "inkoop" not in xml and "aip" not in xml


def test_add_feed_is_plat():
    # Stock Sync slaat een <variants> met één <variant> stil over (Kala 24-09).
    gelezen = {a: hp.lees_product(pagina(a), a) for a in ("932561", "910213")}
    root, _, _ = add_scraper.bouw(["932561", "910213"], gelezen)
    assert root.find(".//variants") is None and root.find(".//images") is None
    k = root.find("product")
    assert k.findtext("sku") == "HP-932561" and k.findtext("price") == "4.25"
    assert k.findtext("option1") == "Default Title" and k.findtext("image").endswith("/photo.jpg")


def test_add_feed_slaat_product_zonder_ingredienten_over():
    p = dict(hp.lees_product(pagina("932561"), "932561"))
    p.pop("ingredienten")
    root, zonder, _ = add_scraper.bouw(["932561"], {"932561": p})
    assert len(root.findall("product")) == 0 and len(zonder) == 1


def test_add_feed_drempelvuller_tag_tot_15_en_niet_leverbaar_overslaan():
    basis = hp.lees_product(pagina("932561"), "932561")
    duur = dict(basis, avp=18.99)
    op = dict(basis, artikel="1", balk=1)
    root, _, niet = add_scraper.bouw(["932561", "2", "1"], {"932561": basis, "2": dict(duur, artikel="2"), "1": op})
    tags = [el.findtext("tags") for el in root.iter("product")]
    assert len(tags) == 2 and "drempelvuller" in tags[0] and "drempelvuller" not in tags[1]
    assert len(niet) == 1


def test_aroma_apostrof():
    assert hp._tekst("aroma&quot;s, glansmiddel") == "aroma's, glansmiddel"


def test_soort_voor_filter():
    assert add_scraper.soort({"artikelgroep": "Koffie/Thee"}) == "Thee"
    assert add_scraper.soort({"artikelgroep": "Snoepgoed suikervrij"}) == "Snoep"
    assert add_scraper.soort({"artikelgroep": "Vitaminen"}) == ""
    gelezen = {a: hp.lees_product(pagina(a), a) for a in ("932561",)}
    root, _, _ = add_scraper.bouw(["932561"], gelezen)
    assert root.find("product").findtext("soort") == "Snoep"


def test_bijwerkfeed_geeft_soort_mee():
    # Max mapte custom.soort ook in de bijwerk-koppeling (04-11): de kolom moet er dan zijn.
    gelezen = {a: hp.lees_product(pagina(a), a) for a in ("932561",)}
    root = scraper.bouw(["932561"], gelezen, {})
    assert root.find("product").findtext("soort") == "Snoep"


# ── Lamberts: etiket van lamberts.nl, prijs/voorraad/barcode van Holland Pharma (16-12-2026) ──

def _lamberts():
    with open(os.path.join(HIER, "testdata", "lamberts.json"), encoding="utf-8") as f:
        d = json.load(f)
    bron = {p["artikel"]: p for p in map(lamberts.lees, d["lamberts_nl"])}
    return d["holland_pharma"], bron


def test_lamberts_prijs_voorraad_en_barcode_blijven_van_holland_pharma():
    hp_, bron = _lamberts()
    for a, p in hp_.items():
        v = lamberts.verrijk(p, bron)
        assert v["verrijkt"]
        for veld in ("artikel", "merk", "avp", "balk", "ean", "btw"):
            assert v[veld] == p[veld]
        assert v["ingredienten"] and v["samenstelling"] and v["fotos"]


def test_lamberts_waarschuwing_die_alleen_holland_pharma_noemt_gaat_mee():
    hp_, bron = _lamberts()
    v = lamberts.verrijk(hp_["914971"], bron)               # Night time: pistache-extract
    assert "notenallergie" in v["gebruik"] and "notenallergie" in lamberts.beschrijving(v)
    assert "notenallergie" not in bron["914971"]["gebruik"]
    assert "notenallergie" not in v["bewaren"] and v["gebruik"].count("notenallergie") == 1


def test_lamberts_waarschuwing_niet_dubbel():
    assert lamberts.extra_waarschuwingen("Neem 1 per dag. Niet gebruiken tijdens de zwangerschap.",
                                         "Niet gebruiken tijdens zwangerschap of borstvoeding.") == []
    assert lamberts.extra_waarschuwingen("Niet gebruiken bij\nnotenallergie.Geschikt voor veganisten", "") == \
        ["Niet gebruiken bij notenallergie."]


def test_lamberts_foto_volgt_het_etiket():
    hp_, bron = _lamberts()                                  # artisjok: lamberts.nl toont 8250 mg, etiket 7425 mg
    assert lamberts.verrijk(hp_["281217"], bron)["fotos"][0] == hp_["281217"]["foto"]
    assert lamberts.verrijk(hp_["708844"], bron)["fotos"][0].startswith("https://lamberts.nl/")


def test_lamberts_cafeine_groene_thee():
    hp_, bron = _lamberts()
    p = dict(hp_["708844"], artikel="778516")
    assert "cafeïne (25 mg tot 40 mg per tablet)" in lamberts.verrijk(p, {"778516": bron["708844"]})["gebruik"]


def test_lamberts_alleen_voorkant_en_etiket():
    hp_, bron = _lamberts()
    e = dict(bron["708844"], fotos=["https://x/voor-hr.png", "https://x/1_A2N1.png", "https://x/oud-hr.png",
                                    "https://x/1_A7N1.png", "https://x/1_A8N1.png", "https://x/1_A9N1.png"])
    v = lamberts.verrijk(hp_["708844"], {"708844": e})
    assert v["fotos"] == ["https://x/voor-hr.png", "https://x/1_A7N1.png", "https://x/1_A8N1.png"]


def test_lamberts_geen_vegan_naast_gelatine():
    hp_, bron = _lamberts()
    v = lamberts.verrijk(hp_["708883"], bron)
    assert "gelatine" in v["ingredienten"].lower() and "Vegan" in bron["708883"]["dieet"]
    assert not re.search(r"veg(an|et)", lamberts.beschrijving(v), re.I)


def test_lamberts_add_feed_tags_en_fotos():
    hp_, bron = _lamberts()
    p = dict(lamberts.verrijk(hp_["914971"], bron), avp=9.95, balk=6)
    root, _, _ = add_scraper.bouw(["914971"], {"914971": p})
    k = root.find("product")
    tags = k.findtext("tags").split(", ")
    assert "drempelvuller" not in tags and {"burst", "lamberts", "hollandpharma"} <= set(tags)
    assert k.findtext("product_type") == "Supplement" and k.findtext("published") == "false"
    assert k.findtext("image_links").split(",")[0] == k.findtext("image")


def test_lamberts_stopt_bij_halve_lijst():
    import pytest

    class S:
        def get(self, *a, **k):
            class R:
                headers = {"X-WP-TotalPages": "1", "X-WP-Total": "211"}
                raise_for_status = staticmethod(lambda: None)
                json = staticmethod(lambda: [{"sku": "1"}] * 100)
            return R()
    with pytest.raises(SystemExit):
        lamberts.haal_alles(S())


# ── Nutergia: etiket van nutergia.com, prijs/voorraad/barcode van Holland Pharma (16-12-2026) ──

def _nutergia():
    with open(os.path.join(HIER, "testdata", "nutergia.json"), encoding="utf-8") as f:
        d = json.load(f)
    return d["holland_pharma"], {k: nutergia.lees(v) for k, v in d["nutergia_com"].items()}


def _nut(artikel):
    hp_, bron = _nutergia()
    return nutergia.verrijk(hp_[artikel], bron)


def test_nutergia_prijs_voorraad_en_barcode_blijven_van_holland_pharma():
    hp_, bron = _nutergia()
    for a in ("937342", "970813", "289501", "290660", "937350"):
        v = nutergia.verrijk(hp_[a], bron)
        assert v["verrijkt"] and v["ingredienten"] and v["gebruik"] and v["fotos"]
        assert len(v["samenstelling"]) > 2 and not any("\n" in c for r in v["samenstelling"] for c in r)
        for veld in ("artikel", "merk", "avp", "balk", "ean", "btw"):
            assert v[veld] == hp_[a][veld]


def test_nutergia_smaak_krijgt_eigen_kolom_en_ingredienten():
    cacao, vanille = _nut("937342"), _nut("937343")
    assert "cacaopoeder" in cacao["ingredienten"] and "cacaopoeder" not in vanille["ingredienten"]
    assert "Vanillesmaak" not in cacao["ingredienten"] and "MELK" in cacao["ingredienten"]
    assert cacao["samenstelling"][0][1] == "Per 30 g" and cacao["samenstelling"] != vanille["samenstelling"]
    assert "cacao" in cacao["fotos"][0] and "vanille" in vanille["fotos"][0]


def test_nutergia_gecombineerde_rij_wordt_gesplitst():
    r = {x[0]: x[1] for x in _nut("937350")["samenstelling"]}
    assert (r["Vetstoffen"], r["waarvan verzadigde vetzuren"]) == ("0,3 g", "0 g")
    assert (r["Koolhydraten"], r["waarvan suikers"]) == ("21 g", "15 g")


def test_nutergia_ontbrekende_waarschuwing_en_gehalte_hersteld():
    confort = lamberts.beschrijving(_nut("970813"))          # Nederlandse pagina: geen enkele voorzorg
    assert "hormoonafhankelijke kanker (hop)" in confort and "Afgeraden voor zwangere vrouwen" in confort
    assert "Extract van salie" in confort
    r = {x[0]: x[1] for x in _nut("290660")["samenstelling"]}
    assert r["L-glutamine"] == "1000 mg"                     # Nederlandse pagina: 100 mg
    d = _nut("289501")
    assert "zonnebloemolie" in d["ingredienten"] and "oolzaad" not in d["ingredienten"]
    assert "vanaf 11 jaar" in d["gebruik"] and "10 jaar" not in d["gebruik"]


def test_nutergia_geen_medische_toepassingen_in_de_tekst():
    for a in ("937342", "970813", "289501", "290660"):
        assert "aanbevolen?" not in " ".join(_nut(a)["intro"])


def test_nutergia_allergenen_in_hoofdletters_maar_melkzuur_niet():
    assert nutergia._ingredienten("1", "visolie, soja, melkzuur, visgelatine, vissen") == \
        "visolie, SOJA, melkzuur, VISgelatine, VISSEN"


def test_nutergia_elke_uitzondering_hoort_bij_een_gekoppeld_artikel():
    slugs = {p.split("/")[-1] for p in nutergia.KOPPEL.values()}
    for tabel in (nutergia.SAMENSTELLING, nutergia.SAMENSTELLING_VOORAF, nutergia.INGREDIENTEN, nutergia.CEL,
                  nutergia.REGEL, nutergia.VOORZORGEN, nutergia.EXTRA):
        assert set(tabel) <= slugs, set(tabel) - slugs
    assert set(nutergia.FOTO) | nutergia.FOTO_HP | set(nutergia.SMAAK) | set(nutergia.INHOUD) <= set(nutergia.KOPPEL)
    weg = hp.lees_witte_lijst(os.path.join(HIER, "witte_lijst.txt"))[2]
    assert not set(nutergia.KOPPEL) & set(weg)


def test_nutergia_add_feed_tags():
    root, _, _ = add_scraper.bouw(["290660"], {"290660": dict(_nut("290660"), avp=9.95, balk=6)})
    k = root.find("product")
    tags = k.findtext("tags").split(", ")
    assert "drempelvuller" not in tags and {"burst", "nutergia", "hollandpharma"} <= set(tags)
    assert k.findtext("product_type") == "Supplement" and k.findtext("published") == "false"


def test_nutergia_stopt_als_de_site_is_omgebouwd(monkeypatch):
    import pytest

    class S:
        def get(self, *a, **k):
            class R:
                text = "<h1>Nieuw</h1>"
                raise_for_status = staticmethod(lambda: None)
            return R()
    monkeypatch.setattr(nutergia.time, "sleep", lambda s: None)
    with pytest.raises(SystemExit):
        nutergia.haal_alles(S(), list(nutergia.KOPPEL))
