"""
Nutergia — verrijking van de Holland Pharma add-feed (16-12-2026)
=================================================================
Zelfde verdeling als bij Lamberts (zie lamberts.py):
  Holland Pharma        welke artikelen er zijn, prijs (AVP), voorraad, EAN, inhoud, btw
  nutergia.com/nl/nl    samenstelling, ingrediënten, gebruik, voorzorgen, omschrijving, foto

De Nederlandse merksite noemt geen barcodes. Daarom staat de koppeling hier met de hand in KOPPEL.
Controle op 16-12-2026: de Franse pagina's noemen de EAN wél; 69 van de 76 vergelijkbare artikelen
kwamen exact overeen, en op die pagina's zijn ook de gehaltes gelijk. Wat niet overeenkwam zijn
vooral oude versies met een andere samenstelling; die staan in witte_lijst.txt uitgesloten. Een
nieuw artikel zonder regel in KOPPEL komt alleen in de add-feed als Holland Pharma zelf een
ingrediëntenlijst geeft; add_scraper.py meldt het.

Waarschuwingen: de Nederlandse pagina's missen er een aantal die Nutergia op de Franse of Belgische
pagina wel geeft (Ergymeno Confort had er nul). Alles is naast elkaar gelegd; de strengste geldt en
staat hieronder in VOORZORGEN (vervangt) en EXTRA (erbij).

De site is openbaar (robots.txt laat alles toe); elke pagina wordt één keer per run gelezen.
"""
from __future__ import annotations

import html
import re
import time
from urllib.parse import quote

MERK = "Nutergia"
BASIS = "https://www.nutergia.com/nl/nl/onze-voedingssupplementen/"
VERANTWOORDELIJK = "Nutergia Benelux, Rue de la Science 1, 1400 Nijvel, België"
STANDAARD = ["Dit product is geen vervanging van een gevarieerde, evenwichtige voeding en een gezonde levensstijl.",
             "De aanbevolen dagelijkse hoeveelheid niet overschrijden. Buiten bereik van jonge kinderen houden."]

KOPPEL: dict[str, str] = {
    "962552": "bloedsomloop-antioxidanten/bi-orthox",
    "287477": "bloedsomloop-antioxidanten/ergyglucil",
    "200765": "bloedsomloop-antioxidanten/ergyomega-omega-3",
    "200767": "bloedsomloop-antioxidanten/ergyomega-omega-3",
    "937339": "bloedsomloop-antioxidanten/ergyprox",
    "287478": "bloedsomloop-antioxidanten/ergysterol-plus",
    "966256": "bloedsomloop-antioxidanten/ergyveine",
    "962611": "bloedsomloop-antioxidanten/oligomax-selenium",
    "962660": "botten-en-gewrichten/ergycartil-flex",
    "284243": "botten-en-gewrichten/ergycartil-fort",
    "200766": "botten-en-gewrichten/ergyomega-omega-3-6-9",
    "916245": "botten-en-gewrichten/ergyosteo-plus",
    "962587": "botten-en-gewrichten/ergyphytum",
    "962592": "botten-en-gewrichten/ergysil-solution",
    "962597": "botten-en-gewrichten/ergytol",
    "962613": "botten-en-gewrichten/oligomax-zinc-silicium",
    "202555": "complex-van-stammen/ergyphilus-atb",
    "200208": "complex-van-stammen/ergyphilus-confort",
    "201316": "complex-van-stammen/ergyphilus-fem",
    "202078": "complex-van-stammen/ergyphilus-flash",
    "201759": "complex-van-stammen/ergyphilus-gst",
    "938616": "complex-van-stammen/ergyphilus-plus",
    "202556": "complex-van-stammen/ergyphilus-plus-defens",
    "937342": "eiwitpreparaten/ergynutril",
    "937343": "eiwitpreparaten/ergynutril",
    "937344": "eiwitpreparaten/ergynutril-vegan",
    "962564": "elimineren-ontgiften/ergydesmodium",
    "202060": "elimineren-ontgiften/ergydetox",
    "962566": "elimineren-ontgiften/ergydraine",
    "962567": "elimineren-ontgiften/ergyepur",
    "287245": "elimineren-ontgiften/ergypurcol",
    "962605": "elimineren-ontgiften/oligomax-chroom",
    "962556": "evenwichtige-spijsvertering/ergybase",
    "962565": "evenwichtige-spijsvertering/ergydigest",
    "937336": "evenwichtige-spijsvertering/ergyfibral",
    "947684": "evenwichtige-spijsvertering/ergygast",
    "962581": "evenwichtige-spijsvertering/ergypar",
    "290660": "evenwichtige-spijsvertering/ergyprotect-confort",
    "962601": "evenwichtige-spijsvertering/ergyzym",
    "962603": "evenwichtige-spijsvertering/mycokyl",
    "962610": "evenwichtige-spijsvertering/oligomax-molybdene",
    "281358": "kinderen/ergykid-harmony",
    "281359": "kinderen/ergykid-immuno",
    "949317": "kinderen/ergykid-infantis",
    "286143": "kinderen/ergykid-vita",
    "962602": "kousmine-producten/greenflor",
    "937332": "natuurlijke-weerstand/ergy-c-400",
    "289500": "natuurlijke-weerstand/ergy-d",
    "289501": "natuurlijke-weerstand/ergy-d-plus",
    "937333": "natuurlijke-weerstand/ergybreath",
    "962575": "natuurlijke-weerstand/ergymunyl",
    "962609": "natuurlijke-weerstand/oligomax-manganese-cuivre",
    "962612": "natuurlijke-weerstand/oligomax-zinc",
    "962558": "ontspanning-zenuwevenwicht/ergycalm",
    "937337": "ontspanning-zenuwevenwicht/ergymag",
    "962573": "ontspanning-zenuwevenwicht/ergymag",
    "962574": "ontspanning-zenuwevenwicht/ergymag",
    "202079": "ontspanning-zenuwevenwicht/ergystress-activ",
    "201758": "ontspanning-zenuwevenwicht/ergystress-relax",
    "287700": "ontspanning-zenuwevenwicht/oligomax-magnesium",
    "916827": "slaap/ergysleep-melatonine",
    "289502": "slaap/ergysleep-phyto",
    "937347": "sport/ergysport-oligo",
    "937348": "sport/ergysport-recup",
    "937349": "sport/ergysport-regen",
    "937350": "sport/ergysport-regen",
    "937329": "vitaliteit-intellectuele-prestatie/acerol-c",
    "962570": "vitaliteit-intellectuele-prestatie/ergyfosforyl",
    "962578": "vitaliteit-intellectuele-prestatie/ergyoptyl",
    "201716": "vitaliteit-intellectuele-prestatie/ergytonic-intense",
    "289503": "vitaliteit-intellectuele-prestatie/ergytonic-multicebe",
    "289504": "vitaliteit-intellectuele-prestatie/ergytonic-phytomineral",
    "962607": "vitaliteit-intellectuele-prestatie/oligomax-jodium",
    "949316": "vitaliteit-intellectuele-prestatie/oligomax-multimineral",
    "937334": "vrouwelijk-welzijn/ergycapil",
    "962563": "vrouwelijk-welzijn/ergycranberryl",
    "962568": "vrouwelijk-welzijn/ergyfemina",
    "970813": "vrouwelijk-welzijn/ergymeno-confort",
    "970814": "vrouwelijk-welzijn/ergymeno-zen",
    "962576": "vrouwelijk-welzijn/ergynatal",
    "937338": "vrouwelijk-welzijn/ergyonagre",
    "962580": "vrouwelijk-welzijn/ergypaine-plus",
    "949394": "vrouwelijk-welzijn/oligomax-ijzer",
}

# Namen en inhoud zoals ze in de winkel komen; Holland Pharma schrijft ze rommelig ("60 Gél.") of fout
# (Ergysport Oligo is 250 ml, geen 450 gram).
OMSCHRIJVING: dict[str, str] = {
    "937329": "Acerol C", "962552": "Bi-Orthox", "289501": "Ergy D Plus", "202060": "Ergydetox",
    "962660": "Ergycartil Flex", "284243": "Ergycartil Fort", "281358": "Ergykid Harmony",
    "281359": "Ergykid Immuno+", "949317": "Ergykid Infantis", "286143": "Ergykid Vita+",
    "970813": "Ergymeno Confort", "970814": "Ergymeno Zen", "937342": "Ergynutril cacao",
    "937343": "Ergynutril vanille", "937344": "Ergynutril Vegan chocolade-hazelnoot",
    "200765": "Ergyomega 3", "200767": "Ergyomega 3", "200766": "Ergyomega 3-6-9",
    "962580": "Ergypaine Plus", "202555": "Ergyphilus ATB", "200208": "Ergyphilus Confort",
    "201316": "Ergyphilus Fem", "202078": "Ergyphilus Flash", "201759": "Ergyphilus GST",
    "938616": "Ergyphilus Plus", "202556": "Ergyphilus Plus Defens", "290660": "Ergyprotect Confort",
    "916827": "Ergysleep Melatonine", "289502": "Ergysleep Phyto", "937347": "Ergysport Oligo",
    "937348": "Ergysport Recup", "937349": "Ergysport Regen citroen",
    "937350": "Ergysport Regen exotische vruchten", "202079": "Ergystress Activ",
    "202973": "Ergystress Phytomineral", "201758": "Ergystress Relax", "201716": "Ergytonic Intense",
    "289503": "Ergytonic Multicebe", "289504": "Ergytonic Phytomineral", "962602": "Green'Flor",
    "962603": "My'Cokyl", "962609": "Oligomax mangaan-koper", "962613": "Oligomax zink-silicium",
}
INHOUD: dict[str, str] = {
    "937329": "15 kauwtabletten", "284243": "16 sachets", "937336": "12 kauwblokjes", "947684": "20 sticks",
    "202078": "4 sticks", "287245": "20 sachets", "937347": "250 Milliliter",
}

# Meer maten of smaken op één pagina: {artikelnr: stukje van de bestandsnaam van de juiste foto}.
# Staat die foto er niet (meer) bij, dan de foto van Holland Pharma: nooit zomaar een andere maat.
FOTO: dict[str, str] = {
    "937329": "633d62e6aa6a5", "937334": "64f990e20a5b4", "937337": "ERGYMAG-45-", "962574": "ERGYMAG-90-",
    "962573": "ERGYMAG-180-", "200765": "ERGYOMEGA-3-06", "200767": "ERGYOMEGA-3-180", "937342": "cacao",
    "937343": "vanille", "937349": "Citron", "937350": "Exotique", "962576": "ERGYNATAL-06",
}
FOTO_HP = {"962602"}          # Green'Flor: de merksite toont nog de oude pot
# Smaken: (kolomkop in de tabel, kop in de ingrediëntenlijst)
SMAAK: dict[str, tuple[str, str]] = {
    "937342": ("Cacao", "Cacaosmaak"), "937343": ("Vanille", "Vanillesmaak"),
    "937349": ("Citroen", "Citroen"), "937350": ("Exotische vruchten", "Exotische vruchten"),
}
_SMAAKKOP = re.compile(r"\s*\b(Cacaosmaak|Vanillesmaak|Citroen|Exotische vruchten)\s*:\s*")

# ── Correcties op de Nederlandse pagina's (bron: de Franse en Belgische pagina van hetzelfde product) ──

# Samenstelling ontbreekt of staat in het Frans op de Nederlandse pagina.
SAMENSTELLING: dict[str, list[list[str]]] = {
    "ergymeno-confort": [
        ["", "Per 2 capsules", "Referentie-innames"], ["Extract van salie", "375 mg", "-"],
        ["Extract van hop", "100 mg", "-"], ["GABA", "70 mg", "-"], ["Magnesium", "56 mg", "15%"],
        ["Zink", "6 mg", "60%"], ["Koper", "0,15 mg", "15%"], ["Selenium", "33 µg", "60%"],
        ["Chroom", "24 µg", "60%"], ["Vitamine B1", "1,1 mg", "100%"], ["Vitamine B2", "1,4 mg", "100%"],
        ["Vitamine B3", "16 mg", "100%"], ["Vitamine B5", "6 mg", "100%"], ["Vitamine B6", "1,4 mg", "100%"],
        ["Gemethyleerde vitamine B9", "200 µg", "100%"]],
    "ergy-d": [["", "Per druppel", "Referentie-innames"], ["Vitamine D3", "5 µg (200 IE)", "100%"],
               ["Vitamine E", "1,8 mg", "15%"]],
    "ergy-d-plus": [["", "Per druppel", "Referentie-innames"], ["Vitamine D3", "20 µg (800 IE)", "400%"],
                    ["Vitamine E", "1,8 mg", "15%"]],
}
# Rijen die vóór de (voedingswaarde)tabel horen.
SAMENSTELLING_VOORAF: dict[str, list[list[str]]] = {
    "ergyfibral": [["", "Per 2 blokjes", "Referentie-innames"], ["Havervezels", "5,5 g", "-"],
                   ["Pruimenpasta", "4,4 g", "-"], ["Fructo-oligosachariden (FOS)", "4,2 g", "-"],
                   ["Rabarberpasta", "4 g", "-"], ["Extract van kamille", "500 mg", "-"],
                   ["Extract van groene anijs", "200 mg", "-"], ["L-glutamine", "60 mg", "-"],
                   ["Magnesium", "114 mg", "30%"]],
}
# Ergy D Plus: de Nederlandse pagina noemt nog de oude olie (koolzaad); Frankrijk en België de huidige, en die
# past ook bij de 1,8 mg vitamine E per druppel.
INGREDIENTEN: dict[str, str] = {
    "ergy-d-plus": "Oleïnezonnebloemolie (Helianthus annuus L.) [EU-oorsprong], vitamine E (D-alfa-tocoferylacetaat), "
                   "vitamine D3 (cholecalciferol) uit lanoline.",
}
# Eén cel fout: {pagina: (naam, fout, goed)}. Frans én Belgisch noemen 1000 mg.
CEL: dict[str, tuple[str, str, str]] = {"ergyprotect-confort": ("L-glutamine", "100 mg", "1000 mg")}
# Ergy D Plus: Frankrijk en de Nederlandse pagina van Ergy D zeggen 11 jaar, de eigen pagina 10.
REGEL: dict[str, tuple[str, str]] = {"ergy-d-plus": ("vanaf 10 jaar", "vanaf 11 jaar")}

_ASTER = "in het bijzonder voor planten uit de familie van de Asteraceae"
_LAMI = "in het bijzonder voor planten uit de familie van de Lamiaceae"
_ZWANGER = "Afgeraden voor zwangere vrouwen en vrouwen die borstvoeding geven"
_ADVIES = "Het advies van een gezondheidsprofessional is aanbevolen"
# Vervangt de Nederlandse voorzorgen: ontbreekt, onleesbaar, of soepeler dan Frankrijk of België.
VOORZORGEN: dict[str, list[str]] = {
    "ergymeno-confort": [
        "Alleen voor volwassenen. " + _ZWANGER + " (hop en salie) en bij een persoonlijke of familiaire "
        "voorgeschiedenis van hormoonafhankelijke kanker (hop)."],
    "ergy-d-plus": ["Vanaf 11 jaar. Voor jongere kinderen is Ergy D beter geschikt.",
                    _ADVIES + " voor zwangere vrouwen en vrouwen die borstvoeding geven."],
    "oligomax-zinc-silicium": ["Vanaf 3 jaar. Afgeraden voor zwangere vrouwen (bamboe)."],
    "ergyepur": [
        "Alleen voor volwassenen (boldo, mariadistel). " + _ZWANGER + " (boldo, artisjok, mariadistel). Niet "
        "gebruiken bij obstructie van de galwegen (artisjok, boldo) of bij een bekende kruisallergie, " + _ASTER +
        " (mariadistel, artisjok)."],
    "ergycranberryl": [
        "Vanaf 12 jaar (heermoes, guldenroede). " + _ZWANGER + ". Niet gebruiken bij hart- of nierfalen met oedeem "
        "(heermoes, guldenroede) of bij een bekende kruisallergie, " + _ASTER + " (guldenroede)."],
    "mycokyl": [
        "Alleen voor volwassenen. Niet langer dan 14 dagen gebruiken. Niet gebruiken tijdens zwangerschap en "
        "borstvoeding, of bij gelijktijdig gebruik van antistollingsmiddelen of bloedplaatjesremmers (knoflook).",
        "Dit product bevat essentiële oliën: vraag het advies van een arts of apotheker bij gebruik van orale "
        "antidiabetica of bij bloedstollingsstoornissen.",
        "Afgeraden bij maag- of slokdarmaandoeningen, bij gebruik van geneesmiddelen die de lever kunnen "
        "belasten, bij een allergie voor een van de bestanddelen, of bij een bekende kruisallergie voor "
        "Perubalsem (kruidnagel) of planten uit de familie van de Lamiaceae (tijm)."],
    "ergysterol-plus": [
        "Alleen voor volwassenen (knoflook). Niet gebruiken tijdens zwangerschap en borstvoeding (knoflook), of bij "
        "een behandeling met antiretrovirale geneesmiddelen, antistollingsmiddelen of bloedplaatjesremmers "
        "(knoflook). De pot bevat een droogmiddel dat niet mag worden ingenomen."],
    "ergycartil-flex": [
        "Alleen voor volwassenen. " + _ZWANGER + ", voor personen met (beginnende) diabetes of astma, bij een "
        "behandeling met vitamine K-antagonisten, bij een voedselallergie voor schaaldieren of insecten, en voor "
        "wie let op de inname van natrium, kalium of calcium (glucosamine en chondroïtine)."],
}
# Komt erbij; staat niet op de Nederlandse pagina.
EXTRA: dict[str, list[str]] = {
    "oligomax-selenium": ["Vanaf 3 jaar."], "oligomax-molybdene": ["Vanaf 3 jaar."],
    "ergykid-harmony": ["Vanaf 3 jaar."], "ergyfosforyl": ["Vanaf 6 jaar."], "ergypaine-plus": ["Vanaf 12 jaar."],
    "ergyonagre": ["Vanaf 12 jaar. " + _ZWANGER + "."],
    "ergycartil-fort": [_ADVIES + " bij gelijktijdig gebruik van medicijnen (kurkuma)."],
    "ergyosteo-plus": [_ADVIES + " voor zwangere vrouwen en vrouwen die borstvoeding geven. De pot bevat een "
                       "droogmiddel dat niet mag worden ingenomen."],
    "ergyphytum": [_ADVIES + " (brandnetel)."], "ergysil-solution": ["Alleen voor volwassenen (brandnetel)."],
    "ergygast": [_ZWANGER + " (kamille, rozemarijn). Niet gebruiken bij een bekende kruisallergie, " + _ASTER +
                 " (kamille)."],
    "ergydigest": ["Niet gebruiken bij een bekende kruisallergie, " + _ASTER + " (kliskruid, artisjok)."],
    "ergymunyl": [_ADVIES + " bij aanleg voor allergieën."],
    "oligomax-jodium": [_ADVIES + " bij een behandeling met schildklierhormonen."],
    "ergyfemina": ["Afgeraden bij een persoonlijke of familiaire voorgeschiedenis van borstkanker. Niet gebruiken "
                   "bij een bekende kruisallergie, " + _LAMI + " (tijm)."],
    # alleen op de pagina van Holland Pharma
    "ergymeno-zen": ["Niet gebruiken bij een allergie voor pollen."],
    "ergycalm": ["Niet geschikt voor kinderen jonger dan 3 jaar."],
}

# Taal- en tikfouten op de Nederlandse pagina's. 'La prise doit être ponctuelle' is daar vertaald als
# 'De inname dient stipt te gebeuren'; bedoeld is: alleen af en toe (Belgische pagina Ergysleep Melatonine).
_HERSTEL = [(re.compile(a), b) for a, b in (
    ("­", ""), (r"\s*®", ""), ("μ", "µ"), (r"knofl ook", "knoflook"), (r"offi cinalis", "officinalis"),
    (r"insuffi ciëntie", "insufficiëntie"), (r"voorvegetarische", "voor vegetarische"),
    (r"extrait de saffraan", "extract van saffraan"),
    (r"Ingrédients végétaux origine UE\.", "Plantaardige ingrediënten van EU-oorsprong."),
    (r"Extrakte französischen Ursprungs\.", "Extracten van Franse oorsprong."),
    (r"Acide éicosapentaénoïque\s+Eicosapentaeenzuur", "eicosapentaeenzuur"),
    (r"Acide docosahexaénoïque\s+Docosahexaeenzuur", "docosahexaeenzuur"),
    (r"Lactobacilles et Bifidobactéries", "Lactobacillen en bifidobacteriën"), (r"\bmilliards?\b", "miljard"),
    (r"\bmiljiard\b", "miljard"), (r"\bmilijoen\b", "miljoen"), (r"\bKopper\b", "Koper"), (r"\bIjzer\b", "IJzer"),
    (r"(\d)(mg|µg|ml)\b", r"\1 \2"), (r"\bUI\b", "IE"), (r"\[UE oorsprong\]|\[oorsprong UE\]", "[EU-oorsprong]"),
    (r"van UE oorsprong", "van EU-oorsprong"), (r"Alliumursinum", "Allium ursinum"), (r"lancealota", "lanceolata"),
    (r"\b[Bb]lasswier\b", "blaaswier"), (r"ascorbidzuur", "ascorbinezuur"), (r"bortsvoeding", "borstvoeding"),
    (r"\bPampelmoes\b", "Pompelmoes"), (r"De doosje", "De verpakking"), (r"Chrondroïtine", "Chondroïtine"),
    (r"De inname dient stipt te gebeuren\.", "Alleen incidenteel gebruiken."),
    (r"aanbevolen vóór zwangere vrouwen voor elke suppletie", "aanbevolen voor zwangere vrouwen, vóór elke suppletie"),
    (r"in de licham aanwezig", "in het lichaam aanwezig"), (r"Refer[a-z]+-\s?[Il]nn?ames", "Referentie-innames"),
    (r"\bNiewe aroma\b", "Nieuw aroma"), (r"\bNiewe\b", "Nieuwe"), (r"\bkliskuid\b", "kliskruid"),
    (r"(?<=[a-z]{3})\.(?=[A-Z][a-z])", ". "), (r"ERGYPHILUSassortiment", "Ergyphilus-assortiment"),
    (r"Ergypaïne", "Ergypaine"), (r"Multicébé", "Multicebe"), (r"\bPapaye extract", "Extract van papaja"),
    # merknamen in hoofdletters → zoals in de titel
    (r"\bBi-ORTHOX\b", "Bi-Orthox"), (r"\bACEROL\b", "Acerol"), (r"MY[’']COKYL", "My'Cokyl"),
    (r"GREEN[’']FLOR", "Green'Flor"), (r"\bREGEN[’']?(?=\s)", "Regen"))]
_NAAM = re.compile(r"\b(?:ERGY[A-ZÉÏi]*|OL[iI]GOMAX)\b")

_VAK = {"description": "omschrijving", "composition": "samenstelling", "tips": "gebruik",
        "precautions": "voorzorgen"}
# Allergenen in de ingrediëntenlijst in hoofdletters (EU 1169/2011 art. 21), zoals Holland Pharma het ook doet.
_ALLERGEEN = re.compile(r"\bvis(?=gelatine)|\bsoja(?=lecithine)|\b(?:vissen|vis|melk|soja|gluten|ei|mosterd|selderie|"
                        r"sesam|schaalvruchten|schaaldieren|weekdieren|sulfieten|walnoot)\b")
_STANDAARD = re.compile(r"^(Het product is geen vervanging|De aanbevolen dagelijkse hoeveelheid|Vervangt |"
                        r"Te gebruiken in het kader)", re.I)
# Niet in de omschrijving: resten van de webpagina, uitslagen van consumententests en uiterlijk-beloftes.
_INTRO_WEG = re.compile(r"^(Bloc builder|De juiste producten kiezen|www\.|Voor formules die u nergens)|"
                        r"\d\s?% (was tevreden|van de consumenten)|Doeltreffendheidstest|Gebruikerstest|\bPAOT\b|"
                        r"cellulitis|vetkussentjes", re.I)
_BEWAREN = re.compile(r"\bbewaren\b|\bbewaard\b|\bhoudbaar\b", re.I)


def _herstel(t: str) -> str:
    for a, b in _HERSTEL:
        t = a.sub(b, t)
    return _NAAM.sub(lambda m: m.group(0).capitalize(), t)


def _regels(fragment: str) -> list[str]:
    f = re.sub(r"<(style|script|svg)\b.*?</\1>", " ", fragment, flags=re.S | re.I)
    f = re.sub(r"<!--.*?-->", " ", f, flags=re.S)
    f = re.sub(r"\s+", " ", f)
    f = re.sub(r"<br\s*/?>|</?(p|li|tr|h\d|ul|div|table)\b[^>]*>", "\n", f, flags=re.I)
    f = html.unescape(re.sub(r"<[^>]+>", "", f)).replace("\xa0", " ")
    return [r for r in (re.sub(r"\s+", " ", _herstel(x)).strip() for x in f.split("\n")) if r]


def _tabellen(fragment: str) -> list[list[list[str]]]:
    uit = []
    for t in re.findall(r"<table.*?</table>", fragment, re.S | re.I):
        rijen = [[_herstel("\n".join(_regels(c))) for c in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", r, re.S | re.I)]
                 for r in re.findall(r"<tr\b[^>]*>(.*?)</tr>", t, re.S | re.I)]
        rijen = [r for r in rijen if any(r)]
        if rijen:
            uit.append(rijen)
    return uit


def _vakken(pagina: str) -> dict[str, str]:
    """De uitklapvakken onder 'productAccordion', op hun id (description, composition, tips, precautions)."""
    begin = pagina.find('id="productAccordion"')
    if begin < 0:
        return {}
    eind = pagina.find("Ons advies op het gebied van", begin)
    blok = pagina[begin:eind if eind > 0 else len(pagina)]
    plek = sorted((m.start(), k) for k in _VAK for m in [re.search(rf'<div\b[^>]*\bid="{k}"[^>]*>', blok)] if m)
    uit = {}
    for i, (start, k) in enumerate(plek):
        stuk = blok[blok.find(">", start) + 1:plek[i + 1][0] if i + 1 < len(plek) else len(blok)]
        # tot aan de kop (h2 met knop) van het volgende vak
        uit[_VAK[k]] = re.split(r'<h2\b[^>]*id="flush-heading', stuk)[0]
    return uit


def lees(pagina: str) -> dict:
    """Eén productpagina → etiketvelden (tekst van de bron, taalfouten hersteld)."""
    h1 = re.findall(r"<h1\b[^>]*>(.*?)</h1>(.*?)(?=<h1\b|id=\"productAccordion\")", pagina, re.S)
    p: dict = {"naam": " ".join(_regels(h1[-1][0])) if h1 else ""}
    kort = re.split(r"wire:snapshot|id=\"conditioning-select\"", h1[-1][1])[0] if h1 else ""
    kort = [r for r in _regels(re.sub(r"<[^>]*$", "", kort)) if len(r) > 2][:1]
    v = _vakken(pagina)
    lang = _regels(v.get("omschrijving", ""))
    # 'Wanneer is het product aanbevolen?' noemt klachten en aandoeningen: niet voor een winkeltekst.
    stop = next((i for i, r in enumerate(lang) if r.lower().startswith("wanneer is het product")), len(lang))
    p["intro"] = [r for r in kort + lang[:stop] if not _INTRO_WEG.search(r)]
    s = v.get("samenstelling", "")
    p["samenstelling"] = _tabellen(s)
    na = re.split(r"<h5\b[^>]*>\s*Ingredi[^<]*</h5>", s, maxsplit=1)
    p["ingredienten"] = " ".join(_regels(na[1])) if len(na) > 1 else ""
    p["gebruik"] = _regels(v.get("gebruik", ""))
    p["voorzorgen"] = [r for r in _regels(v.get("voorzorgen", "")) if not _STANDAARD.match(r)]
    gal = pagina[:max(pagina.find('id="productAccordion"'), 0)]
    fotos = (html.unescape(u) for u in re.findall(
        r'(?:src|data-src)="(https://nutergia\.ams3\.digitaloceanspaces\.com/production/[^"]+)"', gal))
    p["fotos"] = list(dict.fromkeys(re.sub(r"-square\.webp$", "-square-1000.webp", u) for u in fotos))
    return p


def haal_alles(s, artikelen: list[str]) -> dict[str, dict]:
    """{pagina: etiket} voor de gekoppelde artikelen. STOP als te veel pagina's niet te lezen zijn
    (site omgebouwd): dan blijft de vorige add-feed staan."""
    paginas = list(dict.fromkeys(KOPPEL[a] for a in artikelen if a in KOPPEL))
    uit, mis = {}, []
    for pagina in paginas:
        try:
            r = s.get(BASIS + pagina, timeout=60)
            r.raise_for_status()
            e = lees(r.text)
        except Exception as fout:                      # één pagina weg is geen ramp, tien wel
            e = {}
            print(f"   nutergia.com {pagina}: {type(fout).__name__}")
        if e.get("ingredienten") and e.get("gebruik"):
            uit[pagina] = e
        else:
            mis.append(pagina)
        time.sleep(0.6)
    if mis:
        print(f"   nutergia.com zonder leesbaar etiket: {', '.join(mis)}")
    if paginas and len(mis) * 100 > 15 * len(paginas):
        raise SystemExit(f"STOP: {len(mis)} van de {len(paginas)} pagina's op nutergia.com niet te lezen. "
                         "Vorige add-feed blijft staan.")
    return uit


_WAARDE = re.compile(r"<?\s?\d[\d.,]*\s?(?:mg|µg|g|kJ|kcal)\b")


def _splits(rij: list[str]) -> list[list[str]]:
    """'Vetstoffen / waarvan verzadigd' staan in één rij met twee waarden: twee rijen van maken.
    Lukt dat niet eenduidig, dan blijft het één rij."""
    namen = rij[0].split("\n")
    waarden = [_WAARDE.findall(c) for c in rij[1:]]
    if len(namen) < 2 or not waarden or any(len(w) != len(namen) for w in waarden):
        return [[c.replace("\n", " ") for c in rij]]
    return [[naam] + [w[i].strip() for w in waarden] for i, naam in enumerate(namen)]


def _samenstelling(artikel: str, slug: str, tabellen: list[list[list[str]]]) -> list[list[str]]:
    rijen = SAMENSTELLING.get(slug) or [r for t in tabellen for r in t]
    rijen = [r for r in rijen if not (len([c for c in r if c]) == 1 and r[0].startswith("*Referentie"))]
    if artikel in SMAAK and rijen:
        kop = SMAAK[artikel][0]
        k = next((i for i, c in enumerate(rijen[0]) if c.lower().startswith(kop.lower())), None)
        if k is None:
            raise SystemExit(f"STOP: smaak '{kop}' staat niet meer in de tabel van {slug}.")
        ri = next((i for i, c in enumerate(rijen[0]) if c.lower().startswith("referentie")), None)
        rijen = [[r[0], r[k] if len(r) > k else ""] + ([r[ri] if len(r) > ri else ""] if ri else []) for r in rijen]
        rijen[0] = ["", "Per 30 g"] + (["Referentie-innames"] if ri else [])
    if slug in CEL:
        naam, fout, goed = CEL[slug]
        rijen = [[r[0]] + [goed if c == fout else c for c in r[1:]] if r[0] == naam else r for r in rijen]
    return SAMENSTELLING_VOORAF.get(slug, []) + [s for r in rijen for s in _splits(r)]


def _ingredienten(artikel: str, tekst: str) -> str:
    if artikel in SMAAK:
        delen = _SMAAKKOP.split(tekst)                 # [voor, kop1, tekst1, kop2, tekst2]
        per_smaak = dict(zip(delen[1::2], delen[2::2]))
        if SMAAK[artikel][1] not in per_smaak:
            raise SystemExit(f"STOP: ingrediënten van smaak '{SMAAK[artikel][1]}' niet gevonden ({artikel}).")
        tekst = per_smaak[SMAAK[artikel][1]]
    return _ALLERGEEN.sub(lambda m: m.group(0).upper(), tekst.strip())


def _foto(p: dict, fotos: list[str]) -> list[str]:
    hp_foto = [p["foto"]] if p.get("foto") else []
    if p["artikel"] in FOTO_HP and hp_foto:
        return hp_foto
    if p["artikel"] in FOTO:
        fotos = [f for f in fotos if FOTO[p["artikel"]] in f]
    return [quote(f, safe=":/%") for f in fotos[:1]] or hp_foto


def verrijk(p: dict, bron: dict[str, dict]) -> dict:
    """Holland Pharma-product + etiket van nutergia.com. Prijs, voorraad en EAN blijven van Holland
    Pharma. Geen koppeling of geen leesbare pagina → het product blijft zoals het was."""
    pagina = KOPPEL.get(p["artikel"], "")
    e = bron.get(pagina)
    if not e:
        return p
    slug = pagina.split("/")[-1]
    uit = dict(p)
    uit["omschrijving"] = OMSCHRIJVING.get(p["artikel"], p["omschrijving"])
    uit["inhoud"] = INHOUD.get(p["artikel"], p["inhoud"])
    uit["intro"] = e["intro"]
    uit["samenstelling"] = _samenstelling(p["artikel"], slug, e["samenstelling"])
    uit["ingredienten"] = INGREDIENTEN.get(slug) or _ingredienten(p["artikel"], e["ingredienten"])
    # 'Gebruiks-/Conserveringsadvies' is één vak: zinnen over bewaren apart.
    gebruik, bewaren = [], []
    for regel in e["gebruik"]:
        if slug in REGEL:
            regel = regel.replace(*REGEL[slug])
        zinnen = re.split(r"(?<=[.!])\s+(?=[A-Z])", regel)
        bewaar = [z for z in zinnen if _BEWAREN.search(z)]
        rest = " ".join(z for z in zinnen if z not in bewaar)
        bewaren += bewaar
        if rest and not rest.startswith("Hoe dient"):
            gebruik.append(rest)
    voorzorg = VOORZORGEN.get(slug) or e["voorzorgen"]
    uit["gebruik"] = "\n".join(dict.fromkeys(gebruik + voorzorg + EXTRA.get(slug, [])))
    uit["bewaren"] = " ".join(z if z.endswith(".") else z + "." for z in bewaren) or p.get("bewaren", "")
    uit["standaard"] = STANDAARD
    uit["dieet"] = []
    uit["verantwoordelijk"] = VERANTWOORDELIJK
    uit["fotos"] = _foto(p, e["fotos"])
    uit["verrijkt"] = True
    return uit
