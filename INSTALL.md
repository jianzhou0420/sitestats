# Installing sitestats for your own site

sitestats is a small web page, served from a machine of yours, that shows who
visits a static personal site (GitHub Pages or any other static host): visitor
numbers over time, countries and cities, pages, sources, clicks on outbound
links, each visitor's own timeline, Google search queries, and the traffic of
your GitHub repositories.

The numbers are collected by Google Analytics 4 (GA4). Your site sends events
to GA4 through one small script; sitestats reads them back through Google's
API with a read-only service account, keeps a copy on disk, and draws the page
from that copy.

```
visitor's browser ──(embed/analytics.js)──▶ Google Analytics 4
                                                   │  Data API, read-only service account
                                                   ▼
                              sitestats (server.py, on your machine) ──▶ the page you open
```

Steps 1–5 are required. Steps 6 and 7 each add one section to the page and can
be skipped or done later; the section stays hidden until then.

| Step | What | Where |
|---|---|---|
| 1 | Create a GA4 property for the site | analytics.google.com |
| 2 | Put the tracking script on the site | your site's repository |
| 3 | Create the read-only service account | console.cloud.google.com, analytics.google.com |
| 4 | Get the code and fill in your settings | your machine |
| 5 | Run it and open the page | your machine |
| 6 | Google search queries (optional) | Search Console |
| 7 | GitHub repository traffic (optional) | `gh` CLI |

What you need before starting:

- a Google account;
- a site you can add a script to, and its address (called `yourname.github.io` below);
- a machine that stays on (a server or a desktop) with Python 3.10 or later.
  The visitor timelines exist at Google for only two months, so the service has
  to run regularly to keep them (see "What to expect").

Google renames and moves its menus from time to time. The menu paths below are
the ones in use in December 2026; if one is gone, search the page for the last
word of the path.

## 1. Create the GA4 property

Skip to the last paragraph of this step if the site already reports to a GA4 property.

1. Open <https://analytics.google.com/> and sign in.
2. **Admin** (the gear, bottom left) → **Create** → **Property**. Give it a name,
   and choose the **reporting time zone** you want days to be cut in. Write the
   time zone down.
3. When asked for a platform, choose **Web**, enter the site's address
   (`yourname.github.io`) and create the stream. Leave **Enhanced measurement**
   on: sitestats uses its `scroll` event.
4. The stream's page shows a **Measurement ID** of the form `G-XXXXXXXXXX`.
   Write it down; step 2 needs it.

Then find the **Property ID**: **Admin → Property → Property details**. It is a
number such as `123456789` (not the `G-…` ID). Step 4 needs it, together with
the reporting time zone shown on the same page.

## 2. Put the tracking script on the site

1. Copy `embed/analytics.js` from this repository into your site, for example
   to `assets/analytics.js`.
2. In that copy, set the two values at the top:

   ```js
   var MEASUREMENT_ID = 'G-XXXXXXXXXX';   // from step 1
   var PUBLIC_HOST = 'yourname.github.io'; // the host the public site is served from
   ```

3. Add this line inside `<head>` of **every** page of the site (with a site
   generator such as Jekyll or Hugo, put it in the shared head template):

   ```html
   <script src="/assets/analytics.js"></script>
   ```

4. If the site already had a Google tag snippet (`gtag.js`) for the same
   property, remove it, otherwise every page view is counted twice.
5. Publish the site.

What the script does:

- loads Google's tag and sends a `page_view` for each page;
- sends one `outbound_click` event per click on a link that leaves the site,
  with the link's address and text;
- sends nothing when the page is not served from `PUBLIC_HOST`, so a local
  preview of the site never shows up as a visitor;
- lets a browser opt out: opening `https://yourname.github.io/?notrack=1` once
  switches tracking off for that browser (`?notrack=0` switches it back on).
  Open it in your own browsers if you do not want to count yourself.

Check: open your public site in a browser, then in Google Analytics open
**Reports → Realtime**. You should appear within a minute.

## 3. Create the read-only service account

sitestats does not log in as you. It uses a service account: an account for
programs, which is given read-only access to the one GA4 property.

**3a. A Google Cloud project with the API switched on**

1. Open <https://console.cloud.google.com/>, create a project (any name) or pick
   an existing one. No billing account is needed for what follows.
2. **APIs & Services → Library**, search for **Google Analytics Data API**,
   open it and press **Enable**.

**3b. The service account and its key**

1. **IAM & Admin → Service Accounts → Create service account**. Name it, for
   example, `ga-reader`. Skip the optional steps: it needs no role in the Cloud
   project.
2. Open the new account → **Keys → Add key → Create new key → JSON**. A `.json`
   file is downloaded. This file is the account's password: keep it out of
   every repository.
3. Move it to the machine that will run sitestats:

   ```bash
   mkdir -p ~/.config/sitestats && chmod 700 ~/.config/sitestats
   mv ~/Downloads/<the-file>.json ~/.config/sitestats/ga-reader.json
   chmod 600 ~/.config/sitestats/ga-reader.json
   ```

4. Note the account's email address. It looks like
   `ga-reader@<project-id>.iam.gserviceaccount.com`.

With the `gcloud` CLI, 3a and 3b are three commands (`<project-id>` is your project's ID):

```bash
gcloud services enable analyticsdata.googleapis.com --project <project-id>
gcloud iam service-accounts create ga-reader --project <project-id>
gcloud iam service-accounts keys create ~/.config/sitestats/ga-reader.json \
    --iam-account ga-reader@<project-id>.iam.gserviceaccount.com
```

**3c. Let the account read the property**

In Google Analytics: **Admin → Property → Property access management → + → Add
users**. Enter the service account's email address, choose the role **Viewer**,
and add it.

## 4. Get the code and fill in your settings

```bash
git clone https://github.com/jianzhou0420/sitestats.git
cd sitestats
pip install -r requirements.txt        # requests, google-auth
cp config_local.example.py config_local.py
```

Your settings go in `config_local.py`. Git ignores that file, so updating the
code later never touches it; `config.py` holds the defaults and is not meant to
be edited. Fill in:

| Setting | Set it to |
|---|---|
| `PROPERTY_ID` | the numeric Property ID from step 1, in quotes |
| `KEY_FILE` | the path of the key file from step 3b (the default is `~/.config/sitestats/ga-reader.json`) |
| `SITE_HOST` | the host of the public site, exactly as it appears in the address bar, e.g. `"yourname.github.io"`. Only hits on this host are counted. |
| `TIMEZONE` | the property's reporting time zone as an IANA name, e.g. `"Europe/London"`. It must be the one chosen in step 1. |
| `FIRST_DATE` | the day the property started collecting, `"YYYY-MM-DD"`. The "All" range starts here. |

Optional ones, each explained in `config_local.example.py`:

| Setting | When you need it |
|---|---|
| `OUTBOUND_CUTOVER` | the property was collecting before you added the script of step 2: the day that script went live |
| `DATA_DIR` | you want the pulled data somewhere else than `var/` inside the clone |
| `LANGUAGE` | the page should open in Chinese (`"zh"`) instead of English; either way it can be switched on the page |
| `HOST`, `PORT` | another address or port than `127.0.0.1:8137` |
| `SEARCH_SITE`, `SEARCH_ADDED` | step 6 |
| `GITHUB_OWNER` | step 7 |
| `MAY_READ`, `LOGIN_URL` | you have a login of your own to put the page behind (see `config.py`) |

## 5. Run it and open the page

```bash
python server.py
```

If a required setting is missing or malformed, the server stops at once and
says which one. Otherwise open <http://127.0.0.1:8137/> on the same machine.
The first load asks Google for everything and takes a few seconds; afterwards
the page is drawn from the copies in the data folder.

A quick check without a browser:

```bash
curl -s "http://127.0.0.1:8137/api/stats?view=7d" | cut -c1-200
```

It should print JSON starting with `{"fetched_at": …`. If it prints
`{"error": …`, see "When something goes wrong".

**Who can open the page.** The page lists your visitors one by one, so it is
not meant to be public. By default the server answers only requests that come
from the machine it runs on. To read it from another computer, either

- open an ssh tunnel from that computer and browse to `http://localhost:8137/`:

  ```bash
  ssh -L 8137:127.0.0.1:8137 you@your-server
  ```

- or run a reverse proxy (nginx, Caddy) with its own login on the same machine
  and point it at `127.0.0.1:8137`.

**Keeping it running.** Any process supervisor will do. One example, a systemd
user service in `~/.config/systemd/user/sitestats.service`:

```ini
[Unit]
Description=sitestats
After=network-online.target

[Service]
WorkingDirectory=%h/sitestats
ExecStart=/usr/bin/python3 server.py
Restart=on-failure

[Install]
WantedBy=default.target
```

```bash
systemctl --user enable --now sitestats
loginctl enable-linger "$USER"     # keep it running after you log out
```

## 6. Google search queries (optional)

This fills the "Google Search" section: which queries showed your site in Google
Search, how often, how many clicks, at which position. The data comes from
Google Search Console, which only answers for a site whose ownership has been
verified. Google starts collecting when the site is added, and the first
numbers arrive after a few days.

First switch on the API in the Cloud project of step 3: **APIs & Services →
Library → Google Search Console API → Enable**. Then set in `config_local.py`:

- `SEARCH_SITE`: the site's address with scheme and trailing slash, e.g.
  `"https://yourname.github.io/"`;
- `SEARCH_ADDED`: today's date.

Then give the service account access, in one of two ways.

**Route A: in the browser.** Open <https://search.google.com/search-console>,
**Add property → URL prefix**, enter the same address, and verify it with the
**HTML file** method (Google gives you a file to publish at the root of the
site). Then **Settings → Users and permissions → Add user**: the service
account's email address, permission **Restricted**. The site then also shows
in your own Search Console.

**Route B: without a browser.** The service account itself becomes the verified
owner, and the site does not show in your own Search Console.

```bash
gcloud services enable siteverification.googleapis.com --project <project-id>   # or enable "Site Verification API" in the console
python tools/search_console_owner.py token     # prints a file name and the one line to put in it
# create that file at the root of your site, publish, check that it opens in a browser
python tools/search_console_owner.py verify
python tools/search_console_owner.py add
python tools/search_console_owner.py list      # should list your site with "siteOwner"
```

In both routes the verification file must stay on the site: removing it
removes the ownership.

Restart sitestats afterwards.

## 7. GitHub repository traffic (optional)

This fills the "GitHub repositories" section: views, clones and referrers of your
public repositories. GitHub itself keeps only the last 14 days; sitestats reads
them every six hours and keeps them.

1. Install the GitHub CLI (`gh`) on the machine and log in with your own
   account: `gh auth login`. Traffic can only be read by an account with push
   access to the repositories.
2. Set `GITHUB_OWNER` in `config_local.py` to that account's login name.
3. Restart sitestats.

## What to expect

- **Delays.** The "Realtime" block is at most five minutes old. Everything
  else comes from GA's standard reports, which run several hours behind: a
  visit of this afternoon shows in full detail tonight. Search Console is about
  two days behind.
- **The first day.** A new property has nothing to show until its first
  visitors have been processed by Google.
- **Keep the service running.** GA keeps the by-the-minute data behind the
  visitor timelines for two months, and GitHub keeps traffic for 14 days.
  sitestats pulls both every six hours and keeps them for good, so a gap in
  running longer than those periods is a gap in your history.
- **The data folder is the only copy** of visitor timelines older than two
  months and of GitHub traffic older than 14 days (`var/` inside the clone
  unless you set `DATA_DIR`). Back it up; do not delete it.
- **A "visitor" is an estimate.** GA's API has no per-person field. sitestats
  treats hits of one day that share country, city, browser, operating system,
  screen resolution and the date GA first saw the browser as one visitor. Two
  people who share all of these are shown as one.
- **Quotas.** GA allows each property 200,000 tokens a day for standard reports
  and another 200,000 for realtime reports. This service was measured at about
  190 tokens per realtime reading (14% of the realtime quota on an idle day,
  27% with the page open all day) and a negligible share of the standard quota.
  When a quota runs out, GA answers `RESOURCE_EXHAUSTED` until it is refilled;
  sitestats then slows down by itself.
- **Language.** The page speaks English and Chinese. `LANGUAGE` sets the one it
  opens in, and the switch in the header changes it for your browser. Every
  text is in `static/i18n.js`, one block per language.

## When something goes wrong

| What you see | Likely cause |
|---|---|
| `PERMISSION_DENIED` … "has not been used in project … or it is disabled" | The API named in the message is not enabled in the Cloud project (step 3a, step 6). Enabling takes a minute or two to take effect. |
| `PERMISSION_DENIED` … "does not have sufficient permissions for this property" | The service account was not added to the property as Viewer (step 3c), or `PROPERTY_ID` is another property's ID or the `G-…` Measurement ID. |
| The page loads but every number is 0 | `SITE_HOST` is not exactly the host GA records (for example `www.` is missing), the script of step 2 is not on the pages, or the property is less than a day old. Check **Reports → Realtime** in Google Analytics. |
| `RESOURCE_EXHAUSTED` | A GA quota is used up; it returns within the hour or the day, as the message says. Another tool reading the same property shares the quota. |
| `sitestats cannot start, see INSTALL.md: …` | A setting in `config_local.py` is missing or malformed; the lines that follow name each one (step 4). |
| `{"error": "this page answers only requests from the machine it runs on"}` | You opened the page from another computer. Use the ssh tunnel or a reverse proxy (step 5). |
| "Google Search" shows "Could not load the Google Search data" | The service account has no access to `SEARCH_SITE` (step 6), or the address differs from the property's in Search Console. Nothing else depends on it. |
| "GitHub repositories" stays empty | `gh` is not installed or not logged in; the server's output says which (step 7). Nothing else depends on it. |
| Days look shifted by a few hours | `TIMEZONE` differs from the property's reporting time zone. |
