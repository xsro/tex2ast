# tex2ast

LaTeX to AST converter with XeLaTeX support, roundtrip conversion, and utility commands.

## Features

- **LaTeX to AST**: Parse LaTeX files into Abstract Syntax Tree with position info
- **Roundtrip conversion**: tex -> json -> tex produces identical output
- **changes package**: Strip `\added`, `\deleted`, `\replaced` markup to generate old/new versions
- **Dependency analysis**: Find all included/input/graphics files, clean unreferenced files
- **BibTeX extraction**: Export cited bib entries to a new file
- **Expand includes**: Merge `\input` and `\include` into a single self-contained .tex file
- **Project packing**: Zip the entry .tex file and all its dependencies for sharing/archiving
- **Build automation**: Run xelatex/pdflatex/biber/bibtex sequentially with file tracking
- Full XeLaTeX syntax support (CJK, math, tables, figures, etc.)

## Installation

```bash
git clone <repository-url>
cd tex2ast

uv venv
uv pip install -e .
```

## Commands

### `tex2ast ast` - Convert LaTeX to AST JSON

```bash
tex2ast ast -i document.tex -o document.json
tex2ast ast -i document.tex -o document.json --pretty
```

### `tex2ast tex` - Convert AST JSON back to LaTeX

```bash
tex2ast tex -i document.json -o document.tex
```

### Roundtrip

```bash
tex2ast ast -i document.tex -o document.json
tex2ast tex -i document.json -o document.tex
diff document.tex document.tex  # identical!
```

### `tex2ast ast-remove-changes` - Strip changes package markup (AST-based)

Same as `remove-changes` but uses AST transformation instead of regex for more robust processing.
Supports multi-line arguments (e.g., `\replaced{new\nline}{old}`) and properly handles nested changes commands.

```bash
tex2ast ast-remove-changes -i document.tex                  # → document_new.tex
tex2ast ast-remove-changes -i document.tex --old            # → document_old.tex
tex2ast ast-remove-changes -i document.tex -o clean.tex     # custom output
tex2ast ast-remove-changes -i document.tex --print_change new   # also print to stdout
tex2ast ast-remove-changes -i document.tex --changes-list=none         # disable custom commands
tex2ast ast-remove-changes -i document.tex --changes-list=myconfig.txt # use custom config
tex2ast ast-remove-changes -i document.tex --remove-empty-math           # remove empty math environments
tex2ast ast-remove-changes -i document.tex --append-header              # prepend config file header
tex2ast ast-remove-changes --project tex2ast.config.py     # use project config file
```

### `tex2ast remove-changes` - Strip changes package markup (regex-based)

Supports `\added`, `\deleted`, `\replaced`, `\comment`, `\highlight` commands.
Recursively expands `\include` and `\input` into a single output file.

Custom revision commands can be configured via `.config/remove-changes.txt`.
Use `--changes-list=none` to disable, or `--changes-list=<path>` for custom config.

```bash
tex2ast remove-changes -i document.tex                  # → document_new.tex
tex2ast remove-changes -i document.tex --old            # → document_old.tex
tex2ast remove-changes -i document.tex -o clean.tex     # custom output
tex2ast remove-changes -i document.tex --print_change new   # also print to stdout
tex2ast remove-changes -i document.tex --print_change no    # silent
tex2ast remove-changes -i document.tex --changes-list=none         # disable custom commands
tex2ast remove-changes -i document.tex --changes-list=myconfig.txt # use custom config
tex2ast remove-changes -i document.tex --remove-empty-math           # remove empty math environments
tex2ast remove-changes -i document.tex --append-header              # prepend config file header
tex2ast remove-changes --project tex2ast.config.py     # use project config file
```

> **Note:** When a line is completely deleted (e.g., `\deleted{...}` occupies an entire line),
> a `%` comment is left in its place to prevent LaTeX from merging paragraphs.
> Multi-line arguments (e.g., `\replaced{new\nline}{old}`) are fully supported.

| Command | default (new) | `--old` |
|---------|---------------|---------|
| `\added{text}` | keep text | remove |
| `\deleted{text}` | remove | keep text |
| `\replaced{new}{old}` | use new | use old |
| `\comment{text}` | remove | remove |
| `\highlight{text}` | keep text | keep text |

#### Custom revision commands

The `.config/remove-changes.txt` file defines additional revision commands:

- Lines with `{old}` → content is removed
- Lines with `{new}` → content is kept
- Lines with both `{new}{old}` → replacement (keep new, remove old)

Default commands:

```text
\cancel{old}
\xcancel{old}
\sG{old}
\tG{new}
\replaceG{new}{old}
```

Two region-style markers are also supported, for markup that is not a
brace command:

- `\begin{env}old\end{env}` — environment markup. In new mode the whole
  environment is removed; in old mode the `\begin{env}`/`\end{env}` wrapper
  is stripped and the content is kept (use `new` to reverse this).
- `\color{blue}new\end{black}` — region markup opened by a marker and closed
  by the next switch of the same command (e.g. `\color{black}`). In new mode
  the markers are dropped and the content is kept; in old mode the whole
  region is removed (use `old` to reverse this).

Example:

```text
\begin{tcolorbox}old\end{tcolorbox}
\color{blue}new\end{black}
```

#### Project config file

A `tex2ast.config.py` file can define project-level settings:

```python
tex2ast_config=dict(
    input_tex="main.tex",
    output_tex="main_clean.tex",
    output_bib="refs_clean.bib",  # cleaned copy of the \bibliography files
    remove_empty_math=True,
    append_header=True,  # Prepend a comment showing the config file path
    changes_list=r"""
    \cancel{old}
    \tG{new}
    """,
)
```

Run with `tex2ast remove-changes --project tex2ast.config.py`.
CLI options override config file settings.

#### Cleaning the bibliography (`output_bib`)

When `output_bib` is set (or `--output-bib refs_clean.bib` is passed), the
`.bib` files referenced by `\bibliography` / `\addbibresource` are copied
with their revision markup resolved, and the output `.tex` is pointed at the
cleaned file:

```bash
tex2ast ast-remove-changes -i main.tex -o main_clean.tex --output-bib refs_clean.bib
```

- Entries are copied verbatim (formatting and `@string` blocks preserved);
  only the change markup is removed, using the same mode and custom commands
  as the `.tex` file.
- Multiple bibliography files are merged into the single `output_bib` file.
- The relative path used for `output_bib` is resolved against the project
  config directory (or the current directory when using CLI options).
- The `\bibliography{...}` / `\addbibresource{...}` command in the output is
  rewritten to the cleaned file (path relative to the main `.tex` directory,
  which is how LaTeX resolves it — so this also works when the output is
  written elsewhere), so the generated document compiles without the `changes`
  package. If the cleaned bib lives outside the project directory, an absolute
  path is used.
- If no bibliography command is found, a warning is printed and the `.tex` is
  written unchanged.

### `tex2ast dependency` - Analyze file dependencies

```bash
tex2ast dependency -i document.tex                              # list dependencies
tex2ast dependency -i document.tex --clean_dir ./figures        # find unreferenced files
tex2ast dependency -i document.tex --clean_dir ./figures --run  # delete unreferenced
```

Output:
- `!` marks files that are referenced but missing
- `--clean_dir` lists files in the directory that are NOT referenced
- `--run` deletes unreferenced files

### `tex2ast extract-bib` - Extract cited bib entries

```bash
tex2ast extract-bib -i document.tex -o cited.bib
tex2ast extract-bib -i document.tex                         # output to stdout
tex2ast extract-bib -i document.tex -o cited.bib --bib refs.bib
```

- Auto-detects bib files from `\bibliography` and `\addbibresource`
- Parses `\cite`, `\citep`, `\citet`, `\autocite`, `\parencite`, `\textcite`, `\nocite`, etc.
- Recursively processes `\include`/`\input` for citations

### `tex2ast expand` - Merge includes into a single file

```bash
tex2ast expand -i main.tex                    # output: mainexpanded.tex
tex2ast expand -i main.tex -o merged.tex      # custom output path
```

- Recursively replaces `\input{...}` with the file contents
- `\include{...}` is replaced with the file contents wrapped in `\clearpage`
- Relative paths are resolved from the main file's directory
- Circular includes are detected and skipped

### `tex2ast pack` - Pack a project into a zip archive

```bash
tex2ast pack --input_tex main.tex --output_zip=project.zip

tex2ast pack -i main.tex                              # default: main_packed.zip
tex2ast pack -i main.tex -o project.zip -v            # list packed files
tex2ast pack -i src/main.tex -r . -o project.zip      # archive root = project dir
tex2ast pack --project tex2ast.config.py              # settings from config file
```

- Statically discovers dependencies from the LaTeX source (no compilation needed)
- Follows `\input`, `\include`, `\includeonly` recursively (subdirectories preserved)
- Packs `\includegraphics`, `\bibliography`/`\addbibresource`, `\lstinputlisting`,
  `\includestandalone`, `\includesvg`, `\verbatiminput`, `\inputminted`
- Includes local `.sty`/`.cls` files that exist in the project (system packages are ignored)
- Archive paths are relative to `--root` (default: the entry file's directory), so the
  extracted archive is directly compilable; `.zip` is appended when the output lacks it
- Referenced files that are missing are reported as warnings and skipped

Project config (relative paths are resolved against the config file's directory):

```python
tex2ast_config = {
    'pack': {
        'input_tex': 'main.tex',        # entry .tex file
        'output_zip': 'dist/project.zip',
        'root': '.',                    # optional archive root
        'encoding': 'utf-8',            # optional, default: auto-detect
        'verbose': True,                # optional
    },
}
```

CLI options take precedence over config values; `input_zip`/`output_tex` are
accepted as legacy aliases for `input_tex`/`output_zip`, and a flat
(non-nested) config works too.

### `tex2ast build` - Run LaTeX build tools

```bash
tex2ast build -i main.tex --steps xelatex,biber,xelatex,xelatex
tex2ast build -i main.tex --steps xe,bt,xe2 --log-dir ./logs  # custom log directory
tex2ast build -i main.tex --steps pdf,bibtex,pdf2 --pack project.zip  # pack deps (includes main .tex)
tex2ast build -i project.zip --main main.tex --steps pdf,bibtex,pdf2  # build from zip
```

Supported tools: `xelatex`, `pdflatex`, `biber`, `bibtex`

Step aliases:

| Alias | Expands to |
|-------|-----------|
| `pdf` | `pdflatex` |
| `xe` | `xelatex` |
| `pdf2` | `pdflatex, pdflatex` |
| `xe2` | `xelatex, xelatex` |
| `pdf3` | `pdflatex, pdflatex, pdflatex` |
| `xe3` | `xelatex, xelatex, xelatex` |
| `br` | `biber` |
| `bt` | `bibtex` |

Zip input: use `-i project.zip --main main.tex` to extract and build from a zip archive.
Files are extracted to a temp directory (`tex2ast/{timestamp}`). `--pack` is ignored when building from zip.

Output (default in system temp directory, override with `--log-dir`):
- `build.log` - Compilation output from each step
- `build-io.log` - Summary of all files read during the build (absolute paths)

## Path Resolution

Relative paths in LaTeX are always resolved relative to the **main .tex file's directory**, regardless of where the referencing file is located. All commands follow this rule.

## JSON Output Format

Each AST node includes position info:

```json
{
  "type": "LatexAST",
  "children": [
    {
      "type": "Command",
      "pos": {
        "start": {"line": 1, "column": 15, "offset": 0},
        "end": {"line": 1, "column": 38, "offset": 7}
      },
      "name": "documentclass",
      "arguments": [...]
    }
  ],
  "metadata": {},
  "source": "\\documentclass{article}..."
}
```

## Supported LaTeX Features

- Document structure: `\documentclass`, `\usepackage`, sections
- Text formatting: `\textbf`, `\textit`, `\emph`, etc.
- Math: inline `$...$`, display `$$...$$`, environments (equation, align, matrix, etc.)
- Environments: itemize, enumerate, tabular, figure, table, quote, etc.
- Cross-references: `\label`, `\ref`, `\cite`, `\footnote`
- Graphics: `\includegraphics`
- Links: `\href`, `\url`
- Special characters: `\#`, `\$`, `\%`, `\&`, `\_`, `\{`, `\}`, `\~`, `\^`
- Chinese typesetting (ctex)
- Verbatim environments (lstlisting, verbatim)

## Project Structure

```
tex2ast/
├── src/tex2ast/
│   ├── __init__.py
│   ├── ast_nodes.py      # AST node definitions with position info
│   ├── lexer.py          # LaTeX lexer
│   ├── parser.py         # LaTeX parser
│   ├── serializer.py     # AST to LaTeX serializer
│   ├── remove_changes.py # changes package remover
│   ├── dependency.py     # Dependency analyzer
│   ├── bib_parser.py     # BibTeX parser
│   ├── expand.py         # LaTeX include expander
│   ├── pack.py           # Project dependency packer (zip)
│   ├── build.py          # LaTeX build automation
│   └── cli.py            # Command-line interface
├── pyproject.toml
└── README.md
```

## License

MIT License
