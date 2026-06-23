#!/usr/bin/env python3
"""
AirPods Head Posture Monitor
Floating macOS widget — tracks head tilt & forward lean via AirPods 4 CoreMotion.

What the indicators mean:
  PITCH (main gauge, shifting vertical line):
    Negative = head tilting forward / chin down → forward head posture (FHP)
    Positive  = head tilting back / chin up
    AirPods measure absolute orientation; forward lean shows as pitch drop.

  ROLL (secondary value):
    Ear-to-shoulder lateral tilt. Should stay near 0.

Healthy thresholds (IMU / ergonomics research):
  ±0–15°  = Good      (minimal cervical load)
  ±15–30° = Moderate  (cervical spine load increasing)
  ±30°+   = Poor      (FHP risk; load doubles beyond 15°)

Double-click anywhere to re-calibrate from current position.
Drag to reposition.
"""
import math
import objc
from Foundation import (
    NSObject, NSMakeRect, NSMakePoint, NSTimer,
    NSNotificationCenter, NSAttributedString,
)
from AppKit import (
    NSApplication, NSWindow, NSScreen, NSColor,
    NSFont, NSView, NSBezierPath,
    NSBackingStoreBuffered,
    NSFontAttributeName, NSForegroundColorAttributeName,
    NSParagraphStyleAttributeName, NSMutableParagraphStyle,
)
from CoreMotion import CMHeadphoneMotionManager

GOOD_DEG     = 15.0
MODERATE_DEG = 30.0
GAUGE_RANGE  = 45.0   # ±45° = full gauge width
CALIB_STEPS  = 30     # 3 s at 10 Hz

W, H = 250, 115


# ── helpers ──────────────────────────────────────────────────────────────────

def _astr(text, font, color, align=1):
    """Build a center-aligned NSAttributedString."""
    para = NSMutableParagraphStyle.alloc().init()
    para.setAlignment_(align)
    return NSAttributedString.alloc().initWithString_attributes_(
        text,
        {
            NSFontAttributeName:             font,
            NSForegroundColorAttributeName:  color,
            NSParagraphStyleAttributeName:   para,
        },
    )


def _zone_color(abs_deg):
    if abs_deg <= GOOD_DEG:
        return NSColor.colorWithCalibratedRed_green_blue_alpha_(0.18, 0.72, 0.35, 1.0)
    elif abs_deg <= MODERATE_DEG:
        return NSColor.colorWithCalibratedRed_green_blue_alpha_(0.90, 0.72, 0.12, 1.0)
    else:
        return NSColor.colorWithCalibratedRed_green_blue_alpha_(0.92, 0.22, 0.18, 1.0)


# ── drawing view ─────────────────────────────────────────────────────────────

class PostureView(NSView):

    def initWithFrame_(self, frame):
        self = objc.super(PostureView, self).initWithFrame_(frame)
        if self is None:
            return None
        self._pitch   = 0.0
        self._roll    = 0.0
        self._status  = "Connecting…"
        self._calib   = True
        self._cstep   = 0     # steps done out of CALIB_STEPS
        return self

    def isOpaque(self):
        return False

    def acceptsFirstMouse_(self, _event):
        return True

    def mouseUp_(self, event):
        if event.clickCount() == 2:
            NSNotificationCenter.defaultCenter().postNotificationName_object_(
                "PostureRecalibrate", self
            )

    # called by controller (python_method avoids clash with NSObject -update)
    @objc.python_method
    def update(self, pitch, roll, status, calib, cstep):
        self._pitch  = pitch
        self._roll   = roll
        self._status = status
        self._calib  = calib
        self._cstep  = cstep
        self.setNeedsDisplay_(True)

    # ── drawing ───────────────────────────────────────────────────────────────

    def drawRect_(self, _dirty):
        w = self.bounds().size.width
        h = self.bounds().size.height

        # ── background ───────────────────────────────────────────────────────
        bg = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            self.bounds(), 12, 12
        )
        NSColor.colorWithCalibratedRed_green_blue_alpha_(0.09, 0.09, 0.09, 0.93).setFill()
        bg.fill()

        if self._calib:
            self._draw_calibrating(w, h)
        else:
            self._draw_live(w, h)

    def _draw_calibrating(self, w, h):
        secs = max(1, math.ceil((CALIB_STEPS - self._cstep) / 10))

        # progress bar background
        bar_m = 20
        bar_h = 6
        bar_y = h / 2 - bar_h / 2
        bar_w = w - 2 * bar_m
        dark = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(bar_m, bar_y, bar_w, bar_h), 3, 3
        )
        NSColor.colorWithCalibratedWhite_alpha_(0.25, 1.0).setFill()
        dark.fill()

        # filled portion
        frac = self._cstep / CALIB_STEPS
        if frac > 0:
            filled = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
                NSMakeRect(bar_m, bar_y, bar_w * frac, bar_h), 3, 3
            )
            NSColor.colorWithCalibratedRed_green_blue_alpha_(0.18, 0.72, 0.35, 1.0).setFill()
            filled.fill()

        # "Sit up straight…  3s" text
        _astr("Sit up straight…",
              NSFont.systemFontOfSize_(10),
              NSColor.colorWithCalibratedWhite_alpha_(0.65, 1.0)).drawInRect_(
            NSMakeRect(0, bar_y + 16, w, 14))

        _astr(f"{secs}s",
              NSFont.boldSystemFontOfSize_(22),
              NSColor.colorWithCalibratedWhite_alpha_(0.88, 1.0)).drawInRect_(
            NSMakeRect(0, bar_y - 34, w, 28))

    def _draw_live(self, w, h):
        margin = 14
        track_x = margin
        track_w = w - 2 * margin
        track_h = 22
        track_y = h - 56          # vertical position of gauge (from bottom)

        ppd = track_w / (2 * GAUGE_RANGE)   # pixels per degree
        cx  = track_x + track_w / 2         # centre x

        # ── gauge colour zones ────────────────────────────────────────────────
        zones = [
            (-GAUGE_RANGE,   -MODERATE_DEG,
             NSColor.colorWithCalibratedRed_green_blue_alpha_(0.60, 0.10, 0.08, 0.85)),
            (-MODERATE_DEG,  -GOOD_DEG,
             NSColor.colorWithCalibratedRed_green_blue_alpha_(0.75, 0.58, 0.08, 0.85)),
            (-GOOD_DEG,       GOOD_DEG,
             NSColor.colorWithCalibratedRed_green_blue_alpha_(0.10, 0.52, 0.18, 0.85)),
            ( GOOD_DEG,       MODERATE_DEG,
             NSColor.colorWithCalibratedRed_green_blue_alpha_(0.75, 0.58, 0.08, 0.85)),
            ( MODERATE_DEG,   GAUGE_RANGE,
             NSColor.colorWithCalibratedRed_green_blue_alpha_(0.60, 0.10, 0.08, 0.85)),
        ]

        # clip drawing to rounded track rectangle
        clip = NSBezierPath.bezierPathWithRoundedRect_xRadius_yRadius_(
            NSMakeRect(track_x, track_y, track_w, track_h), 4, 4
        )
        NSGraphicsContext = objc.lookUpClass("NSGraphicsContext")
        ctx = NSGraphicsContext.currentContext()
        ctx.saveGraphicsState()
        clip.addClip()

        for d_start, d_end, color in zones:
            x0 = cx + d_start * ppd
            x1 = cx + d_end   * ppd
            color.setFill()
            NSBezierPath.fillRect_(NSMakeRect(x0, track_y, x1 - x0, track_h))

        ctx.restoreGraphicsState()

        # ── vertical indicator line ───────────────────────────────────────────
        ind_x = cx + self._pitch * ppd
        ind_x = max(track_x + 1.5, min(track_x + track_w - 1.5, ind_x))

        accent = _zone_color(abs(self._pitch))

        line = NSBezierPath.bezierPath()
        line.setLineWidth_(2.5)
        line.moveToPoint_(NSMakePoint(ind_x, track_y - 6))
        line.lineToPoint_(NSMakePoint(ind_x, track_y + track_h + 6))
        NSColor.whiteColor().setStroke()
        line.stroke()

        # small triangle hat above the line
        tri = NSBezierPath.bezierPath()
        tri.moveToPoint_(NSMakePoint(ind_x,     track_y + track_h + 6))
        tri.lineToPoint_(NSMakePoint(ind_x - 5, track_y + track_h + 13))
        tri.lineToPoint_(NSMakePoint(ind_x + 5, track_y + track_h + 13))
        tri.closePath()
        NSColor.whiteColor().setFill()
        tri.fill()

        # ── gauge axis labels ─────────────────────────────────────────────────
        dim = NSColor.colorWithCalibratedWhite_alpha_(0.38, 1.0)
        _astr("← Forward",
              NSFont.systemFontOfSize_(8), dim, align=0).drawInRect_(
            NSMakeRect(track_x, track_y - 18, 64, 12))
        _astr("Neutral",
              NSFont.systemFontOfSize_(8), dim, align=1).drawInRect_(
            NSMakeRect(track_x, track_y - 18, track_w, 12))
        _astr("Back →",
              NSFont.systemFontOfSize_(8), dim, align=2).drawInRect_(
            NSMakeRect(track_x, track_y - 18, track_w, 12))

        # ── title ─────────────────────────────────────────────────────────────
        _astr("HEAD POSTURE",
              NSFont.systemFontOfSize_(9),
              NSColor.colorWithCalibratedWhite_alpha_(0.40, 1.0)).drawInRect_(
            NSMakeRect(0, h - 20, w, 14))

        # ── pitch + roll values ───────────────────────────────────────────────
        psign  = "+" if self._pitch >= 0 else ""
        rsign  = "+" if self._roll  >= 0 else ""
        detail = f"Pitch {psign}{self._pitch:.1f}°   Roll {rsign}{self._roll:.1f}°"
        _astr(detail,
              NSFont.monospacedSystemFontOfSize_weight_(9, 0.0),
              NSColor.colorWithCalibratedWhite_alpha_(0.50, 1.0)).drawInRect_(
            NSMakeRect(0, 22, w, 13))

        # ── status ────────────────────────────────────────────────────────────
        _astr(self._status,
              NSFont.boldSystemFontOfSize_(10), accent).drawInRect_(
            NSMakeRect(0, 6, w, 14))


# ── controller ───────────────────────────────────────────────────────────────

class PostureController(NSObject):

    def init(self):
        self = objc.super(PostureController, self).init()
        if self is None:
            return None
        self._cal_pitch = 0.0
        self._cal_roll  = 0.0
        self._calib     = True
        self._cbuf_p    = []
        self._cbuf_r    = []
        self._setupWindow()
        self._setupMotion()
        NSNotificationCenter.defaultCenter().addObserver_selector_name_object_(
            self, "onRecalibrate:", "PostureRecalibrate", None
        )
        return self

    def _setupWindow(self):
        screen = NSScreen.mainScreen()
        vf = screen.visibleFrame()
        x = vf.origin.x + vf.size.width  - W - 16
        y = vf.origin.y + vf.size.height - H - 8

        self._win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(x, y, W, H), 0, NSBackingStoreBuffered, False
        )
        self._win.setLevel_(3)       # NSFloatingWindowLevel
        self._win.setOpaque_(False)
        self._win.setBackgroundColor_(NSColor.clearColor())
        self._win.setMovableByWindowBackground_(True)
        self._win.setCollectionBehavior_(8)
        self._win.setHasShadow_(True)

        self._view = PostureView.alloc().initWithFrame_(
            NSMakeRect(0, 0, W, H)
        )
        self._win.setContentView_(self._view)
        self._win.makeKeyAndOrderFront_(None)
        self._win.orderFrontRegardless()

    def _setupMotion(self):
        self._mgr = CMHeadphoneMotionManager.alloc().init()
        if self._mgr.isDeviceMotionAvailable():
            self._mgr.startDeviceMotionUpdates()
            NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
                0.1, self, "tick:", None, True
            )
        else:
            self._view.update(0, 0, "Connect AirPods 4", False, 0)
            NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
                2.0, self, "retryConnect:", None, True
            )

    def tick_(self, timer):
        motion = self._mgr.deviceMotion()
        if motion is None:
            return

        att   = motion.attitude()
        pitch = math.degrees(att.pitch())
        roll  = math.degrees(att.roll())

        if self._calib:
            self._cbuf_p.append(pitch)
            self._cbuf_r.append(roll)
            cstep = len(self._cbuf_p)
            self._view.update(0, 0, "calibrating", True, cstep)
            if cstep >= CALIB_STEPS:
                self._cal_pitch = sum(self._cbuf_p) / len(self._cbuf_p)
                self._cal_roll  = sum(self._cbuf_r) / len(self._cbuf_r)
                self._calib     = False
                self._cbuf_p    = []
                self._cbuf_r    = []
            return

        dp = pitch - self._cal_pitch
        dr = roll  - self._cal_roll
        abs_dp = abs(dp)

        if abs_dp <= GOOD_DEG:
            status = "Good posture"
        elif abs_dp <= MODERATE_DEG:
            status = "Moderate forward lean" if dp < 0 else "Moderate head tilt back"
        else:
            status = "Head too far forward!" if dp < 0 else "Head tilted back"

        self._view.update(dp, dr, status, False, CALIB_STEPS)

    def retryConnect_(self, timer):
        if self._mgr.isDeviceMotionAvailable():
            timer.invalidate()
            self._mgr.startDeviceMotionUpdates()
            self._calib  = True
            self._cbuf_p = []
            self._cbuf_r = []
            NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
                0.1, self, "tick:", None, True
            )

    def onRecalibrate_(self, notification):
        if not self._calib and self._mgr.deviceMotion():
            self._calib  = True
            self._cbuf_p = []
            self._cbuf_r = []


# ── entry point ───────────────────────────────────────────────────────────────

def main():
    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(1)   # NSApplicationActivationPolicyAccessory
    controller = PostureController.alloc().init()  # noqa: F841
    app.activateIgnoringOtherApps_(True)
    app.run()


if __name__ == "__main__":
    main()
