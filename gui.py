"""Графічний інтерфейс виявлення аномальної активності користувачів (tkinter)."""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import detector as dt


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Виявлення аномальної активності користувачів")
        self.geometry("1000x600")
        self.minsize(860, 500)
        self.result = None
        self.path = tk.StringVar()
        self.zvalue = tk.DoubleVar(value=dt.DEFAULT_Z)
        self._build()

    def _build(self):
        top = ttk.LabelFrame(self, text=" Вхідні дані та параметри ")
        top.pack(fill="x", padx=10, pady=(10, 4))
        ttk.Label(top, text="Файл даних (CSV):").grid(row=0, column=0, padx=6, pady=6, sticky="w")
        ttk.Entry(top, textvariable=self.path, width=60).grid(row=0, column=1, padx=4, sticky="we")
        ttk.Button(top, text="Обрати…", command=self.choose_file).grid(row=0, column=2, padx=6)
        params = ttk.Frame(top)
        params.grid(row=1, column=0, columnspan=2, sticky="w", padx=6, pady=6)
        ttk.Label(params, text="Поріг аномальності z:").pack(side="left")
        ttk.Spinbox(params, from_=0.5, to=10, increment=0.1, textvariable=self.zvalue, width=6,
                    format="%.1f").pack(side="left", padx=6)
        ttk.Button(top, text="Аналізувати", command=self.run).grid(row=1, column=2, padx=6)
        top.columnconfigure(1, weight=1)

        self.summary = ttk.Label(self, text="Оберіть файл даних та натисніть «Аналізувати».", anchor="w")
        self.summary.pack(fill="x", padx=12, pady=2)

        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True, padx=10, pady=4)
        self.t_ind = self._table(" Показники користувачів ",
                                 ("Користувач", "Вхід", "Тривалість, хв", "Операцій/год", "Змін файлів/год",
                                  "Невдалих авт.", "Дані, МБ"), (170, 70, 140, 130, 160, 150, 120))
        self.t_avg = self._table(" Середні значення групи ",
                                 ("Показник", "Середнє", "σ", "Медіана", "Мін", "Макс"), (260, 100, 100, 100, 100, 100))
        self.t_an = self._table(" Аномальні користувачі ",
                                ("Користувач", "Рівень", "Бали", "Відхилення від середнього"), (170, 100, 80, 560))
        self.t_err = self._table(" Некоректні рядки ", ("№ рядка", "Причина", "Рядок"), (80, 300, 400))
        for t in (self.t_ind, self.t_an):
            t.tag_configure("high", background="#f8c9c9")
            t.tag_configure("mid", background="#fbe6b3")
            t.tag_configure("low", background="#e8f0c8")

        bottom = ttk.Frame(self)
        bottom.pack(fill="x", padx=10, pady=(0, 10))
        ttk.Button(bottom, text="Зберегти звіт…", command=self.save).pack(side="right")

    def _table(self, title, columns, widths):
        frame = ttk.Frame(self.tabs)
        self.tabs.add(frame, text=title)
        tree = ttk.Treeview(frame, columns=columns, show="headings")
        for c, w in zip(columns, widths):
            tree.heading(c, text=c)
            tree.column(c, width=w, anchor="w", stretch=(c in ("Відхилення від середнього", "Рядок")))
        sb = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        return tree

    def choose_file(self):
        p = filedialog.askopenfilename(title="Дані активності користувачів",
                                       filetypes=[("CSV", "*.csv *.txt"), ("Усі файли", "*.*")])
        if p:
            self.path.set(p)

    def run(self):
        if not self.path.get().strip():
            messagebox.showwarning("Немає файлу", "Спочатку оберіть файл даних.")
            return
        try:
            res = dt.analyze(self.path.get(), self.zvalue.get())
        except FileNotFoundError:
            messagebox.showerror("Помилка", "Файл не знайдено.")
            return
        except (OSError, UnicodeDecodeError) as exc:
            messagebox.showerror("Помилка читання", str(exc))
            return
        except tk.TclError:
            messagebox.showerror("Помилка", "Поріг має бути числом.")
            return
        except ValueError as exc:
            messagebox.showerror("Некоректні дані або параметри", str(exc))
            return
        self.result = res
        self.fill(res)

    @staticmethod
    def _tag(level):
        return {"ВИСОКИЙ": "high", "СЕРЕДНІЙ": "mid", "НИЗЬКИЙ": "low"}.get(level, "")

    def fill(self, res):
        for t in (self.t_ind, self.t_avg, self.t_an, self.t_err):
            t.delete(*t.get_children())
        for r in res.results:
            a = r.activity
            self.t_ind.insert("", "end", tags=(self._tag(r.level),), values=(
                a.user, f"{a.login:%H:%M}", f"{a.duration_min:.0f}", f"{a.ops_per_hour:.1f}",
                f"{a.files_per_hour:.1f}", a.failed_auth, f"{a.data_mb:.1f}"))
        for key, (name, _) in dt.INDICATORS.items():
            s = res.stats[key]
            self.t_avg.insert("", "end", values=(name, f"{s.mean:.2f}", f"{s.std:.2f}", f"{s.median:.2f}",
                                                 f"{s.minimum:.1f}", f"{s.maximum:.1f}"))
        anomalous = [r for r in res.results if r.anomalous]
        for r in anomalous:
            parts = [f"{dt.INDICATORS[k][0]}: {r.activity.value(k):.1f} (z={z:+.1f})" for k, z in r.flagged]
            if r.night:
                parts.append(f"нічний вхід {r.activity.login:%H:%M}")
            self.t_an.insert("", "end", tags=(self._tag(r.level),),
                             values=(r.activity.user, r.level, f"{r.score:.2f}", "; ".join(parts)))
        for n, line, why in res.parse_errors:
            self.t_err.insert("", "end", values=(n, why, line))
        self.summary.config(text=(f"Користувачів: {len(res.activities)} | аномальних: {len(anomalous)} | "
                                  f"некоректних рядків: {len(res.parse_errors)} | поріг z = {res.z_threshold:g}"))

    def save(self):
        if not self.result:
            messagebox.showinfo("Немає результатів", "Спочатку виконайте аналіз.")
            return
        p = filedialog.asksaveasfilename(defaultextension=".txt", initialfile="report.txt",
                                         filetypes=[("Текстовий файл", "*.txt")])
        if p:
            dt.save_report(self.result, p)
            messagebox.showinfo("Готово", f"Звіт збережено:\n{p}")


if __name__ == "__main__":
    App().mainloop()
