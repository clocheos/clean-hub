"""A small command line front end, mainly for trying the plugins out.

    python3 -m systemcleaner.cli list
    python3 -m systemcleaner.cli scan [PLUGIN_ID ...]

It only scans; cleaning is done from the app.
"""

import argparse
import sys

from systemcleaner import __version__
from systemcleaner.core.files import format_size
from systemcleaner.plugins import CATEGORIES, get_plugin, get_plugins


def cmd_list(args):
    plugins = get_plugins(available_only=not args.all)
    for category, label in CATEGORIES:
        in_category = [p for p in plugins if p.category == category]
        if in_category:
            print(label)
            for plugin in in_category:
                print('  %-20s %s%s' % (plugin.id, plugin.title, '  [admin]' if plugin.needs_root else ''))
    return 0


def cmd_scan(args):
    if args.plugins:
        try:
            plugins = [get_plugin(plugin_id) for plugin_id in args.plugins]
        except KeyError as e:
            print('Unknown plugin: %s' % e.args[0], file=sys.stderr)
            return 2
    else:
        plugins = get_plugins()

    grand_total = 0
    for plugin in plugins:
        try:
            items = plugin.scan()
        except Exception as e:
            print('%s: scan failed: %s' % (plugin.title, e))
            continue
        total = sum(item.size for item in items)
        grand_total += total
        print('%s: %d items, %s' % (plugin.title, len(items), format_size(total)))
        if args.verbose:
            for item in items:
                print('    %-50s %s' % (item.name, item.get_size_display()))
    print('Total: %s' % format_size(grand_total))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog='system-cleaner-cli')
    parser.add_argument('--version', action='version', version=__version__)
    sub = parser.add_subparsers(dest='command', required=True)

    p = sub.add_parser('list', help='show the plugins that apply to this system')
    p.add_argument('--all', action='store_true', help='include plugins that do not apply')
    p.set_defaults(func=cmd_list)

    p = sub.add_parser('scan', help='show what would be cleaned')
    p.add_argument('plugins', nargs='*', metavar='PLUGIN_ID')
    p.add_argument('-v', '--verbose', action='store_true', help='list every item')
    p.set_defaults(func=cmd_scan)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
