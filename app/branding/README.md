# Pokémon Upgrade Project launcher icon draft

The fully coloured cartridge, Poké Ball and gold upgrade arrow are the approved vector concept. The SVGs retain the original design and its transparent foreground.

Run `python app/tools/render_launcher_icons.py` using Inkscape and Pillow to regenerate the five Android legacy and round icon densities, adaptive foreground/background and web regular/maskable/favicons. The adaptive foreground is scaled uniformly to fit the native 66dp safe circle; the artwork is otherwise unchanged.

The build's existing recursive web-copy and version-file cache automatically include the icon assets. The separate Hard Mode app and monochrome Android notification icon are intentionally unchanged. No version, app identifier, engine logic or release changes.
