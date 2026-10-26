# Ubuntu Cleaner #

![license](https://img.shields.io/github/license/gerardpuig/ubuntu-cleaner.svg)

![screenshot](data/screenshot.png)

### Introduction ###
Ubuntu Cleaner is a tool that makes it easy to clean your Ubuntu system. Ubuntu Cleaner can free up disk space and remove private information from your computer.

- Clear browser cache
- Clear APT cache
- Clear thumbnail cache
- Remove unneeded packages
- Remove old kernels
- Remove old installers

### Installation ###
Installation via PPA:
```
$ sudo apt install software-properties-common
$ sudo add-apt-repository ppa:gerardpuig/ppa
$ sudo apt update
$ sudo apt install ubuntu-cleaner
```
Installation via .DEB (for unsupported Ubuntu versions only):
```
$ wget https://launchpad.net/~gerardpuig/+archive/ubuntu/ppa/+files/ubuntu-cleaner_1.0.4-1_all.deb
$ sudo apt install ./ubuntu-cleaner_1.0.4-1_all.deb
$ rm ubuntu-cleaner_1.0.4-1_all.deb
```
### Development ###
This fork is being ported to GTK 4, libadwaita and a Meson build. The cleaning
core, root helper, new window and Debian packaging are in place.

Dependencies on Ubuntu 24.04:
```
$ sudo apt install meson python3-gi python3-apt gir1.2-gtk-4.0 gir1.2-adw-1 \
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
Build and run the tests:
```
$ meson setup build --prefix=/usr
$ meson test -C build
```
Build the .deb (needs `debhelper dh-python` plus the packages above, and
`xvfb xauth desktop-file-utils` for the tests):
```
$ dpkg-buildpackage -us -uc -b
$ sudo apt install ../ubuntu-cleaner_2.0.0_all.deb
```
See [docs/PORTING.md](docs/PORTING.md) for what changed from 1.x.

### Related websites ###
* Blog <a href="http://ubuntu-cleaner.blogspot.com">http://ubuntu-cleaner.blogspot.com</a>.
* Launchpad <a href="https://launchpad.net/~gerardpuig/+archive/ubuntu/ppa">https://launchpad.net/~gerardpuig/+archive/ubuntu/ppa</a>.
