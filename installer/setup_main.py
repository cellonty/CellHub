"""Entry point for CellHubSetup-<version>.exe."""
from __future__ import annotations

import sys
from pathlib import Path

if __package__:
    from .setup_core import (
        InstallError,
        Log,
        default_install_dir,
        normalize_language,
        parse_args,
        perform_install,
        perform_uninstall,
        previous_desktop_shortcut,
        previous_install_dir,
        previous_language,
        system_language,
        payload_root,
    )
else:
    from setup_core import (  # type: ignore
        InstallError,
        Log,
        default_install_dir,
        normalize_language,
        parse_args,
        perform_install,
        perform_uninstall,
        previous_desktop_shortcut,
        previous_install_dir,
        previous_language,
        system_language,
        payload_root,
    )


def resolve_target(opts: dict) -> Path:
    if opts.get("dir"):
        return Path(str(opts["dir"]))
    if opts.get("uninstall"):
        return previous_install_dir() or default_install_dir()
    return previous_install_dir() or default_install_dir()


def resolve_language(opts: dict) -> str:
    return (
        normalize_language(opts.get("lang"))
        or previous_language()
        or system_language()
    )


def run_silent(opts: dict, log: Log) -> int:
    language = resolve_language(opts)
    target = resolve_target(opts)
    if opts.get("uninstall"):
        try:
            perform_uninstall(target, log, silent=True)
            return 0
        except Exception as exc:
            log.write(f"silent uninstall failed: {exc}")
            return 1
    desktop = previous_desktop_shortcut() if opts.get("desktop") is None else bool(opts["desktop"])
    try:
        perform_install(
            payload_root(),
            target,
            desktop,
            language,
            log,
            uninstaller_source=Path(sys.executable) if getattr(sys, "frozen", False) else None,
        )
        return 0
    except InstallError as exc:
        log.write(f"silent install failed code={exc.code} detail={exc.detail}")
        return 1
    except Exception as exc:
        log.write(f"silent install crashed: {exc}")
        return 1


def run_gui(opts: dict, log: Log) -> int:
    from PySide6.QtGui import QFont, QIcon
    from PySide6.QtWidgets import QApplication, QMessageBox

    try:
        from .setup_core import resources_root
        from .setup_ui import InstallerWindow, UninstallDialog, build_qss, tr
    except ImportError:
        from setup_core import resources_root  # type: ignore
        from setup_ui import InstallerWindow, UninstallDialog, build_qss, tr  # type: ignore

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(build_qss())
    icon = QIcon(str(resources_root() / "assets" / "logo_badge.png"))
    if not icon.isNull():
        app.setWindowIcon(icon)
    language = resolve_language(opts)
    target = resolve_target(opts)

    if opts.get("uninstall"):
        dialog = UninstallDialog(language)
        if dialog.exec() != 1:
            return 0
        try:
            perform_uninstall(target, log, silent=False)
        except Exception as exc:
            QMessageBox.critical(dialog, tr(language, "error_title"), str(exc))
            return 1
        QMessageBox.information(dialog, tr(language, "uninstall_title"), tr(language, "uninstall_done"))
        return 0

    window = InstallerWindow(language=language, opts=opts, log=log)
    window.show()
    return app.exec()


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    opts = parse_args(argv)
    log = Log(opts.get("log"))
    log.write(f"installer started args={argv[1:]} language={resolve_language(opts)}")
    if opts.get("silent"):
        return run_silent(opts, log)
    return run_gui(opts, log)


if __name__ == "__main__":
    raise SystemExit(main())
