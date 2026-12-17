CHANGELOG
=========


here-map-widget-for-jupyter 3.0.3 (unreleased)
----------------------------------------------

- The README on the PyPI page shows the coverage badges of the Python and the JavaScript code, and the PyPI badges
  on the first line.
- The migration notebooks whose 1.x code works in 3.0.0 are in ``examples/migration/``; the ``missing_features``
  folder is gone, and the migration guide lists what 1.x had and 3.0.0 does not.

here-map-widget-for-jupyter 3.0.2 (2026-12-17)
----------------------------------------------

- The links of the README to the example notebooks work on the PyPI page.

here-map-widget-for-jupyter 3.0.1 (2026-12-17)
----------------------------------------------

- The package metadata declares the MIT license, and its description names marimo.
- The README picture is shown on the PyPI page.

here-map-widget-for-jupyter 3.0.0 (2026-12-17)
----------------------------------------------

- Rewritten on `anywidget <https://anywidget.dev/>`_ and version 3.2 of the HERE Maps API for JavaScript, loaded
  from HERE's CDN. Earlier versions bundled version 3.1.
- Runs in JupyterLab, JupyterLite (Pyodide and xeus-python kernels) and marimo, on Python 3.11 to 3.15.
- The API key, and the OAuth credentials of the HERE platform, are read from a ``credentials.properties`` file or
  from environment variables.
- Some 1.x classes and controls are removed or replaced.

The "What's new in 3.0.0" page of the documentation lists the new features, and "Migration guide: 1.x to
3.0.0" the changes to existing code.

here-map-widget-for-jupyter 1.1.3 (2021-10-25)
----------------------------------------------

- Added ``Map.save`` to write a map to an HTML file.
- Added support for Google Colab, which needs its custom widget manager.
- Fixed the ``hover_style`` of GeoJSON layers on features that cannot be styled.


here-map-widget-for-jupyter 1.1.2 (2021-08-19)
----------------------------------------------

- Added support for external basemaps using `xyzservices <https://github.com/geopandas/xyzservices>`_.
- Removed support for python3.6 due to `xyzservices <https://github.com/geopandas/xyzservices>`_.

here-map-widget-for-jupyter 1.1.1 (2021-06-16)
----------------------------------------------

- Added bounds trait to map object
- Added point_style for GeoJSON layer
- Fixed JS bundle load issue for unpkg.com

here-map-widget-for-jupyter 1.1.0 (2021-06-09)
----------------------------------------------

- Added transparent_bg parameter in WidgetControl
- Added dedicated LayersControl to toggle layers on the map.
- Fix layout issue of ipywidgets
- Fix basemap trait for Map object
- Fix MapSettingsControl dynamic update

here-map-widget-for-jupyter 1.0.1 (2021-03-31)
----------------------------------------------

- Add ``ImageTileProvider`` to support XYZ and WMTS Tile layer.
- Add support for ``+=`` and ``-=`` operators to add and remove Layers, Controls, and Objects.


here-map-widget-for-jupyter 1.0.0 (2021-02-26)
----------------------------------------------

- Add support for JupyterLab 3
- Add support for custom XYZ URL for XYZ space layer.


here-map-widget-for-jupyter 0.1.1 (2021-02-08)
----------------------------------------------

- Added binder setup for the example notebooks.
- Fixed readthedocs build.
- Updated README.

here-map-widget-for-jupyter 0.1.0 (2021-02-04)
----------------------------------------------

- Initial release

