# Porting notes (1.1.4 → 2.0)

> Clean Hub was called Ubuntu Cleaner until 2.1.0 and System Cleaner
> until 2.2.0. These notes describe
> the 2.0 port and keep the names it used at the time (`ubuntu-cleaner`,
> `ubuntucleaner`, `com.ubuntu_cleaner.*`).

## Done in step 1: the core

**Structure.** The cleaning logic no longer depends on GTK. Plugins are plain
Python classes with a blocking `scan()` and `clean()`, so the new GTK 4 window
(or the command line) just runs them on a worker thread.

| Path | What it is |
| --- | --- |
| `ubuntucleaner/core/` | Cruft objects, plugin base classes, size helpers, kernel and system queries |
| `ubuntucleaner/plugins/` | The cleaning plugins, listed in `plugins/__init__.py` |
| `ubuntucleaner/helper/` | The root helper (GDBus service, client, and the checked operations) |
| `ubuntucleaner/cli.py` | Scan-only command line, for trying the plugins out |
| `data/` | D-Bus service and policy, polkit action, icons, desktop file |
| `tests/` | pytest suite, including the real helper on a private D-Bus with a fake polkit |

**Gone:** dbus-python, aptdaemon (and its GTK 3 dialogs), python-defer, lxml,
setup.py/stdeb, the Makefile, Travis and the 18.04 Dockerfile, and the GTK 3
window and `.xml` UI files (replaced in step 2).

**Root helper.** It's still D-Bus activated as root and checked by polkit
(`com.ubuntu-cleaner.daemon.clean`), but it now uses GDBus, quits after five
idle minutes, and checks every request again as root before acting:

- APT cache: only `*.deb` files directly inside `/var/cache/apt/archives`, never symlinks.
- Packages: only auto-removable packages or old kernels. It runs an `apt-get -s` simulation first and refuses if apt would also take anything else with it.
- Package configs: only packages dpkg lists as removed with configs left (`rc`).
- Snaps: only revisions `snap list --all` marks as disabled.
- Journal: only archived files (`name@….journal`, `*.journal~`) inside `/var/log/journal/<machine-id>/`.

Package removal used to go through aptdaemon. It now runs `apt-get purge`
through the helper, so packages and their config files go in one go.

## Plugin changes

| Plugin | Change |
| --- | --- |
| Old Kernels | Recognises current Ubuntu kernel package names (modules, modules-extra, tools, hwe…). Never touches the running kernel or newer ones, and **keeps one older kernel as a fallback**. |
| Unneeded Packages | Same idea, but leaves kernels to the Old Kernels plugin. |
| Firefox, Thunderbird | Also clean the Snap copies (`~/snap/...`), which is how Ubuntu ships them now. Whole cache folder per profile. |
| Chrome, Chromium, Edge | All profiles, not only `Default`. Chromium also covers the Snap. |
| Opera | Points at the current `~/.cache/opera`. |
| Google Earth | Only the cache folders. The old version offered all of `~/.googleearth`, which includes your saved places. |
| Thumbnails | Unchanged apart from dropping the 12.04 path. |
| **New:** Old Snap Revisions | Disabled revisions snapd keeps after updates. |
| **New:** Unused Flatpak Runtimes | Uses libflatpak; flatpak asks for the password itself for system installs. |
| **New:** Old System Logs | Archived journal files older than a week. |
| Removed | Empathy, Ubuntu Software Center (both gone from Ubuntu), the old Opera path. |

## Done in step 2: the window

A single GTK 4 + libadwaita window (`ubuntucleaner/app.py`, `ubuntucleaner/ui/`):

- Scans everything on start, one cleaner at a time on a worker thread, with a spinner per row.
- Cleaners are grouped into System, Personal and Apps. Each one folds open to show what it found, with sizes. The tick box on a cleaner selects all of its items.
- A padlock marks cleaners that need your password.
- The **Clean…** button asks for confirmation, says when a password will be needed, and warns if a browser whose cache you picked is still open.
- When cleaning finishes, a notification says how much space was freed, and those cleaners are scanned again. If you cancel the password prompt, the system cleaners are skipped and your own caches are still cleaned.
- Dark mode works automatically. Shortcuts: Ctrl+R / F5 scan again, Ctrl+W close, Ctrl+Q quit.
- The app ID is `com.ubuntu_cleaner.UbuntuCleaner` (desktop file and icons are named after it).

## Done in step 3: the .deb

`debian/` builds a single `ubuntu-cleaner_2.0.0_all.deb` with
`dpkg-buildpackage -us -uc -b`, running the full test suite during the build.
The package removes the old 1.x D-Bus config file (`/etc/dbus-1/system.d/ubuntu-cleaner-daemon.conf`)
when it upgrades over it.

Tested on Ubuntu 24.04 by installing the .deb and running a real system bus and polkit:

- D-Bus starts the helper as root on demand, and it cleans the APT cache.
- A normal user without admin rights is refused.
- An admin user sees the password prompt ("Authentication is required to remove system files and packages."). After the correct password, the clean goes through.
- The installed app starts from `ubuntu-cleaner`. Purging the package removes all its files.

Not tested here: the upgrade from the old 1.x package (its download is blocked from the build machine), old kernel removal on real hardware, and the GNOME Shell password dialog itself (the test used polkit's text agent).

## After 2.0: enhancements

- **Disk space overview** at the top of the window, with one bar per disk (a separate `/home` gets its own). Each bar shows used space, what can be freed, and free space.
- **New cleaners:** Brave and Vivaldi caches, the Trash (each file and its `.trashinfo`), crash reports in `/var/crash` (through the helper), and a new Developer Tools group with the pip, npm and Yarn caches plus Docker's untagged images and build cache (only offered when you can use Docker without sudo).
- **CI:** `.github/workflows/ci.yml` runs the tests, builds the .deb, installs it and keeps it as a build artifact. Pushing a `v*` tag publishes a GitHub release with the .deb.
- **PPA:** see [PPA.md](PPA.md).

## Step 4: publishing (partly done)

Done: the README is rewritten with credits to Gerard Puig and Ubuntu Tweak,
plus AppStream metadata (validated) and man pages.

Waiting on a home for the fork: the GitHub repo, then the homepage links
(About dialog, AppStream, `debian/control`), screenshots in the AppStream
file, a release with the .deb attached, and CI.
