"""Elsewhere MCP server: search VIE job offers by keyword, country, city or category.

Read-only. The data is the public CSV published by Elsewhere, my job monitoring tool.
"""
import csv
import io
import re
import time
import unicodedata
from collections import Counter

import httpx
from fastmcp import FastMCP

CSV_URL = "https://raw.githubusercontent.com/boblikesalice/Elsewhere-dashboard/main/all_offers.csv"
CACHE_SECONDS = 600
MAX_LIMIT = 50

mcp = FastMCP(
    "elsewhere",
    instructions=(
        "Search VIE job offers (French international volunteer program) collected by "
        "Elsewhere. Use list_countries or list_categories to see what exists, then "
        "search_offers. Country, city and category names work in English or French."
    ),
)


# ---------------------------------------------------------------- text helpers

def norm(text: str) -> str:
    """Lowercase, strip accents, turn punctuation into spaces."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9&+]+", " ", text).strip()


def has_word(text: str, phrase: str) -> bool:
    """True if phrase appears in text as whole words (both normalized)."""
    return bool(phrase) and f" {phrase} " in f" {text} "


def has_prefix(text: str, word: str) -> bool:
    """True if a word of text starts with word (so 'develop' finds 'developer')."""
    return bool(word) and f" {word}" in f" {text}"


# ---------------------------------------------------------------- countries

# Canonical English name: other names and spellings (English, French, local).
COUNTRIES = {
    "France": ["france", "francia"],
    "United States": ["united states", "united states of america", "usa", "us", "etats unis", "etat unis", "america", "amerique"],
    "Canada": ["canada"],
    "Mexico": ["mexico", "mexique", "mexicana"],
    "Brazil": ["brazil", "bresil", "brasil"],
    "Argentina": ["argentina", "argentine"],
    "Chile": ["chile", "chili"],
    "Colombia": ["colombia", "colombie"],
    "Peru": ["peru", "perou"],
    "Dominican Republic": ["dominican republic", "republique dominicaine"],
    "United Kingdom": ["united kingdom", "uk", "royaume uni", "england", "angleterre", "scotland", "ecosse", "great britain", "grande bretagne"],
    "Ireland": ["ireland", "irlande"],
    "Germany": ["germany", "allemagne", "deutschland"],
    "Belgium": ["belgium", "belgique", "belgie"],
    "Netherlands": ["netherlands", "pays bas", "holland", "hollande", "nederland"],
    "Luxembourg": ["luxembourg"],
    "Switzerland": ["switzerland", "suisse", "schweiz", "svizzera"],
    "Austria": ["austria", "autriche", "osterreich"],
    "Italy": ["italy", "italie", "italia"],
    "Spain": ["spain", "espagne", "espana"],
    "Portugal": ["portugal"],
    "Sweden": ["sweden", "suede", "sverige"],
    "Norway": ["norway", "norvege", "norge"],
    "Denmark": ["denmark", "danemark", "danmark"],
    "Finland": ["finland", "finlande"],
    "Poland": ["poland", "pologne", "polska"],
    "Czech Republic": ["czech republic", "czechia", "republique tcheque", "tchequie"],
    "Slovakia": ["slovakia", "slovaquie"],
    "Hungary": ["hungary", "hongrie"],
    "Romania": ["romania", "roumanie"],
    "Bulgaria": ["bulgaria", "bulgarie"],
    "Greece": ["greece", "grece"],
    "Turkey": ["turkey", "turquie", "turkiye"],
    "Morocco": ["morocco", "maroc"],
    "Tunisia": ["tunisia", "tunisie"],
    "Algeria": ["algeria", "algerie"],
    "Egypt": ["egypt", "egypte"],
    "Ivory Coast": ["ivory coast", "cote d ivoire", "cote divoire"],
    "Senegal": ["senegal"],
    "Nigeria": ["nigeria"],
    "Kenya": ["kenya"],
    "South Africa": ["south africa", "afrique du sud"],
    "Mozambique": ["mozambique"],
    "Zimbabwe": ["zimbabwe"],
    "Rwanda": ["rwanda"],
    "Congo": ["congo", "republic of the congo"],
    "Madagascar": ["madagascar"],
    "United Arab Emirates": ["united arab emirates", "emirats arabes unis", "uae", "eau"],
    "Saudi Arabia": ["saudi arabia", "arabie saoudite"],
    "Qatar": ["qatar"],
    "Israel": ["israel"],
    "Lebanon": ["liban"],
    "India": ["india", "inde"],
    "Bangladesh": ["bangladesh"],
    "China": ["china", "chine"],
    "Hong Kong": ["hong kong"],
    "Taiwan": ["taiwan"],
    "Japan": ["japan", "japon"],
    "South Korea": ["south korea", "korea", "coree du sud", "coree", "korea republic of"],
    "Singapore": ["singapore", "singapour"],
    "Malaysia": ["malaysia", "malaisie"],
    "Thailand": ["thailand", "thailande"],
    "Vietnam": ["vietnam", "viet nam"],
    "Indonesia": ["indonesia", "indonesie"],
    "Philippines": ["philippines"],
    "Kazakhstan": ["kazakhstan"],
    "Mongolia": ["mongolia", "mongolie"],
    "Turkmenistan": ["turkmenistan"],
    "Australia": ["australia", "australie"],
    "New Zealand": ["new zealand", "nouvelle zelande"],
}

# French name shown next to the English one, and searchable.
FRENCH = {
    "United States": "Etats-Unis", "Mexico": "Mexique", "Brazil": "Brésil", "Chile": "Chili",
    "Colombia": "Colombie", "Peru": "Pérou", "United Kingdom": "Royaume-Uni", "Ireland": "Irlande",
    "Germany": "Allemagne", "Belgium": "Belgique", "Netherlands": "Pays-Bas", "Switzerland": "Suisse",
    "Austria": "Autriche", "Italy": "Italie", "Spain": "Espagne", "Sweden": "Suède",
    "Norway": "Norvège", "Denmark": "Danemark", "Finland": "Finlande", "Poland": "Pologne",
    "Czech Republic": "République tchèque", "Slovakia": "Slovaquie", "Hungary": "Hongrie",
    "Romania": "Roumanie", "Bulgaria": "Bulgarie", "Greece": "Grèce", "Turkey": "Turquie",
    "Morocco": "Maroc", "Tunisia": "Tunisie", "Algeria": "Algérie", "Egypt": "Egypte",
    "Ivory Coast": "Côte d'Ivoire", "South Africa": "Afrique du Sud", "United Arab Emirates": "Emirats arabes unis",
    "Saudi Arabia": "Arabie saoudite", "Lebanon": "Liban", "India": "Inde", "China": "Chine",
    "Japan": "Japon", "South Korea": "Corée du Sud", "Singapore": "Singapour", "Malaysia": "Malaisie",
    "Thailand": "Thaïlande", "Indonesia": "Indonésie", "Mongolia": "Mongolie", "Australia": "Australie",
    "New Zealand": "Nouvelle-Zélande", "Dominican Republic": "République dominicaine",
}

# Two-letter codes seen after a comma, e.g. "Hennigsdorf, DE".
CODES = {
    "FR": "France", "DE": "Germany", "BE": "Belgium", "NL": "Netherlands", "ES": "Spain",
    "IT": "Italy", "PT": "Portugal", "GB": "United Kingdom", "UK": "United Kingdom",
    "IE": "Ireland", "SE": "Sweden", "NO": "Norway", "DK": "Denmark", "CH": "Switzerland",
    "AT": "Austria", "PL": "Poland", "RO": "Romania", "CZ": "Czech Republic", "HU": "Hungary",
    "CN": "China", "JP": "Japan", "MX": "Mexico", "CA": "Canada", "CI": "Ivory Coast",
    "CIV": "Ivory Coast", "MG": "Madagascar", "US": "United States", "USA": "United States",
}
US_STATES = set(
    "AL AK AZ AR CO CT FL GA HI ID IL IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY "
    "NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
)

# City groups: every name of a city, and its country. The first name is shown.
CITIES = [
    (["new york", "nyc", "brooklyn", "manhattan"], "United States"),
    (["los angeles"], "United States"), (["san francisco"], "United States"),
    (["chicago"], "United States"), (["boston"], "United States"), (["houston"], "United States"),
    (["dallas", "irving"], "United States"), (["denver"], "United States"), (["miami"], "United States"),
    (["philadelphia", "philadelphie"], "United States"), (["washington"], "United States"),
    (["atlanta", "cumming"], "United States"), (["reno"], "United States"),
    (["lombard"], "United States"),
    (["montreal"], "Canada"), (["toronto"], "Canada"), (["vancouver"], "Canada"),
    (["saint bruno", "st bruno"], "Canada"), (["thunder bay"], "Canada"), (["quebec"], "Canada"),
    (["mexico city", "ciudad de mexico"], "Mexico"), (["san luis potosi"], "Mexico"),
    (["monterrey", "apodaca"], "Mexico"), (["puebla"], "Mexico"),
    (["sao paulo"], "Brazil"), (["rio de janeiro"], "Brazil"), (["bogota"], "Colombia"),
    (["buenos aires"], "Argentina"), (["santiago"], "Chile"),
    (["paris"], "France"), (["boulogne billancourt"], "France"), (["massy"], "France"),
    (["nanterre"], "France"), (["meudon"], "France"), (["cergy"], "France"),
    (["sophia antipolis"], "France"), (["lyon"], "France"), (["toulouse"], "France"),
    (["london", "londres"], "United Kingdom"), (["manchester"], "United Kingdom"),
    (["bristol"], "United Kingdom"), (["harrogate"], "United Kingdom"), (["gatwick"], "United Kingdom"),
    (["dublin"], "Ireland"), (["tuam"], "Ireland"),
    (["berlin"], "Germany"), (["munich", "munchen", "muenchen"], "Germany"),
    (["frankfurt", "francfort"], "Germany"), (["hamburg", "hambourg"], "Germany"),
    (["stuttgart"], "Germany"), (["dusseldorf"], "Germany"), (["cologne", "koln"], "Germany"),
    (["bietigheim bissingen"], "Germany"), (["donauworth"], "Germany"), (["wemding"], "Germany"),
    (["neuses"], "Germany"), (["hennigsdorf"], "Germany"), (["salzgitter"], "Germany"),
    (["brussels", "bruxelles", "brussel"], "Belgium"), (["charleroi"], "Belgium"), (["uccle"], "Belgium"),
    (["amsterdam"], "Netherlands"), (["rotterdam"], "Netherlands"), (["hilversum"], "Netherlands"),
    (["the hague", "la haye", "den haag"], "Netherlands"),
    (["luxembourg"], "Luxembourg"),
    (["geneva", "geneve", "genf"], "Switzerland"), (["zurich"], "Switzerland"),
    (["lausanne"], "Switzerland"), (["basel", "bale"], "Switzerland"), (["nyon"], "Switzerland"),
    (["vienna", "vienne", "wien"], "Austria"),
    (["milan", "milano"], "Italy"), (["rome", "roma"], "Italy"), (["turin", "torino"], "Italy"),
    (["naples", "napoli"], "Italy"), (["bologna", "bologne"], "Italy"),
    (["madrid", "getafe", "fuenlabrada"], "Spain"), (["barcelona", "barcelone"], "Spain"),
    (["seville", "sevilla", "seville"], "Spain"), (["valencia", "valence"], "Spain"),
    (["lisbon", "lisbonne", "lisboa", "oeiras", "alges"], "Portugal"), (["porto"], "Portugal"),
    (["stockholm"], "Sweden"), (["gothenburg", "goteborg"], "Sweden"),
    (["oslo"], "Norway"), (["copenhagen", "copenhague", "kobenhavn"], "Denmark"),
    (["helsinki"], "Finland"), (["warsaw", "varsovie", "warszawa"], "Poland"),
    (["krakow", "cracovie"], "Poland"), (["prague", "praha"], "Czech Republic"),
    (["presov"], "Slovakia"), (["budapest"], "Hungary"), (["veszprem"], "Hungary"), (["gyor"], "Hungary"),
    (["bucharest", "bucarest"], "Romania"), (["cluj napoca"], "Romania"),
    (["istanbul"], "Turkey"), (["athens", "athenes"], "Greece"),
    (["casablanca"], "Morocco"), (["rabat"], "Morocco"), (["tunis"], "Tunisia"),
    (["cairo", "le caire"], "Egypt"), (["abidjan"], "Ivory Coast"), (["dakar"], "Senegal"),
    (["lagos"], "Nigeria"), (["nairobi"], "Kenya"), (["johannesburg"], "South Africa"),
    (["maputo"], "Mozambique"), (["antananarivo", "tananarive"], "Madagascar"),
    (["dubai", "dubai"], "United Arab Emirates"), (["abu dhabi"], "United Arab Emirates"),
    (["riyadh", "riyad"], "Saudi Arabia"), (["doha"], "Qatar"), (["beirut", "beyrouth"], "Lebanon"),
    (["bangalore", "bengaluru"], "India"), (["mumbai", "bombay"], "India"), (["chennai"], "India"),
    (["new delhi", "delhi", "noida", "greater noida"], "India"), (["pune"], "India"),
    (["ahmadabad", "ahmedabad"], "India"), (["nagpur"], "India"), (["dhaka"], "Bangladesh"),
    (["shanghai"], "China"), (["beijing", "pekin"], "China"), (["shenzhen"], "China"),
    (["tianjin"], "China"), (["changchun"], "China"), (["nanjing", "nankin"], "China"),
    (["hong kong"], "Hong Kong"), (["taipei"], "Taiwan"),
    (["tokyo"], "Japan"), (["osaka"], "Japan"), (["saitama", "kumagaya", "kohnan"], "Japan"),
    (["seoul"], "South Korea"), (["daegu", "taegu"], "South Korea"),
    (["gyeongju"], "South Korea"), (["geoje"], "South Korea"),
    (["singapore", "singapour"], "Singapore"), (["kuala lumpur"], "Malaysia"),
    (["bangkok"], "Thailand"), (["ho chi minh", "hanoi"], "Vietnam"), (["jakarta"], "Indonesia"),
    (["manila", "manille"], "Philippines"), (["almaty"], "Kazakhstan"),
    (["ulaanbaatar", "oulan bator"], "Mongolia"), (["ashgabat"], "Turkmenistan"),
    (["sydney", "parramatta"], "Australia"), (["melbourne"], "Australia"),
    (["brisbane", "wacol"], "Australia"), (["perth"], "Australia"),
    (["auckland"], "New Zealand"), (["wellington"], "New Zealand"),
]

COUNTRY_ALIAS = {}
for name, aliases in COUNTRIES.items():
    for alias in [name, *aliases, FRENCH.get(name, "")]:
        if alias and alias != "Lebanon":  # "LEBANON -OH-" is a US town
            COUNTRY_ALIAS[norm(alias)] = name
# Two-letter codes are too ambiguous in a free-text location, so they only
# count after a comma (see detect_countries); "us" and "uk" also work in queries.
for short in ("us", "uk", "uae", "eau"):
    COUNTRY_ALIAS.pop(short, None)
QUERY_COUNTRY_ALIAS = {**COUNTRY_ALIAS, "us": "United States", "uk": "United Kingdom",
                       "uae": "United Arab Emirates", "eau": "United Arab Emirates"}

CITY_NAMES = [([norm(n) for n in names], country) for names, country in CITIES]


def resolve_country(text: str) -> str | None:
    return QUERY_COUNTRY_ALIAS.get(norm(text))


def resolve_city(text: str) -> list[str]:
    """All names of the city the user typed, or just what they typed."""
    wanted = norm(text)
    for names, _ in CITY_NAMES:
        if wanted in names:
            return names
    return [wanted]


def detect_countries(location: str) -> list[str]:
    """Work out the country (or countries) of a free-text location."""
    text = norm(location)
    found = {c for alias, c in COUNTRY_ALIAS.items() if has_word(text, alias)}
    if not found:
        found = {c for names, c in CITY_NAMES if any(has_word(text, n) for n in names)}
    if not found:
        raw = location or ""
        if re.search(r"-\s*[A-Z]{2}\s*-", raw):  # "DENVER -CO-, ETATS-UNIS" style
            found.add("United States")
        tokens = [t.strip().upper() for t in re.split(r"[,/]", raw)[1:]]
        for token in tokens:
            if token in CODES:
                found.add(CODES[token])
        if not found and any(t in US_STATES for t in tokens):
            found.add("United States")
    return sorted(found)


# ---------------------------------------------------------------- categories

# Words in a job title. Uppercase entries must match in uppercase (acronyms).
CATEGORIES = {
    "Cybersecurity": ["cyber*", "information security", "it security", "security analyst",
                      "security engineer", "security officer", "security specialist", "securite informatique",
                      "securite des systemes", "securite de l information", "infosec", "SOC", "SSI",
                      "pentest*", "VOC", "vulnerab*", "GRC", "IAM"],
    "AI & Data": ["AI", "IA", "artificial intelligence", "intelligence artificielle", "data", "donnees",
                  "machine learning", "ML", "analytics", "BI", "quantitative"],
    "IT & Software": ["IT", "software", "logiciel*", "developer", "developpeur", "developpement java",
                      "informatique", "cloud", "devops", "digital*", "numerique", "systems", "systemes",
                      "network", "reseau*", "SAP", "ERP", "web", "full stack", "backend", "frontend",
                      "java", "angular", "wordpress", "QA", "service desk", "support technique",
                      "IT support", "automaticien", "application support", "application and development",
                      "administrator", "ICT"],
    "Finance & Banking": ["financ*", "accounting", "accountant", "comptab*", "controller", "controleur",
                          "controlling", "controle de gestion", "treasury", "tresorerie", "investment*",
                          "banking", "portfolio", "credit", "M&A", "fund*", "tax", "fiscal*", "actuar*",
                          "collateral", "middle office*", "custody", "clearing", "ALM", "derivatives",
                          "capital market*", "coverage", "transaction*", "P&L", "structurer",
                          "depositaire", "solvency", "reserving", "private equity", "securitisation",
                          "syndicate", "real assets", "trade finance", "onboarding", "FP&A", "pricing",
                          "bill to cash", "back office", "client setup", "market analyst"],
    "Audit, Risk & Compliance": ["audit*", "risk*", "risque*", "compliance", "conformite", "KYC", "AML",
                                 "regulatory", "reglementaire", "internal control*", "controle interne",
                                 "controls"],
    "Sales & Business development": ["sales", "vente*", "commercial", "business development",
                                     "account manager", "account executive", "key account", "export",
                                     "technico commercial", "business developer", "pre sales", "presales",
                                     "customer acquisition", "bid manager", "business manager"],
    "Marketing & Communication": ["marketing", "communication*", "brand*", "marque", "events",
                                  "evenementiel", "CRM", "e commerce", "ecommerce", "social media",
                                  "media", "merchandis*", "e visual", "graphic design*",
                                  "government affairs", "public affairs"],
    "Engineering & Industry": ["engineer", "engineering", "ingenieur*", "R&D", "mechanical",
                               "mecanique", "electrical", "electronique", "electronics", "industrial",
                               "industriel*", "manufacturing", "production", "process", "methodes",
                               "quality", "qualite", "test*", "validation", "maintenance", "usine",
                               "plant manager", "scientist", "sub system", "geoscien*", "amelioration continue",
                               "excellence operationnelle", "travaux", "topograph*", "hydrogeolog*",
                               "technologist", "InSAR", "management system"],
    "Supply chain & Procurement": ["supply*", "logistic*", "logistique", "procurement", "purchasing",
                                   "purchase", "achat*", "acheteur", "buyer", "sourcing", "supplier",
                                   "fournisseur*", "demand planning", "planning", "planner", "transport*", "outsourcing"],
    "Project & Product management": ["project*", "projet*", "PMO", "program*", "chef de projet",
                                     "product manag*", "product owner", "business analyst",
                                     "delivery manager", "coordinator", "coordinateur*",
                                     "customer success", "chef de produit", "workplace transformation"],
    "HR": ["HR", "RH", "human resources", "ressources humaines", "talent*", "recruit*", "recrutement", "payroll", "rewards"],
    "Consulting": ["consultant*", "consulting", "conseil*"],
    "Legal": ["legal", "juridique", "juriste", "lawyer", "avocat"],
    "Energy & Environment": ["energ*", "sustainab*", "durabilite", "environment*", "environnement*",
                             "CSR", "RSE", "renewable", "renouvelable*", "climat*", "climate",
                             "nuclear", "nucleaire", "circular economy", "HSE", "hygiene"],
}

CATEGORY_ALIAS = {}
for name, words in CATEGORIES.items():
    for alias in [name, *[w.rstrip("*") for w in words if not w.isupper()]]:
        CATEGORY_ALIAS.setdefault(norm(alias), name)
CATEGORY_ALIAS.update({"cybersecurity": "Cybersecurity", "cybersecurite": "Cybersecurity",
                       "cyber security": "Cybersecurity", "cyber securite": "Cybersecurity",
                       "security": "Cybersecurity", "securite": "Cybersecurity",
                       "ai": "AI & Data", "ia": "AI & Data", "it": "IT & Software",
                       "hr": "HR", "rh": "HR", "data": "AI & Data", "tech": "IT & Software",
                       "dev": "IT & Software", "finance": "Finance & Banking", "banque": "Finance & Banking", "bank": "Finance & Banking", "sales": "Sales & Business development",
                       "risk": "Audit, Risk & Compliance", "audit": "Audit, Risk & Compliance",
                       "engineering": "Engineering & Industry", "supply chain": "Supply chain & Procurement",
                       "achats": "Supply chain & Procurement", "marketing": "Marketing & Communication"})


def resolve_category(text: str) -> str | None:
    wanted = norm(text)
    if wanted in CATEGORY_ALIAS:
        return CATEGORY_ALIAS[wanted]
    for name in CATEGORIES:  # partial name, e.g. "supply" or "cyber"
        if wanted and wanted in norm(name):
            return name
    return None


def detect_categories(title: str) -> list[str]:
    text = norm(title)
    raw = re.sub(r"[^A-Za-z0-9&]+", " ", unicodedata.normalize("NFKD", title or ""))
    found = []
    for name, words in CATEGORIES.items():
        for word in words:
            if word.isupper():
                hit = has_word(f" {raw} ", word)
            elif word.endswith("*"):
                hit = has_prefix(text, norm(word[:-1]))
            else:
                hit = has_word(text, norm(word))
            if hit:
                found.append(name)
                break
    return found or ["Other"]


# ---------------------------------------------------------------- data

_cache: dict = {"time": 0.0, "offers": []}


def load_offers() -> list[dict]:
    """Download the CSV (at most every 10 minutes) and enrich each offer."""
    if _cache["offers"] and time.time() - _cache["time"] < CACHE_SECONDS:
        return _cache["offers"]
    response = httpx.get(CSV_URL, timeout=20, follow_redirects=True)
    response.raise_for_status()
    offers = []
    for row in csv.DictReader(io.StringIO(response.content.decode("utf-8-sig"))):
        countries = detect_countries(row.get("location", "")) or detect_countries(
            " ".join(re.split(r"\s[-–]\s", row.get("title", ""))[1:]))
        categories = detect_categories(row.get("title", ""))
        date = (row.get("date") or "").strip()
        offer = {
            "company": (row.get("company") or "").strip(),
            "title": (row.get("title") or "").strip(),
            "location": " ".join((row.get("location") or "").split()),
            "countries": countries,
            "categories": categories,
            "date": date if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) else "",
            "url": (row.get("url") or "").strip(),
        }
        offer["_text"] = norm(" ".join([
            offer["company"], offer["title"], offer["location"], *countries,
            *[FRENCH.get(c, "") for c in countries], *categories,
        ]))
        offers.append(offer)
    _cache.update(time=time.time(), offers=offers)
    return offers


def public(offer: dict) -> dict:
    return {k: v for k, v in offer.items() if not k.startswith("_")}


def newest_first(offers: list[dict]) -> list[dict]:
    return sorted(offers, key=lambda o: o["date"], reverse=True)


def matches_query(offer: dict, query: str) -> bool:
    """Every word must match the offer; country and category names also count."""
    terms = query_terms(query)
    return query_score(offer, terms) == len(terms)


def query_terms(query: str) -> list[str]:
    """Split a query into terms, keeping known two-word names together."""
    words = norm(query).split()
    terms, i = [], 0
    while i < len(words):
        pair = " ".join(words[i:i + 2])
        known = pair in QUERY_COUNTRY_ALIAS or pair in CATEGORY_ALIAS or any(
            pair in names for names, _ in CITY_NAMES)
        if i + 1 < len(words) and known:
            terms.append(pair)
            i += 2
        else:
            terms.append(words[i])
            i += 1
    return terms


def term_matches(offer: dict, term: str) -> bool:
    country = QUERY_COUNTRY_ALIAS.get(term)
    category = CATEGORY_ALIAS.get(term)
    city_names = next((names for names, _ in CITY_NAMES if term in names), [])
    location = norm(offer["location"])
    return (
        # Words of 5+ letters also match longer words ("develop" -> "developer"),
        # shorter ones only whole words (so "luxe" does not match "luxembourg").
        (has_prefix(offer["_text"], term) if len(term) >= 5 and " " not in term
         else has_word(offer["_text"], term))
        or bool(country and country in offer["countries"])
        or bool(category and category in offer["categories"])
        or any(has_word(location, n) for n in city_names)
    )


def query_score(offer: dict, terms: list[str]) -> int:
    return sum(term_matches(offer, t) for t in terms)


# ---------------------------------------------------------------- tools

@mcp.tool
def search_offers(
    query: str = "",
    country: str = "",
    city: str = "",
    category: str = "",
    company: str = "",
    limit: int = 20,
) -> dict:
    """Search VIE job offers. All filters are optional and combined with AND.

    query: free text, e.g. "data new york", "cyber allemagne", "marketing luxe".
        Every word must match the title, company, location, country or category.
    country: a country in English or French, e.g. "Germany", "Allemagne", "USA".
    city: a city in English or French, e.g. "Munich", "Lisbonne", "NYC".
    category: e.g. "Cybersecurity", "AI & Data", "Finance", "Marketing" (see list_categories).
    company: part of a company name, e.g. "Crédit Agricole".
    Results are newest first. Offers without a date come last.
    """
    notes = []
    offers = load_offers()
    if country:
        wanted = resolve_country(country)
        if not wanted:
            known = sorted({c for o in offers for c in o["countries"]})
            return {"total": 0, "offers": [], "error": f"Unknown country '{country}'.",
                    "countries_with_offers": known}
        offers = [o for o in offers if wanted in o["countries"]]
        notes.append(f"country = {wanted}")
    if city:
        names = resolve_city(city)
        offers = [o for o in offers if any(has_word(norm(o["location"]), n) for n in names)]
        notes.append(f"city = {' / '.join(names)}")
    if category:
        wanted = resolve_category(category)
        if not wanted:
            return {"total": 0, "offers": [], "error": f"Unknown category '{category}'.",
                    "categories": list(CATEGORIES)}
        offers = [o for o in offers if wanted in o["categories"]]
        notes.append(f"category = {wanted}")
    if company:
        offers = [o for o in offers if norm(company) in norm(o["company"])]
        notes.append(f"company contains '{company}'")
    limit = max(1, min(int(limit), MAX_LIMIT))
    if query:
        terms = query_terms(query)
        notes.append(f"query = '{query}' (all of: {', '.join(terms)})")
        exact = [o for o in offers if query_score(o, terms) == len(terms)]
        if not exact and len(terms) > 1:
            scored = [(query_score(o, terms), o) for o in offers]
            best = max((s for s, _ in scored), default=0)
            if best:
                closest = [o for s, o in scored if s == best]
                return {
                    "total": 0,
                    "offers": [],
                    "filters": notes,
                    "note": f"No offer matches every word. Showing {len(closest)} offers "
                            f"that match {best} of {len(terms)} words.",
                    "closest_matches": [public(o) for o in newest_first(closest)[:limit]],
                }
        offers = exact
    return {
        "total": len(offers),
        "shown": min(len(offers), limit),
        "filters": notes,
        "offers": [public(o) for o in newest_first(offers)[:limit]],
    }


@mcp.tool
def list_countries() -> list[dict]:
    """Countries that have offers, with the number of offers in each."""
    counts = Counter(c for o in load_offers() for c in (o["countries"] or ["Unknown"]))
    return [{"country": c, "french": FRENCH.get(c, c), "offers": n} for c, n in counts.most_common()]


@mcp.tool
def list_cities(country: str = "") -> list[dict]:
    """Locations with offers and their counts, optionally for one country."""
    offers = load_offers()
    if country:
        wanted = resolve_country(country)
        offers = [o for o in offers if wanted in o["countries"]]
    counts = Counter()
    for offer in offers:
        text = norm(offer["location"])
        city = next((names[0] for names, _ in CITY_NAMES if any(has_word(text, n) for n in names)),
                    offer["location"] or "Unknown")
        counts[city.title() if city.islower() else city] += 1
    return [{"city": c, "offers": n} for c, n in counts.most_common()]


@mcp.tool
def list_categories() -> list[dict]:
    """Job categories, with the number of offers in each. An offer can be in several."""
    counts = Counter(c for o in load_offers() for c in o["categories"])
    return [{"category": c, "offers": n} for c, n in counts.most_common()]


@mcp.tool
def latest_offers(limit: int = 10) -> list[dict]:
    """The most recent offers (only offers with a publication date)."""
    dated = [o for o in load_offers() if o["date"]]
    return [public(o) for o in newest_first(dated)[: max(1, min(int(limit), MAX_LIMIT))]]


@mcp.tool
def stats() -> dict:
    """Overview: number of offers, companies, countries and the newest date."""
    offers = load_offers()
    return {
        "offers": len(offers),
        "companies": len({o["company"] for o in offers}),
        "countries": len({c for o in offers for c in o["countries"]}),
        "offers_without_known_country": sum(not o["countries"] for o in offers),
        "newest_date": max((o["date"] for o in offers if o["date"]), default=""),
        "source": CSV_URL,
    }


if __name__ == "__main__":
    mcp.run()
