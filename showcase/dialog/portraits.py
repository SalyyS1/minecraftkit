"""The four people of the islands, described for scripts/portrait_kit.py."""
import portrait_kit

PEOPLE = {
    "mira": {"theme": "spring", "skin": "fair", "face": "oval", "eyes": "leaf", "lashes": True, "hair": {"style": "long", "color": "chestnut"}, "headwear": "flower_crown",
             "clothes": {"style": "tunic", "color": "leaf", "trim": "paper"}, "emblem": "blossom"},
    "koa": {"theme": "summer", "skin": "deep", "face": "round", "eyes": "teal", "hair": {"style": "short", "color": "black"}, "headwear": "straw_hat",
            "clothes": {"style": "tunic", "color": "sand", "trim": "teal"}, "emblem": "drop"},
    "rowan": {"theme": "autumn", "skin": "tan", "face": "square", "eyes": "autumn", "hair": {"style": "wild", "color": "ginger"}, "beard": "full", "headwear": "goggles",
              "clothes": {"style": "apron", "color": "wood", "trim": "autumn"}, "extras": ["freckles"], "emblem": "anvil"},
    "isolde": {"theme": "winter", "skin": "pale", "face": "narrow", "eyes": "violet", "lashes": True, "hair": {"style": "straight", "color": "white"}, "headwear": "diadem",
               "clothes": {"style": "robe", "color": "night", "trim": "gold"}, "emblem": "flake"},
}


def portrait(name, mood="calm"):
    return portrait_kit.portrait(PEOPLE[name], mood)


def frames(name, mood="calm"):
    return portrait_kit.frames(PEOPLE[name], mood)
