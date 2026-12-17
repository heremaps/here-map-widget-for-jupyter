###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""The controls of the map (standard, fullscreen, an embedded widget) and its click events reach the page and Python."""

from playwright.sync_api import expect

NOTEBOOK = "tests/browser/notebooks/controls_and_events.ipynb"


def _open_map(p):
    p.open_notebook(NOTEBOOK)
    p.select_kernel(p.kernel_display_name)
    p.page.wait_for_timeout(5000)
    p.run_cell(0)
    container = p.page.locator('.here-map-container[data-map-ready="true"]').first
    container.wait_for(timeout=60000)
    container.scroll_into_view_if_needed()
    p.page.wait_for_timeout(2000)
    return container


def test_the_standard_controls_the_fullscreen_button_and_an_embedded_widget_are_in_the_map(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)

    expect(container.locator(".H_zoom")).to_be_visible(timeout=10000)
    expect(container.locator(".H_scalebar")).to_be_visible()
    expect(container.locator(".here-map-fullscreen-btn")).to_be_visible()
    expect(container.locator("button", has_text="Inside the map")).to_be_visible()


def test_a_standard_control_is_hidden_when_python_turns_it_off(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    expect(container.locator(".H_zoom")).to_be_visible(timeout=10000)

    p.run_cell(1)
    expect(container.locator(".H_zoom")).to_have_count(0, timeout=10000)
    expect(container.locator(".H_scalebar")).to_have_count(0)
    expect(container.locator(".here-map-fullscreen-btn")).to_be_visible()  # not one of the standard ones


def test_the_fullscreen_button_is_hidden_and_shown_again_by_fullscreen_control(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    expect(container.locator(".here-map-fullscreen-btn")).to_be_visible(timeout=10000)

    p.run_cell(2)  # fullscreen_control = False
    expect(container.locator(".here-map-fullscreen-btn")).to_have_count(0, timeout=10000)
    expect(container.locator(".H_zoom")).to_be_visible()  # the other controls stay

    p.run_cell(3)  # fullscreen_control = True
    expect(container.locator(".here-map-fullscreen-btn")).to_be_visible(timeout=10000)


def test_the_distance_measurement_control_measures_clicks_and_is_hidden_again(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    button = container.locator('.H_btn[title="Measure distance"]')
    expect(button).to_have_count(0)  # opt-in

    p.run_cell(4)  # distance_measurement_control = True
    expect(button).to_be_visible(timeout=10000)
    button.click()
    box = container.bounding_box()
    for dx, dy in ((0.3, 0.4), (0.55, 0.35), (0.6, 0.65)):
        p.page.mouse.click(box["x"] + dx * box["width"], box["y"] + dy * box["height"])
        p.page.wait_for_timeout(700)
    labels = container.locator(".H_dm_label")
    expect(labels.first).to_be_visible(timeout=10000)
    assert all(text.strip().endswith(("m", "km")) for text in labels.all_text_contents()), labels.all_text_contents()
    assert labels.count() >= 3  # each leg, and the running total at each point

    p.run_cell(5)  # distance_measurement_control = False
    expect(button).to_have_count(0, timeout=10000)


def test_a_click_on_the_map_reaches_the_python_callback_and_a_click_on_a_control_does_not(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    box = container.bounding_box()
    clicks = p.page.locator(".widget-html-content", has_text="clicks:")

    p.page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    expect(clicks).to_have_text("clicks: 1", timeout=15000)

    container.locator("button", has_text="Inside the map").click()
    p.page.wait_for_timeout(1500)
    expect(clicks).to_have_text("clicks: 1")


def test_a_right_press_and_a_held_left_press_reach_python_as_contextmenu_and_longpress(jupyter_lab_page):
    p = jupyter_lab_page
    container = _open_map(p)
    p.run_cell(6)  # on_interaction(on_press), which writes what it gets into an HTML widget
    presses = p.page.locator(".widget-html", has_text="presses:")
    expect(presses).to_be_visible(timeout=10000)
    container.scroll_into_view_if_needed()
    box = container.bounding_box()
    x, y = box["x"] + box["width"] * 0.6, box["y"] + box["height"] * 0.6

    p.page.mouse.click(x, y, button="right")
    expect(presses).to_contain_text("mousedown/2", timeout=10000)
    expect(presses).to_contain_text("contextmenu")

    p.page.keyboard.press("Escape")
    p.page.mouse.move(x - 60, y)
    p.page.mouse.down()
    p.page.wait_for_timeout(1200)  # held longer than the 650 ms of a long press
    p.page.mouse.up()
    expect(presses).to_contain_text("longpress", timeout=10000)
