###############################################################################
#
# Copyright (c) 2026 HERE Europe B.V.
#
# SPDX-License-Identifier: MIT
# License-Filename: LICENSE
#
###############################################################################

"""scripts/function_sizes.py finds the functions that are too long, and only those."""

import textwrap

from scripts.function_sizes import javascript_sizes, main, python_sizes, too_long


def _write(tmp_path, name, source):
    path = tmp_path / name
    path.write_text(textwrap.dedent(source), encoding="utf-8")
    return path


def test_python_functions_are_counted_without_their_docstring_blank_lines_and_comments(tmp_path):
    path = _write(
        tmp_path,
        "a.py",
        '''
        def short():
            return 1


        def padded():
            """A docstring
            over two lines."""

            # a comment

            x = 1

            return x
        ''',
    )
    assert sorted((count, name) for count, _, name in python_sizes(path)) == [(2, "short"), (3, "padded")]


def test_javascript_functions_are_found_in_every_form_and_braces_in_strings_and_comments_do_not_count(tmp_path):
    path = _write(
        tmp_path,
        "a.js",
        """
        function plain(a) {
          // } a brace in a comment
          return "}"; /* } */
        }
        const arrow = async (x) => {
          const text = `{ ${x} }`;
          return text;
        };
        const assigned = function (y) {
          return y;
        };
        """,
    )
    sizes = {name: count for count, _, name in javascript_sizes(path)}
    assert sizes == {"plain": 3, "arrow": 4, "assigned": 3}


def test_only_the_functions_over_their_limit_are_reported_and_setup_functions_have_a_larger_one(tmp_path):
    body = "\n".join(f"  const v{i} = {i};" for i in range(70))
    _write(tmp_path, "long.js", f"function tooLong() {{\n{body}\n}}\nfunction setupFeature() {{\n{body}\n}}\n")
    _write(tmp_path, "ok.py", "def fine():\n    return 1\n")
    found = too_long([tmp_path])
    assert [(name, limit) for _, limit, _, name in found] == [("tooLong", 60)]
    assert too_long([tmp_path], js_setup_limit=50) != found
    assert [name for *_, name in too_long([tmp_path], js_limit=100, js_setup_limit=50)] == ["setupFeature"]


def test_the_report_is_a_warning_until_strict_is_asked_for(tmp_path, capsys):
    body = "\n".join(f"  const v{i} = {i};" for i in range(70))
    _write(tmp_path, "long.js", f"function tooLong() {{\n{body}\n}}\n")
    assert main([str(tmp_path)]) == 0
    assert "tooLong" in capsys.readouterr().out
    assert main([str(tmp_path), "--strict"]) == 1
    assert main([str(tmp_path / "missing_folder_has_no_files")]) == 0
