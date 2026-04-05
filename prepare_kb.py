"""
Prepare Knowledge Base for RAG chatbot.

Universe: Star Wars → "Synth Flux Chronicles" (all key terms replaced).
Source: Wikipedia articles via wikipedia-api library.
Output: knowledge_base/*.md  +  terms_map.json (already present).

Usage:
    pip install wikipedia-api
    python prepare_kb.py
"""

import json
import re
import time
from pathlib import Path

import wikipediaapi

KNOWLEDGE_BASE_DIR = Path("knowledge_base")
TERMS_MAP_FILE = Path("terms_map.json")
DELAY_BETWEEN_REQUESTS = 1.0
MAX_SECTION_DEPTH = 2

PAGES: dict[str, str] = {
    "Darth Vader":            "xarn_velgor",
    "Luke Skywalker":         "kaen_solrath",
    "Leia Organa":            "vara_nessen",
    "Han Solo":               "dax_orren",
    "Obi-Wan Kenobi":         "torvyn_aldec",
    "Yoda":                   "zeth",
    "Palpatine":              "malgrath_sorveth",
    "Anakin Skywalker":       "tarek_solrath",
    "Chewbacca":              "grahl",
    "Boba Fett":              "cael_vorn",
    "Lando Calrissian":       "mano_dressen",
    "Darth Maul":             "keth_malor",
    "Padmé Amidala":          "seryn_valdara",
    "Qui-Gon Jinn":           "aldros_ceth",
    "Mace Windu":             "dren_velos",
    "R2-D2":                  "kx7_automech",
    "C-3PO":                  "vx3_automech",

    "Coruscant":              "nexara",
    "Tatooine":               "duvara_prime",
    "Alderaan":               "elysara",
    "Hoth":                   "glacius",
    "Dagobah":                "murkveil",
    "Naboo":                  "sylvaron",
    "Mustafar":               "pyreth",
    "Kashyyyk":               "grolveth",
    "Endor (Star Wars)":      "verdara",

    "Galactic Empire (Star Wars)":       "dominion_pact",
    "Alliance to Restore the Republic":  "free_systems_coalition",
    "Jedi Order":                        "velorian_order",
    "Sith":                              "korrathi",
    "Mandalorians":                      "valdorian",

    "Death Star":             "void_core",
    "Millennium Falcon":      "stellar_wraith",
    "Star Destroyer":         "void_carrier",
    "Lightsaber":             "flux_blade",
    "X-wing starfighter":     "razor_wing",
    "TIE fighter":            "shade_fighter",
    "AT-AT":                  "titan_walker",
    "Force (Star Wars)":      "synth_flux",

    "Battle of Yavin":        "battle_of_solara",
    "Battle of Hoth":         "battle_of_glacius",
    "Battle of Endor":        "battle_of_verdara",
    "Clone Wars":             "synth_wars",
    "Order 66":               "directive_zero",

    "Wookiee":                "grolvian_species",
    "Hutt":                   "vorrn_species",
    "Ewok":                   "shrubling_species",
    "Stormtrooper (Star Wars)": "shadowguard",
}

def load_terms_map(path: Path) -> dict[str, str]:
    """Load terms_map.json, strip comment keys, sort longest-first."""
    with open(path, encoding="utf-8") as f:
        raw = json.load(f)
    terms = {k: v for k, v in raw.items() if not k.startswith("_")}
    return dict(sorted(terms.items(), key=lambda x: len(x[0]), reverse=True))


def apply_replacements(text: str, terms: dict[str, str]) -> str:
    """Replace all original terms with fictional equivalents."""
    for original, replacement in terms.items():
        text = text.replace(original, replacement)
    return text


def clean_text(text: str) -> str:
    """Remove Wikipedia-specific noise from plain text."""
    text = re.sub(r"\[\d+\]", "", text)
    text = re.sub(r"\[note \d+\]", "", text)
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_sections(page, depth: int = 0) -> str:
    """Recursively extract section text from a wikipediaapi Page object."""
    parts = []
    for section in page.sections:
        if depth < MAX_SECTION_DEPTH:
            header = "#" * (depth + 2)
            parts.append(f"{header} {section.title}\n\n{section.text}")
            parts.append(extract_sections(section, depth + 1))
    return "\n\n".join(filter(None, parts))


def fetch_article(wiki: wikipediaapi.Wikipedia, title: str) -> str | None:
    """Fetch and return clean text for a Wikipedia page."""
    page = wiki.page(title)
    if not page.exists():
        print(f"  [SKIP] Page not found: '{title}'")
        return None

    body = page.text
    if not body:
        print(f"  [SKIP] Empty content: '{title}'")
        return None

    return clean_text(body)


def save_document(output_path: Path, title: str, original_title: str, content: str) -> None:
    """Save a single knowledge-base document as Markdown."""
    header = f"# {title}\n\n> *Source entity: {original_title} (Wikipedia)*\n\n"
    output_path.write_text(header + content, encoding="utf-8")

def main() -> None:
    KNOWLEDGE_BASE_DIR.mkdir(exist_ok=True)

    print("Loading terms map...")
    terms = load_terms_map(TERMS_MAP_FILE)
    print(f"  {len(terms)} replacement rules loaded.\n")

    wiki = wikipediaapi.Wikipedia(
        language="en",
        user_agent="QuantumForge-RAG-KB/1.0",
    )

    success, skipped = 0, 0

    for wiki_title, filename in PAGES.items():
        output_path = KNOWLEDGE_BASE_DIR / f"{filename}.md"

        if output_path.exists():
            print(f"  [EXISTS] {filename}.md — skipping")
            success += 1
            continue

        print(f"Fetching: {wiki_title}")
        raw_text = fetch_article(wiki, wiki_title)

        if raw_text is None:
            skipped += 1
            continue

        fictional_title = apply_replacements(wiki_title, terms)
        fictional_text  = apply_replacements(raw_text, terms)

        save_document(output_path, fictional_title, wiki_title, fictional_text)
        print(f"  → saved as {filename}.md  ({len(fictional_text):,} chars)")
        success += 1

        time.sleep(DELAY_BETWEEN_REQUESTS)

    print(f"\nDone. {success} documents saved, {skipped} skipped.")
    print(f"Knowledge base: {KNOWLEDGE_BASE_DIR.resolve()}")


if __name__ == "__main__":
    main()
