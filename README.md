# Ubuntu Cleaner #

![screenshot](data/screenshot.png)

Ubuntu Cleaner makes it easy to free up disk space and remove private data
from your Ubuntu system. It shows you what it found and how much space it
takes, and only removes what you tick.

- Browser and app caches: Firefox, Chrome, Chromium, Edge, Opera, Thunderbird
  and Google Earth, including the Snap versions
- Thumbnail cache
- APT package cache
- Unneeded packages
- Old kernels (the running kernel and one older fallback are always kept)
- Config files left behind by removed packages
- Old snap revisions
- Unused Flatpak runtimes
- Archived system logs

Version 2 is a port to GTK 4 and libadwaita for current GNOME and Ubuntu
24.04 or newer. See [docs/PORTING.md](docs/PORTING.md) for what changed.

### Credits ###
Ubuntu Cleaner was created by **Gerard Puig**
([gerardpuig/ubuntu-cleaner](https://github.com/gerardpuig/ubuntu-cleaner)),
based on Ubuntu Tweak by Tualatrix Chou. This fork keeps the original's
GPL-3 license; see [LICENSE](LICENSE).

### Installation ###
Download `ubuntu-cleaner_2.0.0_all.deb` and install it with apt, which also
pulls in the dependencies:
```
$ sudo apt install ./ubuntu-cleaner_2.0.0_all.deb
```

### How it works ###
Your own caches are deleted directly by the app. Everything system-wide goes
through a small helper (`/usr/libexec/ubuntu-cleaner-helper`) that D-Bus starts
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
$ ./ubuntu-cleaner
```
Or just see what would be cleaned:
```
$ python3 -m ubuntucleaner.cli list
$ python3 -m ubuntucleaner.cli scan -v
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
