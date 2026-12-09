"""Tests for the pack command and packing module."""

import zipfile
from pathlib import Path

from click.testing import CliRunner

from tex2ast.cli import cli
from tex2ast.pack import collect_project_files, pack_project


def _write(path: Path, content: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def _names(zip_path: Path) -> set[str]:
    with zipfile.ZipFile(zip_path) as zf:
        return set(zf.namelist())


class TestCollectProjectFiles:
    """Test static dependency discovery."""

    def test_recursive_inputs(self, tmp_path):
        """\\input dependencies are followed recursively with subdirectories."""
        main = _write(tmp_path / "main.tex",
                      "\\documentclass{article}\n\\begin{document}\n"
                      "\\input{body/intro}\n\\include{body/deep/end}\n"
                      "\\end{document}\n")
        _write(tmp_path / "body" / "intro.tex", "intro\n\\input{body/deep/more}")
        _write(tmp_path / "body" / "deep" / "more.tex", "more")
        _write(tmp_path / "body" / "deep" / "end.tex", "end")

        result = collect_project_files(main)

        arcnames = {arc for _p, arc in result.files}
        assert arcnames == {
            "main.tex",
            "body/intro.tex",
            "body/deep/more.tex",
            "body/deep/end.tex",
        }
        assert result.missing == []

    def test_graphics_and_bib(self, tmp_path):
        """Graphics (with implicit extension) and bibliography are packed."""
        main = _write(tmp_path / "main.tex",
                      "\\includegraphics[width=1cm]{figures/plot}\n"
                      "\\includegraphics{figures/photo.png}\n"
                      "\\bibliography{refs}\n")
        _write(tmp_path / "figures" / "plot.pdf", "%PDF")
        _write(tmp_path / "figures" / "photo.png", "png")
        _write(tmp_path / "refs.bib", "@book{a, title={A}}")

        result = collect_project_files(main)

        arcnames = {arc for _p, arc in result.files}
        assert arcnames == {
            "main.tex",
            "figures/plot.pdf",
            "figures/photo.png",
            "refs.bib",
        }

    def test_asset_commands_and_local_package(self, tmp_path):
        """Asset commands and local .sty/.cls files are packed."""
        main = _write(tmp_path / "main.tex",
                      "\\documentclass{mystyle}\n"
                      "\\usepackage{mypkg, graphicx}\n"
                      "\\lstinputlisting{code/sample.py}\n"
                      "\\includestandalone{figures/standalone}\n")
        _write(tmp_path / "mystyle.cls", "%% class")
        _write(tmp_path / "mypkg.sty", "%% package")
        _write(tmp_path / "code" / "sample.py", "print(1)")
        _write(tmp_path / "figures" / "standalone.tex", "standalone")

        result = collect_project_files(main)

        arcnames = {arc for _p, arc in result.files}
        assert "mypkg.sty" in arcnames
        assert "mystyle.cls" in arcnames
        assert "code/sample.py" in arcnames
        assert "figures/standalone.tex" in arcnames
        # System packages must not be reported as missing
        assert not any("graphicx" in str(p) for p in result.missing)

    def test_non_tex_input_extension(self, tmp_path):
        """\\input with an explicit non-.tex extension resolves correctly."""
        main = _write(tmp_path / "main.tex", "\\input{table.dat}\n")
        _write(tmp_path / "table.dat", "1 2 3")

        result = collect_project_files(main)

        arcnames = {arc for _p, arc in result.files}
        assert arcnames == {"main.tex", "table.dat"}
        assert result.missing == []

    def test_missing_files_reported(self, tmp_path):
        """Missing dependencies are reported but not packed."""
        main = _write(tmp_path / "main.tex",
                      "\\input{missing_chapter}\n\\includegraphics{nope}\n")

        result = collect_project_files(main)

        assert [arc for _p, arc in result.files] == ["main.tex"]
        assert len(result.missing) == 2

    def test_root_dir_controls_layout(self, tmp_path):
        """Paths are relative to --root; outside files are flattened."""
        project = tmp_path / "project"
        _write(project / "main.tex", "\\input{chapter}\n")
        _write(project / "chapter.tex", "chapter")
        main = _write(project / "src" / "main.tex", "\\input{../shared.tex}\n")
        _write(project / "shared.tex", "shared")

        result = collect_project_files(project / "main.tex", root_dir=project)
        arcnames = {arc for _p, arc in result.files}
        assert arcnames == {"main.tex", "chapter.tex"}
        assert result.external == []

        # Relative paths resolve from the main file's directory, not --root
        result_src = collect_project_files(main, root_dir=project)
        arcnames = {arc for _p, arc in result_src.files}
        assert arcnames == {"src/main.tex"}
        assert result_src.missing

        result_default = collect_project_files(main)
        arcnames = {arc for _p, arc in result_default.files}
        assert arcnames == {"main.tex", "shared.tex"}
        assert len(result_default.external) == 1

    def test_auto_detect_encoding(self, tmp_path):
        """GB18030 sources are read without raising."""
        main = tmp_path / "main.tex"
        main.write_bytes("\\input{中文章节}\n".encode("gb18030"))
        _write(tmp_path / "中文章节.tex", "内容")

        result = collect_project_files(main)

        arcnames = {arc for _p, arc in result.files}
        assert arcnames == {"main.tex", "中文章节.tex"}


class TestPackCommand:
    """Test the CLI pack command."""

    def test_pack_with_output(self, tmp_path):
        """pack --input_tex/--output_zip produces a zip with the project layout."""
        main = _write(tmp_path / "main.tex", "\\input{body/intro}\n")
        _write(tmp_path / "body" / "intro.tex", "intro")
        _write(tmp_path / "refs.bib", "@book{a}")
        main.write_text("\\input{body/intro}\\bibliography{refs}", encoding="utf-8")
        out = tmp_path / "out" / "project.zip"

        runner = CliRunner()
        result = runner.invoke(
            cli, ["pack", "--input_tex", str(main), "--output_zip", str(out), "--verbose"]
        )

        assert result.exit_code == 0, result.output
        assert out.exists()
        assert _names(out) == {"main.tex", "body/intro.tex", "refs.bib"}
        assert "body/intro.tex" in result.output

    def test_pack_output_equals_syntax(self, tmp_path):
        """The --output_zip=ZIPFILE form is accepted."""
        main = _write(tmp_path / "main.tex", "hello")
        out = tmp_path / "doc.zip"

        runner = CliRunner()
        result = runner.invoke(
            cli, ["pack", f"--input_tex={main}", f"--output_zip={out}"]
        )

        assert result.exit_code == 0, result.output
        assert _names(out) == {"main.tex"}

    def test_pack_default_output_and_zip_suffix(self, tmp_path):
        """Output defaults to <stem>_packed.zip and .zip is appended if missing."""
        main = _write(tmp_path / "main.tex", "hello")

        runner = CliRunner()
        result = runner.invoke(cli, ["pack", "-i", str(main)])
        assert result.exit_code == 0, result.output
        assert (tmp_path / "main_packed.zip").exists()

        result = runner.invoke(cli, ["pack", "-i", str(main), "-o", str(tmp_path / "custom")])
        assert result.exit_code == 0, result.output
        assert (tmp_path / "custom.zip").exists()

    def test_pack_reports_missing(self, tmp_path):
        """Missing dependencies produce a warning but still succeed."""
        main = _write(tmp_path / "main.tex", "\\includegraphics{nope}")

        runner = CliRunner()
        result = runner.invoke(cli, ["pack", "-i", str(main), "-o", str(tmp_path / "p.zip")])

        assert result.exit_code == 0
        assert "not found" in result.output
        assert _names(tmp_path / "p.zip") == {"main.tex"}

    def test_pack_requires_input(self, tmp_path):
        """--input_tex is required."""
        runner = CliRunner()
        result = runner.invoke(cli, ["pack", "-o", str(tmp_path / "p.zip")])

        assert result.exit_code != 0
        assert "input_tex" in result.output.lower()

    def test_pack_missing_input_file(self, tmp_path):
        """A non-existent input file is reported clearly."""
        runner = CliRunner()
        result = runner.invoke(cli, ["pack", "-i", str(tmp_path / "nope.tex")])

        assert result.exit_code != 0
        assert "not found" in result.output.lower()

class TestPackProjectConfig:
    """Test --project tex2ast.config.py support for pack."""

    def _write_config(self, path: Path, body: str) -> Path:
        path.write_text(body, encoding="utf-8")
        return path

    def test_nested_config(self, tmp_path):
        """Nested 'pack' section drives input_tex/output_zip/root/verbose."""
        project = tmp_path / "project"
        _write(project / "main.tex", "\\input{chapter}")
        _write(project / "chapter.tex", "chapter")
        config = self._write_config(
            project / "tex2ast.config.py",
            "tex2ast_config = {\n"
            "    'pack': {\n"
            "        'input_tex': 'main.tex',\n"
            "        'output_zip': 'dist/project.zip',\n"
            "        'root': '.',\n"
            "        'verbose': True,\n"
            "    },\n"
            "}\n",
        )

        runner = CliRunner()
        result = runner.invoke(cli, ["pack", "--project", str(config)])

        assert result.exit_code == 0, result.output
        out = project / "dist" / "project.zip"
        assert out.exists()
        assert _names(out) == {"main.tex", "chapter.tex"}
        assert "chapter.tex" in result.output  # verbose from config

    def test_flat_config(self, tmp_path):
        """Flat config keys work as a fallback (backward compatible style)."""
        project = tmp_path / "project"
        _write(project / "main.tex", "hello")
        config = self._write_config(
            project / "tex2ast.config.py",
            "tex2ast_config = dict(input_tex='main.tex', output_zip='flat.zip')\n",
        )

        runner = CliRunner()
        result = runner.invoke(cli, ["pack", "--project", str(config)])

        assert result.exit_code == 0, result.output
        assert _names(project / "flat.zip") == {"main.tex"}

    def test_legacy_input_zip_alias(self, tmp_path):
        """'input_zip' is still accepted as a config alias for input_tex."""
        project = tmp_path / "project"
        _write(project / "main.tex", "hello")
        config = self._write_config(
            project / "tex2ast.config.py",
            "tex2ast_config = {'pack': {'input_zip': 'main.tex',"
            " 'output_zip': 'legacy.zip'}}\n",
        )

        runner = CliRunner()
        result = runner.invoke(cli, ["pack", "--project", str(config)])

        assert result.exit_code == 0, result.output
        assert _names(project / "legacy.zip") == {"main.tex"}

    def test_cli_overrides_config(self, tmp_path):
        """CLI options take precedence over config values."""
        project = tmp_path / "project"
        _write(project / "main.tex", "hello")
        _write(project / "other.tex", "other")
        config = self._write_config(
            project / "tex2ast.config.py",
            "tex2ast_config = {'pack': {'input_tex': 'main.tex',"
            " 'output_zip': 'from_config.zip'}}\n",
        )
        out = tmp_path / "cli.zip"

        runner = CliRunner()
        result = runner.invoke(
            cli,
            ["pack", "--project", str(config), "-i", str(project / "other.tex"),
             "-o", str(out)],
        )

        assert result.exit_code == 0, result.output
        assert _names(out) == {"other.tex"}
        assert not (project / "from_config.zip").exists()

    def test_missing_project_file(self, tmp_path):
        """A missing config file fails cleanly."""
        runner = CliRunner()
        result = runner.invoke(cli, ["pack", "--project", str(tmp_path / "nope.py")])

        assert result.exit_code != 0
        assert "not found" in result.output.lower()

    def test_config_without_pack_keys(self, tmp_path):
        """Config without pack settings falls back to the CLI requirement."""
        config = self._write_config(
            tmp_path / "tex2ast.config.py", "tex2ast_config = {}\n"
        )

        runner = CliRunner()
        result = runner.invoke(cli, ["pack", "--project", str(config)])

        assert result.exit_code != 0
        assert "input_tex" in result.output.lower()


class TestPackDeterminism:
    """Reproducible archive ordering."""

    def test_pack_deterministic_order(self, tmp_path):
        """Archive entries are sorted for reproducible output."""
        main = _write(tmp_path / "main.tex",
                      "\\input{b}\\input{a}\\includegraphics{c.png}")
        _write(tmp_path / "a.tex", "a")
        _write(tmp_path / "b.tex", "b")
        _write(tmp_path / "c.png", "c")
        out = tmp_path / "p.zip"

        pack_project(main, out)

        with zipfile.ZipFile(out) as zf:
            assert zf.namelist() == ["a.tex", "b.tex", "c.png", "main.tex"]
