# Portfolio website: handoff for a new chat

Attach this file and index.html at the start of a new chat and say: "Continue the portfolio, this is the weekly Saturday update."

## About the owner
- Full name: Uma Karthikeya Ganesh Kotyala (goes by Ganesh). B.Tech 3rd year, Indian Institute of Information Technology, Sri City, graduates 2028, CGPA 7.2. IST timezone.
- Email kukganesh.1010@gmail.com. LinkedIn www.linkedin.com/in/kotyala-uma-karthikeya-ganesh-385378321. LeetCode https://leetcode.com/u/vC9YtQF0m8/
- Date of birth was shared but is deliberately NOT on the page.
- GitHub: `kukganesh` (main; repos `python-week2`, `expense-tracker-api`). Older account `GaneshKotyala` has `python-week1` (planned transfer to kukganesh).
- Goal: startup internship first, then a job. 4-month roadmap (Python, backend, AI). Day 1 was Sun 29 Nov 2026.
- Rules he set: he writes the core logic himself; AI explains errors and concepts only. Every project gets a README and a live link. Commit daily, about 3 LeetCode problems a day. No emojis or filler on the page.
- The updater (scripts/update_data.py and the workflow) was written by Claude, not by him, so it is not listed under "What I've built".
- He is clear that his projects are learning tools, not products. The page says so plainly. Never present them as more than that.

## Page design (rebuilt from scratch on 10 Dec 2026; keep unless he asks)
- Idea: a study notebook. Faint ruled lines, a rose margin line, dates and counts in the margin, mistakes struck through and corrected. The one loud element is the plan calendar in the hero: every day of the four months as a square (17 weeks x 7 days), done days filled in blue by commit count, today ringed in rose, future days empty.
- Fonts: Archivo (variable width and weight; display at width 112 to 125) for all text, JetBrains Mono only inside code and terminals.
- Palette: paper #F4F6F5, ink #172036, ballpoint blue #2340B5, margin rose #D3435C, muted #69748A, rule #DFE5EE, back cover #1B2A66. Dark theme follows the system (paper #0F141D, ink #E3E8F1, blue #8EA3FF, rose #F0899D).
- Top line: nav plus a notebook-style "Date / Day" box.
- Sections: hero (name, two-paragraph intro, Email/GitHub/LinkedIn, plan calendar with a readout that describes any day on hover or tap), What I've built so far (each tool with margin dates, what it taught me, links, a real terminal run; the API has Day 9 to 12 code tabs), Practice (pattern filters, latest 12 problems, show all), What I got wrong (struck-through mistake, correction below), Now (list, tools, latest commits live from GitHub), Contact on a deep blue back cover.
- Motion: only the calendar filling in once on load. Off under prefers-reduced-motion.
- The Resume links stay hidden until resume.pdf exists next to index.html on the hosted site (checked with a HEAD request).

## How the page gets its data (automated since 10 Dec 2026)
- `data.json` is rebuilt every night at 23:30 IST by `.github/workflows/update.yml`, which runs `scripts/update_data.py` and redeploys the site. A push to main also redeploys (without rebuilding data). The "Run workflow" button on the Actions tab runs it on demand.
- The script clones every public, non-fork repo of `kukganesh` and `GaneshKotyala` (except this site's repo) and reads:
  - commits per day by IST date, and the 5 latest, from git history (bot commits skipped);
  - problems from every `dayN/**/problems_list.md` (any spelling): `# 1. 1456 redo`, `# 2. 1480`, optional `| Pattern` and `| redo later`. Folder dayN = plan day N (day 1 = 29 Nov);
  - titles, slugs and tags by number from a public copy of LeetCode's problem list on GitHub (Zanger67/leetcode-question-data), then LeetCode itself; cached in `scripts/state.json`;
  - mistakes from tables under any "Mistakes" heading in `notes/dayN*.md`, only rows with a `Show` column set to `yes`.
- `scripts/state.json` is the script's memory: titles, his pattern names (a pattern written on a line overrides), planned redos. The 45 problems up to 10 Dec were seeded from the old page.
- If a source fails, the previous data is kept and the Actions run shows a warning. The page also embeds a fallback copy of both files, used only if they can't be loaded (for example opening index.html from disk).

## Weekly update checklist (only the writing is left)
1. `content.json` > `work`: add a tool he built (t, from, to, stack, body, a real example run, links). Margin dates and counts are computed.
2. `content.json` > `now` and `tools`.
3. Mistakes: nothing to do if he marks rows `yes` in the Show column of his notes. `content.json` > `errata` holds the 10 carried over from before that column existed.
4. Patterns: if a new problem shows a guessed pattern (from LeetCode tags), he can add `| Pattern name` to its line, or edit `scripts/state.json` > `patterns`.
5. When the API is live, replace `pending` in its `work` entry with a link. Put resume.pdf next to index.html.
6. `content.json` > `notes` (optional): a one-line note for a day, shown in the calendar readout.

## Hosting
Repo `kukganesh.github.io` with index.html, data.json, content.json, scripts/ and .github/workflows/ at the root. Settings > Pages > Source must be "GitHub Actions" (the workflow deploys). The resume check only works on the hosted page.

Deploying the API: Render's free plan sleeps after 15 minutes idle (about a minute to wake) and wipes a local SQLite file on every restart, so seed a few rows at startup or move to Postgres. FastAPI's /docs page then works as a live, clickable demo.

## Honest notes
- LeetCode data is hand-maintained; pattern names were assigned from his tracker and he can correct them.
- Tool descriptions, lessons and mistakes come from his own day 8 to 12 notes and READMEs. Don't invent projects, results or contact details.
