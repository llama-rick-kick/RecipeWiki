"""Parse in-memory documents. The public entry point is agent.extract.extract."""
import json
import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from .security import ExtractionLimit, bounded, check_json_depth, plain

FIELDS = {
    "name": "title", "description": "description", "recipeYield": "yield",
    "prepTime": "prep_time", "cookTime": "cook_time", "totalTime": "total_time",
    "recipeCuisine": "cuisine", "recipeCategory": "category", "author": "author",
    "publisher": "publisher", "image": "image", "url": "source_url",
    "recipeIngredient": "ingredient", "recipeInstructions": "step",
}
REQUIRED = {"title", "ingredient", "step"}


def kinds(obj):
    value = obj.get("@type", [])
    return {kind.rstrip("/").split("/")[-1] for kind in
            (value if isinstance(value, list) else [value]) if isinstance(kind, str)}


def clean(value, limits):
    if not isinstance(value, str):
        return ""
    bounded(len(value), limits.field_chars, "field length")
    bounded(len(value), 10000, "profile text")
    value = value.replace("\r\n", "\n").strip()
    if value:
        plain(re.sub(r"[\n\t]", " ", value), limits.field_chars)
    return value


class Candidate:
    def __init__(self, method, limits):
        self.method = method
        self.limits = limits
        self.items = []
        self.warnings = []
        self.counts = {}
        self.output_chars = 0

    def warn(self, message):
        if message not in self.warnings:
            self.warnings.append(message)

    def add(self, key, value, path, groups=()):
        value = clean(value, self.limits)
        if not value:
            self.warn("unsupported or empty " + key)
            return
        if key in ("canonical_url", "source_url", "image"):
            try:
                url = urlsplit(value)
                if url.scheme not in ("", "https", "http") or url.username is not None or "\\" in value:
                    raise ValueError()
            except ValueError:
                self.warn("unsupported URL reference")
                return
        count = self.counts.get(key, 0) + 1
        self.counts[key] = count
        if key in ("ingredient", "step"):
            bounded(count, getattr(self.limits, key + "s"), key)
        elif key in ("title", "prep_time", "cook_time", "total_time", "yield") and count > 1:
            self.warn("ambiguous " + key)
        bounded(len(self.items) + 1, self.limits.nodes, "evidence")
        self.output_chars += len(value) + len(path) + sum(map(len, groups))
        bounded(self.output_chars, 1000000, "recipe output")
        self.items.append((key, value, path, groups))

    def finish(self):
        missing = sorted((set(FIELDS.values()) | {"canonical_url"}) - self.counts.keys())
        confidence = "high" if self.method == "json-ld" else "medium"
        if self.warnings or REQUIRED.intersection(missing):
            confidence = "low"
        return dict(method=self.method, confidence=confidence, missing=missing,
                    warnings=self.warnings, evidence=self.items)


def collect(candidate, key, value, path, groups=()):
    if isinstance(value, list):
        for i, item in enumerate(value):
            collect(candidate, key, item, f"{path}[{i}]", groups)
        return
    if isinstance(value, dict):
        types = kinds(value)
        if key == "step" and "HowToTip" in types:
            candidate.add("tip", value.get("text"), path + ".text", groups)
            return
        if "Recipe" in types:
            candidate.warn("nested recipe excluded")
            return
        if key in ("ingredient", "step") and "itemListElement" in value:
            label = clean(value.get("name"), candidate.limits)
            collect(candidate, key, value["itemListElement"], path + ".itemListElement",
                    groups + (label,) if label else groups)
            return
        names = {"image": ("contentUrl", "url", "@id"), "source_url": ("url", "@id"),
                 "step": ("text", "item"), "ingredient": ("text", "item")}
        for name in names.get(key, ("name",)):
            if name in value:
                collect(candidate, key, value[name], path + "." + name, groups)
                return
        candidate.warn("unsupported " + key)
        return
    if key == "yield" and type(value) in (int, float):
        value = str(value)
    if key == "step" and isinstance(value, str) and "\n" in value:
        bounded(len(value), candidate.limits.field_chars, "field length")
        for i, line in enumerate(value.splitlines(), 1):
            if line.strip():
                candidate.add(key, line, f"{path}:line{i}", groups)
        return
    candidate.add(key, value, path, groups)


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON key")
    return result


def invalid_number(_):
    raise ValueError("invalid JSON number")


def structured(soup, limits, warnings):
    results = []
    blocks = nodes = 0
    for script in soup.find_all("script"):
        if script.get("type", "").split(";")[0].strip().lower() != "application/ld+json":
            continue
        blocks += 1
        bounded(blocks, limits.blocks, "JSON block count")
        text = script.string or ""
        bounded(len(text.encode("utf8")), limits.json_bytes, "JSON block size")
        try:
            check_json_depth(text, limits.depth)
            root = json.loads(text, object_pairs_hook=unique_object, parse_constant=invalid_number,
                              parse_float=str)
        except ExtractionLimit:
            raise
        except (ValueError, RecursionError):
            warnings.append(f"invalid JSON-LD block {blocks}")
            continue
        stack = [(root, f"json-ld[{blocks}]")]
        while stack:
            obj, path = stack.pop()
            nodes += 1
            bounded(nodes, limits.nodes, "JSON nodes")
            if isinstance(obj, list):
                bounded(nodes + len(stack) + len(obj), limits.nodes, "JSON nodes")
                stack.extend((obj[i], f"{path}[{i}]") for i in reversed(range(len(obj))))
            elif isinstance(obj, dict):
                if "Recipe" in kinds(obj):
                    bounded(len(results) + 1, limits.recipes, "recipe")
                    candidate = Candidate("json-ld", limits)
                    for prop, key in FIELDS.items():
                        if prop in obj:
                            collect(candidate, key, obj[prop], path + "." + prop)
                    results.append(candidate)
                for key, child in reversed(obj.items()):
                    if key != "@context" and isinstance(child, (dict, list)):
                        bounded(len(key), 128, "JSON key")
                        bounded(nodes + len(stack) + 1, limits.nodes, "JSON nodes")
                        stack.append((child, path + "." + plain(key, 128)))
    return results


HEADING_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6")
HEADINGS = {"steps": "step", "ingredients": "ingredient", "instructions": "step",
            "directions": "step",
            "method": "step", "preparation": "step", "tips": "tip", "cooking tips": "tip"}


def html_candidate(scope, limits, index):
    candidate = Candidate("html", limits)
    active = None
    groups = ()
    level = 0
    for number, tag in enumerate(scope.find_all(True), 1):
        path = f"html[{index}]/element[{number}]"
        props = tag.get("itemprop", "").split()
        prop = next((name for name in props if name in FIELDS), None)
        if prop in ("recipeInstructions", "recipeIngredient") and tag.find("li"):
            for pos, item in enumerate(tag.find_all("li"), 1):
                if not item.find("li") and not item.get("itemprop") and not item.find(attrs={"itemprop": True}):
                    candidate.add(FIELDS[prop], item.get_text(" ", strip=True),
                                  f"{path}/li[{pos}]", groups)
            continue
        if prop and not tag.find(attrs={"itemprop": True}):
            value = tag.get("content") or tag.get("datetime") or tag.get("src") or tag.get("href")
            candidate.add(FIELDS[prop], value or tag.get_text(" ", strip=True), path, groups)
            continue
        if tag.name in HEADING_TAGS:
            title = clean(tag.get_text(" ", strip=True), limits)
            kind = HEADINGS.get(title.lower().rstrip(":"))
            if kind:
                active, groups, level = kind, (), int(tag.name[1])
            elif active and int(tag.name[1]) > level:
                groups = (title,)
            else:
                active, groups = None, ()
                if tag.name == "h1" or (tag.name == "h2" and not candidate.items):
                    candidate.add("title", title, path)
        elif active and tag.name == "li" and not tag.find(["ul", "ol"]):
            if (not tag.find(attrs={"itemprop": True})
                    and not tag.find_parent(attrs={"itemprop": ["recipeInstructions", "recipeIngredient"]})):
                candidate.add(active, tag.get_text(" ", strip=True), path, groups)
    return candidate


def fallback(soup, limits, warnings):
    for node in soup.select("script,style,template,noscript,nav,footer,aside,[hidden],[aria-hidden=true]"):
        node.extract()
    scopes = soup.select('[itemtype$="/Recipe"], .recipe-card, .wprm-recipe-container')
    if not scopes:
        scopes = soup.find_all("article") or [soup]
    bounded(len(scopes), limits.recipes, "recipe")
    results = []
    for i, scope in enumerate(scopes, 1):
        if any(scope is parent for other in scopes for parent in other.parents):
            warnings.append("nested HTML container skipped")
            continue
        headings = [HEADINGS.get(h.get_text(" ", strip=True).lower().rstrip(":"))
                    for h in scope.find_all(HEADING_TAGS)]
        if (headings.count("ingredient") > 1 or headings.count("step") > 1
                or len(scope.find_all("h1")) > 1):
            warnings.append("ambiguous HTML sections skipped")
            continue
        candidate = html_candidate(scope, limits, i)
        if {"ingredient", "step"} & candidate.counts.keys():
            results.append(candidate)
    return results


def parse(body, limits):
    bounded(len(body), limits.html_bytes, "HTML size")
    bounded(body.count(b"<"), limits.nodes, "HTML nodes")
    soup = BeautifulSoup(body.decode("utf-8-sig"), "html.parser")
    warnings = []
    records = structured(soup, limits, warnings)
    canonical = soup.select_one('link[rel~="canonical"][href]')
    if len(records) <= 1:
        alternative = fallback(soup, limits, warnings)
        if not records:
            records = alternative
        elif len(alternative) == 1 and REQUIRED.issubset(alternative[0].counts):
            original = records[0]

            def values(record, key):
                return [x[1] for x in record.items if x[0] == key]

            common = REQUIRED.intersection(original.counts)
            if any(values(original, key) != values(alternative[0], key) for key in common):
                original.warn("conflicting HTML evidence")
            elif common != REQUIRED:
                records = alternative
                warnings.append("incomplete JSON-LD replaced by standalone HTML")
    recipes = []
    for record in records:
        if not {"ingredient", "step"}.intersection(record.counts):
            warnings.append("recipe without usable ingredients or steps")
            continue
        if canonical:
            record.add("canonical_url", canonical["href"], "link[rel=canonical]")
        recipes.append(record.finish())
    if not recipes:
        warnings.append("no usable recipe")
    return dict(recipes=recipes, warnings=warnings)
