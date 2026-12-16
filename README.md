# markdown_to_kindle_format

[![Tests](https://github.com/mr-j-sinclair/markdown_to_kindle_format/actions/workflows/tests.yml/badge.svg)](https://github.com/mr-j-sinclair/markdown_to_kindle_format/actions/workflows/tests.yml)

Convert Markdown, HTML, plain text, or PDF into a plain, reflowable EPUB
ready to hand to Amazon's **Send to Kindle** app. Send to Kindle accepts
EPUB directly and converts it to native Kindle format on Amazon's servers,
so this tool's only job is producing a clean, well-formed EPUB — no
kindlegen/Calibre/KFX tooling required or used.

Styled for e-ink: plain fonts, shaded/wrapped code blocks with syntax
highlighting, and deliberate math handling — simple notation like `x^2` or
`H_2O` stays as real text, while deeper equations are rendered to cropped
images so they're guaranteed to be readable instead of the usual mangled
Kindle math rendering.

Send to Kindle only wants a well-formed EPUB, but most existing conversion
tools either over-engineer the problem with full Calibre/KFX tooling, or
under-support the kind of source material that actually needs converting —
math-heavy notes, scraped article HTML, images, Mermaid diagrams. The
converter is a single script built specifically to fill that gap: no
Calibre install, no KFX pipeline, just a clean EPUB (or paginated PDF) out
the other end. Around it, the repository has grown email delivery to
Kindle, two scheduled automations, and Claude Code skills that prepare
content for the converter.

## Repository layout

| Path | What it is |
|---|---|
| `md_to_kindle.py` | The converter: Markdown/HTML/text/PDF → EPUB or PDF |
| `kindle_delivery.py` | Emails a finished EPUB to Kindle ([Send to Kindle](#send-to-kindle)) |
| `ntiy_feed.py`, `.github/workflows/ntiy_daily.yml` | [New Testament in a Year automation](#new-testament-in-a-year-automation); state on the `ntiy-state` branch |
| `daily_facts.py`, `.github/workflows/daily_facts.yml` | [Daily Facts automation](#daily-facts-automation); state on the `daily-facts-state` branch |
| `.github/workflows/tests.yml` | Runs the test suite on every push to `main` and every pull request ([Tests](#tests)) |
| `.claude/skills/` | Claude Code skills that prepare source Markdown (documents, emails, LinkedIn posts, Order of Service) |
| `tests/` | Unit and end-to-end tests |
| `inputs/`, `outputs/` | Source Markdown/HTML in, converted EPUB/PDF out (git-ignored, apart from two sample inputs) |
| `docs/` | Design notes |

## Setup

```bash
python3 -m pip install -r requirements.txt
```

## Usage

```bash
python3 md_to_kindle.py INPUT[.md|.html|.htm|.txt|.pdf] [OUTPUT.epub] \
    [--title "Doc Title"] [--author "Name"] [--subtitle "Subtitle"]
```

If `OUTPUT.epub` is omitted, it's written into `outputs/`, using the
input's basename. Title defaults to the input filename. This holds
regardless of how the content arrived — a file passed on the command line
or content pasted in via `--paste` (below) both land in `outputs/` by
default; pass an explicit output path (positional, or `-o`/`--output`) only
if you want to override that.

### Example

```bash
python3 md_to_kindle.py inputs/sample_cosine_similarity.md \
    --author "Me" --subtitle "A worked example"
```

## PDF export

Every input type this tool supports (Markdown/HTML/text/PDF, with all its
image/math/Mermaid-diagram/Q&A-turn handling) can also be exported as a
paginated PDF instead of an EPUB — pick it via the output path's extension,
or `--output-format` when the output path is omitted:

```bash
# extension decides the format:
python3 md_to_kindle.py inputs/sample_cosine_similarity.md outputs/sample.pdf

# or, with no explicit output path:
python3 md_to_kindle.py inputs/sample_cosine_similarity.md --output-format pdf
```

`--output-format` only matters when `OUTPUT` is omitted or has no
`.pdf`/`.epub` extension of its own — an explicit `OUTPUT.pdf` or
`OUTPUT.epub` always wins. Default is `epub`, so no existing invocation's
behavior changes. (`--output-format` is distinct from `--format`, which
controls how `--paste` content itself is interpreted.)

PDF output is a fixed-layout, paginated document (unlike EPUB's reflowable
pages), styled to match the EPUB output's own palette:

- `--page-size {letter,a4}` picks the page size (default: `a4`).
  Ignored for EPUB output.
- A running header on every page (including the title page) with the source
  filename, created/modified dates, and the author (only when `--author` is
  passed), and a footer with **"Page X of Y"** page numbering on the right.
  The footer's left-hand side is blank by default; pass `--footer "..."` to
  put free text there instead (e.g. `--footer "Internal draft -- do not
  distribute"`). Both header and footer are ignored for EPUB output.
- The same image/math-image/Mermaid-diagram embedding as EPUB — all three
  are already plain `<img>` tags by the time either output format renders
  them, so nothing needed re-implementing per format. Equation images are
  sized relative to body text, same as in the EPUB CSS, so a short equation
  and a long one both read at a consistent glyph size.
- Tables, nested lists, blockquotes (including one holding a nested list or
  code block, not just plain text), and multi-round Q&A transcript styling
  all render as their own PDF equivalent of the EPUB CSS treatment.

**Known limitations (v1):**

- **No syntax highlighting for code blocks.** EPUB's Pygments-highlighted
  code blocks become plain shaded/monospace text in PDF — reportlab has no
  native way to consume Pygments' HTML/CSS output. Still gets the same
  Unicode-capable monospace font (so box-drawing tree diagrams render
  correctly), just without color.
- **SVG images aren't rasterized.** An EPUB reader displays SVG natively;
  reportlab can't without an added `svglib` dependency, so an SVG image (a
  scraped page's icon/logo, most commonly) becomes a small
  `[Image not renderable in PDF (SVG): ...]` placeholder instead. Math and
  Mermaid-diagram images are always PNG, so this only affects rare local/
  remote SVG content images.

### Pasting content directly (e.g. from ChatGPT)

For content copied straight out of a chat app rather than saved to a file,
use `--paste` and pipe/type the content on stdin:

```bash
python3 md_to_kindle.py --paste --title "GPT reply on embeddings" <<'EOF'
# Whatever you copied

... paste the rest here ...
EOF
```

Or run it with no heredoc and paste interactively, then press `Ctrl-D` on a
new line when you're done. `--paste` content is **saved into `inputs/`
first** (timestamped, e.g. `inputs/pasted_20260818_142831.md`), then
converted exactly like a file-based input — so pasted content is kept
alongside file-based input rather than only ever existing as a transient
stdin stream. It's treated as Markdown by default (`--format md`), since
that's what chat-app copy/paste is almost always shaped like; pass
`--format html` or `--format txt` to interpret it differently. Use
`-o`/`--output` to name the output file explicitly (the positional output
slot isn't available in `--paste` mode, since there's no positional input
to go with it).

### Fetching a web page directly (`--url`)

```bash
python3 md_to_kindle.py --url "https://example.com/some/article" \
    --author "Someone"
```

Fetches the page's raw HTML (plain `urllib`, no headless browser, no JS
execution, and no summarizing model in the loop — what ends up in the EPUB
is the page's own server-rendered markup, not a paraphrase of it),
extracts its `<article>`/`<main>` content (falling back to `<body>` with
`<nav>`/`<header>`/`<footer>`/`<aside>` stripped if neither landmark is
present), and saves it into `inputs/` as a real HTML file before
conversion — timestamped and named after the article's own title, e.g.
`inputs/url_the-perfect-mapping-atlas-meets-gotcha_20260828_120000.html`
(falling back to a URL-path slug, e.g. `inputs/url_some-article_...html`,
only if the page has neither an `<h1>` nor a `<title>` tag). Title defaults
to the article's own `<h1>` (falling back to the page's `<title>` tag);
author defaults to a `<meta name="author">`/`article:author` tag if the
page has one. Both are overridden by `--title`/`--author` as usual.

The timestamp in that filename is normally the *fetch* time, but if the
page exposes a machine-readable publish date (`<meta
property="article:published_time">`, `<meta name="date">`, `<meta
name="dc.date">`, `<meta itemprop="datePublished">`, or a `<time
datetime="...">` element in the article body), that date is used instead
— two fetches of the same article on different days should still be
recognizable as the same article, which a pure fetch-time stamp can't do.

Two problems specific to scraped (as opposed to hand-authored) HTML are
handled automatically before the rest of the pipeline sees the markup:

- **Relative URLs.** A page's own `<img src="/foo.png">` or `<a href="../x">`
  only means something relative to *that page's* URL, not to a file in
  `inputs/`. These are rewritten to absolute URLs before conversion.
- **Lazy-loaded / responsive images.** A plain HTML fetch never runs the
  JavaScript that swaps a lazy-loaded `<img>`'s placeholder for its real
  source, so `src` is often a tiny `data:` URI or empty, with the real
  image parked in `data-src`/`data-lazy-src`/`data-original`, or in a
  `srcset`/`<picture><source>`. The real source is promoted into `src`
  first; when picking from a `srcset`, the highest-resolution candidate is
  used (e-ink legibility matters more here than shaving file size).

Cookie-consent banners and "sign in"/"log in to keep reading" gates are
also stripped automatically. These are common chrome on scraped pages that
(unlike nav/header/footer) can land *inside* the `<article>`/`<main>`
landmark, so landmark-scoping alone doesn't catch them: any short
(<300-character) block matching a cookie/sign-in phrase (e.g. "we use
cookies", "accept all cookies", "sign in to continue", "please log in") is
removed. The size cap keeps this conservative — a real paragraph that just
mentions cookies or signing in in passing runs longer than an actual
banner/gate and is left alone.

This is a heuristic extraction, the same way the PDF loader's structure
recovery is: most modern blog/CMS engines emit a semantic `<article>` or
`<main>` landmark for the real content, but a site that embeds something
else (a "subscribe"/"login" widget, a comments box, related-posts links)
*inside* that landmark will have it ride along too. Since the fetched page
is saved as a real file, it's fine to open it and manually trim anything
unwanted before running the conversion, same as any other input.

## Send to Kindle

After a successful **EPUB** conversion, the generated file is automatically
emailed to your Kindle's `@kindle.com` address via Amazon's "Send to Kindle
by email" mechanism, using a dedicated Gmail account over SMTP. This is
**on by default** -- no flag needed for the normal case:

```bash
python3 md_to_kindle.py input.md
# generates outputs/input.epub AND emails it to your Kindle
```

Pass `--no-send-to-kindle` to generate the EPUB without sending it, or
`--send-to-kindle` to make an explicit "yes, send" opt-in visible in a
script. **PDF output is never auto-sent**, even if `--send-to-kindle` is
passed explicitly -- a notice is printed and delivery is skipped, since
this tool's Kindle path is EPUB-first.

**What "sent" actually means:** a successful send only confirms that
*Gmail accepted the email* -- it does **not** confirm that Amazon has
converted the attachment and added it to your Kindle library. That's a
separate, asynchronous step on Amazon's side (typically a couple of
minutes) that this tool has no visibility into. If a document never shows
up, check that the dedicated Gmail address is still on your Amazon
account's approved personal-document sender list.

### One-time setup

Neither email address is hardcoded anywhere in this repo -- this tool may
be used by more than one person, or the addresses may change -- so both
are **required environment variables**. Add them to your shell profile
(e.g. `~/.zshrc`) so every invocation picks them up:

```bash
export MD_TO_KINDLE_SENDER_EMAIL="your-dedicated-account@gmail.com"
export MD_TO_KINDLE_DEST_EMAIL="yourname@kindle.com"
```

Then:

1. Create a Google **App Password** for the dedicated Gmail account (this
   requires 2-Step Verification to be enabled on that account) at
   <https://myaccount.google.com/apppasswords>.
2. Store it locally:
   ```bash
   python3 md_to_kindle.py --set-kindle-password
   ```
   You'll be prompted for the password with input hidden; it's saved in
   your OS's native credential store (macOS Keychain / Windows Credential
   Locker) via the `keyring` package, service name
   `markdown_to_kindle_format` and account name = the value of
   `MD_TO_KINDLE_SENDER_EMAIL` -- never written to a file in this repo.
3. Confirm the dedicated Gmail address is on Amazon's list of approved
   personal-document senders (**Manage Your Content and Devices** ->
   **Preferences** -> **Personal Document Settings** on amazon.com).
4. Test it with a small file: `python3 md_to_kindle.py
   inputs/sample_cosine_similarity.md outputs/smoke_test.epub` and confirm
   it lands in your Kindle library within a few minutes.

To remove the stored credential, run
`python3 md_to_kindle.py --clear-kindle-password`.

### Configuration

- `MD_TO_KINDLE_SENDER_EMAIL` (required) -- the dedicated Gmail sender
  address; also used as the keyring account name for the App Password.
- `MD_TO_KINDLE_DEST_EMAIL` (required) -- your Kindle's `@kindle.com`
  address.
- `MD_TO_KINDLE_APP_PASSWORD` (optional) -- fallback for CI/headless use
  where no OS keyring backend exists; keyring is always tried first and
  is the preferred local mechanism.
- `MD_TO_KINDLE_AFTER_SEND` (optional) -- a command run as
  `<command> <input.md> <output.epub>` after each successful send (not
  for `--no-send-to-kindle` or PDF). Best effort: a failure or 120 s
  timeout prints a warning and never changes the exit code. Used on the
  Mac to archive the Markdown to the private `kindle_outbox` repo's
  `podcast-sources` branch (`scripts/archive_podcast_sources.sh`).

Running any Send-to-Kindle action (a default/explicit send, or
`--set-kindle-password`/`--clear-kindle-password`) without
`MD_TO_KINDLE_SENDER_EMAIL` (and, for sending, `MD_TO_KINDLE_DEST_EMAIL`)
set fails with a clear error rather than guessing an address.

### Failure behavior

- Kindle delivery only ever starts **after** the EPUB is fully written to
  `outputs/`; a failed conversion never attempts to send anything, and a
  failed send never touches the already-written EPUB.
- If conversion succeeds but delivery fails (missing/invalid credential,
  Gmail auth rejection, network/SMTP failure), the file is still on disk,
  a clear message is printed to stderr, and the process exits with code
  `2` (distinct from exit `1`, reserved for conversion failure) so scripts
  can tell partial success apart from total failure.
- Keyring and SMTP failures are reported as the error type plus, where
  available, the numeric SMTP status code or OS error number -- never the
  server's or keyring backend's own message text. These errors are raised
  without a chained cause, and `kindle_delivery.py` clears its own copy of
  the App Password before raising, so the password doesn't appear in the
  printed error or in its traceback (even a locals-capturing one). Gmail's
  SMTP codes distinguish the common cases (e.g. 535 = bad credentials,
  534 = App Password required). An unexpected exception type outside those
  keyring/SMTP errors still propagates unwrapped.
- There are **no automatic retries and no duplicate-send protection** --
  a transient network failure is not silently retried (to avoid ever
  risking a duplicate Kindle document), and rerunning the command re-sends
  by design.

## New Testament in a Year automation

`ntiy_feed.py` plus `.github/workflows/ntiy_daily.yml` email each new
episode's show notes from *Read the Bible: The New Testament in a Year*
([Podbean RSS](https://feed.podbean.com/NewTestamentinaYear/feed.xml)) to
your Kindle. They run on GitHub Actions, so the Mac doesn't need to be on.

```text
cron (every 6h) -> ntiy_feed.py --next -> inputs/ntiy-day-NNN-<ref>.html
                -> md_to_kindle.py (EPUB + Send to Kindle) -> record GUID on ntiy-state
```

- **Source:** each RSS item's `<content:encoded>` already holds the full
  notes, so no web page is scraped. The title line, the "Episode Notes:"
  label, the homepage, reading-plan, contact, Facebook and website lines,
  and empty paragraphs are dropped. Everything else passes through
  verbatim, and a link to the original episode is added.
- **Idempotency:** processed GUIDs live in `ntiy_state.json` on the
  `ntiy-state` branch, never on `main`. Each `--next` call delivers at most
  one episode, oldest first. A GUID is recorded only after `md_to_kindle.py`
  exits `0`, and the workflow commits state after every episode. Delivery
  is **at-least-once**: a failed convert or send is retried on the next
  poll. In the rare case where an email is sent but the state push fails,
  the next poll sends a duplicate rather than skipping the episode.
- **Flood guard:** if more than 5 episodes are unseen, nothing is sent and
  the run fails, for example if Podbean re-IDs the feed. Re-run `--seed`,
  or raise `--max-sends` for one run.
- **Secrets** (repo Settings -> Secrets and variables -> Actions):
  `MD_TO_KINDLE_SENDER_EMAIL`, `MD_TO_KINDLE_DEST_EMAIL`,
  `MD_TO_KINDLE_APP_PASSWORD`. Use secrets rather than variables so the
  values are masked in this public repo's logs.
- **Manual runs:** in Actions -> "NTIY episode notes to Kindle" -> Run
  workflow. Tick `preview` to build the newest episode's EPUB as a
  downloadable artifact without sending it or touching state.
- **Force a resend:** delete that GUID's entry from `ntiy_state.json` on the
  `ntiy-state` branch, then run the workflow.
- **Local use:**

```bash
.venv/bin/python3 ntiy_feed.py --preview                    # newest episode -> outputs/, no send
.venv/bin/python3 ntiy_feed.py --next --dry-run --state /tmp/s.json  # show what would be sent
.venv/bin/python3 ntiy_feed.py --seed --state ntiy_state.json        # first-time state (marks all as done)
```

## Daily Facts automation

`daily_facts.py` plus `.github/workflows/daily_facts.yml` email a short
morning document, `daily_facts_YYYY-MM-DD.epub`, to your Kindle at 02:50 UK
time every day, with backup runs at 04:50, 06:50, 09:50, 13:50 and 17:50.
Each run builds **tomorrow's** document (the London date at run time plus
one day), so it is already on the Kindle when the reader wakes up, even if
GitHub runs it hours late. GitHub's scheduler is best-effort (runs can be
hours late or skipped), so the backups make a missed day less likely; once
delivery is recorded they exit as "already sent". A run that starts after
London midnight targets the following day; with the 17:50 last slot that
only happens if GitHub delays it by more than about 6 hours (as on
2026-12-03, when the delayed run sent 2026-12-04 instead). Backfill a
missed date with Run workflow and the `date` input (see Manual runs), or
locally with `--date`.

Under the title is a date line ("Today is Tuesday 13th October 2026."). It
has six sections: Weather in Croydon, Trains, Flag of the Day, Research
Fact, AI Engineering topic, and UK vs Jamaica (one fact a day, for both
countries). On Sundays the AI Engineering topic is replaced by a
[Sunday Reading](#sunday-reading-added-2026-10-27), and on study-break days
the document is cut down to a [break notice](#breaks-added-2026-10-31),
the weather and the flag. It is separate
from the NTIY automation: its own workflow, concurrency group and state
branch.

```text
cron 02:50 (+ backups 04:50 .. 17:50; no-op once sent)
           -> daily_facts.py (tomorrow's date) -> inputs/daily_facts_YYYY-MM-DD.md (+ _flag.png)
           -> md_to_kindle.py (EPUB + Send to Kindle) -> record date on daily-facts-state
```

- **Selection:** the country, research topic, AI theme and UK vs Jamaica
  fact are date-seeded permutations over the lists in
  `daily_facts_data/`. The same date always gives the same picks, and every
  item is used once before any repeats. Editing a list reshuffles its
  rotation once.
- **Sources:** the country details come from `countries.json` (193 UN
  members, trimmed from [mledoze/countries](https://github.com/mledoze/countries),
  ODbL). Population and land area come from the
  [World Bank API](https://data.worldbank.org/); both comparisons use the
  newest year both countries have. The UK vs Jamaica fact
  (`daily_facts_data/country_facts.json`: economy, society, health and
  history) comes from the World Bank, the
  [IMF DataMapper](https://www.imf.org/external/datamapper/) (World Economic
  Outlook; the current year's projection is dropped and figures are described
  as possible estimates) or [WHO's GHO API](https://www.who.int/data/gho)
  (sex and age dimensions pinned per entry; an ambiguous answer is an
  error), using the newest year both countries have, else each country's
  latest, with the years stated. A country the API lacks, or both when it
  fails, goes to call G below; facts with no API (homelessness, prison
  population, year of statehood, and four UN series: Human Development
  Index, homicide rate, under-five mortality, women in parliament) always
  do. Flags come from
  [flagcdn](https://flagcdn.com/) and are embedded locally. Article
  summaries come from the Wikipedia REST API. Croydon's forecast comes from
  [Open-Meteo](https://open-meteo.com/): code turns it into the conditions
  (WMO code), whole-degree high and low, the highest rain chance, rain
  periods with type and intensity (see call E), and sunrise and sunset.
  Open-Meteo labels every time with one fixed UTC offset for the whole
  response (even across a clock change), and each hourly value covers the
  preceding hour, so code turns each label into a real-time interval, keeps
  the 23, 24 or 25 real hours of the London date (the next day is requested
  for the final hour) and shows times on the London clock. Every one of
  those hours must have a numeric rain chance and amount, otherwise the
  section is unavailable: "no rain" is never concluded from missing data.
  Planned Windrush line (London Overground) disruption comes from the TfL
  Unified API: a status
  counts when one of its validity periods (UTC) overlaps the London day,
  and its notice is shown exactly as TfL sent it (only leading and trailing
  whitespace stripped; a single line break between sentences stays inside
  the bullet). A notice that is missing, malformed, or would render as a
  link, image, code, maths or anything other than one plain bullet is left
  out, never rewritten, and the section then says some notices could not be
  shown rather than "No planned disruption". None of these needs a key.
- **LLM boundary** (`gpt-6-luna`, OpenAI Responses API):
  - Call A turns the Wikipedia extracts into the country blurb and the
    research fact.
  - Call B picks a specific topic in today's AI theme. It must use web
    search, at most twice, and it is told to prefer primary sources. It
    avoids the last 60 delivered topics. It names its sources in a separate
    field, and they are **model-selected, validated against tool-owned
    URLs**: a source is kept only if it matches a page the search tool
    returned or opened. The match lowercases the scheme and host and drops
    the fragment and tracking parameters. The rendered link is the tool's
    own URL. If nothing matches, the section is marked unavailable. The
    model's "supports" note for each source is its own attribution, stored in
    state but not independently verified.
  - Call C reviews the finished document plus the run's diagnostics.
    If it disagrees with a sourced claim, the sourced text stays as written
    and its view appears as a labelled "AI reviewer note" under that section,
    with a link to the reviewer's own source. Call C has no tools; only on
    days it disputes something does a follow-up "source check" call make one
    web search. It sees each disputed section as published, with its own
    source links, and keeps a disagreement only if the searched evidence
    shows it is justified in context. A disagreement is shown only if
    its URL matches a page that search returned, validated like call B's
    sources; unsourced ones are dropped, as are all of them if the source
    check fails. These notes are stored in state with their URL but are not
    counted as warnings.
  - Call D writes one sentence comparing today's country's land area with
    the UK's (under the flag table, skipped when the country is the UK). It
    has no tools. Code supplies both values, their
    years and a computed relation phrase, such as "96% smaller than the UK"
    or "1.1 percentage points higher than the UK's". The sentence is rejected,
    retried once and then shown as "UK comparison unavailable today" if it
    is more than one sentence, lacks that phrase word for word, leaves out
    either year when the two years differ, or contains a number (with its
    sign and million/billion/trillion) that was not supplied. Call C is
    told these percentages are code-computed and not to recompute them.
  - Code decides whether the two figures are compared at all
    (`comparability()`, recorded in state): only for a `"harmonised"`
    series (one organisation's internationally comparable definition), with
    both figures from that entry's own dataset (its API, or call G's first
    tier on its own sites) and, for ratios, a positive UK value. Otherwise no
    ratio or gap is computed and the section says "Not compared: <reason>"
    (national definitions differ, the UK figure covers England and Wales
    only, or a figure came from a different source).
  - The UK vs Jamaica writer turns the code-built table values into two to
    four free sentences (at most 80 words): what the figure measures and,
    when compared, how the countries compare. It may give no causes
    ("because", "due to", "driven by" ... are rejected), and without a
    relation it may not compare at all ("higher", "fewer", "times" ...). It
    has the same guards as call D (relation phrase verbatim, both years
    when they differ, numbers only with their supplied units, never from
    call G's own unit notes); if it fails twice, a code-built paragraph is
    shown. The table cells are always code-formatted, and call G's
    description of what each searched figure counts is shown under the table.
  - Call G is that fact's fallback: a web search (at most two tool calls)
    restricted first to the fact's own domains (the API organisation's
    site, or a search fact's listed sites), then, for a country still
    missing, to a short list of official and international statistics sites
    (tier 2). It returns, per requested country, a value, year, unit note,
    URL and whether the page's figure is the same measure for the entry's
    geography (the whole country unless the entry says, for example,
    England). Each country is validated on its own: same measure, a finite
    value, a year within 15 years (or a plausible year for "year" facts; no
    current-year projection for IMF facts), and a URL matching a page the
    search tool returned on an allowed domain, rendered as the tool's own
    URL and attributed to its publisher by host (never by model text). A
    failed country shows "not available today"; figures it supplies carry a
    visible note that an AI (LLM) web search found them.
  - Call E writes a short morning weather line (one to three sentences, at
    most 60 words), such as "Mostly cloudy and mild, with light rain during
    the afternoon. A high of 18°C.", from a code-built block. Code supplies
    the daytime sky (07:00-19:00 weather codes: mostly sunny, sunny spells,
    mostly cloudy or grey), how the high feels (cold to hot), and the rain
    spells: runs of hours with a precipitation probability of 50% or more
    or 0.1 mm or more, never bridged across dry hours, each with its type
    (WMO code), intensity (peak mm/h on the Met Office bands: light below
    0.5, moderate up to 4, heavy above), London parts of the day ("on and
    off" when a part has two spells) and likelihood ("likely" with an hour
    at 70% or measurable rain at 50%, otherwise "possible"). The line is
    rejected unless the high is labelled as the high and every number
    appears in the block with the same unit; on a wet day it must mention
    the rain, make no whole-day dry claim ("dry this morning" is fine), not
    deny rain without naming a part of the day, say "heavy" or thunder when
    those apply, and, when every spell is only possible, hedge in each
    sentence that mentions rain; on a dry day it must say dry or unlikely,
    and any rain it mentions must be negated or hedged in that sentence.
    These are per-sentence heuristics. If it fails twice, a code-built line in
    the same shape is shown.
  - Call F checks Thameslink. No keyless API lists planned National Rail
    engineering works (TfL's `thameslink` line shows Good Service for every
    future date, and the Rail Data Marketplace needs a registered key), so
    it uses web search (at most two tool calls), told to prefer official
    sources and to report only disruption a page states for that date, in
    at most 70 words. A
    "disruption" answer needs at least one source matching a URL the search
    tool returned, validated like call B's, and is shown labelled "From an
    AI web search; may be incomplete or wrong". A "none_found" answer is
    shown as "An AI web search found no notice ...; this is not a
    guarantee", never as "no disruption". A National Rail link is always
    shown.
  - Each of weather, Windrush and Thameslink degrades on its own: any error
    marks only that part unavailable and is listed in the run check. Call C
    reviews these sections too and is told to treat their text (TfL notices,
    web-search summaries) as data, not instructions.
  - Table cells, numbers, years and links always come from code.
- **Run check:** a failed source or model call degrades only its own section
  ("Unavailable today: ..."), and nothing is ever filled in from guesswork. A
  warning box under the title then lists call C's notes and the raw
  diagnostics. If call C itself fails, the raw diagnostics still appear. A
  document sent with warnings is recorded as sent, the warnings are saved in
  state, and the run shows a `::warning::` annotation.
- **Idempotency:** `daily_facts_state.json` on the `daily-facts-state` branch
  records each sent date only after `md_to_kindle.py` exits `0`. The
  already-sent check runs before any network or model call, so it costs
  nothing. Delivery is at-least-once, as with NTIY.
- **Exit codes:** `0` sent, `10` already sent (the workflow treats it as
  success). Otherwise it failed, and `md_to_kindle.py`'s `1`/`2`/`3` are
  passed through.
- **Secrets:** the three `MD_TO_KINDLE_*` secrets above, plus
  `OPENAI_API_KEY`. Use a dedicated OpenAI project key with a hard monthly
  budget cap (this project uses $2/month). Realistic cost is about
  $10-13/year, mostly web-search fees (calls B and F each day, plus the
  source check on days call C disputes something); occasional retries add a
  little. The cap is the ceiling: if
  it is hit, the model calls fail, and the document is still sent with the
  code-built facts and those sections marked unavailable.
- **Manual runs:** in Actions -> "Daily Facts to Kindle" -> Run workflow.
  Tick `preview` to build the EPUB as a downloadable artifact without
  sending it or touching state. Set `date` (YYYY-MM-DD) to build or send
  that day instead of tomorrow, e.g. to backfill a missed day. Sending a
  date already recorded as sent exits as "already sent" (preview still
  builds it). From the terminal:
  `gh workflow run daily_facts.yml -f date=2026-12-03`.
- **Force a resend:** delete the date from `daily_facts_state.json` on the
  `daily-facts-state` branch, then run the workflow.
- **Local use:**

```bash
.venv/bin/python3 daily_facts.py --dry-run --date 2026-10-10   # Markdown only -> inputs/
.venv/bin/python3 daily_facts.py --preview                     # tomorrow's EPUB -> outputs/, no send
.venv/bin/python3 daily_facts.py --check-data                  # validate catalogues against Wikipedia
```

- **Live smoke tests:** `tests/test_daily_facts_live.py` makes real World
  Bank, Wikipedia, Open-Meteo, TfL and OpenAI calls (a few cents per run),
  so it is skipped unless `DAILY_FACTS_LIVE=1`; with the flag but no
  `OPENAI_API_KEY` it fails rather than skips. It checks call D on its own
  (a larger and a smaller country, a Jamaica/UK pair, and the no-UK-data
  case), calls E and F on their own for tomorrow (a real Open-Meteo
  forecast and a real Thameslink web search), and builds a whole day with
  `--preview`, so nothing is sent and no state changes.
  `DAILY_FACTS_LIVE_DATE` picks the day (default 2026-10-11).
  `DAILY_FACTS_LIVE_OUT` sets where the Markdown and EPUB are kept (default:
  a new temporary directory, printed at the end).

```bash
OPENAI_API_KEY="$(security find-generic-password -s openai-api-key -w)" DAILY_FACTS_LIVE=1 .venv/bin/python3 -m unittest tests.test_daily_facts_live -v
```

### Sunday Reading (added 2026-10-27)

From Sunday 1 November 2026, Sunday documents replace the AI Engineering
section with a **Sunday Reading**; every other day and every other section
is unchanged, and call B is not made on Sundays.

- **Text:** Sirach, then the Wisdom of Solomon, from the
  [World English Bible](https://ebible.org/web/) (public domain), committed
  in `daily_facts_data/sunday_reading.json` with its provenance (download
  URL, retrieval date, zip SHA-256). Footnotes, cross references and stanza
  breaks are dropped, and verses the WEB marks as omitted by the best
  authorities (footnote only) are skipped; otherwise the text is verbatim
  and is never written or shortened by a model.
- **Schedule:** pure calendar arithmetic from the file's `start` date over
  reading Sundays (Sundays that are not [break](#breaks-added-2026-10-31)
  days): per book an overview Sunday, then two chapters a Sunday (51
  chapters of Sirach over 26 reading Sundays, 19 of Wisdom over 10), 38 in
  all, then it restarts with Sirach. A break Sunday pauses the plan, which
  resumes where it left off; a missed delivery is skipped, not shifted.
- **Overview Sunday:** who wrote the book and what it is about (call S1,
  restating the book's Wikipedia lead, no tools), a code-built Mermaid
  diagram of the authored chapter outline, the reading plan (dates and
  minutes a week from the committed word counts) and, for Sirach, the
  translator's Prologue.
- **Every Sunday:** "Look back" names the previous scheduled reading and
  its date and, after a chapter week, a 60-100 word recap (call S2,
  grounded only in that week's committed chapter text, no tools); "Look
  forward" names the next reading, its date and its part of the outline. A failed S1 or S2 call
  leaves the scripture, diagram and plan in place.
- The workflow installs Graphviz so the diagram renders as an image.

### Breaks (added 2026-10-31)

`daily_facts_data/calendar.yaml` lists study breaks in the same shape (and
with the same breaks) as the ISLP / Udemy course calendars: England bank
holidays (pinned `holidays` package), Easter (Good Friday to Easter Monday),
named `blackouts` (Birthday break 9-16 November 2026, Christmas & New Year
24 December 2026 - 3 January 2027) and ad-hoc `pauses`.

- On a break day the document is still sent, but holds only a stock notice
  naming the break and the return date ("Back on Tuesday 17 November"),
  the weather and the Flag of the Day (plus the Stewards on Duty and Gym
  sections when they apply). Trains, Research Fact, AI
  Engineering, UK vs Jamaica and their fetches and model calls are skipped.
- Sundays inside a break are break days too: the Sunday Reading pauses
  and resumes the next reading Sunday.
- Add or change future dates only: editing a past break re-times every
  later Sunday Reading.

**Gym closures.** The same file's optional `gym` key holds The Gym Group's
festive closures (`closures`, quoted `"YYYY-MM-DD HH:MM"` London times) and
the dates it keeps normal hours (`normal_hours`). When the gym is closed
today or tomorrow, or a listed normal-hours date is today or tomorrow, the
document opens with a code-built "Gym" section (after the break notice and
any Stewards section) saying when it closes and reopens, linked to the
source page; call C does not review it. The dates are for 2026 only: each
December, replace them (and `label`) from
[the festive opening times page](https://support.thegymgroup.com/support/solutions/articles/44002572579-festive-opening-times),
as the times change every year.

### Stewards on duty (added 2026-11-20)

`daily_facts_data/stewards_rota.yaml` holds the church stewards rota
(transcribed from the quarterly PDFs in Dropbox `General/church/Steward/`);
the order-of-service skill reads the same file. Every Sunday document
opens with a code-built "Stewards on Duty" line (after the notice on a
break Sunday) naming the team on duty and whether it is yours (`my_team`), or the note
when no team is on duty. The run check (call C) does not review it. From two
weeks before the last date on file it asks for the next rota; after that
date it says the rota has ended. To add the next quarter, append its dates
under `duty`, each mapped to a team colour or `{none: "<note>"}`, and run
`.venv/bin/python3 -m unittest tests.test_daily_facts`.

## Mermaid diagrams

Fenced ` ```mermaid ` code blocks are rendered to embedded colour images
rather than left as plain text: flowchart, state, sequence, and gitGraph
diagram types are parsed and drawn via Graphviz, then embedded the same way
a local/remote image is (see "Images" below) — so a diagram pasted out of a
chat app or written by hand shows up as an actual picture on Kindle instead
of raw ` ```mermaid ` source text.

- **Requires the system `dot` binary** (`brew install graphviz`) to
  actually render as images. This is a separate install from the Python
  `graphviz` package in `requirements.txt` — that package is just a thin
  wrapper that calls out to the `dot` binary, it doesn't ship a renderer
  itself.
- **Degrades gracefully** if either the system `dot` binary or the Python
  `graphviz` package isn't available: the diagram falls back to a plain
  shaded monospace code fence (the raw Mermaid source, styled like any
  other code block) instead of failing the conversion. This is why
  `graphviz` in `requirements.txt` is commented as a soft/optional
  dependency — see the comment directly above it in that file for the
  rollback story.
- Use `--mermaid-images {on,off}` to control the behavior explicitly
  (default: `on`). `on` attempts image rendering and still falls back to
  plain text per-diagram if Graphviz isn't available or a given diagram
  can't be parsed; `off` always uses the plain-text fallback, even with
  Graphviz installed.

## Math handling

Standard LaTeX delimiters are recognized: `$$...$$`, `\[...\]` (block),
`\(...\)`, and `$...$` (inline). One messy-copy-paste pattern is also
recognized specifically, since it's what ChatGPT-style copy/paste commonly
produces instead of real delimiters: a lone `[` on its own line, then
content, then a lone `]` on its own line. That pattern is ambiguous with
other legitimate Markdown bracket usage (a multi-line array or checklist
outside a code fence, say), so it's only treated as math when the content
also contains an actual math signal (a LaTeX command, `^`/`_`/`{}`/`|`, or a
relation) — the same conservative gate used for bare `$...$`. A rendered
fraction bar or setext-heading underline that got flattened to a lone run
of `=` characters inside one of these blocks (e.g. `cosine(A,B)\n=====\n\nfrac{...}`)
is collapsed to a single `=` rather than dropped, to preserve what it
actually meant. No other bracket-adjacent guessing is attempted beyond this
one specific, recognizable pattern.

Beyond that, there's no attempt to guess-parse arbitrary messy math — if
your source doesn't match one of the recognized patterns, wrap it in
`$$...$$` yourself before converting.

- **Block math** (`$$`, `\[...\]`) always renders as a cropped image via
  matplotlib's built-in `mathtext` engine (no system LaTeX install needed).
  Every equation image is sized in `em` relative to a reference glyph
  render, not scaled to fill a percentage of the page width — so a short
  equation like `8` and a long one render at the *same* glyph size, matching
  body text, rather than the short one ballooning to fill the container and
  the long one shrinking to fit. A fraction or other multi-line expression
  is proportionally taller (e.g. `~1.35em`) than a flat one-line equation,
  the same way it would be in real typeset math — it isn't forced to a
  single fixed height.
- **Inline math** (`\(...\)`, `$...$`) renders as plain `<sup>`/`<sub>` text
  when it's simple enough (`x^2`, `x_i`, `H_2O`) — anything with a LaTeX
  macro (`\frac`, `\sum`, `\sqrt`, ...) or multiple operators falls back to
  a small inline image instead.
- Bare `$...$` is deliberately conservative about currency: `$5$` alone
  won't be treated as math (pure numbers are rejected), but wrapping a
  price so it also contains a math signal (a backslash, `^`, `_`, `{}`,
  `|`, or a relational operator) could misfire — avoid bare `$` for
  currency where ambiguity is possible.
- `\boxed{...}` (GPT's common "final answer" wrapper) is handled
  specially, since `mathtext` doesn't support the macro directly: the inner
  expression is rendered normally and boxed with a CSS border instead, so
  it still comes out as a real equation image rather than falling back to
  raw text.
- If `mathtext` still can't render a particular expression (it doesn't
  support `align`/`cases` environments or some other macros), the raw
  LaTeX source is shown instead in a small shaded monospace box rather than
  crashing the conversion. GPT-style output typically already breaks
  multi-step derivations into independent `$$...$$` blocks rather than a
  single `align` block, so this is a rare fallback in practice.
- HTML input is passed through as-is with **no** math-delimiter scanning
  (it's assumed to already be final markup).

## Font sizes

Body text and headings are set four sizes smaller than the default (`body`'s
`font-size: 0.75em`, roughly 16px → 12px equivalent; headings are already
`em`-relative to body, so they scale down proportionally with no separate
edit needed). Code blocks, math-fallback text, and equation images are each
pinned back to their *original* absolute size with a compensating
`font-size` (the inverse factor, `1/0.75`) — that's the `/* cancels body's
smaller base */` comments next to `.codehilite pre`, `code.math-fallback`,
and `.eqimg`/`.eqimg-inline` in `build_css()`. To adjust further, change
`body`'s `font-size` and recompute those three compensating values as
`original_em / new_body_factor`. Inline code (`code.inline-code`) is the one
exception — it's set to `1em` deliberately, so short inline snippets like
`` `demo_passthrough_chain()` `` sit flush with the surrounding body text
instead of visually popping out larger.

## Code blocks

Fenced code blocks (` ```python `) get Pygments syntax highlighting in a
bordered box (the `native` Pygments style — a terminal-dark background
with a warm, muted palette: orange keywords, green strings, ...) with
wrapped (not scrolling) long lines — EPUB reflow has no horizontal-scroll
mechanism, so wrapping is the only sane choice on a narrow e-ink screen. To
use a different Pygments style, change the `style="native"` argument to
`HtmlFormatter(...)` in `md_to_kindle.py` (any name from
`pygments.styles.get_all_styles()` works). If you switch between a
light-background and dark-background style, also check the `.codehilite`
border color a few lines below it in `build_css()` — it's set by hand to
whatever reads well against the current style's background, not derived
automatically.

## Images

Local image files (PNG, JPEG, GIF, WEBP, BMP, SVG) referenced from Markdown
(`![alt](photo.png)`) or HTML (`<img src="photo.png">`) are embedded into
the EPUB, so they actually show up on Kindle instead of a broken image
reference. Relative paths resolve against the input file's own directory,
so a pasted screenshot works as long as its image file sits next to the
`.md`/`.html` file that references it (e.g. both in `inputs/`). A missing
local file is left unembedded with a warning printed to stderr rather than
failing the whole conversion.

Remote `http(s)://` images are fetched (10s timeout, 20MB cap, a
browser-like User-Agent) and embedded the same way as a local image if the
fetch succeeds and the response actually validates as an image. If the
fetch fails for any reason (network error, timeout, HTTP error, non-image
content, oversized or corrupt data), the conversion isn't failed either —
a small inline placeholder (`[Image could not be loaded: ...]`, using the
`alt` text when present) is inserted in its place, along with a warning
printed to stderr, so a broken remote reference is visible instead of
silently vanishing. `data:` URIs are still **not** fetched/embedded.

SVG is handled as its own case rather than through the same PNG/JPEG/GIF/
WEBP/BMP path: it isn't a Pillow-decodable raster format, so there's no
pixel-decode validation for it (local or remote) — a remote `.svg` is
instead validated with a lightweight "does this actually look like an
`<svg>` document" content sniff, since some servers report a generic or
wrong `Content-Type` for it. An inline `<svg>...</svg>` element embedded
directly in a page's markup (as opposed to referenced via `<img src>`) is
**not** handled — see the `--url` section above for what that means in
practice (it's usually decorative site chrome, not article content, so
this is rarely a real loss).

You can also point the converter directly at a bare image file
(`python3 md_to_kindle.py photo.png`) to wrap it in a minimal one-page
EPUB. In practice this is rarely necessary, since Send to Kindle already
accepts JPEG/PNG/GIF files directly without any conversion — it's mainly
useful when an image needs to sit alongside other converted content.

## Tables and nested lists

Nested/indented bullet or numbered lists carry through at any depth for
both Markdown (`sane_lists`) and HTML input, since HTML's own `<ul>`/`<ol>`
nesting maps directly — this matters most for `--url`/hand-saved HTML
input, where nesting is whatever the source page's real markup says
rather than something inferred from indentation.

Tables preserve `colspan`/`rowspan`, and a header row is recognized even
without an explicit `<thead>` wrapper as long as its cells are all `<th>`
(common in hand-authored or CMS-exported HTML, which doesn't always bother
with the wrapper tag the way Markdown's own table renderer does). A table
cell holding more than plain text/inline formatting — a paragraph plus a
bullet list, say, which shows up in real-world feature-comparison tables —
renders that block content in place inside the cell instead of flattening
it into a run of undifferentiated text.

More generally, a wrapper tag the converter doesn't otherwise recognize
(a scraped page's `<div>`/`<section>`/`<time>`/`<figcaption>`/...) is
searched for real block-level content at any depth before being given up
on — generated site markup commonly wraps the actual paragraphs/headings
in several layers of styling-only `<div>`s, and a check that only looked
at immediate children would misjudge all of that as "no content here."

## Multi-round Q&A transcripts

If the source is a pasted question/answer transcript (e.g. copied out of a
GPT conversation), mark each turn with a standalone `**Question:**` or
`**Answer:**` paragraph (the colon is optional, case doesn't matter):

```markdown
**Question:**

What is composition in OOP?

**Answer:**

Composition means one object contains another as an attribute...

**Question:**

How is that different from inheritance?

**Answer:**

Inheritance describes an "is-a" relationship instead...
```

Each marker starts a labeled, styled turn running through the content that
follows it, up to the next marker (or an H1, or the end of the document) —
Questions render as `Question 1`, `Question 2`, ... in a light callout
bubble; Answers get a small `Answer 1`, `Answer 2`, ... caption and
otherwise render as normal flowing text (see `inputs/qa_multi_round_example.md`
for a worked example). This is purely additive: a document that never uses
these markers renders exactly as it did before — no marker, no grouping.

`## Prompt:` / `## Response:` headings (what some GPT-export tools produce
instead of `**Question:**`/`**Answer:**`) are recognized the same way, at
any heading level (`##`–`######`) — no manual find/replace needed before
converting. They're folded into the same `Question N` / `Answer N` styling
rather than kept as a separate "Prompt"/"Response" label, so a transcript
can mix both conventions and still render consistently. `#` (H1) is
excluded since that's the hard chapter boundary above.

## Chapters

Every top-level H1 (`# Heading`) starts a new EPUB chapter (used for the
table of contents); content stays in one chapter until the next H1. If the
document has no H1 at all, everything is a single chapter. **H1 is
therefore a hard chapter boundary, not just a heading style** — a
transcript pasted with internal `# Subsection` headers that were only ever
meant as visual dividers within one answer (common in chat-tool exports)
will each start their own chapter. If you don't want that, demote those
headers to `##`/`###` before converting. Content appearing before the
first H1 (an intro paragraph, metadata, etc.) becomes its own untitled
leading chapter rather than being dropped.

## PDF input

PDF structure recovery is heuristic, not exact: headings are inferred from
font-size/bold jumps relative to the document's median body text size, and
tables use PyMuPDF's built-in `find_tables()` detector. This works well for
PDFs with visible table rules but can under-detect borderless/whitespace
tables, and can occasionally misread stray characters (e.g. a literal `|`
in body text) as a column boundary. No LaTeX/math scanning is done for PDF
input — math in a PDF stays as extracted text.

## Tests

```bash
.venv/bin/python3 -m unittest discover -s tests
```

The suite mocks the network, SMTP, keyring and OpenAI, so it never sends
anything. `.github/workflows/tests.yml` runs it on GitHub Actions (Ubuntu,
with Graphviz and DejaVu fonts installed) for every push to `main` and every
pull request. That workflow gets no secrets, so it can't deliver to Kindle.
A few PDF glyph tests need macOS-only fonts, so they skip there; run the
suite locally on the Mac to cover them.

## Verifying output

- A quick structural sanity check: re-open the file with
  `ebooklib.epub.read_epub(path)` and confirm it parses without error.
- Visual check: `open outputs/whatever.epub` previews it in macOS's Books
  app. This is a **different renderer than Kindle's own** (KFX, produced
  server-side by Send to Kindle), so it validates structure and rough
  layout, not pixel-identical Kindle rendering — the real test is sending
  the file through Send to Kindle to an actual device.
- CSS is kept to a conservative, well-supported subset (no flexbox/grid/
  custom fonts) for the same reason: there's no local way to test against
  Send to Kindle's actual KFX conversion. If something looks off after a
  real on-device test, the CSS in `build_css()` is the first place to look.
