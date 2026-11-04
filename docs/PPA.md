# Publishing to a Launchpad PPA

A PPA lets people get updates through Software Updater instead of downloading
each .deb by hand. Launchpad builds the package from source on its own machines,
so you upload a source package, not the .deb.

## One-time set-up

1. Create an account at <https://launchpad.net> and sign the Ubuntu Code of Conduct
   (Launchpad links to it from your profile).
2. Make a GPG key and upload it to Launchpad:
   ```
   $ gpg --full-generate-key
   $ gpg --keyserver keyserver.ubuntu.com --send-keys YOUR_KEY_ID
   ```
   Then add the fingerprint under "OpenPGP keys" on your Launchpad profile and
   confirm the email Launchpad sends you.
3. On your Launchpad profile, choose "Create a new PPA" and name it `system-cleaner`.
4. Install the upload tools:
   ```
   $ sudo apt install devscripts dput
   ```
5. Make sure the name and email in `debian/changelog` match your GPG key.

## Each release

1. Add a changelog entry (this also bumps the version):
   ```
   $ dch -v 2.1.0 "Describe the changes"
   $ dch -r -D noble ""
   ```
2. Build a signed source package and upload it:
   ```
   $ dpkg-buildpackage -S -sa
   $ dput ppa:YOUR_LAUNCHPAD_NAME/system-cleaner ../system-cleaner_2.1.0_source.changes
   ```
3. Launchpad emails you when the build finishes, usually within an hour.

To publish the same version for another Ubuntu release (for example `plucky`),
use the "Copy packages" page of the PPA rather than uploading again.

## How people install it

```
$ sudo add-apt-repository ppa:YOUR_LAUNCHPAD_NAME/system-cleaner
$ sudo apt install system-cleaner
```

Tag the same version on GitHub (`git tag v2.1.0 && git push --tags`) and the
CI workflow attaches the .deb to a GitHub release as well.
