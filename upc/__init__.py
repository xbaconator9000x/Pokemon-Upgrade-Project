"""Pokemon Upgrade Project: map Gen 3 Pokemon games and port them between engines."""

__version__ = "0.1.0"


def _install_fallbacks() -> None:
    from . import literals
    literals.install()


_install_fallbacks()
