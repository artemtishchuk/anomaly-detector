"""Виявлення аномальної активності користувачів інформаційної системи.

Формат вхідного CSV (роздільник «;», один рядок = один користувач):
    user;login_time;logout_time;operations;file_changes;failed_auth;data_mb
    ivan.petrenko;2026-03-16 09:05:00;2026-03-16 17:40:00;310;22;1;85.5
"""
from __future__ import annotations

import argparse
import statistics
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

DATE_FORMAT = "%Y-%m-%d %H:%M:%S"
FIELD_COUNT = 7

# Показники активності: ключ -> (назва, вага в оцінці аномальності)
INDICATORS = {
    "ops_per_hour": ("Операцій на годину", 1.5),
    "files_per_hour": ("Змін файлів на годину", 2.0),
    "failed_auth": ("Невдалих автентифікацій", 3.0),
    "data_mb": ("Обсяг даних, МБ", 2.0),
    "duration_min": ("Тривалість сеансу, хв", 1.0),
}
NIGHT_HOURS = range(0, 5)       # вхід 00:00–04:59 вважається нетиповим
NIGHT_PENALTY = 4.0             # штрафні бали за нічний вхід
LEVEL_MEDIUM = 5.0
LEVEL_HIGH = 15.0
DEFAULT_Z = 2.0


@dataclass(frozen=True)
class UserActivity:
    user: str
    login: datetime
    logout: datetime
    operations: int
    file_changes: int
    failed_auth: int
    data_mb: float

    @property
    def duration_min(self) -> float:
        return (self.logout - self.login).total_seconds() / 60

    @property
    def hours(self) -> float:
        return max(self.duration_min, 1.0) / 60      # захист від ділення на ~0

    @property
    def ops_per_hour(self) -> float:
        return self.operations / self.hours

    @property
    def files_per_hour(self) -> float:
        return self.file_changes / self.hours

    @property
    def night_login(self) -> bool:
        return self.login.hour in NIGHT_HOURS

    def value(self, key: str) -> float:
        return float(getattr(self, key))


@dataclass
class Stats:
    mean: float
    std: float
    median: float
    minimum: float
    maximum: float


@dataclass
class UserResult:
    activity: UserActivity
    z: dict
    flagged: list                    # [(ключ показника, z)]
    night: bool
    score: float

    @property
    def level(self) -> str:
        return risk_level(self.score)

    @property
    def anomalous(self) -> bool:
        return self.score > 0


@dataclass
class AnalysisResult:
    activities: list
    parse_errors: list
    stats: dict
    results: list
    z_threshold: float


# ---------------------------------------------------------------- читання

def parse_line(line: str) -> UserActivity:
    parts = [p.strip() for p in line.split(";")]
    if len(parts) != FIELD_COUNT:
        raise ValueError(f"очікується {FIELD_COUNT} полів, знайдено {len(parts)}")
    user, t_in, t_out, ops, files, failed, data = parts
    if not user:
        raise ValueError("порожній ідентифікатор користувача")
    try:
        login = datetime.strptime(t_in, DATE_FORMAT)
        logout = datetime.strptime(t_out, DATE_FORMAT)
    except ValueError:
        raise ValueError("некоректна дата/час входу або виходу") from None
    if logout <= login:
        raise ValueError("час виходу не пізніше за час входу")
    try:
        operations, file_changes, failed_auth = int(ops), int(files), int(failed)
        data_mb = float(data.replace(",", "."))
    except ValueError:
        raise ValueError("числові поля мають бути числами") from None
    if min(operations, file_changes, failed_auth, data_mb) < 0:
        raise ValueError("числові поля не можуть бути від'ємними")
    return UserActivity(user, login, logout, operations, file_changes, failed_auth, data_mb)


def read_data(path):
    """Повертає (записи, помилки[(№ рядка, рядок, причина)])."""
    records, errors, seen = [], [], set()
    with open(path, encoding="utf-8") as f:
        for number, line in enumerate(f, start=1):
            line = line.strip()
            if not line or line.startswith("#") or line.lower().startswith("user;"):
                continue
            try:
                rec = parse_line(line)
                if rec.user in seen:
                    raise ValueError(f"користувач «{rec.user}» уже є у файлі")
                seen.add(rec.user)
                records.append(rec)
            except ValueError as exc:
                errors.append((number, line, str(exc)))
    return records, errors


# ---------------------------------------------------------------- статистика

def group_stats(activities) -> dict:
    out = {}
    for key in INDICATORS:
        values = [a.value(key) for a in activities]
        out[key] = Stats(statistics.fmean(values), statistics.pstdev(values),
                         statistics.median(values), min(values), max(values))
    return out


def risk_level(score: float) -> str:
    if score <= 0:
        return "НОРМА"
    if score >= LEVEL_HIGH:
        return "ВИСОКИЙ"
    if score >= LEVEL_MEDIUM:
        return "СЕРЕДНІЙ"
    return "НИЗЬКИЙ"


def score_user(act: UserActivity, stats: dict, z_threshold: float) -> UserResult:
    """Оцінка аномальності: сума w·z за показниками, де z ≥ порога,
    плюс штраф за нічний вхід. z = (x − середнє) / σ."""
    z, flagged, score = {}, [], 0.0
    for key, (_, weight) in INDICATORS.items():
        s = stats[key]
        z[key] = (act.value(key) - s.mean) / s.std if s.std > 0 else 0.0
        if z[key] >= z_threshold:
            flagged.append((key, z[key]))
            score += weight * z[key]
    if act.night_login:
        score += NIGHT_PENALTY
    return UserResult(act, z, flagged, act.night_login, round(score, 2))


def analyze(path, z_threshold: float = DEFAULT_Z) -> AnalysisResult:
    if z_threshold <= 0:
        raise ValueError("поріг z має бути додатним")
    activities, errors = read_data(path)
    if len(activities) < 3:
        raise ValueError("для порівняння потрібно щонайменше 3 коректні записи")
    stats = group_stats(activities)
    results = [score_user(a, stats, z_threshold) for a in activities]
    results.sort(key=lambda r: -r.score)
    return AnalysisResult(activities, errors, stats, results, z_threshold)


# ---------------------------------------------------------------- звіт

def build_report(res: AnalysisResult) -> str:
    L, add = [], None
    L_add = L.append
    L_add("=" * 78)
    L_add("ЗВІТ ПРО АНАЛІЗ АНОМАЛЬНОЇ АКТИВНОСТІ КОРИСТУВАЧІВ")
    L_add("=" * 78)
    L_add(f"Дата формування: {datetime.now():%Y-%m-%d %H:%M:%S}")
    L_add(f"Користувачів: {len(res.activities)}; некоректних рядків: {len(res.parse_errors)}; "
          f"поріг z = {res.z_threshold}")

    L_add("\n1. СЕРЕДНІ ЗНАЧЕННЯ ПО ГРУПІ")
    L_add(f"   {'Показник':<26}{'Середнє':>10}{'σ':>10}{'Медіана':>10}{'Мін':>9}{'Макс':>10}")
    for key, (name, _) in INDICATORS.items():
        s = res.stats[key]
        L_add(f"   {name:<26}{s.mean:>10.2f}{s.std:>10.2f}{s.median:>10.2f}{s.minimum:>9.1f}{s.maximum:>10.1f}")

    anomalous = [r for r in res.results if r.anomalous]
    L_add(f"\n2. ПОТЕНЦІЙНО АНОМАЛЬНІ КОРИСТУВАЧІ ({len(anomalous)})")
    if not anomalous:
        L_add("   Не виявлено.")
    for r in anomalous:
        L_add(f"   {r.activity.user:<18} {r.level:<9} бали: {r.score:>6.2f}")
        for key, z in r.flagged:
            name = INDICATORS[key][0]
            L_add(f"        - {name}: {r.activity.value(key):.1f} (z = {z:+.2f})")
        if r.night:
            L_add(f"        - нічний вхід о {r.activity.login:%H:%M}")

    L_add("\n3. РІВЕНЬ РИЗИКУ ВСІХ КОРИСТУВАЧІВ")
    L_add(f"   {'Користувач':<20}{'Бали':>8}  Рівень")
    for r in res.results:
        L_add(f"   {r.activity.user:<20}{r.score:>8.2f}  {r.level}")

    if res.parse_errors:
        L_add("\n4. ПРОПУЩЕНІ НЕКОРЕКТНІ РЯДКИ")
        for n, _, why in res.parse_errors:
            L_add(f"   рядок {n}: {why}")
    return "\n".join(L) + "\n"


def save_report(res: AnalysisResult, path) -> None:
    Path(path).write_text(build_report(res), encoding="utf-8")


def main():
    p = argparse.ArgumentParser(description="Виявлення аномальної активності користувачів")
    p.add_argument("input", help="CSV-файл з активністю користувачів")
    p.add_argument("-o", "--output", default="results/report.txt", help="файл звіту")
    p.add_argument("-z", "--zscore", type=float, default=DEFAULT_Z, help="поріг z (за замовчуванням 2.0)")
    a = p.parse_args()
    try:
        res = analyze(a.input, a.zscore)
    except FileNotFoundError:
        raise SystemExit(f"Файл не знайдено: {a.input}")
    except ValueError as exc:
        raise SystemExit(f"Помилка: {exc}")
    Path(a.output).parent.mkdir(parents=True, exist_ok=True)
    save_report(res, a.output)
    print(build_report(res))
    print(f"Звіт збережено: {a.output}")


if __name__ == "__main__":
    main()
