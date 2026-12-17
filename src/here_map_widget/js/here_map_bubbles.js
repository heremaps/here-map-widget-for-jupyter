/******************************************************************************
 *
 * Copyright (c) 2026 HERE Europe B.V.
 *
 * SPDX-License-Identifier: MIT
 * License-Filename: LICENSE
 *
 *****************************************************************************/

// The standalone information bubbles of a Map: the `_bubbles_data` trait, from Map.add_bubble, as H.ui.InfoBubble
// objects on the view's own H.ui.UI. A plain script, put in front of here_map.mjs by _assets.py. Unlike the bubble of a
// marker, which closes the previous one, any number of them stay open. Closing one with its close button tells Python,
// which then takes it out of the trait.
function setupBubbles({ H, ui, model }) {
  const shown = new Map(); // id -> H.ui.InfoBubble

  const take = (id) => {
    const bubble = shown.get(id);
    shown.delete(id); // first, so the statechange that removeBubble may fire is ignored
    ui.removeBubble(bubble);
  };

  const whenClosed = (id, bubble) => () => {
    if (shown.get(id) !== bubble || bubble.getState() !== H.ui.InfoBubble.State.CLOSED) return;
    take(id);
    model.send({ type: "bubble_closed", id });
  };

  const show = (bd) => {
    const bubble = new H.ui.InfoBubble({ lat: bd.lat, lng: bd.lng }, { content: bd.content });
    bubble.addEventListener("statechange", whenClosed(bd.id, bubble));
    shown.set(bd.id, bubble);
    ui.addBubble(bubble);
  };

  const sync = () => {
    const items = model.get("_bubbles_data") || [];
    const wanted = new Set(items.map((bd) => bd.id));
    for (const id of [...shown.keys()]) {
      if (!wanted.has(id)) take(id);
    }
    for (const bd of items) {
      const bubble = shown.get(bd.id);
      if (!bubble) {
        show(bd);
      } else {
        bubble.setPosition({ lat: bd.lat, lng: bd.lng });
        bubble.setContent(bd.content);
      }
    }
  };

  return {
    sync,
    dispose: () => {
      for (const id of [...shown.keys()]) take(id);
    },
  };
}
