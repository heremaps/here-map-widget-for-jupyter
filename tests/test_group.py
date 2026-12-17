# Copyright (C) 2019-2024 HERE Europe B.V.
# SPDX-License-Identifier: MIT

"""Tests for Group class and grouping functionality."""

import pytest

from here_map_widget import Circle, Group, Map, Marker, Polygon, Polyline, Rectangle


class TestGroup:
    """Tests for the Group class."""

    def test_group_creation(self):
        """Test basic Group creation."""
        g = Group()
        assert g.volatility is False
        assert len(g.objects()) == 0

    def test_group_creation_with_volatility(self):
        """Test Group creation with volatility flag."""
        g = Group(volatility=True)
        assert g.volatility is True

    def test_add_single_object(self):
        """Test adding a single object to a group."""
        g = Group()
        m = Marker(lat=10, lng=20)
        g.add_object(m)
        assert len(g.objects()) == 1
        assert g.objects()[0] is m

    def test_add_multiple_objects(self):
        """Test adding multiple objects via add_objects."""
        g = Group()
        m1 = Marker(lat=10, lng=20)
        m2 = Marker(lat=30, lng=40)
        p = Polyline(points=[[0, 0], [1, 1]])

        g.add_object([m1, m2, p])

        assert len(g.objects()) == 3
        assert m1 in g.objects()
        assert m2 in g.objects()
        assert p in g.objects()

    def test_add_object_invalid_type(self):
        """Test that adding a non-MapObject raises TypeError."""
        g = Group()
        with pytest.raises(TypeError, match="add_object expects a MapObject"):
            g.add_object("not a map object")

    def test_remove_object(self):
        """Test removing an object from a group."""
        g = Group()
        m1 = Marker(lat=10, lng=20)
        m2 = Marker(lat=30, lng=40)

        g.add_object([m1, m2])
        assert len(g.objects()) == 2

        g.remove_object(m1)
        assert len(g.objects()) == 1
        assert m2 in g.objects()

    def test_remove_object_not_in_group(self):
        """Test that removing non-existent object raises ValueError."""
        g = Group()
        m = Marker(lat=10, lng=20)

        with pytest.raises(ValueError, match="Object not found in group"):
            g.remove_object(m)

    def test_remove_multiple_objects(self):
        """Test removing multiple objects from a group."""
        g = Group()
        m1 = Marker(lat=10, lng=20)
        m2 = Marker(lat=30, lng=40)
        m3 = Marker(lat=50, lng=60)

        g.add_object([m1, m2, m3])
        assert len(g.objects()) == 3

        g.remove_object([m1, m3])
        assert len(g.objects()) == 1
        assert m2 in g.objects()

    def test_mixed_object_types(self):
        """Test group with mixed MapObject types."""
        g = Group()
        marker = Marker(lat=10, lng=20)
        polyline = Polyline(points=[[0, 0], [1, 1], [2, 2]])
        polygon = Polygon(points=[[0, 0], [1, 0], [1, 1], [0, 1]])
        rectangle = Rectangle(bounds=([[0, 0], [1, 1]]))
        circle = Circle(center=[0.5, 0.5], radius=1000)

        g.add_object([marker, polyline, polygon, rectangle, circle])

        assert len(g.objects()) == 5
        assert all(obj in g.objects() for obj in [marker, polyline, polygon, rectangle, circle])

    def test_nested_groups(self):
        """Test groups containing other groups."""
        inner_group = Group()
        m1 = Marker(lat=10, lng=20)
        m2 = Marker(lat=30, lng=40)
        inner_group.add_object([m1, m2])

        outer_group = Group()
        m3 = Marker(lat=50, lng=60)
        outer_group.add_object([inner_group, m3])

        assert len(outer_group.objects()) == 2
        assert inner_group in outer_group.objects()
        assert m3 in outer_group.objects()

    def test_volatility_flag_behavior(self):
        """Test that volatility flag can be toggled."""
        g = Group()
        g.volatility = False
        assert g.volatility is False

        g.volatility = True
        assert g.volatility is True

    def test_objects_returns_copy(self):
        """Test that objects() returns a copy, not the internal list."""
        g = Group()
        m1 = Marker(lat=10, lng=20)
        g.add_object(m1)

        obj_list = g.objects()
        assert len(obj_list) == 1

        # Modifying returned list shouldn't affect group
        obj_list.append(Marker(lat=99, lng=99))
        assert len(g.objects()) == 1


class TestGroupMapIntegration:
    """Tests for Group integration with Map."""

    def test_map_add_group(self):
        """Test adding a group to a map."""
        m = Map()
        g = Group()
        marker1 = Marker(lat=10, lng=20)
        marker2 = Marker(lat=30, lng=40)

        g.add_object([marker1, marker2])
        m.add_object(g)

        # Group should be registered with the map
        assert g._map is m
        # Markers from group should be in map's markers
        assert len(m._markers) == 2

    def test_map_add_empty_group(self):
        """Test adding an empty group to a map."""
        m = Map()
        g = Group()

        m.add_object(g)

        assert g._map is m
        assert len(m._markers) == 0

    def test_map_add_group_with_mixed_objects(self):
        """Test adding a group with mixed object types to map."""
        m = Map()
        g = Group()
        marker = Marker(lat=10, lng=20)
        polyline = Polyline(points=[[0, 0], [1, 1]])
        polygon = Polygon(points=[[0, 0], [1, 0], [1, 1], [0, 1]])

        g.add_object([marker, polyline, polygon])
        m.add_object(g)

        assert g._map is m
        assert len(m._markers) == 1
        assert len(m._polylines) == 1
        assert len(m._polygons) == 1

    def test_remove_group_from_map(self):
        """Test removing a group from a map."""
        m = Map()
        g = Group()
        m1 = Marker(lat=10, lng=20)
        m2 = Marker(lat=30, lng=40)

        g.add_object([m1, m2])
        m.add_object(g)

        assert len(m._markers) == 2

        m.remove_object(g)

        assert g._map is None
        assert len(m._markers) == 0

    def test_add_object_to_group_after_group_added_to_map(self):
        """Test adding objects to a group after it's been added to a map."""
        m = Map()
        g = Group()
        marker1 = Marker(lat=10, lng=20)

        g.add_object(marker1)
        m.add_object(g)

        assert len(m._markers) == 1

        # Add another marker to the group
        marker2 = Marker(lat=30, lng=40)
        g.add_object(marker2)

        assert len(m._markers) == 2
        assert len(g.objects()) == 2

    def test_remove_object_from_group_after_group_added_to_map(self):
        """Test removing objects from a group after it's been added to a map."""
        m = Map()
        g = Group()
        marker1 = Marker(lat=10, lng=20)
        marker2 = Marker(lat=30, lng=40)

        g.add_object([marker1, marker2])
        m.add_object(g)

        assert len(m._markers) == 2

        # Remove a marker from the group
        g.remove_object(marker1)

        assert len(m._markers) == 1
        assert len(g.objects()) == 1

    def test_map_add_objects_with_group(self):
        """Test adding multiple objects including groups to map."""
        m = Map()
        g1 = Group()
        g1.add_object(Marker(lat=10, lng=20))

        g2 = Group()
        g2.add_object(Marker(lat=30, lng=40))

        m.add_object([g1, g2])

        assert len(m._markers) == 2
        assert g1._map is m
        assert g2._map is m

    def test_map_remove_objects_with_group(self):
        """Test removing multiple objects including groups from map."""
        m = Map()
        g1 = Group()
        g1.add_object(Marker(lat=10, lng=20))

        g2 = Group()
        g2.add_object(Marker(lat=30, lng=40))

        m.add_object([g1, g2])
        assert len(m._markers) == 2

        m.remove_object([g1])

        assert g1._map is None
        assert len(m._markers) == 1
        assert g2._map is m


class TestGroupVolatility:
    """Tests for Group volatility batch operations."""

    def test_add_objects_respects_volatility(self):
        """Test that add_objects preserves volatility state."""
        g = Group(volatility=False)
        markers = [Marker(lat=i * 10, lng=i * 20) for i in range(5)]

        # add_objects should preserve original volatility
        g.add_object(markers)

        assert g.volatility is False
        assert len(g.objects()) == 5

    def test_add_objects_with_volatility_true(self):
        """Test add_objects when volatility is already True."""
        g = Group(volatility=True)
        markers = [Marker(lat=i * 10, lng=i * 20) for i in range(3)]

        g.add_object(markers)

        assert g.volatility is True
        assert len(g.objects()) == 3

    def test_remove_objects_respects_volatility(self):
        """Test that remove_objects preserves volatility state."""
        g = Group(volatility=False)
        markers = [Marker(lat=i * 10, lng=i * 20) for i in range(5)]
        g.add_object(markers)

        to_remove = markers[:2]
        g.remove_object(to_remove)

        assert g.volatility is False
        assert len(g.objects()) == 3

    def test_add_objects_and_remove_objects_interaction(self):
        """Test complex interactions between add and remove with volatility."""
        m = Map()
        g = Group()

        # Add group to map
        m.add_object(g)

        # Add several markers
        initial_markers = [Marker(lat=i * 10, lng=i * 20) for i in range(3)]
        g.add_object(initial_markers)

        assert len(m._markers) == 3

        # Remove some and add others
        g.remove_object([initial_markers[0]])
        new_markers = [Marker(lat=100, lng=200)]
        g.add_object(new_markers)

        assert len(g.objects()) == 3  # 3 - 1 + 1
        assert len(m._markers) == 3
