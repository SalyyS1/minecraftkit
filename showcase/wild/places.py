"""Three wild places for one world. `python3 ../../scripts/structure_kit.py make places.py OUT --lang vi` builds the pack."""
from camp import camp
from common import sk
from shrine import shrine
from tower import tower


def kit(lang="en"):
    k = sk.Kit("wild", {"en": "Wild Places", "vi": "Chốn Hoang"}, icon="spyglass", lang=lang, background="block/tuff_bricks")
    shrine(k, lang)
    tower(k, lang)
    camp(k, lang)
    return k
