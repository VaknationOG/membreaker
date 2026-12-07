"""Position fitness (0..1) per hero for positions 1-5."""
from __future__ import annotations

MIN_FITNESS = 0.45

CORE = 0.95
SECONDARY = 0.65

# Curated: well-known position heroes (localized names).
CURATED_CORE: dict[int, list[str]] = {
    1: ["Anti-Mage", "Phantom Assassin", "Juggernaut", "Faceless Void", "Luna", "Medusa", "Terrorblade",
        "Slark", "Spectre", "Morphling", "Sven", "Troll Warlord", "Gyrocopter", "Drow Ranger", "Lifestealer",
        "Ursa", "Naga Siren", "Phantom Lancer", "Wraith King", "Chaos Knight", "Alchemist", "Muerta",
        "Riki", "Weaver", "Monkey King", "Bloodseeker", "Clinkz", "Kez", "Lycan"],
    2: ["Arc Warden", "Storm Spirit", "Ember Spirit", "Void Spirit", "Puck", "Invoker", "Queen of Pain",
        "Outworld Destroyer", "Shadow Fiend", "Lina", "Zeus", "Tinker", "Templar Assassin", "Sniper",
        "Huskar", "Leshrac", "Viper", "Kunkka", "Tiny", "Meepo", "Dragon Knight", "Batrider", "Necrophos",
        "Death Prophet", "Pangolier", "Magnus", "Windranger", "Pugna", "Broodmother", "Timbersaw", "Primal Beast"],
    3: ["Axe", "Centaur Warrunner", "Tidehunter", "Mars", "Bristleback", "Legion Commander", "Underlord",
        "Dark Seer", "Sand King", "Beastmaster", "Brewmaster", "Night Stalker", "Enigma", "Doom",
        "Dawnbreaker", "Slardar", "Spirit Breaker", "Clockwerk", "Omniknight", "Abaddon", "Razor",
        "Timbersaw", "Primal Beast", "Pangolier", "Marci", "Treant Protector", "Lycan", "Necrophos"],
    4: ["Earth Spirit", "Mirana", "Tusk", "Rubick", "Skywrath Mage", "Hoodwink", "Snapfire", "Bounty Hunter",
        "Spirit Breaker", "Clockwerk", "Nyx Assassin", "Dark Willow", "Earthshaker", "Windranger", "Techies",
        "Ringmaster", "Shadow Demon", "Grimstroke", "Lion", "Jakiro", "Marci", "Silencer", "Disruptor",
        "Venomancer", "Vengeful Spirit", "Phoenix", "Io", "Treant Protector", "Enchantress", "Elder Titan",
        "Keeper of the Light", "Largo", "Pugna", "Visage", "Ogre Magi", "Dazzle", "Oracle", "Witch Doctor"],
    5: ["Crystal Maiden", "Lich", "Lion", "Shadow Shaman", "Witch Doctor", "Dazzle", "Warlock", "Jakiro",
        "Vengeful Spirit", "Io", "Oracle", "Winter Wyvern", "Ogre Magi", "Undying", "Treant Protector", "Chen",
        "Disruptor", "Ancient Apparition", "Silencer", "Grimstroke", "Enchantress", "Keeper of the Light",
        "Abaddon", "Omniknight", "Shadow Demon", "Skywrath Mage", "Bane", "Snapfire", "Dark Willow",
        "Venomancer", "Pugna", "Phoenix", "Rubick", "Techies", "Largo", "Hoodwink", "Nyx Assassin", "Tusk"],
}

# Usable-but-not-standard picks (moderate fitness).
CURATED_SECONDARY: dict[int, list[str]] = {
    1: ["Arc Warden", "Templar Assassin", "Razor", "Sniper", "Dragon Knight", "Huskar", "Lone Druid",
        "Tiny", "Necrophos", "Viper", "Pangolier", "Ember Spirit", "Marci", "Primal Beast"],
    2: ["Grimstroke", "Rubick", "Lone Druid", "Bristleback", "Mirana", "Skywrath Mage", "Dark Willow",
        "Lion", "Jakiro", "Shadow Demon", "Visage", "Ringmaster", "Hoodwink", "Alchemist", "Phantom Assassin",
        "Riki", "Bounty Hunter", "Lifestealer", "Night Stalker", "Axe", "Mars", "Legion Commander", "Venomancer",
        "Enigma", "Warlock"],
    3: ["Lone Druid", "Mirana", "Bloodseeker", "Phantom Lancer", "Wraith King", "Legion Commander", "Huskar",
        "Dragon Knight", "Tiny", "Windranger", "Venomancer", "Kunkka", "Viper", "Monkey King", "Earthshaker",
        "Ember Spirit", "Weaver", "Riki", "Lone Druid", "Shadow Demon", "Silencer", "Lifestealer"],
    4: ["Bane", "Chen", "Crystal Maiden", "Lich", "Shadow Shaman", "Winter Wyvern", "Undying", "Ancient Apparition",
        "Zeus", "Lina", "Storm Spirit", "Void Spirit", "Puck", "Ember Spirit", "Batrider", "Kunkka", "Magnus",
        "Dawnbreaker", "Mars", "Tidehunter", "Centaur Warrunner", "Sand King", "Dark Seer", "Night Stalker",
        "Underlord", "Warlock", "Brewmaster", "Beastmaster", "Bristleback", "Axe"],
    5: ["Mirana", "Spirit Breaker", "Clockwerk", "Earthshaker", "Earth Spirit", "Windranger", "Elder Titan",
        "Ringmaster", "Bounty Hunter", "Dawnbreaker", "Sand King", "Tidehunter", "Centaur Warrunner",
        "Lina", "Zeus", "Death Prophet", "Marci", "Mars", "Underlord"],
}

_CORE_BY_HERO: dict[str, dict[int, float]] = {}
for _pos, _names in CURATED_CORE.items():
    for _n in _names:
        _CORE_BY_HERO.setdefault(_n, {})[_pos] = CORE
for _pos, _names in CURATED_SECONDARY.items():
    for _n in _names:
        _CORE_BY_HERO.setdefault(_n, {}).setdefault(_pos, SECONDARY)


def _clip(x: float) -> float:
    return max(0.0, min(1.0, x))


def role_fitness(roles: list[str], pos: int) -> float:
    """Heuristic fitness from OpenDota roles (used for heroes not in the curated lists)."""
    r = set(roles or [])
    carry, support = "Carry" in r, "Support" in r
    if pos == 1:
        return _clip(0.85 if carry else 0.15)
    if pos == 2:
        return _clip(0.3 + 0.2 * ("Nuker" in r) + 0.15 * ("Escape" in r) + 0.2 * carry)
    if pos == 3:
        return _clip(0.25 + 0.3 * ("Durable" in r) + 0.3 * ("Initiator" in r) - 0.15 * support)
    if pos == 4:
        return _clip(0.25 + 0.3 * support + 0.2 * ("Disabler" in r) + 0.15 * ("Initiator" in r))
    return _clip(0.2 + 0.4 * support + 0.15 * ("Disabler" in r) - 0.2 * carry)


def position_fitness(name: str, roles: list[str], pos: int) -> float:
    curated = _CORE_BY_HERO.get(name)
    if curated is not None:
        if pos in curated:
            return curated[pos]
        return min(role_fitness(roles, pos), 0.3)
    return role_fitness(roles, pos)


def fits_position(name: str, roles: list[str], pos: int) -> bool:
    return position_fitness(name, roles, pos) >= MIN_FITNESS
