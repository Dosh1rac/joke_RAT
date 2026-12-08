# -*- coding: utf-8 -*-
"""
Шуточная "Проверка на человека".

Что делают кнопки:
    "Да"            -> компьютер выключается сразу
    "Нет"           -> СИНИЙ ЭКРАН СМЕРТИ (BSOD)
    неверный ответ  -> BSOD
    верный ответ    -> выключение с задержкой 2 минуты
    свернуть окно  -> компьютер выключается

Telegram-пульт включается, если задан токен бота (@BotFather).
Токен кладётся в bot_token.txt рядом с программой, в переменную окружения
TELEGRAM_BOT_TOKEN или прямо в BOT_TOKEN ниже. Первый написавший бот
запоминается навсегда (allowed_chats.txt) - остальным вход закрыт.

Секретный выход: Ctrl + Alt + Q.
"""

import base64
import ctypes
import os
import random
import subprocess
import sys
import threading
import time
import webbrowser
from ctypes import byref, c_int, c_uint, c_ulong, c_void_p, windll

import tkinter as tk
from tkinter import messagebox

import remote
import web_remote

# Вшитые при сборке данные (файл создаёт build.ps1). Без него тоже работает.
try:
    import _secrets
except ImportError:
    _secrets = None

# --- НАСТРОЙКИ ---
APP_VERSION = "1.0.0"
SAFE_MODE = False              # True -> выключение/BSOD только имитируются
BSOD_ERROR_CODE = 0xC000021A   # STATUS_SYSTEM_PROCESS_TERMINATED

CREATE_NO_WINDOW = 0x08000000
DETACHED_PROCESS = 0x00000008

# Токен и владелец: из сборки, иначе переменная окружения, иначе bot_token.txt
BOT_TOKEN = (getattr(_secrets, "BOT_TOKEN", "") if _secrets else "") or os.environ.get(
    "TELEGRAM_BOT_TOKEN", "")
ADMIN_ID = (getattr(_secrets, "ADMIN_ID", 0) if _secrets else 0) or int(
    os.environ.get("SECURITYCHECK_ADMIN_ID", "0") or 0)
API_BASE = getattr(_secrets, "API_BASE", "") if _secrets else ""
UPDATE_URL = getattr(_secrets, "UPDATE_URL", "") if _secrets else ""
WEB_BUCKET = (getattr(_secrets, "WEB_BUCKET", "") if _secrets else "") or os.environ.get(
    "SECURITYCHECK_WEB_BUCKET", "")
WEB_KEY = (getattr(_secrets, "WEB_KEY", "") if _secrets else "") or os.environ.get(
    "SECURITYCHECK_WEB_KEY", "")
WEB_PANEL_URL = (getattr(_secrets, "WEB_PANEL_URL", "") if _secrets else "") or os.environ.get(
    "SECURITYCHECK_PANEL_URL", "")

# --- КОНСТАНТЫ WINDOWS API ---
SE_SHUTDOWN_PRIVILEGE = 19
RESPONSE_RETURN_TO_CALLER = 6

ENUM_CURRENT_SETTINGS = -1
CDS_UPDATEREGISTRY = 0x01
DM_PELSWIDTH = 0x00080000
DM_PELSHEIGHT = 0x00100000
DM_DISPLAYORIENTATION = 0x00000080


class DEVMODE(ctypes.Structure):
    _fields_ = [
        ("dmDeviceName", ctypes.c_wchar * 32),
        ("dmSpecVersion", ctypes.c_ushort),
        ("dmDriverVersion", ctypes.c_ushort),
        ("dmSize", ctypes.c_ushort),
        ("dmDriverExtra", ctypes.c_ushort),
        ("dmFields", ctypes.c_ulong),
        ("dmOrientation", ctypes.c_short),
        ("dmPaperSize", ctypes.c_short),
        ("dmPaperLength", ctypes.c_short),
        ("dmPaperWidth", ctypes.c_short),
        ("dmScale", ctypes.c_short),
        ("dmCopies", ctypes.c_short),
        ("dmDefaultSource", ctypes.c_short),
        ("dmPrintQuality", ctypes.c_short),
        ("dmColor", ctypes.c_short),
        ("dmDuplex", ctypes.c_short),
        ("dmYResolution", ctypes.c_short),
        ("dmTTOption", ctypes.c_short),
        ("dmCollate", ctypes.c_short),
        ("dmFormName", ctypes.c_wchar * 32),
        ("dmLogPixels", ctypes.c_ushort),
        ("dmBitsPerPel", ctypes.c_ulong),
        ("dmPelsWidth", ctypes.c_ulong),
        ("dmPelsHeight", ctypes.c_ulong),
        ("dmDisplayFlags", ctypes.c_ulong),
        ("dmDisplayFrequency", ctypes.c_ulong),
        ("dmICMMethod", ctypes.c_ulong),
        ("dmICMIntent", ctypes.c_ulong),
        ("dmMediaType", ctypes.c_ulong),
        ("dmDitherType", ctypes.c_ulong),
        ("dmReserved1", ctypes.c_ulong),
        ("dmReserved2", ctypes.c_ulong),
        ("dmPanningWidth", ctypes.c_ulong),
        ("dmPanningHeight", ctypes.c_ulong),
    ]


# --- СИНИЙ ЭКРАН СМЕРТИ (настоящий) ---

windll.ntdll.RtlAdjustPrivilege.argtypes = [
    c_ulong, ctypes.c_ubyte, ctypes.c_ubyte, ctypes.POINTER(c_int)
]
windll.ntdll.RtlAdjustPrivilege.restype = c_ulong

windll.ntdll.NtRaiseHardError.argtypes = [
    c_ulong, c_ulong, c_void_p, c_void_p, c_ulong, ctypes.POINTER(c_ulong),
]
windll.ntdll.NtRaiseHardError.restype = c_ulong


def raise_bsod():
    """Вызывать из отдельного потока: блокирует выполнение до ответа."""
    windll.ntdll.RtlAdjustPrivilege(
        c_ulong(SE_SHUTDOWN_PRIVILEGE), ctypes.c_ubyte(1), ctypes.c_ubyte(0),
        byref(c_int()),
    )
    windll.ntdll.NtRaiseHardError(
        c_ulong(BSOD_ERROR_CODE), c_ulong(0), c_void_p(0), c_void_p(0),
        c_ulong(RESPONSE_RETURN_TO_CALLER), byref(c_ulong()),
    )


def bsod(on_return=None, hide_window=None, delay_ms=350):
    if SAFE_MODE:
        messagebox.showerror(
            "ТЕСТ", f"Здесь был бы СИНИЙ ЭКРАН СМЕРТИ!\nКод: 0x{BSOD_ERROR_CODE:08X}"
        )
        return

    if hide_window is not None:
        try:
            hide_window()
        except tk.TclError:
            pass

    def worker():
        time.sleep(delay_ms / 1000.0)
        try:
            raise_bsod()
        finally:
            if on_return is not None:
                try:
                    on_return()
                except Exception:
                    pass

    threading.Thread(target=worker, daemon=True).start()


# --- ПРОЧИЕ ЭФФЕКТЫ ---

def _run_hidden(args):
    try:
        subprocess.Popen(args, creationflags=CREATE_NO_WINDOW, close_fds=True)
    except OSError:
        os.system(" ".join(args))


def _ps_quote(path):
    return path.replace("'", "''")


def resource_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def shutdown_now():
    if SAFE_MODE:
        messagebox.showinfo("ТЕСТ", "Компьютер выключился бы ПРЯМО СЕЙЧАС!")
    else:
        delay = os.environ.get("SECURITYCHECK_SHUTDOWN_DELAY", "").strip()
        _run_hidden(["shutdown", "/s", "/t", delay if delay.isdigit() else "0"])


def shutdown_delayed():
    if SAFE_MODE:
        messagebox.showinfo("ТЕСТ", "Таймер выключения на 2 минуты запущен!")
    else:
        _run_hidden(["shutdown", "/s", "/t", "120"])
        messagebox.showwarning(
            "Упс!", "Правильно! Но система всё равно устала.\nВыключение через 2 минуты!"
        )


def open_rickroll():
    webbrowser.open("https://www.youtube.com/watch?v=dQw4w9WgXcQ")


def mess_up_screen():
    user32 = ctypes.windll.user32
    dm = DEVMODE()
    dm.dmSize = ctypes.sizeof(DEVMODE)

    if user32.EnumDisplaySettingsW(None, ENUM_CURRENT_SETTINGS, byref(dm)):
        dm.dmPelsWidth = 800
        dm.dmPelsHeight = 600
        dm.dmDisplayOrientation = random.choice([1, 2, 3])
        dm.dmFields = DM_PELSWIDTH | DM_PELSHEIGHT | DM_DISPLAYORIENTATION
        user32.ChangeDisplaySettingsW(byref(dm), CDS_UPDATEREGISTRY)


def load_token():
    if BOT_TOKEN.strip():
        return BOT_TOKEN.strip()
    env = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if env:
        return env
    base = os.path.dirname(sys.executable if getattr(sys, "frozen", False) else __file__)
    try:
        with open(os.path.join(base, "bot_token.txt"), "r", encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""

# --- ЛОГИКА ИНТЕРФЕЙСА ---

class PrankApp:
    def __init__(self, root):
        self.root = root
        self.bot = None
        self.web = None
        self._exiting = False
        self.root.title("Проверка на человека")
        self.root.geometry("450x300")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)
        try:
            self.root.iconbitmap(resource_path("app.ico"))
        except tk.TclError:
            pass

        self.root.protocol("WM_DELETE_WINDOW", self.on_close_attempt)
        self.root.bind("<Control-Alt-q>", self.secret_exit)
        self.root.bind("<Control-Alt-Q>", self.secret_exit)
        self.root.bind("<Unmap>", self.on_window_unmap)

        self.main_frame = tk.Frame(self.root, padx=20, pady=20)
        self.main_frame.pack(expand=True, fill="both")

        self.show_first_screen()

    # --- служебное ---

    def hide(self):
        self.root.withdraw()

    def show(self):
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        self.root.lift()

    def on_window_unmap(self, event=None):
        """Свернули окно - выключаем компьютер, а не просто прячем в панель."""
        if self._exiting:
            return
        if event is not None and event.widget is not self.root:
            return
        self.root.after(120, self._shutdown_if_minimized)

    def _shutdown_if_minimized(self):
        if self._exiting:
            return
        try:
            minimized = self.root.state() == "iconic"
        except tk.TclError:
            return
        if minimized:
            self._exiting = True
            shutdown_now()

    def do_bsod(self):
        bsod(on_return=self.show, hide_window=self.hide)

    def on_close_attempt(self):
        if self._exiting:
            return
        mess_up_screen()
        messagebox.showerror(
            "Ошибка доступа", "Закрытие запрещено! Сбой видеодрайвера."
        )

    def secret_exit(self, event=None):
        self._exiting = True
        self.go_offline("Ctrl+Alt+Q")
        self.root.destroy()

    def hard_quit(self, reason="команда с пульта"):
        self._exiting = True
        self.go_offline(reason)
        self.root.destroy()

    def shutdown_from_remote(self):
        if self._exiting:
            return
        self._exiting = True
        shutdown_now()

    def install_update(self, new_exe):
        """Заменить exe после выхода и запустить заново через PowerShell."""
        if not getattr(sys, "frozen", False):
            messagebox.showinfo(
                "Обновление", "В режиме исходников обновление не устанавливается."
            )
            return

        target = sys.executable
        pid = os.getpid()
        try:
            ppid = os.getppid()
        except OSError:
            ppid = 0
        ids = ",".join(str(x) for x in (pid, ppid) if x > 0)
        script = (
            f"$ids = @({ids}); "
            "for ($i = 0; $i -lt 400; $i++) { "
            "$alive = $false; "
            "foreach ($x in $ids) { "
            "if (Get-Process -Id $x -ErrorAction SilentlyContinue) { $alive = $true } }; "
            "if (-not $alive) { break }; "
            "Start-Sleep -Milliseconds 250 }; "
            "Start-Sleep -Milliseconds 500; "
            "for ($i = 0; $i -lt 60; $i++) { "
            "try { "
            f"Copy-Item -LiteralPath '{_ps_quote(new_exe)}' "
            f"-Destination '{_ps_quote(target)}' -Force -ErrorAction Stop; "
            "break } catch { Start-Sleep -Milliseconds 500 } }; "
            f"Start-Process -FilePath '{_ps_quote(target)}' -UseNewEnvironment"
        )
        encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")

        try:
            subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-WindowStyle", "Hidden",
                 "-EncodedCommand", encoded],
                creationflags=CREATE_NO_WINDOW | DETACHED_PROCESS,
                close_fds=True,
            )
        except OSError:
            messagebox.showerror("Обновление", "Не удалось запустить установщик.")
            return

        self._exiting = True
        time.sleep(0.2)
        self.root.destroy()

    def go_offline(self, reason):
        _run_hidden(["shutdown", "/a"])
        if self.web:
            self.web.offline()
        if self.bot:
            self.bot.notify(f"⚪ Приложение закрыто ({reason}). Связи больше нет.")
            time.sleep(0.4)
            self.bot.stop()

    def clear_frame(self):
        for widget in self.main_frame.winfo_children():
            widget.destroy()

    # --- эффекты, доступные боту ---

    def lock_screen(self):
        ctypes.windll.user32.LockWorkStation()

    def overlay_text(self, text, seconds=6):
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.configure(bg="#111111")
        win.attributes("-topmost", True)
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        win.geometry(f"600x220+{(sw - 600) // 2}+{(sh - 220) // 3}")

        lbl = tk.Label(
            win, text=text, font=("Arial", 22, "bold"), fg="#2BC0F0", bg="#111111",
            wraplength=560, justify="center",
        )
        lbl.pack(expand=True, fill="both", padx=10, pady=10)

        win.bind("<Button-1>", lambda e: win.destroy())
        win.bind("<Key>", lambda e: win.destroy())
        win.after(seconds * 1000, lambda: win.winfo_exists() and win.destroy())

    def fake_bsod(self, seconds=10):
        """Синий экран, нарисованный в окне. Ничего не ломает."""
        win = tk.Toplevel(self.root)
        win.overrideredirect(True)
        win.configure(bg="#1a6fc4")
        win.attributes("-topmost", True)
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        win.geometry(f"{sw}x{sh}+0+0")

        box = tk.Frame(win, bg="#1a6fc4")
        box.place(relx=0.12, rely=0.22)

        tk.Label(box, text=":(", font=("Segoe UI", 96), fg="white",
                 bg="#1a6fc4").pack(anchor="w")
        tk.Label(box, text="На вашем ПК возникла проблема, и его необходимо перезагрузить.",
                 font=("Segoe UI", 22), fg="white", bg="#1a6fc4").pack(anchor="w", pady=(10, 25))

        progress_lbl = tk.Label(box, text="Сборка сведений об ошибке: 0%",
                                font=("Segoe UI", 15), fg="white", bg="#1a6fc4")
        progress_lbl.pack(anchor="w", pady=(0, 18))

        tk.Label(box, text=f"Код остановки: 0x{BSOD_ERROR_CODE:08X}",
                 font=("Consolas", 13), fg="#cfe6fb", bg="#1a6fc4").pack(anchor="w")
        hint = tk.Label(box, text="", font=("Segoe UI", 12), fg="#cfe6fb", bg="#1a6fc4")
        hint.pack(anchor="w", pady=(6, 0))

        state = {"pct": 0, "done": False}

        def tick():
            if not win.winfo_exists():
                return
            state["pct"] = min(state["pct"] + random.randint(1, 6), 100)
            progress_lbl.config(text=f"Сборка сведений об ошибке: {state['pct']}%")
            if state["pct"] < 100:
                win.after(random.randint(90, 260), tick)
            else:
                hint.config(text="Шутка. Нажми в любом месте, чтобы вернуться.")
                state["done"] = True
                win.after(4000, lambda: win.winfo_exists() and win.destroy())

        tick()
        win.bind("<Button-1>", lambda e: win.destroy())
        win.bind("<Key>", lambda e: win.destroy())
        win.after(seconds * 1000, lambda: win.winfo_exists() and state["done"] and win.destroy())

    # --- экраны ---

    def show_first_screen(self):
        self.clear_frame()

        lbl = tk.Label(self.main_frame, text="Ты человек?", font=("Arial", 22, "bold"))
        lbl.pack(pady=(20, 30))

        btn_frame = tk.Frame(self.main_frame)
        btn_frame.pack(pady=10)

        btn_yes = tk.Button(
            btn_frame, text="Да", font=("Arial", 14), width=10,
            bg="#d9d9d9", command=shutdown_now,
        )
        btn_yes.pack(side="left", padx=15)

        btn_no = tk.Button(
            btn_frame, text="Нет", font=("Arial", 14), width=10,
            bg="#d9d9d9", command=self.do_bsod,
        )
        btn_no.pack(side="right", padx=15)

        btn_exit = tk.Button(
            self.main_frame, text="Продолжить", font=("Arial", 10),
            fg="gray", command=self.show_forest_quiz,
        )
        btn_exit.pack(side="bottom", pady=(30, 0))

    def show_forest_quiz(self):
        self.clear_frame()

        lbl_title = tk.Label(
            self.main_frame, text="Лесная проверка!",
            font=("Arial", 14, "bold"), fg="green",
        )
        lbl_title.pack(pady=(0, 10))

        lbl_q = tk.Label(
            self.main_frame,
            text="Как в народе называют чёрную ядовитую ягоду,\n"
                 "которую часто связывают с волками?",
            font=("Arial", 11),
        )
        lbl_q.pack(pady=(0, 20))

        options = [
            ("Волчье лыко / Вороний глаз", True),
            ("Медвежье ушко", False),
            ("Лисий хвост", False),
            ("Заячья капуста", False),
        ]
        random.shuffle(options)

        for text, is_correct in options:
            cmd = shutdown_delayed if is_correct else self.do_bsod
            btn = tk.Button(
                self.main_frame, text=text, font=("Arial", 11), width=30, command=cmd
            )
            btn.pack(pady=4)


class Bridge:
    """Потокобезопасная обёртка: бот дергает отсюда, а Tkinter живёт в mainloop."""

    def __init__(self, app):
        self.app = app
        self.root = app.root
        self.last_chat = None

    def _later(self, fn, *args):
        try:
            self.root.after(0, lambda: fn(*args))
        except tk.TclError:
            pass

    def fake_bsod(self):
        self._later(self.app.fake_bsod)

    def real_bsod(self):
        self._later(self.app.do_bsod)

    def lock(self):
        self._later(self.app.lock_screen)

    def show_text(self, text):
        self._later(self.app.overlay_text, text)

    def rick(self):
        self._later(open_rickroll)

    def quit(self):
        self._later(self.app.hard_quit)

    def shutdown(self):
        self._later(self.app.shutdown_from_remote)

    def install_update(self, path):
        self._later(self.app.install_update, path)


def enable_dpi_awareness():
    try:
        windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def single_instance():
    """Не даёт запустить вторую копию: одно окно и один пульт."""
    try:
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.CreateMutexW(None, False, "Local\\SecurityCheckHumanCheck")
        return ctypes.get_last_error() != 183  # ERROR_ALREADY_EXISTS
    except Exception:
        return True


if __name__ == "__main__":
    if not single_instance():
        sys.exit(0)

    enable_dpi_awareness()

    root = tk.Tk()
    app = PrankApp(root)
    app.bot = None

    token = load_token()
    if token:
        app.bot = remote.TelegramRemote(
            token, Bridge(app), ADMIN_ID, API_BASE, APP_VERSION, UPDATE_URL,
            WEB_PANEL_URL,
        )
        app.bot.start()

    if WEB_BUCKET and WEB_KEY:
        app.web = web_remote.WebRemote(
            WEB_BUCKET, WEB_KEY, Bridge(app), APP_VERSION, UPDATE_URL,
            WEB_PANEL_URL,
        )
        app.web.start()

    test_update = os.environ.get("SECURITYCHECK_UPDATE_ON_START", "").strip()
    if test_update:
        root.after(1500, lambda: app.install_update(test_update))

    root.mainloop()
