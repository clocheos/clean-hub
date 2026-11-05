import gettext

GETTEXT_DOMAIN = 'clean-hub'

_translation = gettext.translation(GETTEXT_DOMAIN, fallback=True)
_ = _translation.gettext
ngettext = _translation.ngettext
