# Third-party software in CVora

CVora bundles the following components. Each remains under its own license.

| Component | Use in CVora | License |
|---|---|---|
| Python 3.12 | Runtime | Python Software Foundation License |
| Qt 6 / PySide6 / Shiboken6 | Desktop interface | LGPL v3 (dynamically linked; the Qt libraries in the install folder can be replaced) |
| Tectonic | LaTeX engine | MIT |
| TeX packages from the Tectonic bundle (fontspec, titlesec, enumitem, hyperref, xcolor, geometry and their dependencies) | Resume typesetting | LaTeX Project Public License and others as stated in each package |
| TeX Gyre Heros | Resume font | GUST Font License |
| Inter | Interface font | SIL Open Font License 1.1 (`cvora/app/assets/fonts/OFL-Inter.txt`) |
| PDFium / pypdfium2 | PDF preview and checks | BSD-3-Clause / Apache-2.0 |
| Pillow | Image conversion for the preview | MIT-CMU (HPND) |
| pydantic, pydantic-core | Data validation | MIT |
| keyring, pywin32-ctypes | Windows Credential Manager access | MIT / BSD-3-Clause |
| anthropic (Python SDK) and its dependencies | Optional AI provider | MIT and permissive licenses of its dependencies |

The CVora name, logo, and brand assets are original work created for this product.
