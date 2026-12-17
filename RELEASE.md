# Release Instructions
This document describes the release process of here-map-widget-for-jupyter, and is mostly intended for package maintainers.

## Preparation

The following are mandatory pre-release steps to bring the repository into a proper shape:

- Update the version in [src/here_map_widget/__about__.py](src/here_map_widget/__about__.py) as desired.
- Make sure all tests listed in `CONTRIBUTING.md` pass successfully.
- Make sure badges appear as expected in the [README.md on GitHub](https://github.com/heremaps/here-map-widget-for-jupyter/blob/master/README.md).

## Packaging
- Run `pip install build && python -m build`.
- Make sure sdist and wheel packages are created in [dist](dist/).
- Make sure the wheel package works by `pip install /path/to/dist/directory/here_map_widget_for_jupyter-version-py2.py3-none-any.whl`.
- Create a Merge Request in the GitHub.

## Release on PyPI

- Create a new release in the GitHub UI by clicking on [Draft a new release](https://github.com/heremaps/here-map-widget-for-jupyter/releases/new) button, then update the tag version and release description.
- Click on the `Publish release` button to release the [package on PyPI](https://pypi.org/project/here-map-widget-for-jupyter/). The workflow checks that the release tag is the package version (`3.0.0` or `v3.0.0`), builds with `python -m build`, runs `twine check` and uploads with the `PYPI_TOKEN` secret.
- Once released verify that `pip install here-map-widget-for-jupyter` does indeed install the latest release.

## NPM

From 3.0 on, the JavaScript of the widget ships inside the Python wheel (anywidget), so there is no NPM package to
publish. `@here/map-widget-for-jupyter` stays at 1.1.3, for the 1.x JupyterLab extension. The GitHub release
workflow publishes to PyPI only.
