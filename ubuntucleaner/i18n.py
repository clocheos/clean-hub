import gettext

GETTEXT_DOMAIN = 'ubuntu-cleaner'

_translation = gettext.translation(GETTEXT_DOMAIN, fallback=True)
_ = _translation.gettext
ngettext = _translation.ngettext
