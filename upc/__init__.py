"""Pokemon Upgrade Project: map Gen 3 Pokemon games and port them between engines."""

__version__ = "0.1.0"


def _install_fallbacks() -> None:
    from . import literals
    literals.install()
    _same_order_everywhere()


def _same_order_everywhere() -> None:
    """Folders are read in the order the disk happens to have, and where the first of several matches counts the port would differ from one computer to the next.
    So every listing is sorted."""
    from pathlib import Path
    for name in ("glob", "rglob", "iterdir"):
        real = getattr(Path, name)
        if not hasattr(real, "sorted_by_upc"):
            def listing(self, *a, _real=real, **k):
                return iter(sorted(_real(self, *a, **k)))
            listing.sorted_by_upc = True
            setattr(Path, name, listing)


_install_fallbacks()
