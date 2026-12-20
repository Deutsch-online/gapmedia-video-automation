# Cinetic Studio in GapMedia

Source: https://github.com/Leonxlnx/cinetic
Pinned revision: `3f7836b6b7b49f09c4b9768d8930b1ca8004164b` (Studio v3).
Code license: MIT; see `tools/cinetic.LICENSE.txt`. Recording rights listed in the
upstream sound catalog are separate. No music, reference films or paid service is
bundled or fetched by this integration.

Install the complete 25-file skill in the project (Python 3.10+):

```sh
python scripts/install-cinetic.py
python scripts/install-cinetic.py --check
```

The installer downloads only the named public revision and checks every file's
size and SHA-256 against `tools/cinetic.lock.json`. It preserves modified installs,
uses a temporary folder, and activates the folder only after all checks pass.
The generated `.agents/skills/cinetic-studio` directory is ignored by git. To use
it, read its SKILL.md and `docs/cinetic-project-brief.md`. It can be installed from
a verified offline source bundle with `--from-bundle PATH`.

Review an already approved master:

```sh
python scripts/review-cinetic.py renders/cinematic-series/EPISODE/MASTER.mp4
```

The standard review needs only Python, FFmpeg and ffprobe. It measures decoded
frames, timestamps, dimensions and audio, and writes frame sheets, a CSV, a JSON
report and a local HTML player. It reads the original movie in place. Other
Studio tools, such as tempo, compositing, lettering and audio comparison, are
installed too; their optional packages are documented in the upstream skill and
are not dependencies of daily video delivery.

The existing daily workflow runs this review **after** successful production and
private delivery. It installs the pinned skill if absent and keeps review files
under `cinetic-review/` in the same Actions artifact. There is no new schedule or
GPU request. An unavailable download or failed companion review is non-blocking;
existing generation, quality and delivery checks are unchanged. Repeated review
of unchanged media reuses the verified bundle. Partial or modified bundles are
preserved and refused, rather than overwritten.

This is an additional technical inspection and creative skill. It does not
provide avatar generation, voice cloning, a TikTok account connection, verified
semantic lip sync, automatic recutting, or guaranteed audience growth.
