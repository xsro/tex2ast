import copy
# Project configuration for tex2ast
# This file defines settings used by the tex2ast CLI commands.

changes1 = {
    # Main input file (relative to this config file's directory)
    'input_tex': 'main.tex',

    # Output file for remove-changes commands
    'output_tex': 'main_cleaned.tex',

    # If the tex file includes a bib, write a copy of it with the changes
    # resolved to this file and point the output tex at it
    'output_bib': 'refs_cleaned.bib',

    # Inline changes commands configuration
    # Format: command_name:type (one per line)
    'changes_list': """
\\sG{old}
\\tG{new}
\\replaceG{new}{old}
\\cancel{old}
\\xcancel{old}
\\cG{old}
""",

    # Remove empty math environments
    'remove_empty_math': True,

    # Prepend a header comment showing the config file path
    # 'append_header': True,
}
changes2 = copy.copy(changes1)
changes2["output_tex"] = 'main_cleaned_grep.tex'

tex2ast_config = {
    "ast-remove-changes": changes1,
    "remove-changes": changes2,
}
