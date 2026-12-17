/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

const ENTER_FULLSCREEN_ICON =
  '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" ' +
  'stroke-width="2" stroke-linecap="round"><path d="M4 9V4h5"/><path d="M20 9V4h-5"/>' +
  '<path d="M4 15v5h5"/><path d="M20 15v5h-5"/></svg>';
const EXIT_FULLSCREEN_ICON =
  '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" ' +
  'stroke-width="2" stroke-linecap="round"><path d="M9 4v5H4"/><path d="M15 4v5h5"/>' +
  '<path d="M9 20v-5H4"/><path d="M15 20v-5h5"/></svg>';

// The controls of a Map: the SDK's own zoom, scale bar, settings and zoom-rectangle controls (shown or hidden from
// Python), the fullscreen button, and the ipywidgets that `add_control(WidgetControl(...))` embeds in the map. A plain
// script, put in front of here_map.mjs by _assets.py. `ui` is the view's own H.ui.UI, shared with the info bubbles.
function setupControls({ H, ui, model, logic, container, defaultLayers }) {
  // zoom_control/scale_bar/map_settings_control/zoom_rectangle: thin Python-side
  // show/hide switches for the SDK's own standard H.ui controls, not full reconciler
  // state objects -- H.ui.UI already builds/positions/styles these, there's nothing
  // to reimplement, just whether each is attached. `defaultLayers` (createDefault
  // above) already auto-adds "zoom"/"scalebar"/"mapsettings" with its own hardcoded
  // alignment -- reuse those exact instances via ui.getControl(name) instead of
  // building fresh ones, so toggling one off and back on preserves createDefault's
  // own styling. "zoomrectangle" (drag-a-box-to-zoom) is never auto-added by either
  // path, legacy's own ZoomRectangle control was opt-in too (unlike zoom/scalebar,
  // which legacy always showed), so it's built once here and defaults to hidden.
  const zoomControlObj = defaultLayers ? ui.getControl("zoom") : new H.ui.ZoomControl();
  const scaleBarObj = defaultLayers ? ui.getControl("scalebar") : new H.ui.ScaleBar();
  // mapsettings (the layer switcher/basemap-style selector) needs defaultLayers to
  // build its entries from -- H.ui.UI.createDefault's own private
  // getMapSettingsOptions_ does that, no equivalent exists for a bare H.ui.UI, so
  // there's nothing to construct in that case; map_settings_control stays a no-op.
  const mapSettingsControlObj = defaultLayers ? ui.getControl("mapsettings") : null;
  const zoomRectangleObj = new H.ui.ZoomRectangle();
  // The SDK's own distance measurement (legacy's DistanceMeasurementControl wrapped the same class): a button that,
  // once pressed, puts a point at every click on the map and shows the length of each leg and the total. Opt-in, like
  // the zoom rectangle, and built once so that hiding it and showing it again keeps the same control.
  const distanceMeasurementObj = new H.ui.DistanceMeasurement();

  const applyStandardControlVisibility = (name, control, visible) => {
    if (!control) {
      if (visible) {
        console.warn(`Map: "${name}" control unavailable without an api_key/HERE basemap`);
      }
      return;
    }
    if (visible) {
      if (!ui.getControl(name)) ui.addControl(name, control);
    } else if (ui.getControl(name)) {
      ui.removeControl(name);
    }
  };

  const syncStandardControls = () => {
    applyStandardControlVisibility("zoom", zoomControlObj, model.get("zoom_control"));
    applyStandardControlVisibility("scalebar", scaleBarObj, model.get("scale_bar"));
    applyStandardControlVisibility("mapsettings", mapSettingsControlObj, model.get("map_settings_control"));
    applyStandardControlVisibility("zoomrectangle", zoomRectangleObj, model.get("zoom_rectangle"));
    applyStandardControlVisibility(
      "distancemeasurement",
      distanceMeasurementObj,
      model.get("distance_measurement_control"),
    );
    // Shown unless fullscreen_control is false (a model without the trait keeps the button).
    applyStandardControlVisibility("fullscreen", fullscreenControl, model.get("fullscreen_control") !== false);
  };
  const onStandardControlsChange = () => syncStandardControls();

  // Fullscreen is a pure DOM/browser concern with no Python-observable state, and
  // requestFullscreen() only works from within a real user gesture (a click), so it
  // can't be triggered from Python via `send` -- hence a frontend-only control rather
  // than a Map method. The existing ResizeObserver on `container` already calls
  // map.getViewPort().resize() when fullscreen changes its size, so that's not
  // duplicated here. It's a real H.ui.Control (like the legacy FullscreenControl),
  // not a plain absolutely-positioned button, so it gets corner placement and
  // collision-avoidance with the zoom/layer-switcher controls from H.ui.UI for free.
  class FullscreenControl extends H.ui.Control {
    renderInternal(el, doc) {
      this.button = doc.createElement("button");
      this.button.type = "button";
      this.button.className = "here-map-fullscreen-btn";
      this.button.addEventListener("click", () => {
        if (document.fullscreenElement === container) {
          document.exitFullscreen();
        } else {
          container.requestFullscreen();
        }
      });
      this.updateIcon();
      el.appendChild(this.button);
      super.renderInternal(el, doc);
    }

    updateIcon() {
      const active = document.fullscreenElement === container;
      this.button.innerHTML = active ? EXIT_FULLSCREEN_ICON : ENTER_FULLSCREEN_ICON;
      this.button.title = active ? "Exit fullscreen" : "View fullscreen";
    }
  }

  const fullscreenAlignmentFor = (position) => {
    const key = logic.resolveFullscreenAlignment(position);
    if (!key) {
      console.warn(`Map: unknown fullscreen_position "${position}", falling back to top-right`);
      return H.ui.LayoutAlignment["TOP_RIGHT"];
    }
    return H.ui.LayoutAlignment[key];
  };

  const fullscreenControl = new FullscreenControl();
  fullscreenControl.setAlignment(fullscreenAlignmentFor(model.get("fullscreen_position")));
  ui.addControl("fullscreen", fullscreenControl);

  const onDocumentFullscreenChange = () => fullscreenControl.updateIcon();
  document.addEventListener("fullscreenchange", onDocumentFullscreenChange);

  const onFullscreenPositionChange = () => {
    fullscreenControl.setAlignment(fullscreenAlignmentFor(model.get("fullscreen_position")));
  };

  // Map.add_control(WidgetControl(widget=...)) -- embeds an arbitrary ipywidget inside
  // the map's own UI chrome. A real H.ui.Control (like FullscreenControl above), so it
  // gets corner placement/collision-avoidance with the other controls for free; unlike
  // FullscreenControl, its content is a *child widget's own view*, not a plain DOM
  // element built here. Mirrors legacy's WidgetControl.js (renderInternal builds an
  // "H_ctl H_el H_grp" chrome div unless transparentBg, setContent appends into it or
  // directly into the control's own element) almost exactly -- minus the
  // @jupyter-widgets/base/Lumino attach dance legacy needed to move a child view's DOM
  // into a foreign parent; a plain appendChild after model.widget_manager.create_view
  // resolves is enough for the ordinary (non-Lumino-internals) widgets this targets.
  class EmbeddedWidgetControl extends H.ui.Control {
    constructor(transparentBg) {
      super();
      this.transparentBg = transparentBg;
    }

    renderInternal(el, doc) {
      this.em = el;
      if (!this.transparentBg) {
        this.div = doc.createElement("div");
        this.div.className = "H_ctl H_el H_grp";
      }
      super.renderInternal(el, doc);
    }

    setContent(contentEl) {
      if (this.transparentBg) {
        this.em.appendChild(contentEl);
      } else {
        this.div.appendChild(contentEl);
        this.em.appendChild(this.div);
      }
    }
  }

  const controlAlignmentFor = (alignment) => {
    if (H.ui.LayoutAlignment[alignment] === undefined) {
      console.warn(`Map: unknown control alignment "${alignment}", falling back to RIGHT_BOTTOM`);
      return H.ui.LayoutAlignment.RIGHT_BOTTOM;
    }
    return H.ui.LayoutAlignment[alignment];
  };

  // Full "remove all, rebuild all" per change, like Layer/GeoJSON (not the incremental
  // add-one/remove-one path Marker/Polyline/Polygon/Rectangle/Circle have) -- controls
  // are a handful of UI elements added rarely, not bulk data, so there's no O(n^2) risk
  // to mitigate. `model.widget_manager` (present on every anywidget model) is the
  // standard @jupyter-widgets/base manager -- get_model resolves a bare model id (see
  // logic.parseWidgetRef) to the child's live model, create_view builds its real
  // ipywidgets view, and its .el is what setContent hands to the H.ui.Control above.
  let controlEntries = [];

  const syncControls = () => {
    controlEntries.forEach((entry) => ui.removeControl(entry.name));
    controlEntries = [];
    const controlsData = model.get("_controls_data") || [];
    if (controlsData.length && !model.widget_manager) {
      console.warn("Map: controls need a live kernel/widget manager; skipping here.");
      return;
    }
    for (const cd of controlsData) {
      const modelId = logic.parseWidgetRef(cd.widget);
      if (!modelId) continue;
      const name = `control-${cd.id}`;
      const control = new EmbeddedWidgetControl(!!cd.transparent_bg);
      control.setAlignment(controlAlignmentFor(cd.alignment));
      ui.addControl(name, control);
      controlEntries.push({ name });
      model.widget_manager
        .get_model(modelId)
        .then((childModel) => model.widget_manager.create_view(childModel))
        .then((view) => control.setContent(view.el))
        .catch((error) => console.warn(`Map: failed to render control widget: ${error}`));
    }
  };

  return {
    syncStandardControls,
    syncControls,
    updateFullscreenPosition: onFullscreenPositionChange,
    dispose: () => {
      controlEntries.forEach((entry) => ui.removeControl(entry.name));
      document.removeEventListener("fullscreenchange", onDocumentFullscreenChange);
      if (ui.getControl("fullscreen")) ui.removeControl("fullscreen");
    },
  };
}
