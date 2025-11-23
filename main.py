from bs4 import BeautifulSoup
from csv import DictReader, DictWriter
from pathlib import Path
import requests
import sys

# Error Codes
USAGE_ERROR = 1
EMPTY_QUERY = 2
OVERLONG_QUERY = 3
TOO_MANY_QUERY_WORDS = 4
NON_ALPHABETIC_QUERY = 5
UNKNOWN_LANGUAGE_CODE = 6
HTTP_RESPONSE_NOT_OK = 7
UNKNOWN_TRANSLATION = 8

# Source: https://www.linguee.com/?moreLanguages=1#moreLanguages
SUPPORTED_LANGUAGES = [
    "EN",  # English
    "DE",  # German
    "FR",  # French
    "ES",  # Spanish
    "ZH",  # Chinese
    "RU",  # Russian
    "JA",  # Japanese
    "PT",  # Portoguese
    "IT",  # Italian
    "NL",  # Dutch
    "PL",  # Polish
    "SV",  # Swedish
    "DA",  # Danish
    "FI",  # Finish
    "EL",  # Greek
    "CS",  # Czech
    "RO",  # Romanian
    "HU",  # Hungarian
    "SK",  # Slovak
    "BG",  # Bulgarian
    "SL",  # Slovene
    "LT",  # Lithuanian
    "LV",  # Latvian
    "ET",  # Estonian
    "MT",  # Maltese
]  # Last checked: 2025-11-22

MAX_QUERY_LENGTH = 50
MAX_QUERY_WORDS = 3

HISTORY_PATH = Path(Path.home() / ".lingue_cli.csv")


def run(query, source_lang, target_lang):
    _validate_arguments(query, source_lang, target_lang)

    translation = _check_history(query, source_lang, target_lang)
    if not translation:
        translation = _translate(query, source_lang, target_lang)
        _add_to_history(query, source_lang, target_lang, translation)

    print(translation)


def _validate_arguments(query, source_lang, target_lang):
    if query == "" or query.isspace():
        print("Query can't be empty", file=sys.stderr)
        sys.exit(EMPTY_QUERY)

    if len(query) > MAX_QUERY_LENGTH:
        print(
            "Query can't be longer than %d characters" % MAX_QUERY_LENGTH,
            file=sys.stderr
        )
        sys.exit(OVERLONG_QUERY)

    if len(query.split()) > MAX_QUERY_WORDS:
        print(
            "Query can't have more than %d words" % MAX_QUERY_WORDS,
            file=sys.stderr
        )
        sys.exit(TOO_MANY_QUERY_WORDS)

    if not query.isalpha():
        print(
            "Query can't contain non-alphabetic characters",
            file=sys.stderr
        )
        sys.exit(NON_ALPHABETIC_QUERY)

    if source_lang not in SUPPORTED_LANGUAGES:
        print(
            "Unknown language code '%s'" % source_lang,
            file=sys.stderr
        )
        sys.exit(UNKNOWN_LANGUAGE_CODE)

    if target_lang not in SUPPORTED_LANGUAGES:
        print(
            "Unknown language code '%s'" % target_lang,
            file=sys.stderr
        )
        sys.exit(UNKNOWN_LANGUAGE_CODE)


def _check_history(query, source_lang, target_lang):
    if HISTORY_PATH.exists():
        with open(HISTORY_PATH, mode="r") as file:
            history = DictReader(file)
            for line in history:
                if (
                    line["SOURCE_LANG"] == source_lang
                    and line["TARGET_LANG"] == target_lang
                    and line["QUERY"] == query
                ):
                    return line["TRANSLATION"].replace("\\n", "\n")


def _add_to_history(query, source_lang, target_lang, translation):
    with open(HISTORY_PATH, mode="a+") as file:
        fieldnames = ["QUERY", "SOURCE_LANG", "TARGET_LANG", "TRANSLATION"]
        history = DictWriter(file, fieldnames)
        if file.tell() == 0:
            # new file created => add headers
            history.writeheader()
        history.writerow({
            "QUERY": query,
            "SOURCE_LANG": source_lang,
            "TARGET_LANG": target_lang,
            "TRANSLATION": translation.replace("\n", "\\n")
        })


def _translate(query, source_lang, target_lang):
    url = "https://www.linguee.com/%s-%s/search?query=%s" % (
        source_lang,
        target_lang,
        query
    )

    response = requests.get(url, allow_redirects=False)
    if response.ok:
        raw_html = response.content
    else:
        print(response.reason, file=sys.stderr)
        sys.exit(HTTP_RESPONSE_NOT_OK)

    parsed_html = BeautifulSoup(raw_html, features='html5lib')

    dictionary = parsed_html.find("div", { "data-source-lang": source_lang })
    if not dictionary:
        print("Unknown translation", file=sys.stderr)
        sys.exit(UNKNOWN_TRANSLATION)

    lemmata = dictionary.find_all("div", { "class": "lemma featured" })
    if not lemmata:
        print("Unknown translation", file=sys.stderr)
        sys.exit(UNKNOWN_TRANSLATION)

    result = ""
    for lemma in lemmata:
        wordtype = lemma.find("span", { "class": "tag_wordtype" })
        if wordtype: # Note: Lemmata do _not_ require a wordtype!
            result += "%s:\n" % wordtype.text.upper()

        translations = lemma.find_all("a", { "class": "dictLink featured" })
        for t in translations:
            # strip all grammar information from the text
            for tag in t.select("span.grammar_info"):
                tag.decompose()
            result += "• %s\n" % t.text
        result += "\n"

    return result.rstrip()


if __name__ == '__main__':
    if len(sys.argv) == 4:
        run(
            sys.argv[1].strip(),  # query
            sys.argv[2].strip().upper(),  # source_language
            sys.argv[3].strip().upper()  # target_language
        )
    else:
        print(
            "Usage: python %s <query> <source language> <target language>"
            % sys.argv[0],
            file=sys.stderr
        )
        sys.exit(USAGE_ERROR)
