# Clean Hub #

![screenshot](data/screenshot.png)

Clean Hub makes it easy to free up disk space and remove private data
from your Ubuntu system. It shows you what it found and how much space it
takes, and only removes what you tick.

- Browser and app caches: Firefox, Chrome, Chromium, Edge, Opera, Brave,
  Vivaldi, Thunderbird and Google Earth, including the Snap versions
- Thumbnail cache and the Trash
- APT package cache
- Unneeded packages
- Old kernels (the running kernel and one older fallback are always kept)
- Config files left behind by removed packages
- Old snap revisions
- Unused Flatpak runtimes
- Archived system logs and old crash reports
- Developer caches: pip, npm, Yarn, and untagged Docker images and build cache

A bar at the top shows how full your disk is and how much of it can be freed.

Version 2 is a port to GTK 4 and libadwaita for current GNOME and Ubuntu
24.04 or newer. See [docs/PORTING.md](docs/PORTING.md) for what changed.

### Credits ###
Clean Hub is developed by **phlthydelphya** and contributors. It is a fork of
**Ubuntu Cleaner** by **Gerard Puig**
([gerardpuig/ubuntu-cleaner](https://github.com/gerardpuig/ubuntu-cleaner)),
which was based on Ubuntu Tweak by Tualatrix Chou. It was called Ubuntu
Cleaner until version 2.1.0 and System Cleaner until 2.2.0. This fork keeps the original's GPL-3 license;
see [LICENSE](LICENSE).

### Installation ###
Download `clean-hub_2.2.0_all.deb` from the
[Releases page](https://github.com/phlthydelphya/system-cleaner/releases) and install it with apt, which also
pulls in the dependencies:
```
$ sudo apt install ./clean-hub_2.2.0_all.deb
```

### How it works ###
Your own caches are deleted directly by the app. Everything system-wide goes
through a small helper (`/usr/libexec/clean-hub-helper`) that D-Bus starts
as root when needed. It asks for your password with polkit, then checks each
request again before acting. For example, it will only remove packages that
are unneeded or old kernels, and it refuses if apt would take anything else
with them.

### Development ###
Dependencies on Ubuntu 24.04:
```
$ sudo apt install meson python3-gi python3-gi-cairo python3-apt gir1.2-gtk-4.0 gir1.2-adw-1 \
      gir1.2-flatpak-1.0 python3-pytest python3-dbusmock
```
Run the app straight from the source tree (cleaning system files needs the
installed helper, so only your own caches can be cleaned this way):
```
$ ./clean-hub
```
Or just see what would be cleaned:
```
$ python3 -m cleanhub.cli list
$ python3 -m cleanhub.cli scan -v
```
Build and run the tests (the window tests run when `xvfb-run` is installed):
```
$ meson setup build --prefix=/usr
$ meson test -C build
```
Build the .deb (needs `debhelper dh-python` plus the packages above, and
`xvfb xauth desktop-file-utils appstream` for the tests):
```
$ dpkg-buildpackage -us -uc -b
```
GitHub Actions runs the tests and builds the .deb for every push and pull
request. Pushing a `v*` tag publishes a release with the .deb attached. See
[docs/PPA.md](docs/PPA.md) for publishing to a Launchpad PPA.
