"""Pingaster — Windows ping widget."""
import tkinter as tk
import json
import subprocess
import threading
import time
import re
import os
import sys
import urllib.request
from datetime import datetime

# ── Paths ─────────────────────────────────────────────────────────────────────
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CONFIG_FILE = os.path.join(BASE_DIR, 'config.json')

# ── Defaults ──────────────────────────────────────────────────────────────────
DEFAULT_CONFIG: dict = {
    'hosts': [
        {'name': 'Google DNS',  'host': '8.8.8.8'},
        {'name': 'Cloudflare',  'host': '1.1.1.1'},
        {'name': 'Google',      'host': 'google.com'},
        {'name': 'Yandex',      'host': 'ya.ru'},
        {'name': 'Host 5',      'host': ''},
        {'name': 'Host 6',      'host': ''},
        {'name': 'Host 7',      'host': ''},
        {'name': 'Host 8',      'host': ''},
    ],
    'interval_minutes': 15,
    'ping_duration_seconds': 30,
}

# ── Catppuccin Mocha palette ──────────────────────────────────────────────────
C = {
    'base':    '#1e1e2e',
    'mantle':  '#181825',
    'surface': '#313244',
    'surf1':   '#45475a',
    'overlay': '#6c7086',
    'subtext': '#a6adc8',
    'text':    '#cdd6f4',
    'blue':    '#89b4fa',
    'green':   '#a6e3a1',
    'red':     '#f38ba8',
    'yellow':  '#f9e2af',
}

LAMP = {'ok': '#a6e3a1', 'fail': '#f38ba8', 'busy': '#f9e2af', 'idle': '#45475a'}

WIN_W = 300  # widget width px


# ── Config helpers ─────────────────────────────────────────────────────────────
def load_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as fh:
                return json.load(fh)
        except Exception:
            pass
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    save_config(cfg)
    return cfg


def save_config(cfg: dict) -> None:
    with open(CONFIG_FILE, 'w', encoding='utf-8') as fh:
        json.dump(cfg, fh, ensure_ascii=False, indent=2)


# ── OEM encoding (cmd.exe output) ─────────────────────────────────────────────
def _oem_enc() -> str:
    try:
        import ctypes
        return f'cp{ctypes.windll.kernel32.GetOEMCP()}'
    except Exception:
        return 'cp866'

_OEM = _oem_enc()


# ── Network helpers ────────────────────────────────────────────────────────────
def ping_once(host: str):
    """Return RTT in ms or None on failure."""
    try:
        raw = subprocess.run(
            ['ping', '-n', '1', '-w', '1000', host],
            capture_output=True, timeout=4,
            creationflags=0x08000000,   # CREATE_NO_WINDOW
        ).stdout
        # cmd.exe outputs in OEM codepage; text=True would use ANSI → garbled on RU Windows
        text = raw.decode(_OEM, errors='replace')
        # Matches both EN "time=27ms" and RU "время=27мс"
        m = re.search(r'[=<](\d+)\s*(?:ms|мс)', text, re.IGNORECASE)
        return int(m.group(1)) if m else None
    except Exception:
        return None


def get_external_ip() -> str:
    try:
        with urllib.request.urlopen('https://api.ipify.org', timeout=8) as r:
            return r.read().decode().strip()
    except Exception:
        return 'unavailable'


# ── Main widget ───────────────────────────────────────────────────────────────
class Pingaster:

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.cfg = load_config()
        self._cancel = threading.Event()
        self._timer = None
        self._rows: list[dict] = []
        self._dx = self._dy = 0

        self._init_window()
        self._build_ui()
        self._fetch_ip()
        self._schedule()

    # ── Window setup ─────────────────────────────────────────────────────────
    def _init_window(self) -> None:
        r = self.root
        r.overrideredirect(True)
        r.attributes('-topmost', True)
        r.configure(bg=C['base'])
        try:
            from ctypes import windll
            windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
        sw = r.winfo_screenwidth()
        sh = r.winfo_screenheight()
        r.geometry(f'+{sw - WIN_W - 24}+{sh - 520}')

    # ── UI construction ───────────────────────────────────────────────────────
    def _build_ui(self) -> None:
        self._build_titlebar()
        self._build_ip_bar()
        self._host_frame = tk.Frame(self.root, bg=C['base'])
        self._host_frame.pack(fill='both', padx=10, pady=8)
        self._build_rows()
        self._build_footer()

    def _build_titlebar(self) -> None:
        bar = tk.Frame(self.root, bg=C['mantle'], height=34)
        bar.pack(fill='x')
        bar.pack_propagate(False)
        self._bind_drag(bar)

        lbl = tk.Label(bar, text='  PINGASTER',
                       font=('Consolas', 9, 'bold'),
                       bg=C['mantle'], fg=C['blue'])
        lbl.pack(side='left')
        self._bind_drag(lbl)

        for text, action, hover in [
            ('×', self.root.destroy, C['red']),
            ('⚙', self._open_settings, C['text']),
        ]:
            btn = tk.Label(bar, text=text, font=('Consolas', 12),
                           bg=C['mantle'], fg=C['overlay'],
                           cursor='hand2', padx=8)
            btn.pack(side='right')
            btn.bind('<Button-1>', lambda e, a=action: a())
            btn.bind('<Enter>',   lambda e, b=btn, cl=hover: b.config(fg=cl))
            btn.bind('<Leave>',   lambda e, b=btn: b.config(fg=C['overlay']))

    def _build_ip_bar(self) -> None:
        frm = tk.Frame(self.root, bg=C['surface'], pady=5, padx=10)
        frm.pack(fill='x', padx=10, pady=(8, 0))
        tk.Label(frm, text='External IP', font=('Consolas', 7),
                 bg=C['surface'], fg=C['overlay']).pack(side='left')
        self._ip_var = tk.StringVar(value='fetching…')
        tk.Label(frm, textvariable=self._ip_var,
                 font=('Consolas', 8, 'bold'),
                 bg=C['surface'], fg=C['text']).pack(side='right')

    def _build_rows(self) -> None:
        for w in self._host_frame.winfo_children():
            w.destroy()
        self._rows.clear()

        # Header row
        hdr = tk.Frame(self._host_frame, bg=C['base'])
        hdr.pack(fill='x')
        tk.Label(hdr, text='', width=2, bg=C['base']).pack(side='left')
        tk.Label(hdr, text='Name', font=('Consolas', 7),
                 bg=C['base'], fg=C['overlay'], anchor='w').pack(
                     side='left', fill='x', expand=True)
        tk.Label(hdr, text='Avg ms', font=('Consolas', 7),
                 bg=C['base'], fg=C['overlay'], width=7, anchor='e').pack(side='right')
        tk.Label(hdr, text='pkts', font=('Consolas', 7),
                 bg=C['base'], fg=C['overlay'], width=6, anchor='e').pack(side='right')
        tk.Frame(self._host_frame, bg=C['surf1'], height=1).pack(fill='x', pady=(2, 5))

        active = [h for h in self.cfg.get('hosts', []) if h.get('host', '').strip()]
        if not active:
            tk.Label(self._host_frame,
                     text='No hosts configured.\nClick ⚙ to add hosts.',
                     font=('Consolas', 8), bg=C['base'], fg=C['overlay'],
                     justify='center').pack(pady=18)
            return

        for hcfg in active:
            row = tk.Frame(self._host_frame, bg=C['base'], pady=4)
            row.pack(fill='x')

            cv = tk.Canvas(row, width=10, height=10,
                           bg=C['base'], highlightthickness=0)
            cv.pack(side='left', padx=(2, 8))
            lid = cv.create_oval(1, 1, 9, 9, fill=LAMP['idle'], outline='')

            tk.Label(row, text=hcfg['name'], font=('Consolas', 9),
                     bg=C['base'], fg=C['text'], anchor='w').pack(
                         side='left', fill='x', expand=True)

            val = tk.Label(row, text='—', font=('Consolas', 9),
                           bg=C['base'], fg=C['overlay'], width=7, anchor='e')
            val.pack(side='right')

            pkt = tk.Label(row, text='—', font=('Consolas', 9),
                           bg=C['base'], fg=C['overlay'], width=6, anchor='e')
            pkt.pack(side='right')

            self._rows.append({'cfg': hcfg, 'cv': cv, 'lid': lid, 'val': val, 'pkt': pkt})

    def _build_footer(self) -> None:
        foot = tk.Frame(self.root, bg=C['mantle'], pady=7, padx=10)
        foot.pack(fill='x')

        self._btn = tk.Button(
            foot, text='Ping Now', font=('Consolas', 8, 'bold'),
            bg=C['blue'], fg=C['base'], relief='flat',
            cursor='hand2', padx=10, pady=3,
            command=self._ping_all,
        )
        self._btn.pack(side='left')

        self._status = tk.StringVar()
        tk.Label(foot, textvariable=self._status,
                 font=('Consolas', 7),
                 bg=C['mantle'], fg=C['overlay']).pack(side='right')

    # ── Drag support ──────────────────────────────────────────────────────────
    def _bind_drag(self, widget: tk.Widget) -> None:
        widget.bind('<Button-1>',  self._drag_start)
        widget.bind('<B1-Motion>', self._drag_move)

    def _drag_start(self, e: tk.Event) -> None:
        self._dx, self._dy = e.x, e.y

    def _drag_move(self, e: tk.Event) -> None:
        x = self.root.winfo_x() + e.x - self._dx
        y = self.root.winfo_y() + e.y - self._dy
        self.root.geometry(f'+{x}+{y}')

    # ── UI helpers ────────────────────────────────────────────────────────────
    def _ui(self, fn) -> None:
        """Schedule fn on main thread; silently ignore errors if widgets gone."""
        def safe():
            try:
                fn()
            except Exception:
                pass
        self.root.after(0, safe)

    def _set_lamp(self, row: dict, state: str) -> None:
        row['cv'].itemconfig(row['lid'], fill=LAMP[state])

    # ── Ping logic ────────────────────────────────────────────────────────────
    def _ping_worker(self, row: dict, cancel_ev: threading.Event) -> None:
        host = row['cfg']['host']
        dur = self.cfg.get('ping_duration_seconds', 30)
        samples: list[int] = []
        sent = 0
        t0 = time.time()

        self._ui(lambda: (
            self._set_lamp(row, 'busy'),
            row['val'].config(text='…', fg=C['yellow']),
            row['pkt'].config(text='…', fg=C['yellow']),
        ))

        while time.time() - t0 < dur:
            if cancel_ev.is_set():
                break
            sent += 1
            ms = ping_once(host)
            if ms is not None:
                samples.append(ms)
            # Live packet counter update
            s, r = sent, len(samples)
            pkt_col = C['green'] if r == s else C['yellow'] if r > 0 else C['red']
            self._ui(lambda s=s, r=r, c=pkt_col: row['pkt'].config(
                text=f'{r}/{s}', fg=c,
            ))
            time.sleep(0.8)

        if cancel_ev.is_set():
            return

        received = len(samples)
        pkt_color = C['green'] if received == sent else C['yellow'] if received > 0 else C['red']

        if samples:
            avg = round(sum(samples) / len(samples))
            self._ui(lambda a=avg, s=sent, r=received, pc=pkt_color: (
                self._set_lamp(row, 'ok'),
                row['val'].config(text=f'{a} ms', fg=C['green']),
                row['pkt'].config(text=f'{r}/{s}', fg=pc),
            ))
        else:
            self._ui(lambda s=sent, pc=pkt_color: (
                self._set_lamp(row, 'fail'),
                row['val'].config(text='N/A', fg=C['red']),
                row['pkt'].config(text=f'0/{s}', fg=C['red']),
            ))

    def _ping_all(self) -> None:
        """Signal any running pings to stop, then start fresh pings in bg."""
        self._cancel.set()
        threading.Thread(target=self._do_ping_all, daemon=True).start()

    def _do_ping_all(self) -> None:
        time.sleep(0.15)       # let workers notice cancel
        self._cancel.clear()
        rows = list(self._rows)

        self._ui(lambda: self._btn.config(
            state='disabled', bg=C['surf1'], fg=C['overlay'], text='Pinging…',
        ))

        threads = [
            threading.Thread(target=self._ping_worker,
                             args=(r, self._cancel), daemon=True)
            for r in rows
        ]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        now = datetime.now().strftime('%H:%M:%S')
        self._ui(lambda: (
            self._btn.config(state='normal', bg=C['blue'],
                             fg=C['base'], text='Ping Now'),
            self._status.set(f'Last: {now}'),
        ))

    # ── Auto-ping scheduler ───────────────────────────────────────────────────
    def _schedule(self) -> None:
        if self._timer:
            self.root.after_cancel(self._timer)
        ms = self.cfg.get('interval_minutes', 15) * 60_000
        self._timer = self.root.after(ms, self._auto_ping)

    def _auto_ping(self) -> None:
        self._ping_all()
        self._schedule()

    # ── External IP ───────────────────────────────────────────────────────────
    def _fetch_ip(self) -> None:
        def _go() -> None:
            ip = get_external_ip()
            self._ui(lambda: self._ip_var.set(ip))
        threading.Thread(target=_go, daemon=True).start()

    # ── Settings window ───────────────────────────────────────────────────────
    def _open_settings(self) -> None:
        # Always reload from disk so manual file edits are reflected
        self.cfg = load_config()

        win = tk.Toplevel(self.root)
        win.title('Pingaster — Settings')
        win.configure(bg=C['base'])
        win.resizable(False, False)
        win.attributes('-topmost', True)
        win.grab_set()

        tk.Label(win, text='Host Configuration',
                 font=('Consolas', 10, 'bold'),
                 bg=C['base'], fg=C['blue']).pack(padx=16, pady=(14, 6))

        # Column labels
        hdr = tk.Frame(win, bg=C['base'])
        hdr.pack(fill='x', padx=16)
        for text, w in [('#', 2), ('Display name', 14), ('Host / IP / Domain', 22)]:
            tk.Label(hdr, text=text, font=('Consolas', 7),
                     bg=C['base'], fg=C['overlay'],
                     width=w, anchor='w').pack(side='left', padx=2)
        tk.Frame(win, bg=C['surf1'], height=1).pack(fill='x', padx=16, pady=(3, 6))

        hosts = list(self.cfg.get('hosts', []))
        while len(hosts) < 8:
            hosts.append({'name': f'Host {len(hosts) + 1}', 'host': ''})

        es = dict(
            font=('Consolas', 9), bg=C['surface'], fg=C['text'],
            relief='flat', insertbackground=C['text'],
            highlightthickness=1,
            highlightbackground=C['surf1'],
            highlightcolor=C['blue'],
        )
        entries: list[tuple[tk.StringVar, tk.StringVar]] = []
        for i, h in enumerate(hosts):
            rf = tk.Frame(win, bg=C['base'])
            rf.pack(fill='x', padx=16, pady=1)
            tk.Label(rf, text=f'{i + 1}', width=2, font=('Consolas', 8),
                     bg=C['base'], fg=C['overlay']).pack(side='left', padx=2)
            nv = tk.StringVar(value=h.get('name', f'Host {i + 1}'))
            hv = tk.StringVar(value=h.get('host', ''))
            tk.Entry(rf, textvariable=nv, width=14, **es).pack(side='left', padx=2)
            tk.Entry(rf, textvariable=hv, width=22, **es).pack(side='left', padx=2)
            entries.append((nv, hv))

        tk.Frame(win, bg=C['surf1'], height=1).pack(fill='x', padx=16, pady=(8, 4))

        # Numeric options
        iv = tk.IntVar(value=self.cfg.get('interval_minutes', 15))
        dv = tk.IntVar(value=self.cfg.get('ping_duration_seconds', 30))
        for label, var in [
            ('Auto-ping interval (min):', iv),
            ('Ping duration      (sec):', dv),
        ]:
            rf = tk.Frame(win, bg=C['base'])
            rf.pack(fill='x', padx=16, pady=3)
            tk.Label(rf, text=label, font=('Consolas', 8),
                     bg=C['base'], fg=C['subtext']).pack(side='left')
            tk.Entry(rf, textvariable=var, width=5, **es).pack(side='left', padx=8)

        def _save() -> None:
            self.cfg['hosts'] = [
                {'name': n.get().strip(), 'host': h.get().strip()}
                for n, h in entries
            ]
            try:
                self.cfg['interval_minutes'] = max(1, int(iv.get()))
            except ValueError:
                pass
            try:
                self.cfg['ping_duration_seconds'] = max(5, int(dv.get()))
            except ValueError:
                pass
            save_config(self.cfg)
            win.destroy()
            # Cancel running pings; rebuild after brief delay
            self._cancel.set()
            self.root.after(300, self._apply_new_config)

        bf = tk.Frame(win, bg=C['base'])
        bf.pack(pady=(8, 16))
        tk.Button(bf, text='Save & Close',
                  font=('Consolas', 9, 'bold'),
                  bg=C['blue'], fg=C['base'], relief='flat',
                  cursor='hand2', padx=12, pady=4,
                  command=_save).pack(side='left', padx=6)
        tk.Button(bf, text='Cancel',
                  font=('Consolas', 9),
                  bg=C['surface'], fg=C['text'], relief='flat',
                  cursor='hand2', padx=12, pady=4,
                  command=win.destroy).pack(side='left', padx=6)

    def _apply_new_config(self) -> None:
        self._cancel.clear()
        self.cfg = load_config()
        self._build_rows()
        self._schedule()


# ── Entry point ───────────────────────────────────────────────────────────────
def main() -> None:
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    root = tk.Tk()
    root.title('Pingaster')
    Pingaster(root)
    root.mainloop()


if __name__ == '__main__':
    main()
