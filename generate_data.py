"""Генератор тестових даних: 30 користувачів, 5 з нетиповою поведінкою."""
import random
from datetime import datetime, timedelta

random.seed(5)
NAMES = ["ivan.petrenko", "olena.koval", "maks.shevchuk", "iryna.bondar", "taras.melnyk", "nadiia.moroz",
         "admin", "oleh.tkachuk", "andrii.bondarenko", "svitlana.lysenko", "yurii.kravchuk", "halyna.savchuk",
         "dmytro.hrytsenko", "kateryna.polishchuk", "volodymyr.rudenko", "oksana.marchenko", "serhii.pavlenko",
         "tetiana.kovalenko", "mykola.shapoval", "liudmyla.honchar", "pavlo.zinchenko", "viktoriia.tkach",
         "roman.klymenko", "anna.havrylyuk", "bohdan.sydorenko", "maryna.yaroshenko", "denys.moroziuk",
         "yulia.kharchenko", "artem.vasylenko", "sofiia.demchenko"]
DAY = datetime(2026, 3, 16)
rows = []


def row(u, h, m, dur_min, ops, files, failed, mb):
    t_in = DAY + timedelta(hours=h, minutes=m)
    t_out = t_in + timedelta(minutes=dur_min)
    rows.append(f"{u};{t_in:%Y-%m-%d %H:%M:%S};{t_out:%Y-%m-%d %H:%M:%S};{ops};{files};{failed};{mb:.1f}")


special = {
    "oleh.tkachuk": dict(mb=3200.0),                                  # викачування даних
    "admin": dict(failed=17),                                         # багато невдалих автентифікацій
    "iryna.bondar": dict(files=520, ops=880),                         # масова зміна файлів
    "taras.melnyk": dict(h=3, m=12, dur=240, ops=620, mb=640.0, failed=4),   # нічний вхід + підвищена активність
    "nadiia.moroz": dict(ops=720),                                    # помірне відхилення
}
for u in NAMES:
    dur = random.randint(400, 520)
    p = dict(h=random.randint(8, 9), m=random.randint(0, 59), dur=dur,
             ops=int(dur / 60 * random.uniform(35, 55)), files=random.randint(8, 40),
             failed=random.choice([0, 0, 0, 1, 1, 2]), mb=random.uniform(30, 220))
    p.update(special.get(u, {}))
    row(u, p["h"], p["m"], p["dur"], p["ops"], p["files"], p["failed"], p["mb"])

with open("data/users.csv", "w", encoding="utf-8") as f:
    f.write("# user;login_time;logout_time;operations;file_changes;failed_auth;data_mb\n")
    f.write("\n".join(rows) + "\n")
    # навмисно пошкоджені рядки
    f.write("test.user;2026-03-16 10:00:00;2026-03-16 09:00:00;100;5;0;10\n")
    f.write("bad.user;2026-03-16 10:00:00;2026-03-16 18:00:00;abc;5;0;10\n")
print(f"Згенеровано {len(rows)} записів (+2 некоректні рядки)")
