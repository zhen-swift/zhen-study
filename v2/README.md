# Study 2

| File | What |
|---|---|
| `PLAN.md` | what is measured: three phases, conditions, hypotheses in outline |
| `RUN.md` | how it runs: Claude on the MacBook, a plain runner on the mini, the window, authority |
| `STEPS.md` | the steps in order, where each happens, and its gate |
| `config.json` | **every value that depends on the network or the clock**: the home network, the window, block counts |
| `SETUP.md` | what a ready Mac mini looks like; `/study-setup` makes it so |
| `runner/` | the mini's job runner, its window check, its LaunchDaemon and installer |
| `REVIEW-PR.md` | the layout of the freeze PR and the final PR |
| `RESULTS.md` | **what was found**: the hypotheses, the home network, and the exploratory section on why cold scans missed a device |
| `phase2/`, `phase3/` | the generated reports, one row per cell and per test |
| `STATE` | the current step |
| `LEDGER.md` | every gate and decision, append-only |
| `frozen-binary-v2.json` | the binary study 2 measures |

From the MacBook, in `~/Dev/InfinityCastle`: `/study-setup` once, `/study-run <phase>` per phase,
`/study-status` any time, `/study-sync` to bring data back.
