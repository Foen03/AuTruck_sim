import builtins
import carb.input
import omni.appwindow
import omni.kit.app
import omni.graph.core as og

G = "/World/ForkliftControl"
V_MAX      = 4.0     # rad/s Radgeschwindigkeit (~0,6 m/s)
STEER_MAX  = 0.8     # rad
STEER_RATE = 1.5     # rad/s
LIFT_MIN, LIFT_MAX = -0.10, 2.5   # m, an LIFT_LOWER/UPPER im Build-Skript anpassen
LIFT_RATE  = 0.3     # m/s
V_SIGN     = 1.0     # -1.0 setzen, falls W rückwärts fährt
STEER_SIGN = 1.0     # -1.0 setzen, falls A nach rechts lenkt

K  = carb.input.KeyboardInput
ET = carb.input.KeyboardEventType

def _approach(x, target, step):
    return min(x + step, target) if x < target else max(x - step, target)

class Teleop:
    def __init__(self):
        self.pressed, self.steer, self.lift = set(), 0.0, 0.0
        self.a_v = og.Controller.attribute(f"{G}/DriveCtrl.inputs:velocityCommand")
        self.a_p = og.Controller.attribute(f"{G}/PosCtrl.inputs:positionCommand")
        self.inp = carb.input.acquire_input_interface()
        self.kb  = omni.appwindow.get_default_app_window().get_keyboard()
        self.kb_sub  = self.inp.subscribe_to_keyboard_events(self.kb, self._on_key)
        self.upd_sub = omni.kit.app.get_app().get_update_event_stream().create_subscription_to_pop(self._on_update)
        print("WASD aktiv: W/S fahren, A/D lenken, Pfeil hoch/runter Gabel, Leertaste Stopp")

    def _on_key(self, e, *args):
        if e.type in (ET.KEY_PRESS, ET.KEY_REPEAT):
            self.pressed.add(e.input)
        elif e.type == ET.KEY_RELEASE:
            self.pressed.discard(e.input)
        return True

    def _on_update(self, e):
        try:
            dt = float(e.payload["dt"])
        except Exception:
            dt = 1.0 / 60.0
        p = self.pressed
        v = (V_MAX if K.W in p else 0.0) - (V_MAX if K.S in p else 0.0)
        if K.SPACE in p:
            v = 0.0
        target = (STEER_MAX if K.A in p else 0.0) - (STEER_MAX if K.D in p else 0.0)
        self.steer = _approach(self.steer, target, STEER_RATE * dt)
        if K.UP in p:
            self.lift = min(self.lift + LIFT_RATE * dt, LIFT_MAX)
        if K.DOWN in p:
            self.lift = max(self.lift - LIFT_RATE * dt, LIFT_MIN)
        og.Controller.set(self.a_v, [V_SIGN * v])
        og.Controller.set(self.a_p, [STEER_SIGN * self.steer, self.lift])

    def stop(self):
        self.inp.unsubscribe_to_keyboard_events(self.kb, self.kb_sub)
        self.upd_sub = None
        og.Controller.set(self.a_v, [0.0])
        print("Teleop gestoppt")

if getattr(builtins, "_forklift_teleop", None):
    builtins._forklift_teleop.stop()
builtins._forklift_teleop = Teleop()