"""House-style names for the timeline assembler — issue 63, part 63.4.

Moved out of ``TimelineAssembler`` unchanged in behaviour: epoch names from the
C99079 house terms, activity short names, instance names, and the registries
that keep every one of them unique across a study. One ``Naming`` per
assembly; ``TimelineAssembler.clear`` makes a fresh one.
"""

import re
from pathlib import Path
from typing import ClassVar

import yaml

_HOUSE_NAMES_PATH = Path(__file__).parent.parent / "data" / "house_names.yaml"


class Naming:
    _house_names: dict | None = None

    _ACT_STOPWORDS: ClassVar[set] = {
        "of", "the", "and", "or", "a", "an", "for", "to", "in", "at", "by",
        "with", "per", "on", "from", "if",
    }  # fmt: skip

    _SAI_TEXT_PATTERNS = (
        (re.compile(r"^day\s*(-?\d+)$", re.IGNORECASE), "D{}"),
        (re.compile(r"^week\s*(-?\d+)$", re.IGNORECASE), "W{}"),
        (re.compile(r"^cycle\s*(\d+)[ ,]*day\s*(-?\d+)$", re.IGNORECASE), "C{}D{}"),
    )

    _UNIT_PREFIXES: ClassVar[dict] = {
        "day": "D",
        "d": "D",
        "week": "W",
        "wk": "W",
        "w": "W",
        "hour": "H",
        "hr": "H",
        "h": "H",
        "minute": "MIN",
        "min": "MIN",
        "month": "MTH",
        "mth": "MTH",
        "year": "Y",
        "yr": "Y",
        "y": "Y",
    }

    def __init__(self):
        # SAI names are derived from timing/visit text (D1, W12, SCREENING) so
        # the timing sheet's from/to references are human-readable. The
        # registry keeps them unique across every timeline in the study; a
        # name belongs to the first timeline that uses it.
        self._sai_name_registry: dict[str, int] = {}
        self._sai_name_timeline: dict[str, int] = {}
        self._activity_name_registry: dict[str, str] = {}
        # Epoch names come from the CT epoch terms, which are deliberately
        # many-to-one: two screening periods, or three treatment cycles, all
        # ask for the same house name. Registered under the QUALIFIED name, so
        # `T1-SCR` and `T2-SCR` remain distinct in a multi-timeline study.
        self._epoch_name_registry: dict[str, str] = {}
        self.multi_timeline: bool = False

    # ------------------------------------------------------------------
    # Shared helpers

    def qualify(self, name: str, t: int) -> str:
        """House style: `E1` in a single-timeline study, `T2-E1` where several
        timelines are built. Prefixing unconditionally makes every identifier
        in the common case four characters longer for no gain."""
        return f"T{t}-{name}" if self.multi_timeline else name

    @classmethod
    def house(cls) -> dict:
        """The curated short-name vocabulary, loaded once.

        `data/house_names.yaml` is meant to be added to: an entry there beats
        the generated form, so curating a name is how an ugly one gets fixed.
        A missing or unreadable file degrades to generation for everything
        rather than failing the assembly."""
        if cls._house_names is None:
            try:
                cls._house_names = (
                    yaml.safe_load(_HOUSE_NAMES_PATH.read_text(encoding="utf-8")) or {}
                )
            except (OSError, yaml.YAMLError):
                cls._house_names = {}
        return cls._house_names

    @staticmethod
    def name_key(text: str) -> str:
        """Lookup key: case, punctuation, whitespace and a trailing footnote
        marker all removed. `Pregnancy Test`, `pregnancy test` and
        `Pregnancy testb` resolve to the same entry."""
        t = (text or "").strip().lower()
        t = re.sub(r"[\s,;]*\(?[a-z]?\d{1,2}\)?$", "", t)
        t = re.sub(r"[^a-z0-9/ -]+", " ", t)
        return re.sub(r"\s+", " ", t).strip()

    @staticmethod
    def identity(text: str) -> str:
        """What counts as the SAME thing when deciding a name is taken.

        Surrounding whitespace and case, nothing else. Deliberately NOT
        ``name_key``, which strips a trailing number: that is right for a
        house-name lookup and wrong for identity, because it makes `Cycle 1`
        and `Cycle 2` — two real epochs — indistinguishable.
        """
        return (text or "").strip().casefold()

    def significant_words(self, text: str) -> list[str]:
        return [
            w
            for w in re.split(r"[^A-Za-z0-9]+", text or "")
            if w and w.lower() not in self._ACT_STOPWORDS
        ]

    def initials(self, text: str) -> str:
        """Initials of the significant words, uppercased and capped. A single
        word gives its first four characters."""
        words = self.significant_words(text)
        if not words:
            return ""
        return (
            words[0][:4] if len(words) == 1 else "".join(w[0] for w in words)[:6]
        ).upper()

    # ------------------------------------------------------------------
    # Epochs

    def epoch_term(self, label: str) -> str | None:
        """The CDISC C99079 (SDTM Epoch) submission value the label matches in
        `data/house_names.yaml` (`Screening` -> `SCREENING`), or None.

        The one match both the epoch's name (`epoch_name`) and its type
        (GitHub 93) come from."""
        key = self.name_key(label)
        if not key:
            return None
        pairs = [
            (c, term)
            for term, entry in (self.house().get("epochs") or {}).items()
            for c in (entry.get("match") or [])
        ]
        # Longest candidate first: `long-term follow-up` must not be taken
        # by `follow-up`, which it ends with.
        for candidate, term in sorted(pairs, key=lambda x: -len(x[0])):
            if (
                key == candidate
                or key.startswith(candidate + " ")
                or key.endswith(" " + candidate)
            ):
                return term
        return None

    def epoch_name(self, label: str, index: int) -> str:
        """House-style epoch name.

        Matched against the CDISC C99079 (SDTM Epoch) terms in
        `data/house_names.yaml` (`epoch_term`) — SCREENING -> `SCR`,
        FOLLOW-UP -> `FU` — so the same phase carries the same name across
        protocols however the document words it. Unmatched epochs generate
        from the label.

        The result is the house name for this label alone and may already be
        held by another epoch in the same study — the matching is many-to-one
        by design. `claim_epoch_name` is what makes it unique; call it on the
        qualified form, never use this on its own."""
        if not self.name_key(label):
            return f"EP{index}"
        term = self.epoch_term(label)
        if term:
            return self.house()["epochs"][term]["name"]
        # No CT term fits — generate the same way an activity does, rather
        # than truncating a slug mid-word (`BONEMARROWSU`).
        return self.initials(label) or f"EP{index}"

    def claim_epoch_name(self, name: str, label: str) -> str:
        """Claim ``name`` for ``label``, or the next free ordinal of it.

        A name is a cross-reference key and has to be unique within the study,
        however it was arrived at. Two epochs labelled `Period I - Screening`
        and `Period II - Screening` both resolve to `SCR`; without this the
        second raises a duplicate cross-reference in the builder and the
        failure propagates until the study itself comes back None.

        **Only a DIFFERENT epoch takes an ordinal.** Asking again for a name
        already held by the same label hands back that same name. The ordinal
        goes on the LOSER, never the holder.
        """
        taken = self._epoch_name_registry
        identity = self.identity(label)
        if taken.get(name, identity) == identity:
            taken[name] = identity
            return name
        ordinal = 2
        while f"{name}{ordinal}" in taken:
            ordinal += 1
        taken[f"{name}{ordinal}"] = identity
        return f"{name}{ordinal}"

    # ------------------------------------------------------------------
    # Activities

    def activity_name(self, text: str, seq: int, identity: str | None = None) -> str:
        """House style short name for an activity: `VS`, `IC`, `ECG`.

        `name` is a shorthand identifier — short, unique, and meaningful enough
        to follow a cross-reference by eye. The protocol's own wording is the
        `label`. Derivation is initials of the significant words (one word
        gives its first four characters). A collision extends the abbreviation
        from the word that diverges rather than appending a number:
        `physical examination` -> `PE`, `participant education` -> `PEDU`.

        A curated name can collide too, by design (`house_names.yaml` maps
        synonyms onto one name). The first label to ask keeps it; a later one
        with different text is named as though it were not curated.

        ``identity`` overrides what counts as the same activity, for a row
        that shares its text with another activity yet is not it (a child
        named as its own group, issue 88): it is then named apart.
        """
        raw = (text or "").strip()
        if not raw:
            return f"ACT{seq}"
        table = self.house().get("activities") or {}
        key = self.name_key(raw)
        curated = table.get(key)
        if curated is None and len(key) > 4 and key[-1].isalpha():
            # `Pregnancy testb` — a footnote LETTER. Only consulted to find a
            # curated entry; the text itself is never rewritten.
            curated = table.get(key[:-1].strip())
        taken = self._activity_name_registry
        me = identity or self.identity(raw)
        if curated and taken.get(curated, me) == me:
            taken[curated] = me
            return curated
        words = self.significant_words(raw)
        if not words:
            return f"ACT{seq}"
        base = self.initials(raw)
        if base not in taken:
            taken[base] = me
            return base
        if taken[base] == me:
            return base
        for extra in range(1, 4):  # PE -> PEDU -> PEDUC
            longer = "".join(w[: 1 + extra] for w in words)[:8].upper()
            if longer not in taken:
                taken[longer] = me
                return longer
        n = 2
        while f"{base}{n}" in taken:
            n += 1
        taken[f"{base}{n}"] = me
        return f"{base}{n}"

    # ------------------------------------------------------------------
    # Scheduled activity instances

    def sai_name(
        self,
        timing_text: str | None,
        timing_value: int | None,
        timing_unit: str | None,
        visit_text: str | None,
        t: int,
        index: int,
        cycle: int | None = None,
    ) -> str:
        """Human-readable SAI name for the timing sheet's from/to references.
        In a single-cycle column with a day timing, from the parsed cycle and
        day (``cycle=2``, ``Day 8`` → ``C2D8``, issue 66); otherwise derived
        from the timing text (``Day 1`` → ``D1``, ``Week 12`` → ``W12``,
        ``Cycle 2 Day 1`` → ``C2D1``), else an upper-cased slug of the timing
        or visit text, else the positional fallback ``T{t}-SAI-{n}``. Unique
        across the study (``_register_sai``)."""
        if cycle is not None and timing_value is not None and timing_unit == "day":
            base = f"C{cycle}D{timing_value}"
        else:
            base = self._sai_base_name(
                timing_text, timing_value, timing_unit, visit_text
            )
        return self._register_sai(base or f"T{t}-SAI-{index + 1}", t)

    def decision_name(self, cycle: str | int | None, t: int) -> str:
        """A cycle range's decision (issue 69): ``C3+DEC``. Uniqued across
        the study with the SAI names."""
        return self.cycle_name(cycle, "DEC", t)

    def cycle_name(self, cycle: str | int | None, suffix: str, t: int) -> str:
        """A cycle's loop instance (issues 69, 95): ``C3+ENTRY``, ``C3+PAD``,
        ``C3+DEC``; ``T1-PAD`` with no cycle."""
        return self._register_sai(
            f"C{cycle}{suffix}" if cycle is not None else f"T{t}-{suffix}", t
        )

    def start_name(self, t: int) -> str:
        """The start instance of a timeline whose first column is a delay
        from it (issue 92): ``T1-START``."""
        return self._register_sai(f"T{t}-START", t)

    def end_name(self, t: int) -> str:
        """The end instance after a range that is the last column (issue
        69): ``T1-END``."""
        return self._register_sai(f"T{t}-END", t)

    def gate_name(self, n: int, t: int, suffix: str = "") -> str:
        """A gate's instances (issue 74, R8): ``GATE1`` (its column),
        ``GATE1ENTRY`` and ``GATE1PAD`` (issue 95), ``GATE1DEC`` (its
        decision), ``GATE1END`` (its end node)."""
        return self._register_sai(f"GATE{n}{suffix}", t)

    def repeat_name(self, n: int, t: int, suffix: str = "") -> str:
        """An open repeat's loop (issue 84): ``REPEAT1ENTRY`` and
        ``REPEAT1PAD`` (issue 95), ``REPEAT1DEC`` (its decision),
        ``REPEAT1END`` (its end node)."""
        return self._register_sai(f"REPEAT{n}{suffix}", t)

    def _register_sai(self, base: str, t: int) -> str:
        """``base``, unique in the study: a name another timeline has takes this
        one's number (``T2-D1``), and a repeat within a timeline a numeric
        suffix (``D1-2``)."""
        if self._sai_name_timeline.setdefault(base, t) != t:
            base = f"T{t}-{base}"
        count = self._sai_name_registry.get(base, 0) + 1
        self._sai_name_registry[base] = count
        return base if count == 1 else f"{base}-{count}"

    def _sai_base_name(
        self,
        timing_text: str | None,
        timing_value: int | None,
        timing_unit: str | None,
        visit_text: str | None,
    ) -> str:
        for source, text in (
            ("timing", timing_text or ""),
            ("visit", visit_text or ""),
        ):
            text = text.strip()
            if not text:
                continue
            if source == "timing" and re.fullmatch(r"[+-]?\d+", text):
                # A bare number is a day/week count — prefix with the unit
                # letter, preferring the signed value (the text often drops
                # the sign).
                unit = (timing_unit or "").strip().lower().rstrip("s")
                prefix = self._UNIT_PREFIXES.get(unit)
                if prefix:
                    value = timing_value
                    return f"{prefix}{value if value is not None else text}"
            for pattern, template in self._SAI_TEXT_PATTERNS:
                match = pattern.match(text)
                if match:
                    return template.format(*match.groups())
            slug = re.sub(r"[^A-Z0-9+,_ .-]", "", text.upper().replace("/", " "))
            slug = re.sub(r"\s+", " ", slug).strip()
            if slug:
                return slug[:20].rstrip()
        return ""
