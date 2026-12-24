# timreOS

A browser desktop for `Zakii360.github.io`. It keeps the reference site's classic raised-window styling while using the name **timreOS**, your GitHub avatar as the round-cropped favicon, remote wallpaper choices, built-in apps, and a persistent local filesystem.

## Desktop features

- Terminal with filesystem-aware commands.
- File Manager, local Text Editor, Notes, and a Browser window.
- Calculator, Calendar, Color Picker, Photo Viewer, Task Manager, and App Store.
- Desktop Backgrounds with a varied Unsplash library.
- IndexedDB filesystem and settings. Files remain in the current browser profile and are not uploaded.
- Sites menu populated from `sites.json`, including custom domains such as `360-search.com`.
- Projects window for Glide, WeBlock, ManyTweaks, 360, Pupil Renderer, Orbit, and Weave.
- GitHub statistics loaded from the public GitHub API.
- YouTube channel link: [@Zakii360](https://www.youtube.com/@Zakii360).
- Service worker app-shell caching for offline startup after the first successful visit.

## GitHub Pages index and sitemap

`sites.config.json` contains the GitHub accounts to inspect and a curated list of existing custom domains and Pages paths. The workflow `.github/workflows/sync-pages.yml` runs daily, on relevant configuration changes, or manually.

`scripts/sync_pages.py` checks every repository owned by `Zakii360` and `360DigitalCo` against the GitHub Pages API. For each enabled Pages site it records the canonical URL, repository description, star count, fork count, and repository link in `sites.json`. It also writes `sitemap.xml`; each sitemap entry has an XML comment containing its repository description and star count. The workflow commits the generated files only when they change.

The workflow uses the built-in `GITHUB_TOKEN` and requires `contents: write`. Public repository and Pages metadata is read through GitHub's API. No external API key or backend is required.

## Install / deploy

Upload the contents of this ZIP to the root of `Zakii360/Zakii360.github.io` on the `main` branch, replacing the current homepage `index.html` and adding the other files and folders. Keep the existing Google verification HTML file in the repository if you still use it. GitHub Pages should publish from the repository root.

After the files are pushed, open **Actions → Sync GitHub Pages sites → Run workflow** once. That first run fills in the live repository descriptions and star counts and refreshes the sitemap. It will repeat daily automatically.

## Storage notes

The filesystem is stored in IndexedDB in the browser profile. It survives reloads and browser restarts in that profile, but clearing site data removes it. Use Settings to request persistent browser storage. It is a browser simulation, not a native Linux installation, and cannot access the computer's real filesystem except through explicit file upload and download controls.

## AnuraOS inspiration

Filesystem and application architecture take conceptual inspiration from [AnuraOS](https://github.com/MercuryWorkshop/anuraOS). timreOS is an independent implementation and does not bundle AnuraOS source, the v86 emulator, or its runtime.
