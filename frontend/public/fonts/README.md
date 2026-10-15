# Local fonts

Noto Serif, Inter and Public Sans retain the fonts chosen in `frontend/DESIGN.md`.
WOFF2 variable subsets cover Latin, Latin Extended and Vietnamese. CSS `unicode-range`
loads only the subsets needed by the page; no runtime request to Google is required.

Retrieved 2026-10-15 from Google Fonts CSS2:
`https://fonts.googleapis.com/css2?family=Inter:wght@400..800&family=Noto+Serif:wght@400..700&family=Public+Sans:wght@400..600&display=swap`

Font binaries are unmodified files from `fonts.gstatic.com`. The three accompanying
OFL files were retrieved from `https://github.com/google/fonts/tree/main/ofl`
(`inter`, `notoserif`, `publicsans`). These fonts are distributed under the SIL Open
Font License, Version 1.1. Do not remove the included license notices.
