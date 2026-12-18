"""Lets you run the tool as `python -m unplug_test`, even if the command isn't on PATH."""

from unplug_test.cli import main

raise SystemExit(main())
