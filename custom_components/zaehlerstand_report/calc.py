"""Berechnung des Reports.

Reiner Python-Code ohne Home-Assistant-Abhängigkeiten, damit er sich isoliert testen lässt.
"""

from __future__ import annotations

from calendar import monthrange
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any


@dataclass(frozen=True, slots=True)
class Stichtag:
    """Zeitbezug des Reports."""

    sti: datetime  # Stichtag (geplanter Lauf: heute 00:00, Test: jetzt)
    year: int  # Berichtsjahr
    month: int  # letzter (ggf. angebrochener) Monat
    dim: int  # Tage im Monat
    elapsed: float  # vergangene Tage im Monat
    ps: int  # erster Monat des Berichtszeitraums
    test: bool

    @property
    def restf(self) -> float:
        """Noch fehlender Anteil des laufenden Monats."""
        return (self.dim - self.elapsed) / self.dim


def stichtag(now: datetime, months: int, test: bool) -> Stichtag:
    """Stichtag berechnen. ``now`` muss in lokaler Zeit vorliegen."""
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    sti = now if test else midnight
    last = sti if test else sti - timedelta(days=1)
    dim = monthrange(last.year, last.month)[1]
    elapsed = (sti.day - 1 + sti.hour / 24 + sti.minute / 1440) if test else float(dim)
    ps = months * ((last.month - 1) // months) + 1
    return Stichtag(sti, last.year, last.month, dim, elapsed, ps, test)


def report_year(now: datetime, test: bool) -> int:
    """Jahr, für das die Statistik abgefragt wird."""
    return (now if test else now - timedelta(days=1)).year


def _key(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def meter(
    st: Stichtag, values: Mapping[str, float], current: float | None
) -> dict[str, Any]:
    """Auswertung eines Zählers.

    ``values`` bildet „YYYY-MM“ (lokale Zeit) auf den Zählerstand am Monatsende ab.
    ``current`` ist der aktuelle Zustand als Rückfall, wenn der Monat in der Statistik fehlt.
    """
    y, n = st.year, st.month
    cur: list[float | None] = []
    prev: list[float | None] = []
    for yy in (y - 1, y):
        for mm in range(1, 13):
            k1 = _key(yy, mm)
            k0 = _key(yy, mm - 1) if mm > 1 else _key(yy - 1, 12)
            c = values[k1] - values[k0] if k1 in values and k0 in values else None
            (cur if yy == y else prev).append(c)

    ks = _key(y - 1, 12)
    first = next(iter(values.values()), None)
    s0 = values[ks] if ks in values else (first if first is not None else 0.0)
    ke = _key(y, n)
    e1 = values[ke] if ke in values else (current if current is not None else 0.0)

    restf = st.restf
    el, dim = st.elapsed, st.dim
    rest = 0.0
    mo: list[list[float]] = []
    for i in range(12):
        mm = i + 1
        if mm < n:
            mo.append([cur[i] or 0.0, 0.0])
        elif mm == n:
            c = cur[i] or 0.0
            if restf <= 0:
                r = 0.0
            elif prev[i] is not None:
                r = prev[i] * restf
            else:
                r = c / el * (dim - el) if el > 0 else 0.0
            rest += r
            mo.append([c, r])
        else:
            r = prev[i] or 0.0
            rest += r
            mo.append([0.0, r])

    kq = _key(y, st.ps - 1) if st.ps > 1 else _key(y - 1, 12)
    qv = e1 - (values[kq] if kq in values else s0)
    pq = prev[st.ps - 1 : n]
    pqs = sum(pq) if all(v is not None for v in pq) else None  # type: ignore[arg-type]

    return {
        "von": min(values) if values else None,
        "s0": s0,
        "e": e1,
        "ytd": e1 - s0,
        "fc": e1 - s0 + rest,
        "q": qv,
        "pq": pqs,
        "mo": mo,
    }


def build_d(
    st: Stichtag,
    sensors: Mapping[str, str | None],
    values: Mapping[str, Mapping[str, float]],
    current: Mapping[str, float | None],
) -> dict[str, Any]:
    """Stände, Prognosen und Monatswerte je Zähler."""
    out: dict[str, Any] = {
        "Y": st.year,
        "n": st.month,
        "ps": st.ps,
        "teil": st.test and st.restf > 0,
        "sti": st.sti.strftime("%d.%m.%Y, %H:%M"),
    }
    for key in ("heat", "water", "strom", "pv", "ex"):
        sid = sensors.get(key)
        out[key] = meter(st, values.get(sid, {}), current.get(sid)) if sid else None
    return out


def build_k(d: Mapping[str, Any], o: Mapping[str, Any]) -> dict[str, Any]:
    """Kosten, Abschläge und Solar-Kennzahlen."""
    heat, water, strom, pv, ex = d["heat"], d["water"], d["strom"], d["pv"], d["ex"]
    ks = _key(d["Y"] - 1, 12)
    exok = bool(
        pv
        and ex
        and pv["von"] is not None
        and ex["von"] is not None
        and ex["von"] <= max(pv["von"], ks)
    )
    if exok:
        eig = max(pv["fc"] - ex["fc"], 0.0)
    elif pv:
        eig = pv["fc"] * (1 - o["pv_einspeisung"] / 100)
    else:
        eig = 0.0
    return {
        "hk": heat["fc"] * o["heat_ap"] / 100 + o["heat_fix"] if heat else 0.0,
        "ha": o["heat_abschlag"] * o["heat_anzahl"] if heat else 0.0,
        "sk": strom["fc"] * o["strom_ap"] / 100 + o["strom_gp"] if strom else 0.0,
        "sa": o["strom_abschlag"] * o["strom_anzahl"] if strom else 0.0,
        "wk": water["fc"] * o["wasser_preis"] if water else 0.0,
        "wa": o["wasser_abschlag"] * o["wasser_anzahl"] if water else 0.0,
        "exok": exok,
        "exteil": bool(pv and ex and not exok),
        "gesamt": (strom["fc"] if strom else 0.0) + eig,
        "eigen": eig,
        "einsp": pv["fc"] - eig if pv else 0.0,
    }


MONATE = [
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
]  # fmt: skip


def zeitraum(months: int, n: int) -> str:
    """Bezeichnung des Berichtszeitraums."""
    if months == 1:
        return MONATE[n - 1]
    if months == 3:
        return f"Q{(n - 1) // 3 + 1}"
    if months == 6:
        return f"{(n - 1) // 6 + 1}. Halbjahr"
    return "Jahr"


def is_due(now: datetime, months: int, start: str | None) -> bool:
    """True, wenn am Tag ``now`` ein geplanter Bericht fällig ist."""
    return (
        now.day == 1
        and (now.month - 1) % months == 0
        and (not start or now.date().isoformat() >= start)
    )


def next_run(
    now: datetime, months: int, hour: int, minute: int, second: int, start: str | None
) -> datetime:
    """Nächster geplanter Versandzeitpunkt nach ``now`` (lokale Zeit)."""
    y, m = now.year, now.month
    for _ in range(14 * 12):
        cand = now.replace(
            year=y,
            month=m,
            day=1,
            hour=hour,
            minute=minute,
            second=second,
            microsecond=0,
        )
        if cand > now and is_due(cand, months, start):
            return cand
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    raise ValueError("Kein Versandtermin gefunden")
