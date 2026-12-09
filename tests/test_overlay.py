# Copyright (C) 2019-2024 HERE Europe B.V.
# SPDX-License-Identifier: MIT

"""Tests for Bbox and Overlay classes."""

from here_map_widget import Bbox, Map, Overlay


class TestBbox:
    """Tests for the Bbox class."""

    def test_bbox_creation(self):
        """Test basic Bbox creation."""
        bbox = Bbox(top=70.0, left=-24.0, bottom=29.5, right=44.0)
        assert bbox.top == 70.0
        assert bbox.left == -24.0
        assert bbox.bottom == 29.5
        assert bbox.right == 44.0

    def test_bbox_float_conversion(self):
        """Test that Bbox converts inputs to floats."""
        bbox = Bbox(top=70, left=-24, bottom=29, right=44)
        assert isinstance(bbox.top, float)
        assert isinstance(bbox.left, float)
        assert isinstance(bbox.bottom, float)
        assert isinstance(bbox.right, float)

    def test_bbox_to_dict(self):
        """Test Bbox.to_dict() method."""
        bbox = Bbox(top=70.5, left=-24.5, bottom=29.5, right=44.5)
        d = bbox.to_dict()

        assert isinstance(d, dict)
        assert d["top"] == 70.5
        assert d["left"] == -24.5
        assert d["bottom"] == 29.5
        assert d["right"] == 44.5

    def test_bbox_repr(self):
        """Test Bbox string representation."""
        bbox = Bbox(top=70.0, left=-24.0, bottom=29.5, right=44.0)
        repr_str = repr(bbox)

        assert "Bbox" in repr_str
        assert "70.0" in repr_str
        assert "-24.0" in repr_str

    def test_bbox_with_negative_coordinates(self):
        """Test Bbox with negative coordinates."""
        bbox = Bbox(top=-30.0, left=-180.0, bottom=-60.0, right=-90.0)
        assert bbox.top == -30.0
        assert bbox.left == -180.0
        assert bbox.bottom == -60.0
        assert bbox.right == -90.0

    def test_bbox_with_large_coordinates(self):
        """Test Bbox with large coordinate values."""
        bbox = Bbox(top=85.0511287798, left=-180.0, bottom=-85.0511287798, right=180.0)
        assert bbox.top == 85.0511287798
        assert bbox.right == 180.0


class TestOverlay:
    """Tests for the Overlay class."""

    def test_overlay_creation_minimal(self):
        """Test basic Overlay creation with minimal params."""
        o = Overlay()
        assert o.bounding_box is None
        assert o.bitmap == ""
        assert o.volatility is False

    def test_overlay_creation_full(self):
        """Test Overlay creation with all parameters."""
        bbox = Bbox(top=70.0, left=-24.0, bottom=29.5, right=44.0)
        bitmap_url = "https://example.com/image.png"

        o = Overlay(bounding_box=bbox, bitmap=bitmap_url, volatility=True)

        assert o.bounding_box is bbox
        assert o.bitmap == bitmap_url
        assert o.volatility is True

    def test_overlay_set_bitmap(self):
        """Test set_bitmap method for animation."""
        o = Overlay(bitmap="https://example.com/image1.png")
        assert o.bitmap == "https://example.com/image1.png"

        o.set_bitmap("https://example.com/image2.png")
        assert o.bitmap == "https://example.com/image2.png"

    def test_overlay_bounding_box_trait(self):
        """Test that bounding_box trait accepts Bbox instances."""
        bbox1 = Bbox(top=70.0, left=-24.0, bottom=29.5, right=44.0)
        bbox2 = Bbox(top=80.0, left=-30.0, bottom=20.0, right=50.0)

        o = Overlay(bounding_box=bbox1)
        assert o.bounding_box is bbox1

        # Update bounding box
        o.bounding_box = bbox2
        assert o.bounding_box is bbox2

    def test_overlay_volatility_trait(self):
        """Test volatility trait behavior."""
        o = Overlay()
        assert o.volatility is False

        o.volatility = True
        assert o.volatility is True

        o.volatility = False
        assert o.volatility is False

    def test_overlay_bitmap_animation_sequence(self):
        """Test simulating image animation with set_bitmap."""
        o = Overlay()

        urls = [f"https://example.com/frame{i}.png" for i in range(3)]
        for url in urls:
            o.set_bitmap(url)
            assert o.bitmap == url


class TestOverlayMapIntegration:
    """Tests for Overlay integration with Map."""

    def test_map_add_overlay(self):
        """Test adding an Overlay to a map."""
        m = Map()
        bbox = Bbox(top=70.0, left=-24.0, bottom=29.5, right=44.0)
        o = Overlay(bounding_box=bbox, bitmap="https://example.com/image.png")

        result = m.add_layer(o)

        # Overlay should be registered with the map
        assert result is o
        assert o._map is m
        assert o in m._overlays

    def test_map_add_overlay_multiple(self):
        """Test adding multiple overlays to a map."""
        m = Map()

        bbox1 = Bbox(top=70.0, left=-24.0, bottom=29.5, right=44.0)
        o1 = Overlay(bounding_box=bbox1, bitmap="https://example.com/image1.png")

        bbox2 = Bbox(top=50.0, left=0.0, bottom=30.0, right=20.0)
        o2 = Overlay(bounding_box=bbox2, bitmap="https://example.com/image2.png")

        m.add_layer(o1)
        m.add_layer(o2)

        assert len(m._overlays) == 2
        assert o1 in m._overlays
        assert o2 in m._overlays

    def test_map_sync_overlays(self):
        """Test overlays are serialized to the frontend model state."""
        m = Map()
        bbox = Bbox(top=70.0, left=-24.0, bottom=29.5, right=44.0)
        overlay = Overlay(
            bounding_box=bbox,
            bitmap="https://example.com/image.png",
            volatility=True,
            opacity=0.4,
            visibility=False,
        )

        m.add_layer(overlay)

        assert m._overlays_data == [
            {
                "id": id(overlay),
                "bounding_box": bbox.to_dict(),
                "bitmap": "https://example.com/image.png",
                "min": float("inf"),
                "max": float("inf"),
                "opacity": 0.4,
                "visibility": False,
                "volatility": True,
            }
        ]

    def test_map_add_overlay_with_animation(self):
        """Test animating an overlay after adding to map."""
        m = Map()
        bbox = Bbox(top=70.0, left=-24.0, bottom=29.5, right=44.0)
        o = Overlay(bounding_box=bbox, bitmap="https://example.com/image1.png")

        m.add_layer(o)

        # Animate by changing bitmap
        o.set_bitmap("https://example.com/image2.png")
        assert o.bitmap == "https://example.com/image2.png"
        assert o in m._overlays

    def test_overlay_map_reference(self):
        """Test that overlay stores reference to map."""
        m = Map()
        o = Overlay(bitmap="https://example.com/image.png")

        assert o._map is None

        m.add_layer(o)

        assert o._map is m

    def test_overlay_update_bounding_box_on_map(self):
        """Test updating overlay's bounding box after it's on the map."""
        m = Map()
        bbox1 = Bbox(top=70.0, left=-24.0, bottom=29.5, right=44.0)
        o = Overlay(bounding_box=bbox1)

        m.add_layer(o)

        # Update bounding box
        bbox2 = Bbox(top=80.0, left=-30.0, bottom=20.0, right=50.0)
        o.bounding_box = bbox2

        assert o.bounding_box is bbox2
        assert o in m._overlays

    def test_overlay_add_via_map_add(self):
        """Test adding Overlay via Map.add() method (layer mode)."""
        m = Map()
        bbox = Bbox(top=70.0, left=-24.0, bottom=29.5, right=44.0)
        o = Overlay(bounding_box=bbox, bitmap="https://example.com/image.png")

        result = m.add_layer(o)

        assert result is o
        assert o in m._overlays


class TestOverlayWithBbox:
    """Integration tests for Overlay and Bbox together."""

    def test_overlay_with_complex_bbox(self):
        """Test Overlay with complex bbox coordinates."""
        # Europe bounding box
        bbox = Bbox(
            top=85.0511287798,  # Max latitude
            left=-10.0,  # West boundary
            bottom=34.4,  # South boundary
            right=40.0,  # East boundary
        )

        o = Overlay(bounding_box=bbox, bitmap="https://example.com/europe_map.png")

        assert o.bounding_box.top == 85.0511287798
        assert o.bounding_box.left == -10.0
        assert o.bounding_box.bottom == 34.4
        assert o.bounding_box.right == 40.0

    def test_overlay_bbox_to_dict_integration(self):
        """Test converting Overlay's Bbox to dict."""
        bbox = Bbox(top=70.0, left=-24.0, bottom=29.5, right=44.0)
        o = Overlay(bounding_box=bbox, bitmap="https://example.com/image.png")

        bbox_dict = o.bounding_box.to_dict()

        assert bbox_dict["top"] == 70.0
        assert bbox_dict["left"] == -24.0
        assert bbox_dict["bottom"] == 29.5
        assert bbox_dict["right"] == 44.0

    def test_multiple_overlays_different_regions(self):
        """Test multiple overlays covering different geographic regions."""
        m = Map()

        # North America
        na_bbox = Bbox(top=83.0, left=-170.0, bottom=15.0, right=-50.0)
        na_overlay = Overlay(bounding_box=na_bbox, bitmap="https://example.com/north_america.png")

        # Europe
        eu_bbox = Bbox(top=71.0, left=-10.0, bottom=35.0, right=40.0)
        eu_overlay = Overlay(bounding_box=eu_bbox, bitmap="https://example.com/europe.png")

        # Asia
        as_bbox = Bbox(top=77.0, left=27.0, bottom=-11.0, right=150.0)
        as_overlay = Overlay(bounding_box=as_bbox, bitmap="https://example.com/asia.png")

        m.add_layer(na_overlay)
        m.add_layer(eu_overlay)
        m.add_layer(as_overlay)

        assert len(m._overlays) == 3
        assert all(o._map is m for o in [na_overlay, eu_overlay, as_overlay])
