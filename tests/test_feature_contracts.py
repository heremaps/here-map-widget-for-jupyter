###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The feature classes of Map say what they need from it, and the declarations stay true.

`Map` is built from feature classes (`_objects.py`, `_vector.py`, ...). A feature reads traits and state that `map.py`
defines and calls methods of the other features, so each one lists those names as class-level annotations. These tests
fail when a feature starts using something it did not declare, when a declaration is no longer used, when `Map` lacks a
declared name, and when two features define the same method (the later one in the MRO would silently hide the other).
"""

import ast
import inspect
import textwrap

import pytest

from here_map_widget._bubbles import BubblesFeature
from here_map_widget._events import EventsFeature
from here_map_widget._layer_state import LayerStateFeature
from here_map_widget._objects import ObjectsFeature
from here_map_widget._vector import VectorFeature
from here_map_widget._view import ViewFeature
from here_map_widget.map import Map

FEATURES = [ObjectsFeature, VectorFeature, LayerStateFeature, ViewFeature, EventsFeature, BubblesFeature]


def _own_methods(cls) -> set[str]:
    return {
        name
        for name, member in vars(cls).items()
        if inspect.isfunction(member) or isinstance(member, (staticmethod, classmethod))
    }


def _self_attributes(cls) -> set[str]:
    tree = ast.parse(textwrap.dedent(inspect.getsource(cls)))
    return {
        node.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "self"
    }


def _declared(cls) -> set[str]:
    return set(cls.__annotations__)


@pytest.mark.parametrize("feature", FEATURES, ids=lambda cls: cls.__name__)
def test_a_feature_declares_everything_it_reads_from_map(feature):
    undeclared = _self_attributes(feature) - _own_methods(feature) - _declared(feature)
    assert not undeclared, f"{feature.__name__} uses {sorted(undeclared)} without declaring it"


@pytest.mark.parametrize("feature", FEATURES, ids=lambda cls: cls.__name__)
def test_a_feature_declares_nothing_it_does_not_use(feature):
    unused = _declared(feature) - _self_attributes(feature)
    assert not unused, f"{feature.__name__} declares {sorted(unused)} but never uses it"


@pytest.mark.parametrize("feature", FEATURES, ids=lambda cls: cls.__name__)
def test_map_has_everything_a_feature_declares(feature):
    widget = Map(api_key="an_api_key")
    missing = {name for name in _declared(feature) if not hasattr(widget, name)}
    assert not missing, f"Map lacks {sorted(missing)}, declared by {feature.__name__}"


def test_no_method_is_defined_by_two_features():
    seen: dict[str, str] = {}
    for cls in [*FEATURES, Map]:
        for name in _own_methods(cls):
            if name.startswith("__"):
                continue
            assert name not in seen, f"{name} is defined by both {seen[name]} and {cls.__name__}"
            seen[name] = cls.__name__


def test_a_declared_method_of_another_feature_is_defined_by_a_feature():
    feature_methods = set().union(*(_own_methods(cls) for cls in FEATURES))
    for feature in FEATURES:
        for name, annotation in feature.__annotations__.items():
            if str(annotation).startswith("Callable") and name != "send":
                assert name in feature_methods, f"{feature.__name__} declares {name}, which no feature defines"
