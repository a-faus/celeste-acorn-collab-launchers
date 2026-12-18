# Acorn Collab Browser Launchers

One launcher directory with a separate browser start for the Acorn Collab lobby and all 21 regular maps. The checked Acorn archive contains no separate Gym folder, so the page labels the lobby and each map accurately.

Open the launchers at https://a-faus.github.io/celeste-acorn-collab-launchers/.

## Required files

Each launcher installs the official Acorn Collab archive and all 52 non-Everest dependencies declared by the archive's `everest.yaml`. The browser-compatible Everest runtime is installed separately. The package list is generated from the official Everest update catalog and verified by archive size and xxHash64. Browser downloads go directly to the final CORS-enabled GameBanana file-cache URL, while the credits page links to each official MMDL download. Mod archives are not copied into this repository.

The Acorn archives total approximately 310 MB. The shared Celeste browser base is about 868 MB for a first launch in a browser profile. Compatible a-faus launchers reuse the existing browser-local game files and saves. Browser storage and available memory can limit the larger modded packs.

## Saves and browser use

Progress stays in local browser storage on this device and is shared with compatible a-faus launchers in the same browser profile. Saves are not committed to this repository or uploaded by the launcher. They do not sync across devices or profiles. Keep only one Celeste game tab open at a time.

No Steam account or local Celeste installation is needed. Use current desktop Chrome or Edge with OPFS, Web Locks, WebAssembly threads, service workers, and cross-origin isolation enabled.

## Build and checks

`tools/build_acorn_launchers.py` takes the official Acorn Collab archive and current Everest update catalog. It creates one small direct-start Everest module per lobby/map SID and writes the package manifest. The archive and full game files are not published in this repository.

Run `python tools/build_acorn_launchers.py --source-zip <acorn-zip> --update-yaml <everest-update-yaml> --dotnet <dotnet-exe> --everest-dir <browser-everest-files> --public-site public-site` to rebuild the modules. Run `python tools/test_acorn_packages.py --source-zip <acorn-zip> --update-yaml <everest-update-yaml>` and `node --check public-site/public-boot.mjs` to validate the result.

GitHub Pages publishes `public-site` through `.github/workflows/pages.yml`. See [credits, notices, and the complete package links](https://a-faus.github.io/celeste-acorn-collab-launchers/credits.html).
