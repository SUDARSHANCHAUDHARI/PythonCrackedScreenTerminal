# PythonCrackedScreenTerminal Repository Instructions

## Scope

PythonCrackedScreenTerminal is a single Python 3 script, `crackedscreen.py`, that draws a cracked phone in a photographed living room. It uses 24-bit colour upper half blocks in the terminal. It uses the standard library only and has no build step. `checks/js-twin.mjs` is a Node script that compares it with its three.js twin. Do not add third-party packages (numpy included), a `requirements.txt`, a framework, a curses dependency, a backend or analytics unless the project owner explicitly asks.

## Behavior contracts

- Standard library only. `termios` and `tty` handle POSIX input; no third-party packages.
- The `PAGE` section is the line-for-line port of `polyArea`, `crackImpact` and `classifyGesture` from `../../ThreeJS/ThreeJSCrackedScreen/index.html`. Keep names, order, random draws, and floating-point operation order in sync. Never edit the page to make the twin pass.
- Do not use `sum()` on floats in the page port.
- The terminal shows a phone home screen with a room-like background, glass cracks, status lines, and 24-bit `▀` pixels.
- Tap/click adds cracks. Left and right arrows switch home-screen page; Enter cracks; M opens settings; B toggles screen damage; +/- changes bend; [/] changes spread; N starts a new screen; Space pauses; Q/Esc quits.
- `--at T` prints a plain-text frame with two status lines and the ASCII ramp ` .,:-~=+*vxo%#&W@`.
- The minimum live size is 40 × 16. Rebuild size-dependent tables after resize. Restore terminal state on every exit. Handle suspend between frames.

## Verification

```sh
python3 -B crackedscreen.py --selftest
python3 -B crackedscreen.py --selftest-control
node checks/js-twin.mjs
node checks/js-twin.mjs --control
COLUMNS=120 LINES=40 python3 -B crackedscreen.py --at 3
COLUMNS=30 LINES=10 python3 -B crackedscreen.py --at 1
COLUMNS=120 LINES=40 python3 -B crackedscreen.py --bench 90
```

`checks/js-twin.mjs` cuts the page's own functions from `../../ThreeJS/ThreeJSCrackedScreen/index.html` and compares them against the Python dump.

## Repository safety

- Use `SUDARSHANCHAUDHARI <sunny.sudarshan@gmail.com>` for Git operations.
- Stage files explicitly; do not use `git add .`.
- Never commit `.env*`, credentials, private keys, host-local state, or generated caches.
- Visibility is not decided yet. Treat everything committed here as if it will be world-readable.
- Do not add GitHub Actions workflows.
