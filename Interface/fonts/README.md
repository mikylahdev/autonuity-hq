# HQ typefaces

Since Sun Dec 13, 2026, the HQ uses the website's typefaces. You chose them at 07:27 in the website session ("B: Archivo + Newsreader (Recommended)"), and at 07:27 you asked the HQ for the same facelift.

| File | Typeface | Use in the HQ | Bytes | SHA-256 |
|---|---|---|---|---|
| `archivo-variable.woff2` | Archivo, variable: width 62 to 125 %, weight 100 to 900 | Headlines (wide), labels and the interface | 90,096 | `4c98b9d490d1698ec95f2ff17a6c7d0e72691864c0c5d7bc2a2c161b45afe5ad` |
| `newsreader-variable.woff2` | Newsreader, variable weight 200 to 800 | Reading text | 58,152 | `2a69ec1c0fb79a464de0e19957cdb3a65b5f626d85fffd164f9de557d3a64878` |
| `newsreader-italic-variable.woff2` | Newsreader italic, variable weight 200 to 800 | Accents: your name in the greeting, "(noun)" | 64,500 | `19a83cc7ce02aab990c0f5fb8bd8f12f2f8e4f56430d5a3459521cabd852a51c` |

**Where they come from.** The files are byte-for-byte copies of the ones the website serves (`static/fonts/` in the website project, read only). The website session downloaded them once, at 07:28, with your approval. Nothing was downloaded for the HQ, and the HQ makes no network request for them.

**Licence.** SIL Open Font License 1.1, kept beside the files: `OFL-archivo.txt` (copyright 2020 The Archivo Project Authors) and `OFL-newsreader.txt` (copyright 2020 The Newsreader Project Authors). The licence allows use, bundling and redistribution with the HQ, as long as the licence stays beside the files. The fonts may not be sold on their own. Nothing was bought.

**How the HQ uses them.** `Interface/hq-facelift.css` loads them and sets their roles. `hq.css` is unchanged. The widths follow the website: headlines and large figures at 118 %, labels and codes at 125 %, the interface at 100 %. If a font can't load, the page falls back to the Mac's system fonts. The logo files are images and do not depend on these typefaces.
