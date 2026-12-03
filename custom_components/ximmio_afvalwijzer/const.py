"""Constanten voor Ximmio Afvalwijzer integratie."""

DOMAIN = "ximmio_afvalwijzer"

# Ximmio API
XIMMIO_API_URL = "https://wasteapi.ximmio.com"
XIMMIO_COMPANY_CODE = "8d97bb56-5afd-4cbc-a651-b4f7314264b4"

# Config entry keys — adres
CONF_POSTAL_CODE = "postal_code"
CONF_HOUSE_NUMBER = "house_number"
CONF_SUFFIX = "suffix"

# Config entry keys — afvaltypes
CONF_ENABLED_WASTE_TYPES = "enabled_waste_types"

# Config entry keys — custom papier
CONF_CUSTOM_PAPER = "custom_paper"
CONF_CUSTOM_PAPER_WEEKDAY = "custom_paper_weekday"   # 0=ma … 6=zo
CONF_CUSTOM_PAPER_OCCURRENCES = "custom_paper_occurrences"  # lijst van ints, bijv. [1, 3]

# Update interval in minuten
UPDATE_INTERVAL = 480

# Afvaltypes die via Ximmio worden opgehaald
WASTE_TYPES = {
    "non_recyclable": "Restafval",
    "organic": "GFT",
    "packages": "Verpakkingen",
    "paper": "Papier",
    "christmas_tree": "Kerstboom",
}

# Afvaltypes die de gebruiker kan aan/uitzetten (Kerstboom is altijd aan als beschikbaar)
SELECTABLE_WASTE_TYPES = {
    "non_recyclable": "Restafval",
    "organic": "GFT",
    "packages": "Verpakkingen",
    "paper": "Papier",
    "christmas_tree": "Kerstboom",
}

# Label voor de custom papier sensor
CUSTOM_PAPER_KEY = "custom_paper"
CUSTOM_PAPER_LABEL = "Papier (custom)"

# Dag van de week labels (Python weekday: 0=maandag, 6=zondag)
WEEKDAY_OPTIONS = {
    0: "Maandag",
    1: "Dinsdag",
    2: "Woensdag",
    3: "Donderdag",
    4: "Vrijdag",
    5: "Zaterdag",
    6: "Zondag",
}

# Occurrence labels (1e t/m 4e keer in de maand)
OCCURRENCE_OPTIONS = {
    1: "1e",
    2: "2e",
    3: "3e",
    4: "4e",
}

# Mapping van ximmio _pickupTypeText naar interne sleutels
WASTE_TYPE_MAP = {
    # Tekstnamen (nederlandstalig)
    "restafval": "non_recyclable",
    "gft": "organic",
    "groente": "organic",
    "groente, fruit en tuinafval": "organic",
    "pmd": "packages",
    "plastic": "packages",
    "verpakkingen": "packages",
    "papier": "paper",
    "oud papier": "paper",
    "kerstboom": "christmas_tree",
    "kerstbomen": "christmas_tree",
    # Kleurcodes (zoals Twente Milieu retourneert)
    "grey": "non_recyclable",
    "green": "organic",
    "packages": "packages",
    "paper": "paper",
    "christmastree": "christmas_tree",
}
