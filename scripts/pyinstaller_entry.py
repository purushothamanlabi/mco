"""PyInstaller bootstrap that preserves the mco package import context."""

from mco.cli import main


raise SystemExit(main())
