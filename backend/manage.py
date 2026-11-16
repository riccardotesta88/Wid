#!/usr/bin/env python
"""AntiTinder — Django management utility."""
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Impossibile importare Django. Assicurati che sia installato e "
            "che DJANGO_SETTINGS_MODULE sia configurato correttamente."
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
