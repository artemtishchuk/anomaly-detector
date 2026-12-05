# Виявлення аномальної активності користувачів

Проєкт 5 з практики з програмування (кібербезпека). Python 3.12, без зовнішніх залежностей.

## Запуск
    python gui.py                                        # графічний інтерфейс (потрібен tkinter)
    python detector.py data/users.csv -o results/report.txt -z 2.0
    python generate_data.py                              # згенерувати тестові дані data/users.csv
    python -m unittest -v                                # модульні тести

## Формат даних (CSV, роздільник «;», один рядок = один користувач)
    user;login_time;logout_time;operations;file_changes;failed_auth;data_mb
    ivan.petrenko;2026-03-16 09:47:00;2026-03-16 17:46:00;336;24;1;177.4
