import json
import os
import re
import tempfile
from datetime import datetime
from google import genai
from google.genai import types
from PIL import Image, ImageDraw

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image as KivyImage
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

SAVE_FILE = "solo_kivy_save.json"
THEME_FILE = "solo_kivy_theme.json"
AVATAR_PNG = "solo_kivy_avatar.png"

AVATARS = {
    "1": {"name": "Shadow Monarch", "primary": "#38bdf8", "accent": "#e879f9", "eye": "#ffffff"},
    "2": {"name": "System Core", "primary": "#22d3ee", "accent": "#facc15", "eye": "#0f172a"},
    "3": {"name": "Crimson Arbiter", "primary": "#f43f5e", "accent": "#38bdf8", "eye": "#fef08a"},
    "4": {"name": "Emerald Sentinel", "primary": "#34d399", "accent": "#60a5fa", "eye": "#064e3b"},
    "5": {"name": "Amber Oracle", "primary": "#fbbf24", "accent": "#c084fc", "eye": "#1e1b4b"},
    "6": {"name": "Violet Phantom", "primary": "#a855f7", "accent": "#2dd4bf", "eye": "#fdf4ff"},
    "7": {"name": "Solar Vanguard", "primary": "#fb923c", "accent": "#38bdf8", "eye": "#111827"},
    "8": {"name": "Cyber Frost", "primary": "#67e8f9", "accent": "#f472b6", "eye": "#082f49"},
}

COLOR_PRESETS = {
    "Blue Pixel": {
        "bar_bg": "#0b2545",
        "mini_bg": "#09090b",
        "bar_text": "#7dd3fc",
        "mini_text": "#ffffff",
    },
    "Matrix Cyan": {
        "bar_bg": "#06282d",
        "mini_bg": "#050708",
        "bar_text": "#22d3ee",
        "mini_text": "#67e8f9",
    },
    "Crimson": {
        "bar_bg": "#2d0b16",
        "mini_bg": "#09090b",
        "bar_text": "#fda4af",
        "mini_text": "#fb7185",
    },
    "Royal Gold": {
        "bar_bg": "#261c07",
        "mini_bg": "#09090b",
        "bar_text": "#fde047",
        "mini_text": "#fef08a",
    },
}

DEFAULT_SAVE = {
    "setup_done": False,
    "name": "Hunter",
    "avatar": "1",
    "xp": 0,
    "level": 1,
    "troll_mode": "medium",
    "memory": [],
}

DEFAULT_THEME = {
    "bar_bg": "#0b2545",
    "mini_bg": "#09090b",
    "bar_text": "#7dd3fc",
    "mini_text": "#ffffff",
    "dock_side": "left",
    "boot_delay_sec": 2,
}

BLOCKED_PACKAGES = {
    "com.android.systemui",
    "com.google.android.apps.walletnfcrel",
    "net.one97.paytm",
    "com.phonepe.app",
    "com.google.android.apps.nbu.paisa.user",
    "com.lastpass.lpandroid",
    "com.bitwarden.mobile",
    "com.dashlane",
}

SENSITIVE_HINTS = (
    "password", "passcode", "pin", "otp", "cvv", "card",
    "account", "balance", "upi", "secret", "token", "ssn", "pan",
)

REDACTION_PATTERNS = [
    re.compile(r"\b\d{4,8}\b"),
    re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
    re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I),
    re.compile(r"\b(?:sk-|AIza)[A-Za-z0-9_\-]{10,}\b"),
]


def hex_to_rgba(hex_color: str, alpha: float = 1.0):
    h = (hex_color or "#0b2545").lstrip("#")
    if len(h) != 6:
        h = "0b2545"
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    return (r, g, b, alpha)


def atomic_save(path: str, data: dict):
    folder = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".kivy_", suffix=".json", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def safe_load(path: str, default: dict) -> dict:
    base = json.loads(json.dumps(default))
    if not os.path.exists(path):
        atomic_save(path, base)
        return base
    try:
        with open(path, "r", encoding="utf-8") as f:
            loaded = json.load(f)
        if isinstance(loaded, dict):
            base.update(loaded)
        return base
    except Exception:
        atomic_save(path, base)
        return base


def get_rank(level: int) -> str:
    if level >= 25:
        return "S-RANK"
    if level >= 15:
        return "A-RANK"
    if level >= 8:
        return "B-RANK"
    if level >= 4:
        return "C-RANK"
    return "E-RANK"


def get_greeting(name: str, level: int) -> str:
    hr = datetime.now().hour
    if 5 <= hr < 12:
        greet = "Good morning"
    elif 12 <= hr < 17:
        greet = "Good afternoon"
    elif 17 <= hr < 22:
        greet = "Good evening"
    else:
        greet = "Good night"
    return f"{greet}, {name} [Lv.{level} {get_rank(level)}]. System ready."


def make_pixel_avatar_png(avatar_key: str, out_path: str = AVATAR_PNG, grid: int = 12, scale: int = 8) -> str:
    spec = AVATARS.get(str(avatar_key), AVATARS["1"])
    img = Image.new("RGBA", (grid, grid), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    for y in range(2, 10):
        for x in range(2, 6):
            if (x * 2 + y) % 3 != 0:
                draw.point((x, y), fill=spec["primary"])
                draw.point((grid - 1 - x, y), fill=spec["primary"])

    for x in range(3, grid - 3):
        draw.point((x, 5), fill=spec["accent"])
    draw.point((4, 5), fill=spec["eye"])
    draw.point((grid - 5, 5), fill=spec["eye"])

    scaled = img.resize((grid * scale, grid * scale), Image.Resampling.NEAREST)
    scaled.save(out_path)
    return out_path


class ScreenSanitizer:
    def __init__(self):
        self.blocked = {p.lower() for p in BLOCKED_PACKAGES}

    def redact(self, text: str) -> str:
        out = text or ""
        for pat in REDACTION_PATTERNS:
            out = pat.sub("[REDACTED]", out)
        return out

    def sanitize_nodes(self, package_name: str, nodes: list[dict] | None) -> str:
        pkg = (package_name or "").strip().lower()
        if not pkg or pkg in self.blocked:
            return "[SAFE_MODE_SENSITIVE_SCREEN]"

        parts = []
        for n in nodes or []:
            if not isinstance(n, dict):
                continue
            if n.get("is_password") or n.get("is_sensitive"):
                continue
            hint = (n.get("hint") or "").lower()
            if any(h in hint for h in SENSITIVE_HINTS):
                continue
            txt = (n.get("text") or "").strip()
            if txt:
                parts.append(self.redact(txt))

        return re.sub(r"\s+", " ", " | ".join(parts)).strip()[:380]


class SystemCore:
    def __init__(self):
        self.save = safe_load(SAVE_FILE, DEFAULT_SAVE)
        self.theme = safe_load(THEME_FILE, DEFAULT_THEME)
        self.sanitizer = ScreenSanitizer()
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        self.client = genai.Client(api_key=api_key) if api_key else None
        make_pixel_avatar_png(self.save.get("avatar", "1"), AVATAR_PNG)

    def persist(self):
        atomic_save(SAVE_FILE, self.save)
        atomic_save(THEME_FILE, self.theme)
        make_pixel_avatar_png(self.save.get("avatar", "1"), AVATAR_PNG)

    def add_xp(self, pts: int = 20):
        self.save["xp"] = int(self.save.get("xp", 0)) + pts
        while self.save["xp"] >= 100:
            self.save["xp"] -= 100
            self.save["level"] = int(self.save.get("level", 1)) + 1
        self.persist()

    def ask_ai(self, prompt: str, package_name: str = "", nodes: list[dict] | None = None) -> str:
        safe_ctx = self.sanitizer.sanitize_nodes(package_name, nodes) if package_name else ""
        if not self.client:
            return f"[Set GEMINI_API_KEY] Context: {safe_ctx or 'Solo Kivy System'}"

        instruction = (
            "You are a Solo Leveling System AI running inside a Kivy mobile app. "
            "Be sharp, accurate, two steps ahead of screen activity, and give witty/trolling English lines. "
            "Never request or guess passwords, OTPs, PINs, or account numbers."
        )
        lines = []
        if package_name:
            lines.append(f"App: {package_name}")
        if safe_ctx:
            lines.append(f"Safe Screen: {safe_ctx}")
        lines.append(f"Event/Prompt: {prompt}")

        try:
            resp = self.client.models.generate_content(
                model="gemini-2.5-flash",
                contents="\n".join(lines),
                config=types.GenerateContentConfig(
                    system_instruction=instruction,
                    temperature=0.6,
                ),
            )
            reply = (resp.text or "").strip() or "System ready."
        except Exception as exc:
            reply = f"AI link error: {exc}"

        self.add_xp(20)
        self.save.setdefault("memory", []).append({
            "time": datetime.now().isoformat(),
            "prompt": prompt,
            "reply": reply,
        })
        self.save["memory"] = self.save["memory"][-50:]
        self.persist()
        return reply

    def handle_event(self, event_name: str, detail: str = "") -> str:
        name = self.save.get("name") or "Hunter"
        lvl = int(self.save.get("level", 1))
        if event_name == "screen_off":
            return "Nooo, ohh you are going like this?"
        if event_name == "screen_on":
            return "You're back—not go back."
        if event_name == "restart":
            return f"System restarting, {name}."
        if event_name == "boot":
            return get_greeting(name, lvl)
        return self.ask_ai(
            detail or event_name,
            package_name="com.example.activity",
            nodes=[{"text": "Screen Session", "is_password": False}, {"text": "OTP 551029", "is_password": False}],
        )


class PixelPopup(ModalView):
    def __init__(self, message: str, bg_hex: str, fg_hex: str, side: str = "left", big_avatar: bool = False, duration: float = 2.2, **kwargs):
        super().__init__(auto_dismiss=True, background_color=(0, 0, 0, 0), **kwargs)
        self.size_hint = (0.55, 0.34) if big_avatar else (0.92, 0.16)
        self.pos_hint = {"center_x": 0.5, "center_y": 0.5} if big_avatar else {side: 0.04, "top": 0.94}

        box = BoxLayout(orientation="vertical" if big_avatar else "horizontal", padding=10, spacing=10)
        with box.canvas.before:
            Color(*hex_to_rgba(bg_hex, 0.92))
            self._rect = Rectangle(pos=box.pos, size=box.size)
        box.bind(pos=self._sync_rect, size=self._sync_rect)

        av_img = KivyImage(source=AVATAR_PNG, allow_stretch=True, size_hint=(1, 0.65) if big_avatar else (0.22, 1))
        lbl = Label(
            text=message,
            color=hex_to_rgba(fg_hex, 1.0),
            bold=True,
            halign="left",
            valign="middle",
            text_size=(Window.width * (0.48 if big_avatar else 0.62), None),
        )

        if big_avatar:
            box.add_widget(av_img)
            box.add_widget(lbl)
        else:
            if side == "right":
                box.add_widget(lbl)
                box.add_widget(av_img)
            else:
                box.add_widget(av_img)
                box.add_widget(lbl)

        self.add_widget(box)
        Clock.schedule_once(lambda dt: self.dismiss(), duration)

    def _sync_rect(self, instance, value):
        self._rect.pos = instance.pos
        self._rect.size = instance.size


class SoloKivyRoot(BoxLayout):
    def __init__(self, core: SystemCore, **kwargs):
        super().__init__(orientation="vertical", padding=12, spacing=10, **kwargs)
        self.core = core
        with self.canvas.before:
            Color(0.04, 0.06, 0.11, 1.0)
            self._bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._update_bg, size=self._update_bg)

        self.header_lbl = Label(size_hint_y=None, height=44, bold=True, color=(0.49, 0.83, 0.99, 1))
        self.add_widget(self.header_lbl)

        self.name_input = TextInput(
            text=self.core.save.get("name", "Hunter"),
            hint_text="Apna naam likho",
            multiline=False,
            size_hint_y=None,
            height=44,
        )
        self.setup_btn = Button(text="Save Setup & Start System", size_hint_y=None, height=46)
        self.setup_btn.bind(on_press=self.complete_setup)
        if not self.core.save.get("setup_done"):
            self.add_widget(self.name_input)
            self.add_widget(self.setup_btn)

        self.prompt_input = TextInput(
            hint_text="Screen action ya AI command likho...",
            multiline=False,
            size_hint_y=None,
            height=44,
        )
        self.add_widget(self.prompt_input)

        ask_btn = Button(text="Ask System AI (Mini Black Pop-Up)", size_hint_y=None, height=46)
        ask_btn.bind(on_press=self.trigger_ai)
        self.add_widget(ask_btn)

        ev_row = BoxLayout(size_hint_y=None, height=44, spacing=8)
        btn_off = Button(text="Screen Off")
        btn_off.bind(on_press=lambda *_: self.show_event_popup("screen_off", mini=True))
        btn_on = Button(text="Screen On")
        btn_on.bind(on_press=lambda *_: self.show_event_popup("screen_on", mini=True))
        btn_boot = Button(text="Boot Bar")
        btn_boot.bind(on_press=lambda *_: self.run_boot_popup())
        ev_row.add_widget(btn_off)
        ev_row.add_widget(btn_on)
        ev_row.add_widget(btn_boot)
        self.add_widget(ev_row)

        side_row = BoxLayout(size_hint_y=None, height=44, spacing=8)
        btn_left = Button(text="Dock Left")
        btn_left.bind(on_press=lambda *_: self.set_side("left"))
        btn_right = Button(text="Dock Right")
        btn_right.bind(on_press=lambda *_: self.set_side("right"))
        side_row.add_widget(btn_left)
        side_row.add_widget(btn_right)
        self.add_widget(side_row)

        preset_row = GridLayout(cols=2, size_hint_y=None, height=88, spacing=6)
        for p_name in COLOR_PRESETS:
            b = Button(text=p_name)
            b.bind(on_press=lambda btn, key=p_name: self.apply_preset(key))
            preset_row.add_widget(b)
        self.add_widget(preset_row)

        scroll = ScrollView(size_hint=(1, 1))
        av_grid = GridLayout(cols=2, size_hint_y=None, spacing=6)
        av_grid.bind(minimum_height=av_grid.setter("height"))
        for k, info in AVATARS.items():
            ab = Button(text=f"{k}. {info['name']}", size_hint_y=None, height=42)
            ab.bind(on_press=lambda btn, key=k: self.select_avatar(key))
            av_grid.add_widget(ab)
        scroll.add_widget(av_grid)
        self.add_widget(scroll)

        self.status_lbl = Label(text="Ready.", size_hint_y=None, height=42, color=(1, 1, 1, 1))
        self.add_widget(self.status_lbl)

        self.refresh_header()
        Clock.schedule_once(lambda dt: self.run_boot_popup(), float(self.core.theme.get("boot_delay_sec", 2)))

    def _update_bg(self, instance, value):
        self._bg.pos = instance.pos
        self._bg.size = instance.size

    def refresh_header(self):
        name = self.core.save.get("name", "Hunter")
        lvl = int(self.core.save.get("level", 1))
        xp = int(self.core.save.get("xp", 0))
        side = self.core.theme.get("dock_side", "left")
        self.header_lbl.text = f"{name} | Lv.{lvl} ({get_rank(lvl)}) XP:{xp}/100 | Side:{side.upper()}"

    def complete_setup(self, *_):
        entered = (self.name_input.text or "").strip() or "Hunter"
        self.core.save["name"] = entered
        self.core.save["setup_done"] = True
        self.core.persist()
        self.remove_widget(self.name_input)
        self.remove_widget(self.setup_btn)
        self.refresh_header()
        self.run_boot_popup()

    def select_avatar(self, key: str):
        self.core.save["avatar"] = key
        self.core.persist()
        self.status_lbl.text = f"Avatar: {AVATARS[key]['name']}"
        PixelPopup(
            f"Avatar: {AVATARS[key]['name']}",
            self.core.theme["bar_bg"],
            self.core.theme["bar_text"],
            side=self.core.theme.get("dock_side", "left"),
            big_avatar=True,
            duration=1.5,
        ).open()

    def apply_preset(self, preset_name: str):
        p = COLOR_PRESETS[preset_name]
        self.core.theme["bar_bg"] = p["bar_bg"]
        self.core.theme["mini_bg"] = p["mini_bg"]
        self.core.theme["bar_text"] = p["bar_text"]
        self.core.theme["mini_text"] = p["mini_text"]
        self.core.persist()
        self.status_lbl.text = f"Theme: {preset_name}"
        PixelPopup(
            f"Theme: {preset_name}",
            p["bar_bg"],
            p["bar_text"],
            side=self.core.theme.get("dock_side", "left"),
            big_avatar=False,
            duration=2.0,
        ).open()

    def set_side(self, side: str):
        self.core.theme["dock_side"] = side
        self.core.persist()
        self.refresh_header()
        self.status_lbl.text = f"Dock side: {side}"

    def run_boot_popup(self):
        side = self.core.theme.get("dock_side", "left")
        PixelPopup(
            f"SYSTEM: {self.core.save.get('name', 'Hunter')}",
            self.core.theme["bar_bg"],
            self.core.theme["bar_text"],
            side=side,
            big_avatar=True,
            duration=1.5,
        ).open()
        greet = self.core.handle_event("boot")
        Clock.schedule_once(
            lambda dt: PixelPopup(
                greet,
                self.core.theme["bar_bg"],
                self.core.theme["bar_text"],
                side=side,
                big_avatar=False,
                duration=2.5,
            ).open(),
            1.6,
        )

    def show_event_popup(self, event_name: str, mini: bool = True):
        msg = self.core.handle_event(event_name)
        self.status_lbl.text = msg
        bg = self.core.theme["mini_bg"] if mini else self.core.theme["bar_bg"]
        fg = self.core.theme["mini_text"] if mini else self.core.theme["bar_text"]
        PixelPopup(
            msg,
            bg,
            fg,
            side=self.core.theme.get("dock_side", "left"),
            big_avatar=False,
            duration=2.2,
        ).open()

    def trigger_ai(self, *_):
        q = (self.prompt_input.text or "").strip() or "User is reading on screen and needs a quick witty nudge."
        reply = self.core.handle_event("ai_action", detail=q)
        self.status_lbl.text = reply
        self.refresh_header()
        PixelPopup(
            reply,
            self.core.theme["mini_bg"],
            self.core.theme["mini_text"],
            side=self.core.theme.get("dock_side", "left"),
            big_avatar=False,
            duration=3.0,
        ).open()


class SoloKivyApp(App):
    def build(self):
        self.title = "Solo System AI"
        core = SystemCore()
        return SoloKivyRoot(core)


if __name__ == "__main__":
    SoloKivyApp().run()
