"""Integration tests for the CLI."""

import pytest
import json
from pathlib import Path
from click.testing import CliRunner

from tex2ast.cli import cli


class TestAstCommand:
    """Test the ast command."""

    def test_ast_to_json(self, tmp_path):
        """Convert LaTeX to JSON."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\documentclass{article}")

        runner = CliRunner()
        result = runner.invoke(cli, ['ast', '-i', str(tex_file)])

        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data['type'] == 'LatexAST'

    def test_ast_to_file(self, tmp_path):
        """Convert LaTeX to JSON file."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\documentclass{article}")
        json_file = tmp_path / "test.json"

        runner = CliRunner()
        result = runner.invoke(cli, ['ast', '-i', str(tex_file), '-o', str(json_file)])

        assert result.exit_code == 0
        assert json_file.exists()
        data = json.loads(json_file.read_text())
        assert data['type'] == 'LatexAST'

    def test_ast_pretty(self, tmp_path):
        """Pretty print JSON output."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\alpha")

        runner = CliRunner()
        result = runner.invoke(cli, ['ast', '-i', str(tex_file), '--pretty'])

        assert result.exit_code == 0
        # Pretty output should have newlines and indentation
        assert '\n' in result.output


class TestTexCommand:
    """Test the tex command."""

    def test_json_to_tex(self, tmp_path):
        """Convert JSON back to LaTeX."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\alpha")
        out_file = tmp_path / "out.tex"

        # First convert to JSON
        runner = CliRunner()
        runner.invoke(cli, ['ast', '-i', str(tex_file), '-o', str(tex_file.with_suffix('.json'))])

        # Then convert back
        result = runner.invoke(cli, ['tex', '-i', str(tex_file.with_suffix('.json')), '-o', str(out_file)])

        assert result.exit_code == 0
        assert out_file.exists()
        assert "\\alpha" in out_file.read_text()


class TestExpandCommand:
    """Test the expand command."""

    def test_expand(self, tmp_path):
        """Expand includes into single file."""
        main = tmp_path / "main.tex"
        included = tmp_path / "included.tex"
        main.write_text("\\input{included}")
        included.write_text("content")

        runner = CliRunner()
        result = runner.invoke(cli, ['expand', '-i', str(main)])

        assert result.exit_code == 0
        assert "Expanded" in result.output


class TestRemoveChangesCommand:
    """Test the remove-changes command (regex-based)."""

    def test_remove_changes_new(self, tmp_path):
        """Generate new version."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\begin{document}\\added{new}\\end{document}")

        runner = CliRunner()
        result = runner.invoke(cli, ['remove-changes', '-i', str(tex_file), '--print_change', 'new'])

        assert result.exit_code == 0
        assert "new" in result.output
        assert "\\added" not in result.output

    def test_remove_changes_old(self, tmp_path):
        """Generate old version."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\begin{document}\\deleted{old}\\end{document}")

        runner = CliRunner()
        result = runner.invoke(cli, ['remove-changes', '-i', str(tex_file), '--print_change', 'old'])

        assert result.exit_code == 0
        assert "old" in result.output


class TestAstRemoveChangesCommand:
    """Test the ast-remove-changes command."""

    def test_ast_remove_changes_new(self, tmp_path):
        """Generate new version with AST approach."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\begin{document}\\added{new}\\end{document}")

        runner = CliRunner()
        result = runner.invoke(cli, ['ast-remove-changes', '-i', str(tex_file), '--print_change', 'new'])

        assert result.exit_code == 0
        assert "new" in result.output
        assert "\\added" not in result.output

    def test_ast_remove_changes_old(self, tmp_path):
        """Generate old version with AST approach."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\begin{document}\\deleted{old}\\end{document}")

        runner = CliRunner()
        result = runner.invoke(cli, ['ast-remove-changes', '-i', str(tex_file), '--print_change', 'old'])

        assert result.exit_code == 0
        assert "old" in result.output

    def test_ast_remove_changes_output_file(self, tmp_path):
        """Output to file."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\begin{document}\\added{new}\\end{document}")
        out_file = tmp_path / "out.tex"

        runner = CliRunner()
        result = runner.invoke(cli, ['ast-remove-changes', '-i', str(tex_file), '-o', str(out_file)])

        assert result.exit_code == 0
        assert out_file.exists()
        assert "new" in out_file.read_text()

    def test_ast_remove_changes_changes_list_none(self, tmp_path):
        """Disable custom commands."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\begin{document}\\custom{test}\\end{document}")

        runner = CliRunner()
        result = runner.invoke(cli, ['ast-remove-changes', '-i', str(tex_file), '--changes-list', 'none', '--print_change', 'new'])

        assert result.exit_code == 0
        # Custom command should be preserved since changes-list is none
        assert "\\custom" in result.output

    def test_ast_remove_changes_with_config(self, tmp_path):
        """Use project config file."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\begin{document}\\added{new}\\end{document}")
        config_file = tmp_path / "config.py"
        config_file.write_text('tex2ast_config = {"input_tex": "%s", "output_tex": "%s"}' % (tex_file, tmp_path / "out.tex"))

        runner = CliRunner()
        result = runner.invoke(cli, ['ast-remove-changes', '--project', str(config_file)])

        assert result.exit_code == 0
        assert (tmp_path / "out.tex").exists()

    def test_ast_remove_changes_env_and_region_config(self, tmp_path):
        """Environment/region markup from an inline project config."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text(
            "\\begin{document}\n"
            "\\begin{tcolorbox}\nboxed\n\\end{tcolorbox}\n"
            "\\color{blue}\ncolored\n\\color{black}\n"
            "\\end{document}"
        )
        out_file = tmp_path / "out.tex"
        config_file = tmp_path / "config.py"
        config_file.write_text(
            "tex2ast_config = {\n"
            "  'ast-remove-changes': {\n"
            "    'input_tex': " + repr(str(tex_file)) + ",\n"
            "    'output_tex': " + repr(str(out_file)) + ",\n"
            "    'changes_list': r\"\"\"\\begin{tcolorbox}old\\end{tcolorbox}\n\\color{blue}new\\end{black}\n\"\"\",\n"
            "  }\n"
            "}\n"
        )

        runner = CliRunner()
        result = runner.invoke(cli, ['ast-remove-changes', '--project', str(config_file)])

        assert result.exit_code == 0
        content = out_file.read_text()
        assert "boxed" not in content
        assert "colored" in content
        assert "\\color{blue}" not in content
        assert "\\color{black}" not in content

    def test_ast_remove_changes_append_header_cli(self, tmp_path):
        """Test --append-header CLI flag for ast-remove-changes."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\begin{document}\\added{new}\\end{document}")
        out_file = tmp_path / "out.tex"
        config_file = tmp_path / "config.py"
        config_file.write_text('tex2ast_config = {"input_tex": "%s", "output_tex": "%s"}' % (tex_file, out_file))

        runner = CliRunner()
        result = runner.invoke(cli, ['ast-remove-changes', '--project', str(config_file), '--append-header'])

        assert result.exit_code == 0
        content = out_file.read_text()
        assert content.startswith("% Generated by:")
        assert "config.py" in content

    def test_ast_remove_changes_append_header_from_config(self, tmp_path):
        """Test append_header set in project config."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\begin{document}\\added{new}\\end{document}")
        out_file = tmp_path / "out.tex"
        config_file = tmp_path / "config.py"
        config_file.write_text(
            'tex2ast_config = {\n'
            '  "ast-remove-changes": {\n'
            '    "input_tex": "%s",\n'
            '    "output_tex": "%s",\n'
            '    "append_header": True\n'
            '  }\n'
            '}' % (tex_file, out_file)
        )

        runner = CliRunner()
        result = runner.invoke(cli, ['ast-remove-changes', '--project', str(config_file)])

        assert result.exit_code == 0
        content = out_file.read_text()
        assert content.startswith("% Generated by:")
        assert "config.py" in content

    def test_ast_remove_changes_no_append_header_by_default(self, tmp_path):
        """Test that header is not added by default."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\begin{document}\\added{new}\\end{document}")
        out_file = tmp_path / "out.tex"
        config_file = tmp_path / "config.py"
        config_file.write_text('tex2ast_config = {"input_tex": "%s", "output_tex": "%s"}' % (tex_file, out_file))

        runner = CliRunner()
        result = runner.invoke(cli, ['ast-remove-changes', '--project', str(config_file)])

        assert result.exit_code == 0
        content = out_file.read_text()
        assert not content.startswith("% Generated by:")


class TestRemoveChangesAppendHeader:
    """Test the append-header feature for remove-changes command."""

    def test_remove_changes_append_header_cli(self, tmp_path):
        """Test --append-header CLI flag for remove-changes."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\begin{document}\\added{new}\\end{document}")
        out_file = tmp_path / "out.tex"
        config_file = tmp_path / "config.py"
        config_file.write_text('tex2ast_config = {"input_tex": "%s", "output_tex": "%s"}' % (tex_file, out_file))

        runner = CliRunner()
        result = runner.invoke(cli, ['remove-changes', '--project', str(config_file), '--append-header'])

        assert result.exit_code == 0
        content = out_file.read_text()
        assert content.startswith("% Generated by:")
        assert "config.py" in content

    def test_remove_changes_append_header_from_config(self, tmp_path):
        """Test append_header set in project config for remove-changes."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\begin{document}\\added{new}\\end{document}")
        out_file = tmp_path / "out.tex"
        config_file = tmp_path / "config.py"
        config_file.write_text(
            'tex2ast_config = {\n'
            '  "remove-changes": {\n'
            '    "input_tex": "%s",\n'
            '    "output_tex": "%s",\n'
            '    "append_header": True\n'
            '  }\n'
            '}' % (tex_file, out_file)
        )

        runner = CliRunner()
        result = runner.invoke(cli, ['remove-changes', '--project', str(config_file)])

        assert result.exit_code == 0
        content = out_file.read_text()
        assert content.startswith("% Generated by:")
        assert "config.py" in content

    def test_remove_changes_no_append_header_by_default(self, tmp_path):
        """Test that header is not added by default for remove-changes."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\begin{document}\\added{new}\\end{document}")
        out_file = tmp_path / "out.tex"
        config_file = tmp_path / "config.py"
        config_file.write_text('tex2ast_config = {"input_tex": "%s", "output_tex": "%s"}' % (tex_file, out_file))

        runner = CliRunner()
        result = runner.invoke(cli, ['remove-changes', '--project', str(config_file)])

        assert result.exit_code == 0
        content = out_file.read_text()
        assert not content.startswith("% Generated by:")


class TestOutputBib:
    """Test the output_bib / --output-bib feature."""

    TEX_BODY = (
        "\\documentclass{article}\n"
        "\\begin{document}\n"
        "\\added{new}\\deleted{old}\n"
        "\\bibliographystyle{plain}\n"
        "\\bibliography{references}\n"
        "\\end{document}\n"
    )

    BIB_BODY = (
        "@article{ref2021,\n"
        "  title = {A \\replaceG{new}{old} approach},\n"
        "  year  = {2021}\n"
        "}\n"
    )

    def _make_project(self, tmp_path, command, extra_config=""):
        tex_file = tmp_path / "main.tex"
        tex_file.write_text(self.TEX_BODY)
        (tmp_path / "references.bib").write_text(self.BIB_BODY)
        out_file = tmp_path / "main_cleaned.tex"
        config_file = tmp_path / "config.py"
        config_file.write_text(
            'tex2ast_config = {\n'
            '  "%s": {\n'
            '    "input_tex": "main.tex",\n'
            '    "output_tex": "main_cleaned.tex",\n'
            '    "output_bib": "refs_cleaned.bib",\n'
            '    "changes_list": r"""\\replaceG{new}{old}\n""",\n'
            '  }\n'
            '}\n' % command
        )
        return tex_file, out_file, config_file

    @pytest.mark.parametrize("command", ["remove-changes", "ast-remove-changes"])
    def test_output_bib_from_config(self, tmp_path, command):
        """output_bib cleans the bib and retargets \\bibliography."""
        tex_file, out_file, config_file = self._make_project(tmp_path, command)

        runner = CliRunner()
        result = runner.invoke(cli, [command, '--project', str(config_file)])

        assert result.exit_code == 0, result.output

        bib_out = tmp_path / "refs_cleaned.bib"
        assert bib_out.exists()
        bib_text = bib_out.read_text()
        assert "A new approach" in bib_text
        assert "\\replaceG" not in bib_text

        tex_text = out_file.read_text()
        assert "\\bibliography{refs_cleaned}" in tex_text
        assert "\\bibliography{references}" not in tex_text

    @pytest.mark.parametrize("command", ["remove-changes", "ast-remove-changes"])
    def test_output_bib_old_mode(self, tmp_path, command):
        """Old mode keeps the deleted side of the bib markup."""
        tex_file, out_file, config_file = self._make_project(tmp_path, command)

        runner = CliRunner()
        result = runner.invoke(cli, [command, '--project', str(config_file), '--old'])

        assert result.exit_code == 0, result.output
        bib_text = (tmp_path / "refs_cleaned.bib").read_text()
        assert "A old approach" in bib_text
        assert "\\replaceG" not in bib_text

    def test_output_bib_cli_option_addbibresource(self, tmp_path):
        """--output-bib works for \\addbibresource (biblatex)."""
        tex_file = tmp_path / "main.tex"
        tex_file.write_text(
            "\\documentclass{article}\n"
            "\\addbibresource{refs.bib}\n"
            "\\begin{document}\n"
            "\\added{new}\n"
            "\\printbibliography\n"
            "\\end{document}\n"
        )
        (tmp_path / "refs.bib").write_text("@book{k1,\n  title = {T \\added{x}},\n}\n")
        out_file = tmp_path / "out.tex"
        bib_out = tmp_path / "clean.bib"

        runner = CliRunner()
        result = runner.invoke(cli, [
            'ast-remove-changes', '-i', str(tex_file), '-o', str(out_file),
            '--output-bib', str(bib_out),
        ])

        assert result.exit_code == 0, result.output
        assert bib_out.exists()
        bib_text = bib_out.read_text()
        assert "T x" in bib_text
        assert "\\added" not in bib_text
        assert "\\addbibresource{clean.bib}" in out_file.read_text()

    def test_output_bib_path_relative_to_main_file(self, tmp_path):
        """The injected path is relative to the main file, not the output file."""
        project = tmp_path / "project"
        project.mkdir()
        (project / "main.tex").write_text(
            "\\begin{document}\n"
            "\\added{new}\n"
            "\\bibliography{references}\n"
            "\\end{document}\n"
        )
        (project / "references.bib").write_text("@book{k1,\n  title = {T},\n}\n")

        out_dir = tmp_path / "build"
        out_dir.mkdir()
        out_file = out_dir / "out.tex"
        bib_out = project / "refs_cleaned.bib"

        runner = CliRunner()
        result = runner.invoke(cli, [
            'ast-remove-changes', '-i', str(project / "main.tex"),
            '-o', str(out_file), '--output-bib', str(bib_out),
        ])

        assert result.exit_code == 0, result.output
        assert "\\bibliography{refs_cleaned}" in out_file.read_text()

    def test_output_bib_path_in_subdirectory(self, tmp_path):
        """A bib in a project subdirectory keeps its relative subpath."""
        (tmp_path / "bib").mkdir()
        tex_file = tmp_path / "main.tex"
        tex_file.write_text(
            "\\begin{document}\n"
            "\\added{new}\n"
            "\\bibliography{bib/references}\n"
            "\\end{document}\n"
        )
        (tmp_path / "bib" / "references.bib").write_text("@book{k1,\n  title = {T},\n}\n")
        out_file = tmp_path / "out.tex"
        bib_out = tmp_path / "bib" / "refs_cleaned.bib"

        runner = CliRunner()
        result = runner.invoke(cli, [
            'remove-changes', '-i', str(tex_file), '-o', str(out_file),
            '--output-bib', str(bib_out),
        ])

        assert result.exit_code == 0, result.output
        assert "\\bibliography{bib/refs_cleaned}" in out_file.read_text()

    def test_output_bib_no_bibliography_warns(self, tmp_path):
        """A warning is printed when no bib is referenced."""
        tex_file = tmp_path / "main.tex"
        tex_file.write_text("\\begin{document}\\added{new}\\end{document}")
        out_file = tmp_path / "out.tex"
        bib_out = tmp_path / "clean.bib"

        runner = CliRunner()
        result = runner.invoke(cli, [
            'ast-remove-changes', '-i', str(tex_file), '-o', str(out_file),
            '--output-bib', str(bib_out),
        ])

        assert result.exit_code == 0, result.output
        assert not bib_out.exists()
        assert "output_bib" in result.output
        assert out_file.exists()

    def test_output_bib_merges_multiple_files(self, tmp_path):
        """Multiple bib files are merged into one output file."""
        tex_file = tmp_path / "main.tex"
        tex_file.write_text(
            "\\begin{document}\n"
            "\\added{new}\n"
            "\\bibliography{a,b}\n"
            "\\end{document}\n"
        )
        (tmp_path / "a.bib").write_text("@book{a1,\n  title = {A},\n}\n")
        (tmp_path / "b.bib").write_text("@book{b1,\n  title = {B},\n}\n")
        out_file = tmp_path / "out.tex"
        bib_out = tmp_path / "clean.bib"

        runner = CliRunner()
        result = runner.invoke(cli, [
            'remove-changes', '-i', str(tex_file), '-o', str(out_file),
            '--output-bib', str(bib_out),
        ])

        assert result.exit_code == 0, result.output
        bib_text = bib_out.read_text()
        assert "a1" in bib_text and "b1" in bib_text
        assert "\\bibliography{clean}" in out_file.read_text()


class TestDependencyCommand:
    """Test the dependency command."""

    def test_dependency(self, tmp_path):
        """List dependencies."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\documentclass{article}\n\\begin{document}\nHello\n\\end{document}")

        runner = CliRunner()
        result = runner.invoke(cli, ['dependency', '-i', str(tex_file)])

        assert result.exit_code == 0
        # Should list the main file
        assert "test.tex" in result.output


class TestExtractBibCommand:
    """Test the extract-bib command."""

    def test_extract_bib(self, tmp_path):
        """Extract bib entries."""
        tex_file = tmp_path / "test.tex"
        tex_file.write_text("\\documentclass{article}\n\\begin{document}\n\\cite{key1}\n\\end{document}")

        runner = CliRunner()
        result = runner.invoke(cli, ['extract-bib', '-i', str(tex_file)])

        # May exit with 1 if no bib file found, that's acceptable
        assert result.exit_code in (0, 1)
        # Should output something
        assert len(result.output) > 0 or len(result.stderr) > 0