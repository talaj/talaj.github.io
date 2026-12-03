#!/usr/bin/env python3
"""Fail if the Czech and English sites drift apart.

Edit both language files, then run this script. It checks structure, facts,
hreflang, the language switcher, the sitemap and the paired copy lock.
`--accept-copy` records a copy change only when both languages moved together.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "i18n" / "pages.json"
LOCK = ROOT / "i18n" / "copy-lock.json"
ORIGIN_FALLBACK = "https://www.dilnamiru.cz"

DIACRITICS = set("áčďéěíňóřšťúůýžÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ")
ALLOW_DIACRITIC_WORDS = {
    "jiří",
    "drbálek",
    "díl",
    "míru",
    "dolní",
    "břežany",
    "dělnická",
    "škoda",
    "zásilkovna",
    "ičo",
}
BANNED_EN_WORDS = {
    "nebo",
    "jako",
    "který",
    "která",
    "které",
    "pokud",
    "podle",
    "pouze",
    "také",
    "ještě",
    "vždy",
    "předem",
    "zdarma",
    "jsem",
    "jsou",
    "není",
    "bude",
    "může",
    "můžete",
    "potřebujete",
    "výroba",
    "ceník",
    "ceník",
    "ceníku",
    "cena",
    "realizace",
    "poptávka",
    "faktura",
    "modelování",
    "spotřebič",
    "nábytek",
    "držák",
    "výměna",
    "montáž",
    "poštou",
    "náhradní",
    "rozbitý",
    "vyrobím",
    "tisknu",
    "posouzení",
    "praha",
    "česko",
    "okolí",
    "tisk",
    "dílu",
    "díly",
    "dílů",
    "todo",
    "fixme",
    "lorem",
}
EN_FUNCTION = {
    "the",
    "and",
    "for",
    "with",
    "from",
    "your",
    "you",
    "a",
    "to",
    "of",
    "in",
    "on",
    "or",
    "is",
    "it",
    "this",
    "that",
    "when",
    "what",
    "how",
    "can",
    "not",
}
WATCH_NUMBERS = {10, 24, 30, 50, 90, 275, 350, 390, 550, 690, 1100}
CS_ENGLISH_LEAK = re.compile(r"\b(the|and|with|your|this|from)\b", re.I)
SM_NS = {
    "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "xhtml": "http://www.w3.org/1999/xhtml",
}


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\xa0", " ")).strip()


def load_manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def abs_url(origin: str, path: str) -> str:
    if path == "/":
        return origin + "/"
    return origin + path


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lang = ""
        self.title = ""
        self.description = ""
        self.canonical = ""
        self.og_url = ""
        self.og_locale = ""
        self.og_locale_alt = ""
        self.hreflang: dict[str, str] = {}
        self.in_title = False
        self.skip_depth = 0
        self.ld_json: list[str] = []
        self._ld = False
        self._ld_chunks: list[str] = []
        self.stack: list[dict] = []
        self.main_depth = 0
        self.footer_depth = 0
        self.header_depth = 0
        self.nav_depth = 0
        self.lang_depth = 0
        self.steps_depth = 0
        self.prices_depth = 0
        self.in_price_td = False
        self.blocks: list[str] = []
        self.visible: list[str] = []
        self.ids: set[str] = set()
        self.h1 = self.h2 = self.h3 = 0
        self.details = 0
        self.li = 0
        self.cards = 0
        self.case_cards = 0
        self.steps_li = 0
        self.imgs: list[str] = []
        self.alts: list[str] = []
        self.price_cells: list[str] = []
        self.nav_links: list[dict] = []
        self.lang_links: list[dict] = []
        self.brand_href = ""
        self.main_links: list[str] = []
        self.nav_label = ""
        self.has_lang_js = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        ad = {k: (v or "") for k, v in attrs}
        classes = set(ad.get("class", "").split())
        if tag == "html":
            self.lang = ad.get("lang", "")
        if ad.get("id"):
            self.ids.add(ad["id"])
        if tag == "title":
            self.in_title = True
        if tag == "meta" and ad.get("name") == "description":
            self.description = ad.get("content", "")
        if tag == "link" and ad.get("rel") == "canonical":
            self.canonical = ad.get("href", "")
        if tag == "link" and ad.get("rel") == "alternate" and ad.get("hreflang"):
            self.hreflang[ad["hreflang"]] = ad.get("href", "")
        if tag == "meta" and ad.get("property") == "og:url":
            self.og_url = ad.get("content", "")
        if tag == "meta" and ad.get("property") == "og:locale":
            self.og_locale = ad.get("content", "")
        if tag == "meta" and ad.get("property") == "og:locale:alternate":
            self.og_locale_alt = ad.get("content", "")
        if tag == "script" and ad.get("type") == "application/ld+json":
            self._ld = True
            self._ld_chunks = []
        if tag in {"script", "style"}:
            self.skip_depth += 1
        if tag == "script" and "lang.js" in ad.get("src", ""):
            self.has_lang_js = True
        if tag == "main":
            self.main_depth += 1
        if tag == "footer":
            self.footer_depth += 1
        if tag == "header":
            self.header_depth += 1
        if tag == "nav" and "nav" in classes:
            self.nav_depth += 1
            self.nav_label = ad.get("aria-label", "")
        if tag == "nav" and "lang-switch" in classes:
            self.lang_depth += 1
        if "steps" in classes:
            self.steps_depth += 1
        if tag == "table" and "prices" in classes:
            self.prices_depth += 1
        if tag == "td" and self.prices_depth:
            self.in_price_td = True
            self.price_cells.append("")
        if tag == "img" and self.main_depth and self.skip_depth == 0:
            self.imgs.append(ad.get("src", ""))
            alt = norm(ad.get("alt", ""))
            if alt:
                self.alts.append(alt)
                self.blocks.append(alt)
        if tag == "a" and self.header_depth and "brand" in classes and not self.brand_href:
            self.brand_href = ad.get("href", "")
        if tag in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}:
            return
        capture = tag in {"h1", "h2", "h3", "p", "li", "summary", "figcaption"} or (
            tag == "a" and "btn" in classes
        )
        region = self.main_depth > 0 or self.footer_depth > 0
        self.stack.append(
            {
                "tag": tag,
                "capture": capture and region and self.skip_depth == 0,
                "chunks": [],
                "attrs": ad,
                "classes": classes,
                "in_main": self.main_depth > 0,
                "in_steps": self.steps_depth > 0,
                "nav": self.nav_depth > 0,
                "lang": self.lang_depth > 0,
                "header": self.header_depth > 0,
                "href": ad.get("href", ""),
                "is_anchor": tag == "a" and (self.main_depth or self.nav_depth or self.lang_depth) > 0 and self.skip_depth == 0,
            }
        )

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
        frame = None
        if self.stack and self.stack[-1]["tag"] == tag:
            frame = self.stack.pop()
        elif self.stack:
            for i in range(len(self.stack) - 1, -1, -1):
                if self.stack[i]["tag"] == tag:
                    frame = self.stack.pop(i)
                    break
        if frame and frame.get("capture"):
            text = norm("".join(frame["chunks"]))
            if text:
                self.blocks.append(text)
                if frame["in_main"]:
                    self.visible.append(text)
        if frame and frame.get("is_anchor"):
            text = norm("".join(frame["chunks"]))
            href = frame.get("href", "")
            if frame["lang"]:
                self.lang_links.append({"href": href, "text": text, "attrs": frame["attrs"]})
            elif frame["nav"]:
                self.nav_links.append(
                    {
                        "href": href,
                        "text": text,
                        "attrs": frame["attrs"],
                        "classes": frame["classes"],
                    }
                )
            elif frame["in_main"]:
                self.main_links.append(href)
        if frame and frame["in_main"] and frame["tag"] == "h1":
            self.h1 += 1
        if frame and frame["in_main"] and frame["tag"] == "h2":
            self.h2 += 1
        if frame and frame["in_main"] and frame["tag"] == "h3":
            self.h3 += 1
        if frame and frame["in_main"] and frame["tag"] == "li":
            self.li += 1
            if "card" in frame["classes"]:
                self.cards += 1
            if "case-card" in frame["classes"]:
                self.case_cards += 1
            if frame["in_steps"]:
                self.steps_li += 1
        if tag == "details" and self.main_depth:
            self.details += 1
        if tag == "td" and self.in_price_td:
            self.in_price_td = False
        if tag == "main" and self.main_depth:
            self.main_depth -= 1
        if tag == "footer" and self.footer_depth:
            self.footer_depth -= 1
        if tag == "header" and self.header_depth:
            self.header_depth -= 1
        if tag == "nav" and self.nav_depth and frame and frame["nav"]:
            self.nav_depth -= 1
        if tag == "nav" and self.lang_depth and frame and frame["lang"]:
            self.lang_depth -= 1
        if tag == "table" and self.prices_depth and frame and "prices" in frame["classes"]:
            self.prices_depth -= 1
        if self.steps_depth and frame and "steps" in frame["classes"]:
            self.steps_depth -= 1
        if tag in {"script", "style"} and self.skip_depth:
            self.skip_depth -= 1
            if tag == "script" and self._ld:
                self.ld_json.append("".join(self._ld_chunks))
                self._ld = False

    def handle_data(self, data: str) -> None:
        if self.in_title and self.skip_depth == 0:
            self.title += data
        if self._ld and self.skip_depth:
            self._ld_chunks.append(data)
            return
        if self.skip_depth:
            return
        if self.in_price_td and self.price_cells:
            self.price_cells[-1] += data
        for frame in self.stack:
            if frame["capture"] or frame.get("is_anchor"):
                frame["chunks"].append(data)


def parse(path: Path) -> PageParser:
    parser = PageParser()
    parser.feed(path.read_text(encoding="utf-8"))
    parser.title = norm(parser.title)
    parser.description = norm(parser.description)
    return parser


def resolve(page_path: str, href: str) -> tuple[str, str]:
    if href.startswith(("mailto:", "tel:", "javascript:")):
        return "", ""
    absolute = urljoin(ORIGIN_FALLBACK + page_path, href)
    parts = urlsplit(absolute)
    path = parts.path or "/"
    if path != "/" and not path.endswith("/") and "." not in path.split("/")[-1]:
        path += "/"
    return path, parts.fragment


def digits_of(href: str) -> str:
    return re.sub(r"\D", "", urlsplit(href).path + urlsplit(href).netloc)


def mail_of(href: str) -> str:
    return href.split("?", 1)[0].replace("mailto:", "").lower()


def classify_links(hrefs: list[str], page_path: str) -> dict[str, Counter]:
    internal: Counter[tuple[str, str]] = Counter()
    external: Counter[str] = Counter()
    phones: Counter[str] = Counter()
    whatsapp: Counter[str] = Counter()
    mails: Counter[str] = Counter()
    for href in hrefs:
        if href.startswith("mailto:"):
            mails[mail_of(href)] += 1
        elif href.startswith("tel:"):
            phones[re.sub(r"\D", "", href)] += 1
        elif "wa.me" in href or "api.whatsapp.com" in href:
            whatsapp[digits_of(href)] += 1
        elif href.startswith("http"):
            external[href] += 1
        else:
            path, fragment = resolve(page_path, href)
            if path:
                internal[(path, fragment)] += 1
    return {"internal": internal, "external": external, "phones": phones, "whatsapp": whatsapp, "mails": mails}


def map_internal(counter: Counter, mapping: dict[str, str]) -> Counter:
    mapped: Counter[tuple[str, str]] = Counter()
    for (path, fragment), count in counter.items():
        mapped[(mapping.get(path, path), fragment)] += count
    return mapped


def words_of(text: str) -> list[str]:
    return re.findall(r"[\w]+", text, flags=re.UNICODE)


def bad_diacritics(text: str) -> list[str]:
    bad = []
    for word in words_of(text):
        if any(ch in DIACRITICS for ch in word) and word.casefold() not in ALLOW_DIACRITIC_WORDS:
            bad.append(word)
    return bad


def banned_en(text: str) -> list[str]:
    return [word for word in words_of(text) if word.casefold() in BANNED_EN_WORDS]


def watch_numbers(text: str) -> set[int]:
    cleaned = re.sub(r"\+?420\s*720\s*060\s*817", " ", text)
    cleaned = re.sub(r"(?<=\d)[ \u00a0,](?=\d)", "", cleaned)
    found = set()
    for raw in re.findall(r"\d+", cleaned):
        value = int(raw)
        if value in WATCH_NUMBERS:
            found.add(value)
    return found


def price_numbers(cells: list[str]) -> list[int]:
    values = []
    for cell in cells:
        cleaned = re.sub(r"(?<=\d)[ \u00a0,](?=\d)", "", cell)
        values.extend(int(n) for n in re.findall(r"\d+", cleaned))
    return values


def ld_summary(raw_blocks: list[str]) -> tuple[Counter, int, int]:
    types: Counter[str] = Counter()
    questions = 0
    crumbs = 0
    for raw in raw_blocks:
        data = json.loads(raw)
        graph = data.get("@graph", [data])
        for node in graph:
            node_type = node.get("@type", "")
            if isinstance(node_type, list):
                types.update(str(item) for item in node_type)
            else:
                types[str(node_type)] += 1
            questions += len(node.get("mainEntity") or []) if node_type == "FAQPage" or (
                isinstance(node_type, list) and "FAQPage" in node_type
            ) else 0
            if node_type == "BreadcrumbList":
                crumbs = len(node.get("itemListElement") or [])
    return types, questions, crumbs


def expected_nav(manifest: dict, lang: str, is_home: bool) -> list[dict]:
    home = "/" if lang == "cs" else "/en/"
    items = []
    for item in manifest["nav"]:
        if "hash" in item:
            href = "#" + item["hash"] if is_home else home + "#" + item["hash"]
        else:
            href = item["csHref"] if lang == "cs" else item["enHref"]
        items.append(
            {
                "key": item["key"],
                "href": href,
                "text": item["cs"] if lang == "cs" else item["en"],
                "className": item.get("className", ""),
            }
        )
    return items


def signature(parser: PageParser) -> tuple:
    return (
        parser.h1,
        parser.h2,
        parser.h3,
        parser.details,
        parser.li,
        parser.cards,
        parser.case_cards,
        parser.steps_li,
        len(parser.imgs),
        len(parser.price_cells),
        tuple(sorted(parser.ids)),
    )


def copy_errors(old_pairs: list[dict], cs_blocks: list[str], en_blocks: list[str]) -> list[str]:
    if len(cs_blocks) != len(en_blocks):
        return [
            f"text block count differs (cs {len(cs_blocks)}, en {len(en_blocks)}); "
            "add the same paragraph, heading or list item in both languages"
        ]
    old_cs = [item["cs"] for item in old_pairs]
    old_en = [item["en"] for item in old_pairs]
    errors = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(a=old_cs, b=cs_blocks).get_opcodes():
        if tag == "equal":
            if old_en[i1:i2] != en_blocks[j1:j2]:
                shown = False
                for offset, (previous, current) in enumerate(zip(old_en[i1:i2], en_blocks[j1:j2])):
                    if previous != current:
                        errors.append(
                            "English copy changed while the Czech copy stayed the same "
                            f"(block {j1 + offset + 1}: {current[:90]!r})"
                        )
                        shown = True
                        break
                if not shown:
                    errors.append(
                        f"English copy changed while the Czech copy stayed the same (blocks {j1 + 1}–{j2})"
                    )
        elif tag in {"replace", "delete", "insert"}:
            old_slice = old_en[i1:i2]
            new_slice = en_blocks[j1:j2]
            if old_slice == new_slice:
                errors.append(
                    f"Czech copy changed without the English copy (blocks {j1 + 1}–{max(j2, j1 + 1)})"
                )
    return errors


def check_language_text(label: str, text: str, lang: str, errors: list[str]) -> None:
    if lang == "en":
        bad = bad_diacritics(text)
        if bad:
            errors.append(f"{label}: English text has untranslated Czech words: {', '.join(bad[:8])}")
        banned = banned_en(text)
        if banned:
            errors.append(f"{label}: English text contains Czech words: {', '.join(banned[:8])}")
        if len(re.findall(r"\bthe\b", text, flags=re.I)) < 2:
            errors.append(f"{label}: English text does not read as English")
    else:
        count = sum(ch in DIACRITICS for ch in text)
        if count < 12:
            errors.append(f"{label}: Czech text is missing Czech copy")
        leak = CS_ENGLISH_LEAK.findall(text)
        if leak:
            errors.append(f"{label}: Czech text contains English words: {', '.join(leak[:6])}")


def check_pair(manifest: dict, page: dict, origin: str, mapping: dict[str, str], errors: list[str]) -> tuple[list[str], list[str]]:
    cs_path = ROOT / page["csFile"]
    en_path = ROOT / page["enFile"]
    label = page["id"]
    if not cs_path.exists():
        errors.append(f"{label}: missing {page['csFile']}")
        return [], []
    if not en_path.exists():
        errors.append(f"{label}: missing {page['enFile']}")
        return [], []
    cs = parse(cs_path)
    en = parse(en_path)
    cs_url = abs_url(origin, page["csPath"])
    en_url = abs_url(origin, page["enPath"])
    raw_cs = cs_path.read_text(encoding="utf-8")
    raw_en = en_path.read_text(encoding="utf-8")

    if cs.lang != "cs":
        errors.append(f"{label}: Czech page lang is {cs.lang or 'missing'}")
    if en.lang != "en":
        errors.append(f"{label}: English page lang is {en.lang or 'missing'}")
    for parser, url, lang in ((cs, cs_url, "cs"), (en, en_url, "en")):
        if parser.canonical != url:
            errors.append(f"{label}: {lang} canonical is {parser.canonical or 'missing'}, expected {url}")
        if parser.og_url != url:
            errors.append(f"{label}: {lang} og:url is {parser.og_url or 'missing'}, expected {url}")
        if parser.hreflang.get("cs") != cs_url or parser.hreflang.get("en") != en_url:
            errors.append(f"{label}: {lang} hreflang pair is incomplete")
        if parser.hreflang.get("x-default") != cs_url:
            errors.append(f"{label}: {lang} x-default must stay the Czech URL")
    if cs.og_locale != "cs_CZ" or cs.og_locale_alt != "en_GB":
        errors.append(f"{label}: Czech og:locale must be cs_CZ with en_GB alternate")
    if en.og_locale != "en_GB" or en.og_locale_alt != "cs_CZ":
        errors.append(f"{label}: English og:locale must be en_GB with cs_CZ alternate")
    if not cs.title or not en.title or cs.title == en.title:
        errors.append(f"{label}: titles must both exist and differ")
    if not cs.description or not en.description or cs.description == en.description:
        errors.append(f"{label}: meta descriptions must both exist and differ")
    for raw, lang in ((raw_cs, "cs"), (raw_en, "en")):
        if "scripts/check-i18n.py" not in raw:
            errors.append(f"{label}: {lang} page is missing the agent reminder comment")
        for fact in ("420720060817", "88514285", "Díl na míru", "Jiří Drbálek", "Dělnická 393"):
            if fact not in raw:
                errors.append(f"{label}: {lang} page is missing {fact}")
    if "info@dilnamiru.cz" not in raw_cs or "info@dilnamiru.cz" not in raw_en:
        if label == "home":
            errors.append(f"{label}: the home page must show the email address")
    if not cs.has_lang_js or not en.has_lang_js:
        errors.append(f"{label}: both pages must load /lang.js")

    is_home = page["csPath"] == "/"
    for parser, lang, path in ((cs, "cs", page["csPath"]), (en, "en", page["enPath"])):
        expected = expected_nav(manifest, lang, is_home)
        if len(parser.nav_links) != len(expected):
            errors.append(f"{label}: {lang} menu has {len(parser.nav_links)} links, expected {len(expected)}")
        else:
            for link, item in zip(parser.nav_links, expected):
                got_path, got_hash = resolve(path, link["href"])
                exp_path, exp_hash = resolve(path, item["href"])
                if (got_path, got_hash) != (exp_path, exp_hash) or link["text"] != item["text"]:
                    errors.append(
                        f"{label}: {lang} menu item {item['key']} is {link['text']!r} {link['href']}, expected {item['text']!r} {item['href']}"
                    )
                current = link["attrs"].get("aria-current", "")
                should = page.get("navCurrent") == item["key"]
                if should and current != "page":
                    errors.append(f"{label}: {lang} menu should mark {item['key']} as the current page")
                if not should and current:
                    errors.append(f"{label}: {lang} menu marks {item['key']} current by mistake")
                if item["className"] and item["className"] not in link["attrs"].get("class", ""):
                    errors.append(f"{label}: {lang} menu item {item['key']} is missing class {item['className']}")
        if parser.nav_label != ("Hlavní menu" if lang == "cs" else "Main menu"):
            errors.append(f"{label}: {lang} menu has the wrong accessible name")
        home = "/" if lang == "cs" else "/en/"
        if parser.brand_href != home:
            errors.append(f"{label}: {lang} logo should link to {home}")
        if len(parser.lang_links) != 2:
            errors.append(f"{label}: {lang} language switch must contain CS and EN")
        else:
            by_lang = {link["attrs"].get("hreflang"): link for link in parser.lang_links}
            for code, target in (("cs", page["csPath"]), ("en", page["enPath"])):
                link = by_lang.get(code)
                if not link:
                    errors.append(f"{label}: {lang} switch is missing {code}")
                    continue
                got, _ = resolve(path, link["href"])
                if got != target:
                    errors.append(f"{label}: {lang} switch {code} points to {link['href']}, expected {target}")
                active = code == lang
                if active and link["attrs"].get("aria-current") != "page":
                    errors.append(f"{label}: {lang} switch must mark {code} as current")
                if not active and link["attrs"].get("aria-current"):
                    errors.append(f"{label}: {lang} switch marks {code} current by mistake")

    if signature(cs) != signature(en):
        cs_sig = signature(cs)
        en_sig = signature(en)
        names = ["h1", "h2", "h3", "details", "li", "cards", "case cards", "steps", "image count", "price rows", "ids"]
        for name, left, right in zip(names, cs_sig, en_sig):
            if left != right:
                errors.append(f"{label}: {name} differ\n  cs: {left}\n  en: {right}")
    cs_imgs = [resolve(page["csPath"], src)[0] for src in cs.imgs]
    en_imgs = [resolve(page["enPath"], src)[0] for src in en.imgs]
    if cs_imgs != en_imgs:
        errors.append(f"{label}: image paths differ\n  cs: {cs_imgs}\n  en: {en_imgs}")
    if price_numbers(cs.price_cells) != price_numbers(en.price_cells):
        errors.append(f"{label}: prices differ ({price_numbers(cs.price_cells)} vs {price_numbers(en.price_cells)})")

    cs_links = classify_links(cs.main_links, page["csPath"])
    en_links = classify_links(en.main_links, page["enPath"])
    mapped = map_internal(cs_links["internal"], mapping)
    if mapped != en_links["internal"]:
        errors.append(f"{label}: internal links differ\n  cs→en: {mapped}\n  en: {en_links['internal']}")
    if cs_links["external"] != en_links["external"]:
        errors.append(f"{label}: external links differ")
    if cs_links["phones"] != en_links["phones"] or cs_links["whatsapp"] != en_links["whatsapp"] or cs_links["mails"] != en_links["mails"]:
        errors.append(
            f"{label}: phone, WhatsApp or e-mail links differ "
            f"(tel {cs_links['phones']} vs {en_links['phones']}, "
            f"whatsapp {cs_links['whatsapp']} vs {en_links['whatsapp']}, "
            f"mail {cs_links['mails']} vs {en_links['mails']})"
        )

    try:
        cs_types, cs_q, cs_crumbs = ld_summary(cs.ld_json)
        en_types, en_q, en_crumbs = ld_summary(en.ld_json)
    except json.JSONDecodeError as exc:
        errors.append(f"{label}: JSON-LD is not valid JSON ({exc})")
    else:
        if cs_types != en_types or cs_q != en_q or cs_crumbs != en_crumbs:
            errors.append(
                f"{label}: structured data differs (types {cs_types} vs {en_types}, "
                f"faq {cs_q} vs {en_q}, breadcrumbs {cs_crumbs} vs {en_crumbs})"
            )
    en_ld = "\n".join(en.ld_json)
    bad_ld = bad_diacritics(en_ld)
    if bad_ld:
        errors.append(f"{label}: English structured data has untranslated Czech words: {', '.join(bad_ld[:8])}")
    banned_ld = banned_en(en_ld)
    if banned_ld:
        errors.append(f"{label}: English structured data contains Czech words: {', '.join(banned_ld[:8])}")

    cs_text = "\n".join([cs.title, cs.description, *cs.blocks, *cs.ld_json])
    en_text = "\n".join([en.title, en.description, *en.blocks, *en.ld_json])
    check_language_text(label + " cs", "\n".join([cs.title, cs.description, *cs.blocks]), "cs", errors)
    check_language_text(label + " en", "\n".join([en.title, en.description, *en.blocks]), "en", errors)
    if watch_numbers(cs_text) != watch_numbers(en_text):
        errors.append(
            f"{label}: the set of prices and other key numbers differs "
            f"({sorted(watch_numbers(cs_text))} vs {sorted(watch_numbers(en_text))})"
        )
    for block in en.blocks:
        if len(block) >= 80 and not any(word.casefold() in EN_FUNCTION for word in words_of(block)):
            errors.append(f"{label}: long English block does not look translated: {block[:80]!r}")

    cs_blocks = [cs.title, cs.description, *cs.blocks]
    en_blocks = [en.title, en.description, *en.blocks]
    return cs_blocks, en_blocks


def check_sitemap(manifest: dict, origin: str, errors: list[str]) -> None:
    sitemap = ROOT / "sitemap.xml"
    if not sitemap.exists():
        errors.append("sitemap.xml is missing")
        return
    tree = ElementTree.parse(sitemap)
    urls = {}
    for node in tree.getroot().findall("sm:url", SM_NS):
        loc = node.findtext("sm:loc", default="", namespaces=SM_NS).strip()
        alternates = {
            link.attrib.get("hreflang"): link.attrib.get("href")
            for link in node.findall("xhtml:link", SM_NS)
        }
        urls[loc] = {
            "changefreq": node.findtext("sm:changefreq", default="", namespaces=SM_NS).strip(),
            "priority": node.findtext("sm:priority", default="", namespaces=SM_NS).strip(),
            "alternates": alternates,
        }
    expected = {abs_url(origin, "/llms.txt"), abs_url(origin, "/en/llms.txt")}
    for page in manifest["pages"]:
        cs_url = abs_url(origin, page["csPath"])
        en_url = abs_url(origin, page["enPath"])
        expected.add(cs_url)
        expected.add(en_url)
        for loc, freq_lang in ((cs_url, "cs"), (en_url, "en")):
            item = urls.get(loc)
            if not item:
                errors.append(f"sitemap is missing {loc}")
                continue
            if item["changefreq"] != page["changefreq"] or item["priority"] != page["priority"]:
                errors.append(f"sitemap metadata differs for {loc}")
            alts = item["alternates"]
            if alts.get("cs") != cs_url or alts.get("en") != en_url or alts.get("x-default") != cs_url:
                errors.append(f"sitemap hreflang differs for {loc}")
    extra = set(urls) - expected
    missing = expected - set(urls)
    for loc in sorted(missing):
        if loc not in {abs_url(origin, "/llms.txt"), abs_url(origin, "/en/llms.txt")}:
            continue
        errors.append(f"sitemap is missing {loc}")
    for loc in sorted(extra):
        errors.append(f"sitemap has an unknown URL {loc}")


def check_llms(manifest: dict, origin: str, errors: list[str]) -> None:
    cs_file = ROOT / "llms.txt"
    en_file = ROOT / "en" / "llms.txt"
    if not cs_file.exists() or not en_file.exists():
        errors.append("llms.txt and en/llms.txt must both exist")
        return
    cs_text = cs_file.read_text(encoding="utf-8")
    en_text = en_file.read_text(encoding="utf-8")
    for page in manifest["pages"]:
        if abs_url(origin, page["csPath"]) not in cs_text:
            errors.append(f"llms.txt is missing {page['csPath']}")
        if abs_url(origin, page["enPath"]) not in en_text:
            errors.append(f"en/llms.txt is missing {page['enPath']}")
    if abs_url(origin, "/en/llms.txt") not in cs_text:
        errors.append("llms.txt must point to the English llms.txt")
    if abs_url(origin, "/llms.txt") not in en_text:
        errors.append("en/llms.txt must point to the Czech llms.txt")
    for label, text in (("llms.txt", cs_text), ("en/llms.txt", en_text)):
        flat = re.sub(r"\s+", "", text)
        if "420720060817" not in flat:
            errors.append(f"{label} is missing the phone number")
        for fact in ("info@dilnamiru.cz", "88514285", "390", "350", "690", "90", "550", "10"):
            if fact not in text:
                errors.append(f"{label} is missing {fact}")
    if bad_diacritics(en_text):
        errors.append("en/llms.txt has untranslated Czech words: " + ", ".join(bad_diacritics(en_text)[:8]))
    if sum(ch in DIACRITICS for ch in cs_text) < 12:
        errors.append("llms.txt no longer looks Czech")


def check_redirects(manifest: dict, origin: str, errors: list[str]) -> None:
    for item in manifest["redirects"]:
        path = ROOT / item["csFile"]
        if not path.exists():
            errors.append(f"missing redirect {item['csFile']}")
            continue
        text = path.read_text(encoding="utf-8")
        target = item["target"]
        if f"url={target}" not in text or f'location.replace("{target}")' not in text:
            errors.append(f"{item['id']} does not redirect to {target}")
        if abs_url(origin, target) not in text:
            errors.append(f"{item['id']} canonical should be the redirect target")


def check_orphans(manifest: dict, errors: list[str]) -> None:
    known = {"404.html"}
    for page in manifest["pages"]:
        known.add(page["csFile"])
        known.add(page["enFile"])
    for item in manifest["redirects"]:
        known.add(item["csFile"])
    found = {path.relative_to(ROOT).as_posix() for path in ROOT.glob("**/index.html")}
    found.update(path.relative_to(ROOT).as_posix() for path in ROOT.glob("**/404.html"))
    for path in sorted(found - known):
        if path.startswith("scripts/"):
            continue
        errors.append(f"{path} is not listed in i18n/pages.json")
    for path in sorted(known - found):
        errors.append(f"i18n/pages.json lists missing file {path}")


def check_404(manifest: dict, errors: list[str]) -> None:
    path = ROOT / "404.html"
    if not path.exists():
        errors.append("404.html is missing")
        return
    text = path.read_text(encoding="utf-8")
    parser = parse(path)
    if 'content="noindex, follow"' not in text:
        errors.append("404.html must stay noindex")
    if 'data-lang-panel="cs"' not in text or 'data-lang-panel="en"' not in text:
        errors.append("404.html must contain Czech and English panels")
    if 'data-lang-panel="en" hidden' not in text or "<noscript>" not in text:
        errors.append("404.html must hide English until chosen, and show both without JavaScript")
    if not parser.has_lang_js:
        errors.append("404.html must load /lang.js")
    for fact in ("420720060817", "Díl na míru", "88514285"):
        if fact not in text:
            errors.append(f"404.html is missing {fact}")

    class Panels(HTMLParser):
        def __init__(self) -> None:
            super().__init__(convert_charrefs=True)
            self.depth = 0
            self.active = ""
            self.text = {"cs": [], "en": []}
            self.h1 = {"cs": 0, "en": 0}
            self.hrefs = {"cs": [], "en": []}
            self.nav: dict[str, list[dict]] = {"cs": [], "en": []}
            self.nav_label = {"cs": "", "en": ""}
            self.in_nav = False
            self.anchor: dict | None = None

        def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
            ad = {k: v or "" for k, v in attrs}
            if self.depth == 0 and ad.get("data-lang-panel") in self.text:
                self.active = ad["data-lang-panel"]
                self.depth = 1
                classes = ad.get("class", "").split()
                if tag == "nav" and "nav" in classes:
                    self.in_nav = True
                    self.nav_label[self.active] = ad.get("aria-label", "")
                return
            if not self.active:
                return
            if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}:
                self.depth += 1
            if tag == "h1":
                self.h1[self.active] += 1
            if tag == "a":
                self.hrefs[self.active].append(ad.get("href", ""))
                if self.in_nav:
                    self.anchor = {
                        "href": ad.get("href", ""),
                        "className": ad.get("class", ""),
                        "text": "",
                    }

        def handle_endtag(self, tag: str) -> None:
            if not self.active:
                return
            if tag in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}:
                return
            self.depth -= 1
            if tag == "a" and self.anchor is not None:
                self.anchor["text"] = " ".join(self.anchor["text"].split())
                self.nav[self.active].append(self.anchor)
                self.anchor = None
            if self.depth <= 0:
                self.active = ""
                self.depth = 0
                self.in_nav = False

        def handle_data(self, data: str) -> None:
            if self.anchor is not None:
                self.anchor["text"] += data
            if self.active:
                self.text[self.active].append(data)

    panels = Panels()
    panels.feed(text)
    if panels.h1["cs"] < 1 or panels.h1["en"] < 1:
        errors.append("404.html needs a heading in each language")
    check_language_text("404 en", "".join(panels.text["en"]), "en", errors)
    check_language_text("404 cs", "".join(panels.text["cs"]), "cs", errors)
    for href in panels.hrefs["en"]:
        if href.startswith("/") and not href.startswith("/en"):
            errors.append(f"404 English panel links to a Czech URL: {href}")
    for href in panels.hrefs["cs"]:
        if href.startswith("/en"):
            errors.append(f"404 Czech panel links to an English URL: {href}")
    for lang, label in (("cs", "Hlavní menu"), ("en", "Main menu")):
        expected = expected_nav(manifest, lang, False)
        got = [(item["href"], item["text"], item["className"]) for item in panels.nav[lang]]
        want = [(item["href"], item["text"], item["className"]) for item in expected]
        if got != want:
            errors.append(f"404 {lang} menu is {got}, expected {want}")
        if panels.nav_label[lang] != label:
            errors.append(f"404 {lang} menu label is {panels.nav_label[lang]!r}")
    if 'data-href-en="/en/"' not in text or 'data-title-en="Page not found | Díl na míru"' not in text:
        errors.append("404.html must switch the logo and the title with the language")


def check_support_files(errors: list[str]) -> None:
    css = (ROOT / "style.css").read_text(encoding="utf-8")
    script = (ROOT / "lang.js").read_text(encoding="utf-8")
    if ".lang-switch" not in css:
        errors.append("style.css is missing .lang-switch")
    if "data-lang-panel" not in script or "location.hash" not in script:
        errors.append("lang.js must preserve the current section and switch the 404 panels")
    agents = ROOT / "AGENTS.md"
    rule = ROOT / ".cursor" / "rules" / "bilingual-site.mdc"
    if not agents.exists() or "check-i18n.py" not in agents.read_text(encoding="utf-8"):
        errors.append("AGENTS.md must tell later agents to update both languages and run the check")
    if not rule.exists():
        errors.append(".cursor/rules/bilingual-site.mdc is missing")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--accept-copy",
        action="store_true",
        help="record copy pairs after both languages were updated together",
    )
    args = parser.parse_args()
    manifest = load_manifest()
    origin = manifest.get("origin", ORIGIN_FALLBACK)
    mapping = {page["csPath"]: page["enPath"] for page in manifest["pages"]}
    errors: list[str] = []
    blocks: dict[str, dict[str, list[str]]] = {}
    for page in manifest["pages"]:
        cs_blocks, en_blocks = check_pair(manifest, page, origin, mapping, errors)
        if cs_blocks or en_blocks:
            blocks[page["id"]] = {"cs": cs_blocks, "en": en_blocks}
    check_sitemap(manifest, origin, errors)
    check_llms(manifest, origin, errors)
    check_redirects(manifest, origin, errors)
    check_orphans(manifest, errors)
    check_404(manifest, errors)
    check_support_files(errors)

    lock = {}
    if LOCK.exists():
        lock = json.loads(LOCK.read_text(encoding="utf-8"))
    copy_problems = []
    updated = {}
    for page_id, pair in blocks.items():
        old = lock.get(page_id, [])
        current = [{"cs": cs, "en": en} for cs, en in zip(pair["cs"], pair["en"])]
        if len(pair["cs"]) != len(pair["en"]):
            continue
        if not old and not args.accept_copy:
            copy_problems.append(f"{page_id}: missing copy lock; translate both pages, then run --accept-copy")
            continue
        problems = copy_errors(old, pair["cs"], pair["en"]) if old else []
        if problems:
            copy_problems.extend(f"{page_id}: {problem}" for problem in problems)
        elif old != current:
            if args.accept_copy:
                updated[page_id] = current
            else:
                copy_problems.append(
                    f"{page_id}: both languages changed; review them, then run python3 scripts/check-i18n.py --accept-copy"
                )
        if args.accept_copy and not problems:
            updated[page_id] = current

    if args.accept_copy and not copy_problems and not errors:
        LOCK.write_text(json.dumps({page["id"]: updated.get(page["id"], lock.get(page["id"], [])) for page in manifest["pages"]}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"Updated {LOCK.relative_to(ROOT)}")
        return 0

    errors.extend(copy_problems)
    if errors:
        print(f"{len(errors)} language consistency problem(s):", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print(f"Language check passed ({len(manifest['pages'])} page pairs).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
