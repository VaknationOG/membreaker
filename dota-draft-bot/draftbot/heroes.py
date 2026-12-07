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
    "Marci": "марси",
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
    "Vengeful Spirit": "venge, венга",
    "Venomancer": "veno, вено, веном",
    "Viper": "вайпер, випер",
    "Visage": "визаж",
    "Void Spirit": "vs, вс, войд спирит",
    "Warlock": "варлок, лок",
    "Weaver": "вивер",
    "Windranger": "wr, вр, виндра, wind ranger",
    "Winter Wyvern": "ww, вв, виверна",
    "Witch Doctor": "wd, вд, доктор",
    "Wraith King": "wk, вк, скелет, skeleton king",
    "Zeus": "зевс",
}

ALIASES: dict[str, list[str]] = {k: [a.strip() for a in v.split(",") if a.strip()] for k, v in _ALIAS_SRC.items()}


def norm(s: str) -> str:
    """Lowercase, ё->е, drop everything except letters/digits (spaces too)."""
    s = s.lower().replace("ё", "е")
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
        for h in hero_stats:
            short = str(h.get("name", "")).replace("npc_dota_hero_", "")
            hero = Hero(int(h["id"]), h["localized_name"], short)
            self.heroes[hero.id] = hero
            self.by_name[hero.name.lower()] = hero
            for key in (hero.name, short, short.replace("_", " ")):
                self.exact.setdefault(norm(key), hero)
        for name, aliases in ALIASES.items():
            hero = self.by_name.get(name.lower())
            if hero:
                for a in aliases:
                    # real names win over aliases; first alias owner wins
                    self.exact.setdefault(norm(a), hero)
        self._keys = list(self.exact)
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

    def resolve_many(self, tokens: list[str]) -> tuple[list[Match], list[str]]:
        """Resolve tokens; returns (matches without duplicates, unknown tokens)."""
        matches: list[Match] = []
        unknown: list[str] = []
        seen: set[int] = set()
        for t in tokens:
            t = t.strip()
            if not t:
                continue
            r = self.resolve(t)
            if r is None:
                # maybe space-separated list without commas
                words = t.split()
                if len(words) > 1:
                    sub_m, sub_u = self.resolve_many(words)
                    for m in sub_m:
                        if m.hero.id not in seen:
                            seen.add(m.hero.id)
                            matches.append(m)
                    unknown.extend(sub_u)
                else:
                    unknown.append(t)
                continue
            hero, conf = r
            if hero.id not in seen:
                seen.add(hero.id)
                matches.append(Match(t, hero, conf))
        return matches, unknown
