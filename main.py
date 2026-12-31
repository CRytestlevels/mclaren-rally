"""
McLaren Rally — top-down racing game for Android (Kivy).
"""
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import (
    Color, Line, Rotate, PushMatrix, PopMatrix,
    Translate, Rectangle,
)
from kivy.metrics import dp
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget
import math
import traceback

Window.clearcolor = (0.05, 0.08, 0.05, 1)

# --- Физика ---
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
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.input = {
            'left': False, 'right': False, 'brake': False,
            'gas': False, 'handbrake': False,
        }
        self.paused = False
        self.finished = False
        self.elapsed = 0.0
        self.finish_time = 0.0
        self._track_drawn = False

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

        Window.bind(
            on_key_down=self._on_key_down,
            on_key_up=self._on_key_up,
        )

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
            # ИСПРАВЛЕНО: передаём центр (0, 0) и радиусы трассы (rx, ry)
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

            self._p_push = PushMatrix()
            self._p_translate = Translate(0, 0)
            self._p_rotate = Rotate(angle=0, origin=(0, 0))
            self._p_color = Color(1.0, 0.34, 0.02, 1)
            self._p_body = Rectangle(pos=(-20, -12), size=(40, 24))
            self._p_wind_color = Color(0.1, 0.1, 0.15, 1)
            self._p_wind = Rectangle(pos=(8, -8), size=(10, 16))
            self._p_pop = PopMatrix()

            self._pop_cam = PopMatrix()

    def _init_hud(self):
        self.lbl_speed = Label(
            text="0 KM/H", size_hint=(None, None),
            size=(dp(220), dp(40)),
            pos_hint={"x": 0.02, "top": 0.98},
            font_size=dp(22), bold=True, color=(1, 1, 1, 1),
        )
        self.add_widget(self.lbl_speed)

        self.lbl_time = Label(
            text="0.0 S", size_hint=(None, None),
            size=(dp(220), dp(34)),
            pos_hint={"x": 0.02, "top": 0.92},
            font_size=dp(18), bold=True, color=(1.0, 0.6, 0.2, 1),
        )
        self.add_widget(self.lbl_time)

        self.lbl_cp = Label(
            text=f"CP 0/{NUM_CHECKPOINTS}", size_hint=(None, None),
            size=(dp(220), dp(34)),
            pos_hint={"x": 0.02, "top": 0.87},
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

    def _toggle_pause(self, *_):
        self.paused = not self.paused
        if self.paused:
            Clock.unschedule(self.update)
            self.btn_stop.text = "PLAY"
        else:
            Clock.schedule_interval(self.update, 1 / 60)
            self.btn_stop.text = "STOP"

    def _on_key_down(self, window, key, *args):
        if key in (276, ord('a'), ord('A')):
            self.input['left'] = True
        elif key in (275, ord('d'), ord('D')):
            self.input['right'] = True
        elif key in (274, ord('s'), ord('S')):
            self.input['brake'] = True
        elif key in (273, ord('w'), ord('W')):
            self.input['gas'] = True
        elif key == ord(' '):
            self.input['handbrake'] = True
        elif key == ord('p'):
            self._toggle_pause()

    def _on_key_up(self, window, key, *args):
        if key in (276, ord('a'), ord('A')):
            self.input['left'] = False
        elif key in (275, ord('d'), ord('D')):
            self.input['right'] = False
        elif key in (274, ord('s'), ord('S')):
            self.input['brake'] = False
        elif key in (273, ord('w'), ord('W')):
            self.input['gas'] = False
        elif key == ord(' '):
            self.input['handbrake'] = False

    def update(self, dt):
        if self.finished:
            return

        self.elapsed += dt
        inp = self.input

        if inp['brake'] and self.player.speed <= 0.01:
            accel = -REVERSE_ACCEL
        elif inp['brake']:
            accel = -BRAKE_DECEL
        elif inp['handbrake']:
            accel = 0.0
        elif inp['gas']:
            accel = ACCEL + GAS_ACCEL
        else:
            accel = ACCEL

        self.player.speed += accel * dt

        if inp['handbrake']:
            self.player.speed *= DRIFT_DECAY

        if self.player.speed > 0:
            self.player.speed -= FRICTION * dt
        elif self.player.speed < 0:
            self.player.speed += FRICTION * dt

        self.player.speed = max(REVERSE_MAX, min(MAX_SPEED, self.player.speed))

        turn = TURN_SPEED * dt
        if inp['handbrake']:
            turn *= DRIFT_TURN_MULT
        if inp['left']:
            self.player.angle += turn
        if inp['right']:
            self.player.angle -= turn

        self.player.x += math.cos(self.player.angle) * self.player.speed * dt
        self.player.y += math.sin(self.player.angle) * self.player.speed * dt

        on_track = False
        for x, y in self.track_points:
            dx = x - self.player.x
            dy = y - self.player.y
            if math.sqrt(dx * dx + dy * dy) < TRACK_HALF_W + 30:
                on_track = True
                break
        if not on_track and abs(self.player.speed) > 60:
            self.player.speed *= 0.96

        for opp in self.opponents:
            opp.update(dt)

        for cp in self.checkpoints:
            if not cp.passed:
                dx = cp.x - self.player.x
                dy = cp.y - self.player.y
                if math.sqrt(dx * dx + dy * dy) < CHECKPOINT_RADIUS:
                    cp.passed = True

        passed = sum(1 for cp in self.checkpoints if cp.passed)
        if passed == NUM_CHECKPOINTS:
            self.finished = True
            self.finish_time = self.elapsed
            Clock.unschedule(self.update)
            self.lbl_cp.text = f"FINISH {self.elapsed:.1f} S"

        self.cam_x = -self.player.x + Window.width / 2
        self.cam_y = -self.player.y + Window.height / 2

        self._render()

        kmh = int(abs(self.player.speed) * KMH_FACTOR)
        prefix = "R " if self.player.speed < -1 else ""
        self.lbl_speed.text = f"{prefix}{kmh} KM/H"
        self.lbl_time.text = f"{self.elapsed:.1f} S"
        if not self.finished:
            self.lbl_cp.text = f"CP {passed}/{NUM_CHECKPOINTS}"

    def _render(self):
        self._bg_rect.pos = (0, 0)
        self._bg_rect.size = Window.size

        self._cam_translate.x = self.cam_x
        self._cam_translate.y = self.cam_y

        # Трассу и границы рисуем один раз (оптимизация для мобилок)
        if not self._track_drawn:
            pts = []
            for x, y in self.track_points:
                pts.extend([x, y])
            self._track_line.points = pts

            lp, rp = [], []
            n = len(self.track_points)
            for i, (x, y) in enumerate(self.track_points):
                x1, y1 = self.track_points[(i - 1) % n]
                x2, y2 = self.track_points[(i + 1) % n]
                dx, dy = x2 - x1, y2 - y1
                length = math.sqrt(dx * dx + dy * dy) or 1
                nx, ny = -dy / length, dx / length
                lp.extend([x + nx * TRACK_HALF_W, y + ny * TRACK_HALF_W])
                rp.extend([x - nx * TRACK_HALF_W, y - ny * TRACK_HALF_W])
            self._border_l.points = lp
            self._border_r.points = rp
            self._track_drawn = True

        for i, cp in enumerate(self.checkpoints):
            if cp.passed:
                self._cp_lines[i].points = []
            else:
                s = CHECKPOINT_RADIUS
                self._cp_lines[i].points = [
                    cp.x - s, cp.y - s, cp.x + s, cp.y - s,
                    cp.x + s, cp.y + s, cp.x - s, cp.y + s,
                    cp.x - s, cp.y - s,
                ]

        for i, opp in enumerate(self.opponents):
            self._opp_translates[i].x = opp.x
            self._opp_translates[i].y = opp.y
            self._opp_rotates[i].angle = math.degrees(opp.heading)

        self._p_translate.x = self.player.x
        self._p_translate.y = self.player.y
        self._p_rotate.angle = math.degrees(self.player.angle)


class RallyApp(App):
    def build(self):
        try:
            return GameWidget()
        except Exception:
            err = traceback.format_exc()
            return Label(
                text=f"ERROR:\n{err}",
                font_size='11sp',
                color=(1, 0.3, 0.3, 1),
                halign='left',
                valign='top',
            )


if __name__ == "__main__":
    RallyApp().run()
