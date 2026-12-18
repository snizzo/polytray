# Model management plan (polytray)

Goal: let the tray app install and start PolyStrata **models** through
setup.sh only — the documented, stable interface — so we never chase
PolyStrata internals.

## Interface facts (verified 2026-12-11 against ~/Downloads/llm/PolyStrata)

- `setup.sh --help` → argparse help. `--family {...}` and `--model {...}`
  choice lists are machine-generated → stable to parse. **Catch:** the
  `--model` list is a flat union of all families' sizes; help does not say
  which size belongs to which family → curated family→sizes table belongs
  in the app config (JSON) later.
- Non-interactive install: `./setup.sh --setup --family F --model M --yes`
  (`--yes` = recommended answers, no questions; explicit flags = consent to
  risks). `--no-start` = install only. `--setup` = install another model /
  change settings instead of starting.
- Installed models: setup writes `run-<model>.sh` (in `terminal/`) per
  installed model — a *documented* output ("writes run-<model>.bat /
  run-<model>.sh"). No scripts = nothing installed.
- `--output jsonl`: machine-readable event stream (step/ok/warning/progress/
  error/done) "for a program that installs" — candidate to replace the
  `ready: http://` marker parsing for loading state.
- Current engine detection (engine.py): `pgrep -f strata-poly`; stop kills
  `strata-poly` and `serve/server.py`.

## Files

- `models.py` — `ModelManager`: `catalog()` (parses --help, cached),
  `installed()` (globs run-*.sh), `install(family, model)`
  (install-only: always passes `--no-start`; background thread;
  log → `~/.local/share/polytray/models.log`),
  `start(model)` → `(proc, offset)` or None (runs run-<name>.sh detached;
  output → engine.log; caller watches the ready marker via
  `engine.track_start`). `busy` flag while an install runs.
- `models_dialog.py` — `ModelInstallDialog`: family/size combos
   (install-only, no start); catalog parsed on a worker thread, delivered
   via Signal (never touches widgets off-thread).
- `config.py` — `AppConfig` (engine_repo_url, engine_dir, panel_url) at
  `~/.config/polytray/config.json`. Future: curated family→sizes table.
- `menu_mockup.py` — throwaway GUI mockup; nested submenus render fine on
  this GNOME (verified by user).

## Status

- [x] models.py v1 (catalog / installed / install / start)
- [x] test catalog parse + installed() against the real install
      (23 families, 42 sizes; 2 installed models detected)
- [x] UI: Engine ▸ Start ▸ per-model entries (rebuilt on submenu open;
      entries disabled while engine running/starting/busy; "Default"
      entry = old setup.sh --yes start; "No models installed" hint when
      the list is empty)
- [x] UI: install flow — ModelInstallDialog (family/size combos,
      install-only — no start option; catalog parsed async via signal;
      "Install engine" clone entry hidden once the engine is present)
- [x] engine.py: track_start(proc, offset) extracted so per-model starts
      get the same ready-marker watching (server.py prints the marker
      with flush=True — verified in source)
- [ ] decide: `--output jsonl` for ready/progress vs `ready: http://` marker
- [ ] status line could show the running model's name
- [x] running detection via run-*.sh: OK as-is — server.py spawns
      strata-poly itself, so pgrep -f strata-poly catches both paths
- [ ] curated family→sizes table in config.json (dialog warns that
      setup.sh rejects invalid combos instead)
- [ ] note: run-inkling2-iq4_nl.sh contains --open (browser pops up when
      that model is started via its run script)

## Notes

- `setup.sh --help` takes 1–2 s (boots Python) → always background/cache,
  never block the tray.
- Model run-script names are lowercase-ish stems (e.g. `run-qwen4-ud-iq4_xs.sh`
  ≈ family `qwen4` + size `UD-IQ4_XS`); no exact reverse mapping yet.
- Git: repo pushed to https://github.com/snizzo/polytray (main).