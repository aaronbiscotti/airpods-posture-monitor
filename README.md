# AirPods Head Posture Monitor

A floating macOS widget that tracks your head angle and forward lean in real time using AirPods 4 motion sensors via Apple's CoreMotion framework.

![Python](https://img.shields.io/badge/python-3.13+-blue) ![macOS](https://img.shields.io/badge/macOS-14%2B-brightgreen) ![License](https://img.shields.io/badge/license-MIT-lightgrey)

## What it does

- Reads pitch and roll from your AirPods via `CMHeadphoneMotionManager`
- Shows a **horizontal gauge with a shifting vertical line** — the line moves left when your head is forward, right when it's back
- Tracks both:
  - **Pitch** (forward/back head tilt — the primary forward head posture indicator)
  - **Roll** (lateral / ear-to-shoulder tilt)
- Color-coded zones based on ergonomics research:

| Zone | Deviation | Cervical load |
|------|-----------|---------------|
| 🟢 Good | ≤ 15° | Neutral, minimal strain |
| 🟡 Moderate | 15–30° | Elevated load |
| 🔴 Poor | > 30° | Forward head posture risk |

- Floats above all windows, draggable, no Dock icon
- Auto-calibrates to your neutral position on startup (3-second warmup)
- **Double-click** anywhere to re-calibrate

## Why pitch = forward head position

When your head juts forward, your chin tilts down to keep your eyes level — this shows as a negative pitch deviation. The AirPods measure absolute 3D orientation with sub-degree precision, making pitch a reliable proxy for forward head posture (FHP).

## Requirements

- macOS 14 (Sonoma) or later
- AirPods 4, AirPods Pro (any gen), AirPods Max, or AirPods 3 — connected and spatial audio enabled
- Python 3.13+
- [`pyobjc-framework-CoreMotion`](https://pypi.org/project/pyobjc-framework-CoreMotion/)

## Install & run

```bash
pip install pyobjc-framework-CoreMotion pyobjc-framework-Cocoa

python3 posture_monitor.py &
```

> macOS may prompt for **Motion & Fitness** permission on first run — grant it in System Settings → Privacy & Security → Motion & Fitness.

## Stop

```bash
pkill -f posture_monitor.py
```

## How it works

Uses Apple's `CMHeadphoneMotionManager` (available on macOS 14+) to stream `CMDeviceMotion` from paired AirPods at 10 Hz. The app runs as an `NSApplicationActivationPolicyAccessory` (no Dock icon), renders a borderless floating `NSWindow` with a custom `NSView` that draws the gauge using `NSBezierPath` and `NSAttributedString`.

## Research behind the thresholds

- A 15° forward head tilt roughly doubles the effective weight load on the cervical spine (from ~10 lbs to ~27 lbs)
- Craniovertebral angle < 50° while standing is commonly classified as forward head posture
- Sources: [PMC/NIH](https://pmc.ncbi.nlm.nih.gov/articles/PMC9987472/), [spine-health.com](https://www.spine-health.com/conditions/neck-pain/how-measure-and-fix-forward-head-posture)

## License

MIT
