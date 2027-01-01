"""
McLaren Rally — Kivy game for Android.
Menu + Settings concept + top-down racing.
"""
import math
import traceback

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import (
    Color, Line, Mesh, Ellipse, Rectangle, RoundedRectangle,
    PushMatrix, PopMatrix, Translate, Rotate,
)
from kivy.metrics import dp
from kivy.properties import NumericProperty
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import ScreenManager, Screen, NoTransition
from kivy.uix.widget import Widget

Window.clearcolor = (0.02, 0.02, 0.03, 1)

ORANGE = (1.0, 0.34, 0.02, 1.0)
ORANGE_LIGHT = (1.0, 0.48, 0.10, 1.0)
TEXT = (0.92, 0.92, 0.94, 1.0)
DARK = (0.045, 0.045, 0.05, 1.0)

# --- Физика игры ---
ACCEL = 200.0
GAS_ACCEL = 200.0
BRAKE_DECEL = 250.0
REVERSE_ACCEL = 150.0
REVERSE_MAX = -120.0
MAX_SPEED = 450.0
FRICTION = 60.0
TURN_SPEED = 2.5
DRIFT_TURN_MULT = 1.8
DRIFT_DECAY = 0.97
KMH_FACTOR = 0.5

# --- Трасса ---
TRACK_HALF_W = 100
TRACK_POINTS = 200
CHECKPOINT_RADIUS = 70
NUM_CHECKPOINTS = 6

# --- Настройки по умолчанию ---
DEFAULT_SETTINGS = {
    "brightness": 0.70,
    "resolution": 0,          # 0=По умолчанию, 1=1280x720, 2=1920x1080, 3=Авто
    "fullscreen": True,
    "motion_blur": False,
    "texture_quality": 2,     # 0=Низкое, 1=Среднее, 2=Высокое
    "music_vol": 0.70,
    "sfx_vol": 0.80,
    "vibration": True,
    "controls_side": 0,       # 0=Стандарт, 1=Зеркально
    "button_scale": 1.00,
    "steer_sens": 0.70,
    "auto_gas": False,
}

RESOLUTION_OPTIONS = ["По умолчанию", "1280x720", "1920x1080", "Авто"]
TEXTURE_OPTIONS = ["Низкое", "Среднее", "Высокое"]
CONTROLS_SIDE_OPTIONS = ["Стандарт", "Зеркально"]


# ---------------------------------------------------------------------------
#  Скошенная кнопка меню
# ---------------------------------------------------------------------------
class SkewMenuButton(Button):
    def __init__(self, **kwargs):
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_down", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("color", (1, 1, 1, 1))
        kwargs.setdefault("font_size", dp(20))
        kwargs.setdefault("bold", True)
        kwargs.setdefault("italic", True)
        kwargs.setdefault("halign", "center")
        kwargs.setdefault("valign", "middle")
        super().__init__(**kwargs)
        self.pressed_anim = NumericProperty(0.0)

        with self.canvas.before:
            self._push = PushMatrix()
            self._move_center = Translate(0, 0)
            self._scale = Translate(0, 0)
            self._move_back = Translate(0, 0)

            self._fill_color = Color(0.08, 0.08, 0.09, 0.92)
            self._fill_mesh = Mesh(
                vertices=[0, 0, 0, 0] * 4,
                indices=[0, 1, 2, 0, 2, 3],
                mode="triangles",
            )
            self._accent_color = Color(1.0, 0.34, 0.02, 0.0)
            self._accent_line = Line(points=[], close=True, width=dp(2))

        with self.canvas.after:
            self._pop = PopMatrix()

        self.bind(pos=self._redraw, size=self._redraw, state=self._on_state)

    def _skew(self):
        return self.height * 0.42

    def _quad(self, shift=0.0):
        x, y, w, h = self.x + shift, self.y, self.width, self.height
        s = self._skew()
        return [
            (x, y),
            (x + w - s, y),
            (x + w, y + h),
            (x + s, y + h),
        ]

    def collide_point(self, x, y):
        if not (self.y <= y <= self.y + self.height):
            return False
        if self.height <= 0 or self.width <= 0:
            return False
        px = x - self.x
        py = y - self.y
        shift = (py / self.height) * self._skew()
        return shift <= px <= (self.width - self._skew()) + shift

    def _redraw(self, *_):
        cx, cy = self.center
        self._move_center.x = cx
        self._move_center.y = cy
        self._move_back.x = -cx
        self._move_back.y = -cy
        self._scale.x = self.pressed_anim * -dp(6)
        self._scale.y = self.pressed_anim * dp(2)

        pts = self._quad()
        verts = []
        for px, py in pts:
            verts.extend([px, py, 0.0, 0.0])
        self._fill_mesh.vertices = verts

        apts = self._quad(shift=self.pressed_anim * dp(4))
        self._accent_line.points = [c for p in apts for c in p]

    def _on_state(self, *_):
        if self.state == "down":
            self._fill_color.rgba = (0.22, 0.12, 0.06, 0.96)
            self._accent_color.rgba = (1.0, 0.34, 0.02, 1.0)
            self.pressed_anim = 1.0
        else:
            self._fill_color.rgba = (0.08, 0.08, 0.09, 0.92)
            self._accent_color.rgba = (1.0, 0.34, 0.02, 0.0)
            self.pressed_anim = 0.0
        self._redraw()


# ---------------------------------------------------------------------------
#  Фон меню + силуэт машины McLaren
# ---------------------------------------------------------------------------
class MenuBackdrop(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.bind(pos=self._redraw, size=self._redraw)

    @staticmethod
    def _fan(points, cx, cy):
        verts = []
        n = len(points) // 2
        for i in range(n):
            x1, y1 = points[i * 2], points[i * 2 + 1]
            x2, y2 = points[((i + 1) % n) * 2], points[((i + 1) % n) * 2 + 1]
            verts.extend([cx, cy, 0, 0, x1, y1, 0, 0, x2, y2, 0, 0])
        return verts

    def _redraw(self, *_):
        self.canvas.clear()
        x, y, w, h = self.x, self.y, self.width, self.height
        if w <= 0 or h <= 0:
            return

        with self.canvas:
            Color(0.95, 0.96, 0.97, 1)
            Rectangle(pos=(x, y), size=(w, h))

            Color(0.86, 0.88, 0.91, 1)
            buildings = [
                (0.02, 0.42, 0.06, 0.28), (0.08, 0.48, 0.05, 0.22),
                (0.14, 0.40, 0.07, 0.30), (0.22, 0.52, 0.05, 0.18),
                (0.28, 0.38, 0.08, 0.32), (0.37, 0.46, 0.06, 0.24),
                (0.44, 0.42, 0.07, 0.28), (0.53, 0.50, 0.05, 0.20),
                (0.60, 0.39, 0.08, 0.31), (0.69, 0.45, 0.06, 0.25),
                (0.76, 0.40, 0.07, 0.30), (0.84, 0.48, 0.05, 0.22),
                (0.90, 0.42, 0.08, 0.28),
            ]
            for bx, by, bw, bh in buildings:
                Rectangle(
                    pos=(x + w * bx, y + h * by),
                    size=(w * bw, h * bh),
                )

            Color(0.16, 0.16, 0.18, 1)
            road_pts = [
                x, y,
                x + w, y,
                x + w, y + h * 0.28,
                x, y + h * 0.44,
            ]
            Mesh(
                vertices=[
                    road_pts[0], road_pts[1], 0, 0,
                    road_pts[2], road_pts[3], 0, 0,
                    road_pts[4], road_pts[5], 0, 0,
                    road_pts[6], road_pts[7], 0, 0,
                ],
                indices=[0, 1, 2, 0, 2, 3],
                mode="triangles",
            )

            Color(0.95, 0.95, 0.95, 0.9)
            dashes = [
                (0.03, 0.10, 0.06, 0.025),
                (0.14, 0.08, 0.09, 0.03),
                (0.30, 0.05, 0.14, 0.035),
                (0.50, 0.02, 0.20, 0.04),
            ]
            for dx, dy, dw, dh in dashes:
                Mesh(
                    vertices=[
                        x + w * dx, y + h * dy, 0, 0,
                        x + w * (dx + dw), y + h * dy, 0, 0,
                        x + w * (dx + dw + 0.03), y + h * (dy + dh), 0, 0,
                        x + w * (dx + 0.03), y + h * (dy + dh), 0, 0,
                    ],
                    indices=[0, 1, 2, 0, 2, 3],
                    mode="triangles",
                )

            cx0 = x + w * 0.24
            cy0 = y + h * 0.12
            cw = w * 0.44
            ch = h * 0.38

            Color(0, 0, 0, 0.45)
            Ellipse(
                pos=(cx0 + cw * 0.02, cy0 + ch * 0.01),
                size=(cw * 0.96, ch * 0.14),
            )

            Color(0.08, 0.08, 0.09, 1)
            Mesh(
                vertices=self._fan([
                    cx0 + cw * 0.02, cy0 + ch * 0.55,
                    cx0 + cw * 0.14, cy0 + ch * 0.58,
                    cx0 + cw * 0.13, cy0 + ch * 0.72,
                    cx0 + cw * 0.01, cy0 + ch * 0.68,
                ], cx0 + cw * 0.07, cy0 + ch * 0.63),
                mode="triangles",
            )

            for wx in (0.18, 0.72):
                Color(0.04, 0.04, 0.05, 1)
                Ellipse(
                    pos=(cx0 + cw * wx, cy0 + ch * 0.04),
                    size=(ch * 0.34, ch * 0.34),
                )
                Color(0.25, 0.25, 0.28, 1)
                Ellipse(
                    pos=(cx0 + cw * wx + ch * 0.06, cy0 + ch * 0.10),
                    size=(ch * 0.22, ch * 0.22),
                )
                Color(0.05, 0.05, 0.06, 1)
                Ellipse(
                    pos=(cx0 + cw * wx + ch * 0.11, cy0 + ch * 0.15),
                    size=(ch * 0.12, ch * 0.12),
                )

            body = [
                cx0 + cw * 0.05, cy0 + ch * 0.26,
                cx0 + cw * 0.96, cy0 + ch * 0.24,
                cx0 + cw * 0.99, cy0 + ch * 0.36,
                cx0 + cw * 0.92, cy0 + ch * 0.52,
                cx0 + cw * 0.78, cy0 + ch * 0.60,
                cx0 + cw * 0.62, cy0 + ch * 0.67,
                cx0 + cw * 0.35, cy0 + ch * 0.68,
                cx0 + cw * 0.15, cy0 + ch * 0.50,
                cx0 + cw * 0.04, cy0 + ch * 0.38,
            ]
            Color(*ORANGE)
            Mesh(
                vertices=self._fan(body, cx0 + cw * 0.5, cy0 + ch * 0.42),
                mode="triangles",
            )

            Color(0.10, 0.08, 0.07, 1)
            Mesh(
                vertices=self._fan([
                    cx0 + cw * 0.08, cy0 + ch * 0.26,
                    cx0 + cw * 0.94, cy0 + ch * 0.24,
                    cx0 + cw * 0.92, cy0 + ch * 0.31,
                    cx0 + cw * 0.14, cy0 + ch * 0.33,
                ], cx0 + cw * 0.5, cy0 + ch * 0.29),
                mode="triangles",
            )

            cabin = [
                cx0 + cw * 0.34, cy0 + ch * 0.66,
                cx0 + cw * 0.60, cy0 + ch * 0.66,
                cx0 + cw * 0.76, cy0 + ch * 0.55,
                cx0 + cw * 0.55, cy0 + ch * 0.53,
                cx0 + cw * 0.42, cy0 + ch * 0.55,
            ]
            Color(0.05, 0.05, 0.06, 1)
            Mesh(
                vertices=self._fan(cabin, cx0 + cw * 0.54, cy0 + ch * 0.59),
                mode="triangles",
            )

            Color(0.10, 0.10, 0.12, 1)
            Mesh(
                vertices=self._fan([
                    cx0 + cw * 0.46, cy0 + ch * 0.36,
                    cx0 + cw * 0.63, cy0 + ch * 0.42,
                    cx0 + cw * 0.60, cy0 + ch * 0.53,
                    cx0 + cw * 0.46, cy0 + ch * 0.47,
                ], cx0 + cw * 0.54, cy0 + ch * 0.44),
                mode="triangles",
            )

            Color(1.0, 0.97, 0.85, 1)
            Mesh(
                vertices=self._fan([
                    cx0 + cw * 0.84, cy0 + ch * 0.40,
                    cx0 + cw * 0.94, cy0 + ch * 0.41,
                    cx0 + cw * 0.92, cy0 + ch * 0.46,
                    cx0 + cw * 0.85, cy0 + ch * 0.45,
                ], cx0 + cw * 0.89, cy0 + ch * 0.43),
                mode="triangles",
            )


# ---------------------------------------------------------------------------
#  Игровые классы
# ---------------------------------------------------------------------------
class GameObject:
    def __init__(self, x=0, y=0, angle=0.0):
        self.x = x
        self.y = y
        self.angle = angle


class PlayerCar(GameObject):
    def __init__(self, x=0, y=0, angle=-math.pi / 2):
        super().__init__(x, y, angle)
        self.speed = 0.0


class OpponentCar:
    def __init__(self, cx, cy, rx, ry, angle_start, angular_speed):
        self.cx, self.cy = cx, cy
        self.rx, self.ry = rx, ry
        self.angle = angle_start
        self.angular_speed = angular_speed
        self.x = cx + rx * math.cos(angle_start)
        self.y = cy + ry * math.sin(angle_start)
        self.heading = 0.0

    def update(self, dt):
        self.angle += self.angular_speed * dt
        self.x = self.cx + self.rx * math.cos(self.angle)
        self.y = self.cy + self.ry * math.sin(self.angle)
        tx = -self.rx * math.sin(self.angle)
        ty = self.ry * math.cos(self.angle)
        self.heading = math.atan2(ty, tx)


class Checkpoint:
    def __init__(self, x, y, index):
        self.x, self.y = x, y
        self.index = index
        self.passed = False


class GameWidget(FloatLayout):
    def __init__(self, on_exit_to_menu=None, **kwargs):
        super().__init__(**kwargs)
        self.on_exit_to_menu = on_exit_to_menu
        self.input = {
            'left': False, 'right': False, 'brake': False,
            'gas': False, 'handbrake': False,
        }
        self.paused = False
        self.finished = False
        self.elapsed = 0.0
        self.finish_time = 0.0
        self._track_drawn = False
        self._finished_ui = None

        self._init_track()
        self._init_player()
        self._init_opponents()
        self._init_checkpoints()

        self.cam_x = 0
        self.cam_y = 0

        self.canvas_widget = Widget()
        self.add_widget(self.canvas_widget)
        self._setup_canvas()

        self._init_hud()
        self._init_buttons()

        Clock.schedule_interval(self.update, 1 / 60)

    def _init_track(self):
        r_x = 1400.0
        r_y = 1000.0
        self.track_rx, self.track_ry = r_x, r_y
        self.track_points = []
        for i in range(TRACK_POINTS):
            a = 2 * math.pi * i / TRACK_POINTS
            self.track_points.append((r_x * math.cos(a), r_y * math.sin(a)))

    def _init_player(self):
        self.player = PlayerCar(
            self.track_points[0][0], self.track_points[0][1],
            math.pi / 2,
        )

    def _init_opponents(self):
        self.opponents = []
        for i in range(3):
            start_a = 2 * math.pi * (i + 1) / 4
            ang_speed = 0.5 + i * 0.08
            self.opponents.append(OpponentCar(
                0, 0, self.track_rx, self.track_ry, start_a, ang_speed,
            ))

    def _init_checkpoints(self):
        self.checkpoints = []
        step = TRACK_POINTS // (NUM_CHECKPOINTS + 1)
        for i in range(NUM_CHECKPOINTS):
            idx = step * (i + 1)
            x, y = self.track_points[idx]
            self.checkpoints.append(Checkpoint(x, y, i))

    def _setup_canvas(self):
        with self.canvas_widget.canvas:
            self._bg_color = Color(0.05, 0.08, 0.05, 1)
            self._bg_rect = Rectangle(pos=(0, 0), size=Window.size)

            self._push_cam = PushMatrix()
            self._cam_translate = Translate(0, 0)

            self._track_color = Color(0.22, 0.22, 0.25, 1)
            self._track_line = Line(points=[], width=dp(18))

            self._border_color = Color(0.9, 0.9, 0.9, 1)
            self._border_l = Line(points=[], width=dp(2))
            self._border_r = Line(points=[], width=dp(2))

            self._cp_color = Color(0.1, 0.9, 0.3, 1)
            self._cp_lines = [Line(points=[], width=dp(3)) for _ in self.checkpoints]

            self._opp_color = Color(0.9, 0.2, 0.2, 1)
            self._opp_pushes = []
            self._opp_translates = []
            self._opp_rotates = []
            self._opp_rects = []
            for _ in self.opponents:
                p = PushMatrix()
                t = Translate(0, 0)
                r = Rotate(angle=0, origin=(0, 0))
                rc = Rectangle(pos=(-20, -12), size=(40, 24))
                PopMatrix()
                self._opp_pushes.append(p)
                self._opp_translates.append(t)
                self._opp_rotates.append(r)
                self._opp_rects.append(rc)

            # Игрок + след (внутри трансформации игрока)
            self._p_push = PushMatrix()
            self._p_translate = Translate(0, 0)
            self._p_rotate = Rotate(angle=0, origin=(0, 0))
            self._trail_color = Color(1.0, 0.34, 0.02, 0.0)
            self._trail_rect = Rectangle(pos=(-28, -17), size=(56, 34))
            self._p_color = Color(1.0, 0.34, 0.02, 1)
            self._p_body = Rectangle(pos=(-20, -12), size=(40, 24))
            self._p_wind_color = Color(0.1, 0.1, 0.15, 1)
            self._p_wind = Rectangle(pos=(8, -8), size=(10, 16))
            self._p_pop = PopMatrix()

            self._pop_cam = PopMatrix()

            # Затемнение яркости
            self._dim_color = Color(0, 0, 0, 0.0)
            self._dim_rect = Rectangle(pos=(0, 0), size=Window.size)

    def _init_hud(self):
        self.lbl_speed = Label(
            text="0 KM/H", size_hint=(None, None),
            size=(dp(220), dp(40)),
            pos_hint={"x": 0.10, "top": 0.98},
            font_size=dp(22), bold=True, color=(1, 1, 1, 1),
        )
        self.add_widget(self.lbl_speed)

        self.lbl_time = Label(
            text="0.0 S", size_hint=(None, None),
            size=(dp(220), dp(34)),
            pos_hint={"x": 0.10, "top": 0.92},
            font_size=dp(18), bold=True, color=(1.0, 0.6, 0.2, 1),
        )
        self.add_widget(self.lbl_time)

        self.lbl_cp = Label(
            text=f"CP 0/{NUM_CHECKPOINTS}", size_hint=(None, None),
            size=(dp(220), dp(34)),
            pos_hint={"x": 0.10, "top": 0.87},
            font_size=dp(18), bold=True, color=(0.4, 1.0, 0.4, 1),
        )
        self.add_widget(self.lbl_cp)

    def _init_buttons(self):
        def mkbtn(text, size, pos, press=None, release=None,
                  color=(0.2, 0.2, 0.25, 0.9)):
            b = Button(
                text=text, size_hint=(None, None), size=size,
                pos_hint=pos, background_normal="",
                background_color=color, color=(1, 1, 1, 1),
                font_size=dp(18), bold=True,
            )
            if press:
                b.bind(on_press=press)
            if release:
                b.bind(on_release=release)
            self.add_widget(b)
            return b

        self.btn_left = mkbtn(
            "◀", (dp(90), dp(90)), {"x": 0.02, "y": 0.03},
            lambda *_: self.input.__setitem__('left', True),
            lambda *_: self.input.__setitem__('left', False),
        )
        self.btn_right = mkbtn(
            "▶", (dp(90), dp(90)), {"x": 0.10, "y": 0.03},
            lambda *_: self.input.__setitem__('right', True),
            lambda *_: self.input.__setitem__('right', False),
        )
        self.btn_gas = mkbtn(
            "GAS", (dp(130), dp(130)), {"right": 0.98, "y": 0.03},
            lambda *_: self.input.__setitem__('gas', True),
            lambda *_: self.input.__setitem__('gas', False),
            (0.15, 0.5, 0.15, 0.9),
        )
        self.btn_brake = mkbtn(
            "BRAKE", (dp(100), dp(100)), {"right": 0.86, "y": 0.03},
            lambda *_: self.input.__setitem__('brake', True),
            lambda *_: self.input.__setitem__('brake', False),
            (0.55, 0.3, 0.15, 0.9),
        )
        self.btn_drift = mkbtn(
            "DRIFT", (dp(130), dp(55)), {"right": 0.98, "y": 0.27},
            lambda *_: self.input.__setitem__('handbrake', True),
            lambda *_: self.input.__setitem__('handbrake', False),
            (0.55, 0.15, 0.15, 0.9),
        )
        self.btn_stop = mkbtn(
            "STOP", (dp(90), dp(45)), {"right": 0.98, "top": 0.98},
            release=self._toggle_pause,
            color=(0.4, 0.4, 0.4, 0.9),
        )
        self.btn_menu = mkbtn(
            "MENU", (dp(90), dp(45)), {"x": 0.02, "top": 0.98},
            release=self
