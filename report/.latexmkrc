# Build configuration for the dissertation.
# Invoked automatically by VS Code (LaTeX Workshop) on save, or by hand:
#     latexmk -pdf main.tex

$pdf_mode  = 1;                 # pdflatex
$bibtex_use = 2;                # run bibtex, and clean its outputs
$out_dir   = 'build';           # keep aux clutter out of the source tree

# -synctex=1 is what makes editor <-> PDF jumping work; without it the PDF
# preview cannot map a click back to a line of source.
$pdflatex = 'pdflatex -synctex=1 -interaction=nonstopmode -file-line-error %O %S';

# The bibliography is shared with the rest of the project (literature/), not
# duplicated into report/. bibtex resolves \bibliography{} against BIBINPUTS,
# so point it there rather than committing a second copy that can drift.
# Both spellings are needed: latexmk runs pdflatex from report/ but bibtex
# from inside build/, so the bibliography sits one level up in one case and two
# in the other.
$ENV{'BIBINPUTS'} = '../literature:../../literature:' . ($ENV{'BIBINPUTS'} // '');
