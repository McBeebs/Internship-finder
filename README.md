# Internship finder

A static site plus an hourly GitHub job that watches company hiring feeds.

- `index.html` is the whole site. It reads `jobs.json` and refreshes it every 5 minutes while open.
- `scripts/fetch_jobs.py` pulls postings from Greenhouse, Lever and Ashby feeds listed in `sources.json`, keeps only internship titles, and rewrites `jobs.json`.
- `.github/workflows/update-jobs.yml` runs the script hourly, commits changes, and opens a GitHub issue (an email to you) when a relevant new internship appears.

## Setup
1. Create a public repo, upload all of these files (keep the folder structure, including the hidden `.github` folder).
2. Settings > Pages: deploy from branch `main`, folder `/ (root)`.
3. Actions tab > "Update internship listings" > Run workflow. Open the run log: each source prints `ok` or `FAIL`.
4. Settings > Actions > General > Workflow permissions: choose "Read and write permissions" if the commit step is denied.

## Add or fix a company
Open the company's careers page. If its address looks like `job-boards.greenhouse.io/NAME`, `jobs.lever.co/NAME` or `jobs.ashbyhq.com/NAME`, add a line to `sources.json` with that NAME as the token. A `FAIL ... feed not found` line means the token is wrong or the company uses another system.

## Limits
- Only companies on those three systems can be watched. Blue Origin, Lockheed Martin, L3Harris, ULA, Northrop and NASA use other systems, so they are listed as links to check by hand.
- GitHub pauses scheduled jobs after 60 days with no repo activity. Press "Run workflow" once to wake it.
- The page checks titles only, so it cannot tell whether a role accepts first- or second-year students or needs US citizenship. Read each posting.
