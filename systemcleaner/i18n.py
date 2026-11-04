import gettext

GETTEXT_DOMAIN = 'system-cleaner'

_translation = gettext.translation(GETTEXT_DOMAIN, fallback=True)
_ = _translation.gettext
ngettext = _translation.ngettext
