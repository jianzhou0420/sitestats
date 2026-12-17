# sitestats

A self-hosted page that shows who visits your static personal site (GitHub
Pages or any other static host), drawn from your own Google Analytics 4 data.

![The overview: realtime visitors, visitors over time, engagement and a world map](docs/overview.png)

<sub>Both screenshots show made-up data, produced by `tools/screenshot.py`.</sub>

Google Analytics already collects the numbers; its own interface makes simple
questions slow to answer. sitestats reads the same data through Google's API
with a read-only service account, keeps a copy on your machine, and puts it on
one page:

- **Realtime**: visitors of the last 30 minutes.
- **Visitors over time**: today, 7, 30 or 90 days, everything, or any single day by the hour.
- **Engagement**: engagement rate, session length, pages per session, new and returning visitors.
- **Where from**: a world map, countries and regions that unfold into cities, languages.
- **Pages**: views, time spent per visitor, how often a page is read to the bottom, landing pages.
- **Sources**: where visitors clicked from.
- **Outbound links**: which links to other sites are clicked, on which page, with the link's text.
- **Visitors one by one**: each visitor's own timeline (pages opened, links
  clicked, where each page was opened from), with place, device, first visit
  and how often they came back; searchable and filterable.
- **Google Search** (optional): queries, impressions, clicks and position, from Search Console.
- **GitHub repositories** (optional): views, clones and referrers of your
  public repositories, kept beyond GitHub's 14 days.

The page speaks English and Chinese; a switch in the header changes the language.

![The visitors tab: one line per visitor, two of them unfolded into their timelines](docs/visitors.png)

## How it works

```
visitor's browser ──(embed/analytics.js)──▶ Google Analytics 4
                                                   │  Data API, read-only service account
                                                   ▼
                              sitestats (server.py, on your machine) ──▶ the page you open
```

- Your site carries one small script, `embed/analytics.js`, which loads
  Google's tag and reports clicks on outbound links.
- `server.py` is a plain Python HTTP server. It asks the GA4 Data API for
  reports, stores every answer as a JSON file, and serves a dependency-free
  page (plain HTML, CSS and JavaScript; charts are hand-written SVG).
- **Local first.** The page is drawn from the stored copies. A view is pulled
  when there is no copy of it, pulled again in the background when Google may
  have newer numbers, and everything is pulled on a timer. A day that can no
  longer change is never asked for again.
- **It outlives the remote.** Google keeps the by-the-minute data behind the
  visitor timelines for about two months and GitHub keeps traffic for 14 days;
  the local copies stay.
- **It stays inside Google's quotas.** Realtime data comes from one timed
  reading shared by everything that needs it, never from a request per page
  load.

## Getting started

[INSTALL.md](INSTALL.md) walks through all of it: creating the GA4 property,
putting the script on your site, creating the service account, configuring and
running the server, and the two optional sections.

The short version, once the Google side exists:

```bash
git clone https://github.com/jianzhou0420/sitestats.git
cd sitestats
pip install -r requirements.txt
cp config_local.example.py config_local.py    # then fill it in
python server.py                               # http://127.0.0.1:8137/
```

Requirements: Python 3.10 or later, `requests`, `google-auth`; optionally the
`gh` CLI for the GitHub section.

To look at the page before setting anything up, `python tools/screenshot.py
--keep-open` opens it in a browser with made-up data (it needs
[Playwright](https://playwright.dev/python/)).

## Access and privacy

- The page lists visitors one by one (city, device, what they opened), so it is
  not meant to be public. By default the server answers only requests from the
  machine it runs on; INSTALL.md shows how to reach it from elsewhere.
- sitestats sees only what Google Analytics reports: no IP addresses, no names.
  A "visitor" is an estimate: hits of one day that share country, city,
  browser, operating system, screen resolution and the date Google first saw
  the browser.
- The service account can only read. Its key file never belongs in a repository.
- `embed/analytics.js` sends nothing from a local preview of your site, and a
  visitor can switch it off for their browser by opening the site once with
  `?notrack=1`.
- You are the one collecting analytics on your visitors: say so on your site
  where the law or good manners ask for it.

## Layout

| Path | What it is |
|---|---|
| `server.py` | the HTTP server and the rules for when each local copy is pulled |
| `config.py`, `config_local.example.py` | settings; your own go in `config_local.py` (ignored by git) |
| `ga.py` | read-only client of the GA4 Data API |
| `reports.py` | the aggregated stats of a range or a day |
| `visitors.py` | visitors one by one, rebuilt from by-the-minute reports |
| `live.py` | the timed reading of the realtime report |
| `search.py` | Google Search Console |
| `github.py` | GitHub repository traffic and its history |
| `store.py`, `views.py` | the local copies on disk; what a "view" (range or day) is |
| `static/` | the page; `static/i18n.js` holds every text it shows, per language |
| `embed/analytics.js` | the script to put on your site |
| `tools/search_console_owner.py` | verifies a site in Search Console without a browser |
| `tools/screenshot.py`, `docs/` | renders the page with made-up data; the screenshots above |
| `build_map.py` | builds `static/world.json`, the map's shapes, from Natural Earth data |

## Credits

The world map is drawn from [Natural Earth](https://www.naturalearthdata.com/)
(public domain), in the Equal Earth projection. Natural Earth publishes its
boundaries in one edition per point of view; `static/world.json` here is built
from the edition that draws them as China does, and `build_map.py` rebuilds it
from any other.

## License

[MIT](LICENSE)
