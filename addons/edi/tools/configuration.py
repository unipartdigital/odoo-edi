"""Configuration file helpers for EDI"""

import configparser
import functools
from odoo.tools import config


@functools.cache
def load_misc(rcfile):
    """Load the sections of the configuration file other than ``options``

    Odoo 20 only reads the ``options`` section, so read the others (e.g.
    ``edi``) here, once per file and with the same conversion of boolean
    values as Odoo 14.
    """
    parser = configparser.RawConfigParser()
    parser.read([rcfile])
    misc = {}
    for section in parser.sections():
        if section == "options":
            continue
        misc[section] = {}
        for name, value in parser.items(section):
            if value.lower() in ("true", "t", "1"):
                value = True
            elif value.lower() in ("false", "f", "0"):
                value = False
            misc[section][name] = value
    return misc


def get_misc(section, key, default=None):
    """Get an option from a section of the configuration file other than ``options``"""
    return load_misc(config["config"]).get(section, {}).get(key, default)
