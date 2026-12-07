"""Hero name resolution: names, aliases (EN/UA/RU), prefix and fuzzy matching."""
from __future__ import annotations

import re
from typing import NamedTuple

from rapidfuzz import fuzz, process

# canonical localized name -> comma separated aliases (any language)
_ALIAS_SRC: dict[str, str] = {
    "Abaddon": "abba, аба, абаддон, абадон",
    "Alchemist": "alch, алх, алхимик",
    "Ancient Apparition": "aa, аа, ancient, апарат",
    "Anti-Mage": "am, ам, антимаг, анти маг",
    "Arc Warden": "arc, aw, арк, аркварден, арк уорден",
    "Axe": "акс",
    "Bane": "бейн, бэйн",
    "Batrider": "bat, бат, батрайдер",
    "Beastmaster": "bm, бм, бист, бистмастер",
    "Bloodseeker": "bs, бс, бладсикер, блад",
    "Bounty Hunter": "bh, бх, баунти",
    "Brewmaster": "brew, брю, брюмастер, панда",
    "Bristleback": "bb, бб, bristle, бристл, бристлбек",
    "Broodmother": "brood, бруда, бруд, паук",
    "Centaur Warrunner": "centaur, cent, кентавр, кент",
    "Chaos Knight": "chaos, хаос",
    "Chen": "чен",
    "Clinkz": "clink, клинкз, клинк",
    "Clockwerk": "clock, клок, клокверк",
    "Crystal Maiden": "cm, цм, см, кристалка, crystal, рилай, rylai",
    "Dark Seer": "ds, дс, dark seer, дарк сир",
    "Dark Willow": "dw, дв, виллоу, вилоу, willow",
    "Dawnbreaker": "dawn, дон, даун, даунбрейкер",
    "Dazzle": "даззл, дазл",
    "Death Prophet": "dp, дп, банши",
    "Disruptor": "дизраптор, диз",
    "Doom": "дум",
    "Dragon Knight": "dk, дк, драгон",
    "Drow Ranger": "drow, дровка, дроу, дров",
    "Earth Spirit": "earth spirit, ерс спирит, эрс спирит, земляной",
    "Earthshaker": "es, ес, шейкер",
    "Elder Titan": "et, ет, титан",
    "Ember Spirit": "ember, ембер, эмбер",
    "Enchantress": "ench, энча, инча",
    "Enigma": "энигма, эниг",
    "Faceless Void": "void, fv, войд, фв",
    "Grimstroke": "grim, грим, гримстрок",
    "Gyrocopter": "gyro, гиро, гирокоптер, вертолет",
    "Hoodwink": "белка, худвинк",
    "Huskar": "хускар, хуск",
    "Invoker": "invo, инвокер, инвок, инво",
    "Io": "io, ио, виспа, висп, wisp",
    "Jakiro": "джакиро, жакиро, jak",
    "Juggernaut": "jugg, джагер, джаггернаут, джаг",
    "Keeper of the Light": "kotl, котл, keeper, кипер",
    "Kez": "кез",
    "Kunkka": "кунка, кунька",
    "Largo": "ларго",
    "Legion Commander": "lc, легионка, легион",
    "Leshrac": "леш, лешрак",
    "Lich": "лич",
    "Lifestealer": "ls, лс, naix, найкс, лайф, лайфстилер",
    "Lina": "лина",
    "Lion": "лион",
    "Lone Druid": "ld, лд, медведь, друид",
    "Luna": "луна",
    "Lycan": "ликан",
    "Magnus": "mag, магнус",
    "Marci": "марси, марсі",
    "Mars": "марс",
    "Medusa": "медуза, дуза",
    "Meepo": "мипо, мепо",
    "Mirana": "пота, мирана, potm",
    "Monkey King": "mk, мк, манки, обезьяна",
    "Morphling": "morph, морф, морфлинг",
    "Muerta": "муерта, муэрта",
    "Naga Siren": "naga, нага",
    "Nature's Prophet": "np, нп, furion, фурион, пророк",
    "Necrophos": "necro, некр, некра, некрофос",
    "Night Stalker": "ns, нс, найт, найтсталкер",
    "Nyx Assassin": "nyx, никс",
    "Ogre Magi": "ogre, огр, огремаг",
    "Omniknight": "omni, омни, омник",
    "Oracle": "оракл, оракул",
    "Outworld Destroyer": "od, од, outworld devourer",
    "Pangolier": "pango, панго, пангольер",
    "Phantom Assassin": "pa, па, фантомка, фантом",
    "Phantom Lancer": "pl, пл, лансер",
    "Phoenix": "феникс",
    "Primal Beast": "primal, праймал, пб",
    "Puck": "пак",
    "Pudge": "пудж, мясник",
    "Pugna": "пугна",
    "Queen of Pain": "qop, квопа, квоп",
    "Razor": "разор",
    "Riki": "рики",
    "Ringmaster": "ring, рингмастер",
    "Rubick": "рубик",
    "Sand King": "sk, ск, сандкинг",
    "Shadow Demon": "sd, сд, шедоу демон",
    "Shadow Fiend": "sf, сф, невермор, нев",
    "Shadow Shaman": "ss, шаман, shaman, rhasta, раста",
    "Silencer": "сайленсер, сайленс, сайл",
    "Skywrath Mage": "sky, скай, скайрат, skywrath",
    "Slardar": "слардар",
    "Slark": "сларк",
    "Snapfire": "бабка, снапфаер",
    "Sniper": "снайпер, снайп",
    "Spectre": "spec, спектра, спека",
    "Spirit Breaker": "sb, сб, бара",
    "Storm Spirit": "storm, шторм, штормспирит",
    "Sven": "свен",
    "Techies": "минер, текис",
    "Templar Assassin": "ta, та, таска, темпларка",
    "Terrorblade": "tb, тб, террор",
    "Tidehunter": "tide, тайд, тайдхантер",
    "Timbersaw": "timber, пила, тимбер",
    "Tinker": "тинкер, тинк",
    "Tiny": "тини",
    "Treant Protector": "treant, трент",
    "Troll Warlord": "troll, тролль, тролл",
    "Tusk": "туск",
    "Underlord": "ul, андерлорд, pit lord",
    "Undying": "андаинг, андаин",
    "Ursa": "урса",
    "Vengeful Spirit": "vs, вс, venge, венга",
    "Venomancer": "veno, вено, веном",
    "Viper": "вайпер, випер",
    "Visage": "визаж",
    "Void Spirit": "void spirit, войд спирит",
    "Warlock": "варлок, лок",
    "Weaver": "вивер",
    "Windranger": "wr, вр, виндра, wind ranger",
    "Winter Wyvern": "ww, вв, виверна",
    "Witch Doctor": "wd, вд, доктор",
    "Wraith King": "wk, вк, скелет, skeleton king",
    "Zeus": "зевс",
}

ALIASES: dict[str, list[str]] = {k: [a.strip() for a in v.split(",") if a.strip()] for k, v in _ALIAS_SRC.items()}


_CYR_MAP = str.maketrans({"ё": "е", "э": "е", "і": "и", "ї": "и", "є": "е", "ґ": "г"})


def norm(s: str) -> str:
    """Lowercase, fold ё/э->е, і/ї->и, є->е, ґ->г, drop everything except letters/digits (spaces too)."""
    s = s.lower().translate(_CYR_MAP)
    return re.sub(r"[\W_]+", "", s)


class Hero(NamedTuple):
    id: int
    name: str
    short: str


class Match(NamedTuple):
    token: str
    hero: Hero
    confidence: float


class HeroIndex:
    def __init__(self, hero_stats: list[dict]):
        self.heroes: dict[int, Hero] = {}
        self.by_name: dict[str, Hero] = {}
        self.exact: dict[str, Hero] = {}
        self._multi_keys: set[str] = set()  # keys of multi-word names/aliases
        for h in hero_stats:
            short = str(h.get("name", "")).replace("npc_dota_hero_", "")
            hero = Hero(int(h["id"]), h["localized_name"], short)
            self.heroes[hero.id] = hero
            self.by_name[hero.name.lower()] = hero
            for key in (hero.name, short, short.replace("_", " ")):
                self.exact.setdefault(norm(key), hero)
                if re.search(r"[\s\-_']", key):
                    self._multi_keys.add(norm(key))
        for name, aliases in ALIASES.items():
            hero = self.by_name.get(name.lower())
            if hero:
                for a in aliases:
                    if re.search(r"[\s\-_']", a):
                        self._multi_keys.add(norm(a))
                    # real names win over aliases; first alias owner wins
                    self.exact.setdefault(norm(a), hero)
        self._keys = list(self.exact)
        self._multi_list = sorted(self._multi_keys)
        self._fuzzy_keys = [k for k in self._keys if len(k) >= 4]

    def resolve(self, token: str) -> tuple[Hero, float] | None:
        key = norm(token)
        if not key:
            return None
        if key in self.exact:
            return self.exact[key], 1.0
        if len(key) >= 3:
            hits = [k for k in self._keys if k.startswith(key)]
            if hits:
                heroes = {self.exact[k] for k in hits}
                best = min(hits, key=lambda k: (len(k), k))
                return self.exact[best], 0.9 if len(heroes) == 1 else 0.7
        if len(key) >= 4:
            res = process.extractOne(key, self._fuzzy_keys, scorer=fuzz.WRatio, score_cutoff=80)
            if res:
                return self.exact[res[0]], res[1] / 100
        return None

    def _fuzzy_span(self, words: list[str], i: int) -> tuple[int, Hero, float] | None:
        """Typo-tolerant match of a 2-4 word span against multi-word names (plain ratio, cutoff 85)."""
        best: tuple[float, int, str] | None = None
        for n in range(2, min(4, len(words) - i) + 1):
            span = words[i:i + n]
            # don't merge words that already are separate exact heroes ("am pudge")
            if len({self.exact[norm(w)] for w in span if norm(w) in self.exact}) >= 2:
                continue
            res = process.extractOne(norm(" ".join(span)), self._multi_list, scorer=fuzz.ratio, score_cutoff=85)
            if res and (best is None or (res[1], n) > (best[0], best[1])):
                best = (res[1], n, res[0])
        if not best:
            return None
        return best[1], self.exact[best[2]], best[0] / 100

    def _resolve_chunk(self, chunk: str) -> tuple[list[Match], list[str]]:
        """Resolve one comma-delimited chunk; multi-word chunks are tokenized greedily."""
        words = chunk.split()
        if len(words) <= 1:
            r = self.resolve(chunk)
            return ([Match(chunk, r[0], r[1])], []) if r else ([], [chunk] if chunk else [])
        matches: list[Match] = []
        unknown: list[str] = []
        i = 0
        while i < len(words):
            for n in range(min(4, len(words) - i), 1, -1):  # longest exact multi-word span
                phrase = " ".join(words[i:i + n])
                if norm(phrase) in self.exact:
                    matches.append(Match(phrase, self.exact[norm(phrase)], 1.0))
                    i += n
                    break
            else:
                span = self._fuzzy_span(words, i)
                if span:
                    n, hero, score = span
                    matches.append(Match(" ".join(words[i:i + n]), hero, score))
                    i += n
                    continue
                # single word: exact, prefix, fuzzy
                r = self.resolve(words[i])
                if r:
                    matches.append(Match(words[i], r[0], r[1]))
                else:
                    unknown.append(words[i])
                i += 1
        return matches, unknown

    def resolve_many(self, tokens: list[str]) -> tuple[list[Match], list[str]]:
        """Resolve tokens; returns (matches without duplicates, unknown tokens)."""
        matches: list[Match] = []
        unknown: list[str] = []
        seen: set[int] = set()
        for t in tokens:
            t = t.strip()
            if not t:
                continue
            ms, us = self._resolve_chunk(t)
            for m in ms:
                if m.hero.id not in seen:
                    seen.add(m.hero.id)
                    matches.append(m)
            unknown.extend(us)
        return matches, unknown
