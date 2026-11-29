# Make your own: rain and snow hexagons for your country — design

Date: 2026-11-29 · Owner: Emma Pidduck · Repo: `piddy376/30dmc2026` (public)

## Intent

The Day 20 hexagon videos (Italy rain, Alps snow) did well. Emma wants others to make their own
and post them, so the idea spreads. Her LinkedIn post gets a comment, "want to make your own?",
linking to a page where anyone picks their country and downloads today's video.

Success is that loop: click, pick country, pick rain or snow, get an MP4 on a phone in seconds,
post it, and the video itself leads the next person back to the page.

## Goals

- One public page on the existing book site (`https://piddy376.github.io/30dmc2026/`).
- Country menu: ECMWF's 35 Member and Co-operating States.
- Rain/snow toggle, then an instant MP4 download of the latest IFS 9 km run, +0 to +240 h.
- Videos refreshed automatically every day, no manual step.
- Every video carries its own way back: QR code + short URL to the page, ECMWF logo, CC-BY
  attribution, and the "not an official ECMWF product" caveat, all burned into the frames.

## Non-goals

- Countries outside the 35 MS/CS (decided by Emma).
- Viewer-side customisation (mode, colours, theme, region drawing). One look per day.
- Rendering in the browser (approach B, rejected below).
- Any account, login, or server we have to run.
- GitHub Releases for the videos (rejected: Zenodo webhook, no CORS).

## Anti-goals (would be a failure even if it works)

- A video that misleads: wrong country outline, stale run shown as today's, or a snow video of
  a dry country that looks broken rather than "no snow this run".
- A video that reads as an official ECMWF forecast product once it travels without the page.
- Slow or flaky on a phone. Most LinkedIn clicks are on phones.
- Breaking the book's existing deploy.

## Constraints

- Data: ECMWF Open Data, IFS HRES `oper`, `resol="0p1"`, 00 UTC run (my call: one run per day;
  00 UTC is complete by ~08 UTC). Steps 0–144 by 3 h, 150–240 by 6 h. `tp` for rain, `sf` for
  snow. CC-BY-4.0 attribution required.
- Country list and outlines: reuse exactly the 35-name list and Natural Earth 10m
  `admin_0_countries` `ADMIN` names from `calendar/page_december.py:37-43`, including the
  Morocco / Western Sahara cut at 27.67° N used on the calendar pages. Drop far-flung islands
  as `day20_hexagons_italy.ipynb` already does (e.g. Portugal's Azores/Madeira, Norway's
  Svalbard, France's overseas territories); keep islands close to the mainland.
- GitHub Pages site limit 1 GB, so videos do not go inside the Pages artifact.
- The book is built by `.github/workflows/deploy.yml` with Jupyter Book 2 / MyST, no execution.
- GitHub Actions on a public repo: free minutes, 6 h per job, matrix parallelism available.

## Approaches

- **A. Pre-rendered videos (chosen).** A daily Action runs the Day 20 rendering code for every
  country × {rain, snow} and publishes the MP4s. The page is a menu + download button.
  Trade-off: ~70 renders a day and one fixed look, in exchange for videos identical to Emma's
  originals and instant, reliable downloads on any phone.
- **B. Browser-rendered.** Action writes small per-country hexagon data; the page draws and
  encodes the MP4 on the viewer's device. Lighter and customisable, but the look would be
  re-implemented in JavaScript (not identical) and phone encoding takes 30–60 s and is the
  part most likely to break. Rejected: the goal is spreading, so reliability beats choice.
- Hybrid (browser preview + pre-rendered download) dropped: pays both costs.

Emma picked A on 2026-11-29.

## Decided

- **Hexagon size by country size** (Emma: "smaller countries with smaller hexagons"). H3
  resolution chosen per country so each has enough hexagons to read as a map. My call:
  res 5 (~8.5 km edge) by default; res 6 (~3.2 km edge) for countries that would otherwise
  get fewer than ~150 hexagons (expected: Luxembourg, Montenegro, North Macedonia, Slovenia,
  Israel, Belgium, possibly Estonia/Latvia/Lithuania — the threshold decides, not a list).
  Cap at res 6: finer than that is below the 9 km grid and would invent detail. At res 6 a
  hexagon holds ~0–1 grid points, so assign values by nearest grid point to the hexagon
  centre rather than averaging. Very large countries (Türkiye, Norway, Sweden, France,
  Spain) may need res 4 to keep the render light and legible: builder may apply the same
  rule upward (fewer than ~2500 hexagons).
- **Format** (my call): MP4, H.264, 1080×1350 (4:5 portrait, LinkedIn feed), 24 fps, ~20 s
  (240 h at 2 frames per forecast hour, as in Day 20). Under ~8 MB per file.
- **Look** (my call): Day 20 light theme, "both" mode (column height = total so far, colour
  = falling now) since it is the most readable single look. Rain palette and snow palette as
  in the Italy and Alps notebooks. Country name, run date/time, and a running valid-time
  clock in the frame.
- **The way back** (my call): QR + short printed URL to the make-your-own page (not the
  notebook), ECMWF logo, attribution line
  `© ECMWF · Source: www.ecmwf.int · CC-BY-4.0`, and "Just for fun, not an official ECMWF
  product" in small print on every frame.
- **No snow in the run**: still publish the video; overlay "No snow forecast for <country>
  in this run" so it reads as an answer, not a bug. Page shows the same note next to the
  download.
- **Hosting** (Emma, 2026-11-29): a separate public repo `piddy376/30dmc2026-videos` with its
  own GitHub Pages site, not Releases on the book repo. Reasons: the book repo's Zenodo
  webhook is live, so any release there would mint a new version of the citable record
  (DOI in `CITATION.cff`); and GitHub release downloads send no CORS headers, so the page
  could not hand the file to the phone's share sheet. Pages serves CORS-open files.
  The daily job publishes to that repo's Pages branch as a single fresh commit and
  force-pushes it, so history never grows (Emma approved the force-push for that branch
  only; never on the book repo). ~70 files x <=8 MB ~ 560 MB, under the 1 GB site limit.
  Stable URLs: `https://piddy376.github.io/30dmc2026-videos/<iso>_<rain|snow>.mp4` plus
  `manifest.json` (run time, per-country file names, has-snow flag) and poster PNGs.
  The workflow in the book repo pushes there with a fine-grained token (contents: write on
  the videos repo only) stored as a repo secret; or the workflow lives in the videos repo
  and checks out the book repo's code (builder's call).
- **Saving on a phone** (my call): on phones, the download button fetches the MP4 and opens
  the share sheet (Web Share API with files) so "Save Video" puts it in Photos, where the
  LinkedIn app looks; plain download link as fallback and on desktop.
- **Borders** (Emma, 2026-11-29): Natural Earth 10m `admin_0_countries` as shipped, plus the
  Morocco cut at 27.67 N. Before the schedule is switched on, run Serbia (Kosovo excluded),
  Israel, Georgia and Morocco past ECMWF comms; launch is gated on that.
- **The page**: a page in the book (`make_your_own.md`, added to `myst.yml` toc, near the
  Day 20 entries) with country menu, rain/snow toggle, a still preview, and a download
  button. It reads the manifest to show "Run: 29 Nov 2026 00 UTC" and the no-snow note.
- **Freshness**: if a day's job fails, yesterday's videos stay up, and the page shows their
  run date, so nothing is silently stale.
- **Workflow**: a new, separate scheduled workflow (daily, after the 00 UTC run is out, plus
  `workflow_dispatch`), so the book deploy is untouched. Matrix over countries; a final job
  uploads assets and the manifest.
- **Code reuse**: lift the Day 20 Italy/Alps rendering into one script/module
  (`make_your_own/render.py` or similar) parameterised by country, variable, resolution.
  The two notebooks stay as they are.

## Left to the builder

- Exact H3 thresholds and the res-4 rule for large countries, verified by looking at the
  renders of the smallest and largest countries.
- How the still preview is produced (a poster PNG per country from the same render) and
  whether the page shows the poster or an inline `<video>` preview.
- Download size of the GRIB: fetch once per variable per run (global or a Europe+Middle-East
  box covering all 35), then cut per country, rather than 70 separate retrievals.
- Matrix shape (per country, or batches) and caching of Natural Earth shapes.
- The short URL text (e.g. `piddy376.github.io/30dmc2026/make-your-own`).
- Keeping the scheduled workflow alive (GitHub disables schedules after 60 days without
  repo activity).
- Test plan; at minimum a dry run for Luxembourg, Italy and Türkiye before turning on the
  schedule.
