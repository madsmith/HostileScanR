"""About action."""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QWidget

from hostile_scanner import __version__


def show_about(parent: QWidget | None = None) -> None:
    """Show a modal About box with the application version."""
    QMessageBox.about(
        parent,
        "About HostileScanR",
        f"<h3>HostileScanR</h3>"
        f"<p>Version {__version__}</p>"
        f"<p>Star Citizen active scanner &mdash; GUI companion.</p>",
    )
