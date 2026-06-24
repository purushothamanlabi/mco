"""PyInstaller bootstrap that preserves the mylang package import context."""

from mylang.cli import main


raise SystemExit(main())
