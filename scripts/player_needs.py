"""Feelings of a test player: counted from what really happened to him, never by the mind that plays him.

Studies of 2026 (arXiv 2606.20708, 2603.11245) show that a language model asked to play a person stays friendly and hardly ever
walks away, also when its text allows it. So the wish to go on, fear, the wish for company, pride and habituation are numbers
in here. The mind is told how it feels; it does not decide whether it is bored. Nothing in this file knows a game.
"""
from __future__ import annotations

# What something seen for the first time is worth, and how fast one gets used to more of its kind: the tenth lantern is no news.
WORTH = {"place": (1.4, 6), "words": (1.6, 10), "window": (5.0, 8), "figure": (3.0, 4), "thing": (1.6, 6), "monster": (3.0, 4), "sound": (0.6, 4), "got": (4.0, 6), "reward": (9.0, 6), "travel": (5.0, 4), "spoken": (3.0, 6)}


class Needs:
    """will: 0 has had enough, 100 cannot stop. fear, company (0 = not alone, 100 = lonely) and pride go from 0 to 100."""

    def __init__(self, character: dict, now: float = 0.0):
        get = lambda key, usual: float(character.get(key, usual))       # noqa: E731
        self.will = get("patience", 75)
        self.top = max(100.0, self.will)
        self.drain = get("drain", 0.10)                                 # per second; grows while nothing new happens
        self.wonder_for = get("curiosity", 1.0)                         # how much something new gives back
        self.temper = get("temper", 4.0)                                # what a failure costs
        self.courage = get("courage", 0.6)
        self.sociable = float((character.get("likes") or {}).get("talk", 0.6))
        self.fear, self.company, self.pride = 0.0, 20.0, 0.0
        self.known: dict[str, set] = {}                                 # kind -> everything of it that is no news any more
        self.again: dict[str, int] = {}                                 # failure -> how often
        self.fails = 0                                                  # in a row
        self.quiet = 0.0                                                # seconds without anything new, shortened by every small novelty
        self.asked: float | None = None                                 # when he said something that nobody has answered yet
        self.unheard = 0
        self.last = now
        self.course: list[tuple[float, float]] = [(round(now, 1), round(self.will, 1))]      # (second, will), for the report

    # ------------------------------------------------------------ what happens to him
    def passed(self, now: float) -> None:
        """Time alone already tires, and more so the longer nothing new comes."""
        seconds, self.last = max(0.0, min(30.0, now - self.last)), max(now, self.last)
        self.quiet += seconds
        self._will(-self.drain * seconds * (1 + self.quiet / 30))
        self.fear *= 0.5 ** (seconds / 40)
        self.pride *= 0.5 ** (seconds / 90)
        self.company = min(100.0, self.company + seconds * 0.25 * self.sociable)
        if self.asked is not None and now - self.asked > 20:
            self.asked, self.unheard = None, self.unheard + 1
            self.company = min(100.0, self.company + 15 * self.sociable)
            self._will(-self.temper * 0.5 * self.sociable)
        if now - self.course[-1][0] >= 5:
            self.course.append((round(now, 1), round(self.will, 1)))

    def wonder(self, kind: str, key: str = "") -> float:
        """Something of this kind was noticed. Returns what it was worth: 0 for what he knows, less and less for more of the same kind."""
        seen = self.known.setdefault(kind, set())
        if key and key in seen:
            return 0.0
        base, used_to = WORTH.get(kind, (1.0, 6))
        worth = base / (1 + len(seen) / used_to)
        seen.add(key or f"#{len(seen)}")
        self.quiet = max(0.0, self.quiet - worth * 12)
        self._will(min(9.0, worth) * self.wonder_for)
        return worth

    def failed(self, what: str) -> None:
        """The same failure annoys more every time, up to three times as much."""
        self.fails += 1
        self.again[what] = self.again.get(what, 0) + 1
        self._will(-self.temper * min(3, self.again[what]))

    def worked(self) -> None:
        self.fails = max(0, self.fails - 1)

    def hurt(self, hearts: float) -> None:
        self.fear = min(100.0, self.fear + hearts * 14 * (1.5 - self.courage))
        self._will(-self.temper * 0.25 * min(4.0, hearts))

    def died(self) -> None:
        """One death is part of a game. The same again and again is the reason why real players leave."""
        self.fear = min(100.0, self.fear + 30 * (1.5 - self.courage))
        self.failed("death")
        self.failed("death")

    def spoken_to(self) -> None:
        self.asked, self.unheard = None, 0
        self.company = max(0.0, self.company - 35)
        self.wonder("spoken")

    def said(self, now: float) -> None:
        if self.asked is None:
            self.asked = now

    def scared(self) -> None:
        """He comes back to a place where something hurt him."""
        self.fear = min(100.0, self.fear + 22 * (1.5 - self.courage))

    def proud(self, much: float = 40) -> None:
        self.pride = min(100.0, self.pride + much)
        self.wonder("reward")

    def _will(self, change: float) -> None:
        self.will = max(-20.0, min(self.top, self.will + change))

    # ------------------------------------------------------------ how he feels
    def mood(self) -> dict:
        return {"will": round(max(0.0, self.will)), "fear": round(self.fear), "company": round(self.company), "pride": round(self.pride)}

    def feelings(self) -> list[tuple[str, dict]]:
        """Names of feelings with their numbers; the body puts them into words of the player's language."""
        out: list[tuple[str, dict]] = []
        if self.fear > 45:
            out.append(("feel_afraid", {}))
        elif self.fear > 20:
            out.append(("feel_uneasy", {}))
        if self.fails >= 3:
            out.append(("feel_annoyed", {}))
        if self.quiet > 45:
            out.append(("feel_bored", {"seconds": round(self.quiet / 10) * 10}))
        if self.pride > 25:
            out.append(("feel_proud", {}))
        if self.unheard:
            out.append(("feel_unheard", {}))
        elif self.company > 70:
            out.append(("feel_lonely", {}))
        if self.will < 12:
            out.append(("feel_leaving", {}))
        elif self.will < 30:
            out.append(("feel_fading", {}))
        elif not out:
            out.append(("feel_fine" if self.will < 70 else "feel_keen", {}))
        return out

    def enough(self) -> bool:
        return self.will <= 0
