# PythonCrackedScreenTerminal

**Web version:** https://crackedscreen.three.sudarshantechlabs.com

![License: MIT](https://img.shields.io/badge/license-MIT-green) ![Python 3](https://img.shields.io/badge/python-3-blue) ![Terminal](https://img.shields.io/badge/platform-terminal-lightgrey)

> A cracked phone home screen in a photographed living room, drawn with 24-bit terminal colour.

## Overview

PythonCrackedScreenTerminal is a terminal twin of ThreeJSCrackedScreen. A phone shows a home screen in a room-like scene. Tap or click to add spiderweb cracks; each crack adds jagged spokes, broken rings, and tilted glass pieces. The output uses one upper-half block per cell, with separate top and bottom pixel colours.

The pure geometry and gesture logic in `crackedscreen.py`'s `PAGE` section is ported line for line from `../../ThreeJS/ThreeJSCrackedScreen/index.html`. `checks/js-twin.mjs` extracts the page's own functions and compares every geometry value with the Python dump.

## Features

- A phone with a home screen, app-colour grid, aluminium edge, glass, and the page's Kiara Interior room HDR.
- Repeatable spiderweb cracks with jagged spokes, broken rings, branches, and offset glass cells.
- Terminal controls for page switching, screen damage, bend, spread, and reset.
- 24-bit colour upper-half blocks, two square pixels per character cell.
- Terminal resize support, two status lines, pause, and clean exit restoration.
- Plain-text snapshots for sharing and inspection.

## Usage

```sh
python3 -B crackedscreen.py
```

The picture fills the terminal. Quit with `Q`, `Esc`, or `Ctrl-C`.

## Keys

- Click or `Enter`: add a crack.
- `Left` / `Right`: switch home-screen page.
- `M`: toggle the settings panel indicator.
- `B`: toggle ink and dead-pixel damage.
- `+` / `-`: bend amount up or down.
- `[` / `]`: spread down or up.
- `N`: new screen.
- `Space`: pause / resume.
- `Q` or `Esc`: quit.

## Options

- `--seed N`: repeatable crack seed.
- `--bend F`: set bend (0..2; default 1).
- `--spread F`: set spread (0.4..1.6; default 1).
- `--bleed on|off`: screen damage option (default on).
- `--at T`: print one plain-text frame and exit. Set frame size with `COLUMNS` and `LINES`.
  ```sh
  COLUMNS=120 LINES=40 python3 -B crackedscreen.py --at 3
  ```
- `--selftest`, `--selftest-control`, `--dump-crack`.
- Hidden: `--bench N`.

## Requirements

- Python 3 standard library only.
- A truecolour terminal on POSIX for live keyboard and SGR mouse input.

## How It Works

- **Crack geometry.** `polyArea`, `crackImpact` and `classifyGesture` follow the page's operation order and seeded random draws.
- **Rendering.** The page's Kiara Interior HDR is baked into a 128 × 96 view, turned by the page's −45° environment yaw, and mapped with exposure 4. Python draws the phone using the page's 0.66 m display width and 30° camera proportions, then maps pixel pairs to coloured `▀` cells. The page's cover glass uses roughness 0.02, transmission 1, and IOR 1.5; those physical refraction and reflection layers are approximated because Python's standard library has no three.js/WebGL renderer.
- **Controls.** Tap adds a seeded crack. Keys map the page's Enter, arrow, settings, screen-damage, bend, spread and New screen controls.

## Checks

```sh
python3 -B crackedscreen.py --selftest
python3 -B crackedscreen.py --selftest-control
node checks/js-twin.mjs
node checks/js-twin.mjs --control
COLUMNS=120 LINES=40 python3 -B crackedscreen.py --at 3
COLUMNS=30 LINES=10 python3 -B crackedscreen.py --at 1
COLUMNS=120 LINES=40 python3 -B crackedscreen.py --bench 90
```

## Tech Stack

- **Language**: Python 3 standard library only.
- **Rendering**: 24-bit ANSI colour and upper-half block pixels.
- **Input**: POSIX terminal keys and SGR mouse reports.
- **Checks**: Node.js extracts and runs the page's own JavaScript functions.

The measured benchmark was 154.7 fps at 120 × 40 in this run (`--bench 90`).

## License

MIT © 2026 Sudarshan Kishor Chaudhari (SudarshanTechLabs) — see [LICENSE](LICENSE).

---

## About

I'm Sudarshan Kishor Chaudhari, a Senior Quality Engineer, Test Automation specialist, and AI systems builder based in Bangkok, Thailand.

I have 13+ years of experience in software quality engineering, working across SaaS, fintech, gaming, web, mobile, cloud, and digital signage platforms. My background combines hands-on test automation with QA leadership, test strategy, CI/CD, release quality, production investigation, and cross-platform validation.

Alongside my professional QA career, I run [SudarshanTechLabs](https://sudarshantechlabs.com/), my independent engineering and product lab where I design, build, test, and ship software across Android, web, AI, cybersecurity, developer tooling, and cross-platform applications.

### What I work on

- ⚙️ **Quality Engineering & Test Automation** — Playwright, Selenium, Cypress, Appium, API testing, automation frameworks, end-to-end testing, CI/CD, release gates, GitHub Actions, risk-based testing, and production validation
- 🤖 **AI Systems & Automation** — AI agents, multi-agent orchestration, MCP servers, AI-assisted QA, prompt tooling, developer workflows, automation systems, and Claude Code plugins
- 📱 **Mobile & Cross-Platform Applications** — Android applications built with Kotlin and Jetpack Compose, Google Play releases, automated build and publishing pipelines, and cross-platform development spanning iOS, web, Windows, and macOS
- 🌐 **Web Applications & Platforms** — Full-stack applications using Next.js, TypeScript, Firebase, Cloudflare, REST APIs, and modern web infrastructure
- 🛠️ **Developer Tooling & CLI Engineering** — Rust, Python, TypeScript, CLI utilities, multi-repository tooling, build automation, release tooling, and engineering productivity systems
- 🛡️ **Cybersecurity & Observability** — Threat detection, log analysis, security auditing, vulnerability assessment, monitoring, and security-focused developer tools
- 📺 **Digital Signage & Device Platforms** — Content validation, playback testing, device compatibility, production investigation, monitoring, and QA across diverse hardware and operating-system environments

My work sits at the intersection of quality engineering, automation, AI, and software development. I approach products with a QA mindset from the beginning: understanding failure modes, designing for testability, automating repetitive work, and building release confidence into the engineering process.

Through SudarshanTechLabs, I also build products and tools from idea to production, covering architecture, development, testing, CI/CD, automation, monitoring, and ongoing maintenance.

🌐 [sudarshantechlabs.com](https://sudarshantechlabs.com/) · 💼 [LinkedIn](https://linkedin.com/in/sudarshan-chaudhari) · 🐙 [GitHub](https://github.com/SUDARSHANCHAUDHARI) · ✉️ [sunny.sudarshan@gmail.com](mailto:sunny.sudarshan@gmail.com)
