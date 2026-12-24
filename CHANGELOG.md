# Changelog

All notable changes to this package are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[SemVer](https://semver.org).

## Unreleased

### Changed

- **The hosted server no longer lists `delete_project`.** It needs an admin API key, so every call to it from a signed-in (OAuth) connection was refused; and an admin API key can no longer delete a project there either. `archive_project` is the way to remove a project on the hosted server: it stops it at once and deletes it after 30 days. Run locally, `delete_project` is offered and works as before. A release's `mcp-tools.json` marks each tool `hosted` true or false.

### Fixed

- **Hosted, one workspace's slow calls no longer hold up everybody else's.** The hosted server ran 40 tool calls at once for all workspaces together, and a call may take 35 seconds: past 40, the next waited for one to finish, whoever it came from. It now runs 100 (`MESHARC_MCP_CALLS`), and one workspace may hold 10 of them (`MESHARC_MCP_CALLS_PER_WORKSPACE`). A call past that is answered at once with `{"code": "too_many_calls", "status": 429}`, which says to wait for one to finish; it does not reach the API and costs nothing. Signing in and listing the tools never count. Run locally, nothing changes.

## 0.7.15 - 2026-12-09

### Added

- **Telling people when work is done: `notify`.** `agent()`, `AgentRun.follow_up()`, `agent_batches.start()`, `monitors.create()` / `update()` and `projects.create()` take `notify`, a list of `{"channel", "on"}`: who hears when a run is answered, stopped or failed (a table: once every row has ended; a monitor or project: each scheduled run, by `on` -- `every`, `change`, `failure`, or `agent` for only what the agent sends itself). `arc.notify_channels()` lists the channels (the built-in bell and members' email, the workspace's Slack, Discord, Teams, Google Chat and webhook channels) and the workspace's default. Needs an API with notifications: until they are live on it, `notify_channels()` answers 404.
- **The MCP's `run_agent` and `create_monitor` take `notify`: channels by name** ("tell me on Slack": `notify=["Slack"]`), and `notify_when`. An unknown name is refused with the names the workspace has, before anything is started or charged.

## 0.7.14 - 2026-11-30

### Added

- **A page longer than 12,000 characters can be read to the end.** One page's bodies still come back up to 12,000 characters at a time, but the cut now names a call and the `offset` that read on, and `list_pages` (with `url`) and `get_job` (a crawl's page, a one-URL scrape or a `full=true` read) take that `offset`. Reading on costs nothing and reads the same copy: `list_pages` names the run the page came from, and a scraped page points to `get_job`, which reads the stored result back (kept a day) rather than fetching the page again. To give it that, a one-URL `scrape_urls` now keeps the job id of its read; how long it waits is unchanged. `scrape_urls` takes no `offset` itself: a repeated scrape can fetch, and charge, again. Until now the cut only said how much was left, and an assistant could not reach the rest.

### Changed

- **`export()` names every dataset the API takes.** Its docstring and the README listed `pages`, `markdown`, `changes`, `fields` and `sitemap` as `jsonl` or `csv`; the API also takes `rows`, `row-events`, `llms` and `llms-full`, and the format `txt`. They now say which pairs the API refuses, and that `urls` does not restrict `rows` or `row-events`.

## 0.7.13 - 2026-11-25

### Changed

- **Hosted, a slow call hands back its job sooner.** A tool on the hosted server now holds the connection for at most 35 seconds (45 until now, `MESHARC_MCP_WAIT` still overrides it) before answering with a job for `get_job`. Claude's connector gives up on a call at about 40 seconds, so a search that ran past that came back as "the connector's server isn't responding" rather than as its job, though it finished server-side.

## 0.7.12 - 2026-11-24

### Changed

- **A search names no engine, and costs one price.** `search_web` gives each result's `position`, `title`, `url`, `snippet` and `source` (and a news result's `publisher` and `age`), without `engine`; the answer has no `engine`, and a blocked one no `attempts` -- its `outcome` and `error` say why. A search costs 8 credits, whatever read it and whichever engine answered; one with no results to be had is free. `search_web` and `create_monitor` say so, and name no engine. The API answers this way from 24 Nov 2026; from an older one, `engine` and `attempts` are not handed on either.

## 0.7.11 - 2026-11-20

### Changed

- **`search_web` and `create_monitor` give the new search price.** A search costs 8 credits when Google answers, whatever read its results page, and 4 when DuckDuckGo's or Bing's page is used; a search costs at most 8. A monitored search's run is 4 to 8 credits.

## 0.7.10 - 2026-11-19

### Added

- **`search_web` searches news** with `source="news"`: the engines' news results instead of the web's, each also saying who published it (`publisher`) and how old it is (`age`, as the engine put it, e.g. `"20h"`). An equal news search within ten minutes of a finished one comes from the cache. DuckDuckGo has no news page and is not asked.

### Changed

- **`get_changes` explains a pair picked with `against`.** The record's `adHoc`, `crossVersion`, `note`, `readDifferentlyCount` and each feed row's `counted` are described, and passed on as the API sends them: a word count the API left null stays null, never 0. When the API sends no `note` and the two runs were read under different extraction rules, the tool adds one saying so, as pages can then differ without the site changing; from an API older than `note`, it also says that a modified page's 0 words in a picked pair means not counted.
- **`screenshot_url` names no price for a render that gave no picture.** It answers with `credits` as the API charged them (the job's `creditsUsed`, else the page's own credits), since a missing picture is never charged for the picture and what the render costs is the API's to say.

### Fixed

- **`search_web` survives a dropped connection.** It sent no idempotency key, and the client repeats a POST only with one, so a single network error failed the search (16 Nov 2026). Each call now sends a fresh random key: one call is retried without searching twice, and two calls are still two searches. A retry that finds the first request still being answered (409 `in_flight`) is asked again with the same key, which replays the first answer at no further charge, for up to five minutes run locally and while the wait allows hosted; past that the search comes back as a job for `get_job`, found in the workspace's searches, never as a 409. Hosted, the client no longer sleeps out a `Retry-After` that would end past the wait.

## 0.7.9 - 2026-11-18

### Added

- **`screenshot_url` returns a picture of a page**, as image content, with its title and what it cost (5 credits: the browser and the picture). It takes `viewport` (`desktop` or `mobile`), browser `actions` run first, and `wait_ms`. When no picture comes back it answers `code: "no_screenshot"` with the browser's reason, which the API now gives as a page's `screenshotError`.
- **`MeshArc.screenshot(run_id)`** reads a one-URL scrape's or extract's picture as bytes.

### Changed

- **`list_projects` says which projects are archived**: each row carries `archived` and `purgeAt`. An archived project is listed until it is deleted, and read as a live draft.

## 0.7.8 - 2026-11-15

### Changed

- **`search_web` refuses a `limit` outside 1 to 10 instead of changing it.** `limit=0` ran as a paid one-result search; it is now refused before anything is sent, as the API refuses it.
- **`create_monitor` gives one message per mistake.** A search monitor with no `query` is told it needs one, and `prompt` or `follow_rows` on a search monitor (or `query` on an agent monitor) each say what they are for, instead of one message for all three.
- **`create_project` and `update_project` answer with only the settings that differ from the defaults**, with a `configNote` saying so; `get_project` still lists every setting.
- **`MeshArc.scrape` sends `formats` when it starts a batch.** The pages of a batch were read without them, so `formats="markdown,text"` across several URLs came back with no text.
- **Every row of a multi-page answer carries every body that was asked for**, each excerpted the same way; rows used to keep markdown only.
- **Every error a tool builds itself carries `status` (400) and `code`**, with `request_id` null since no request was sent; an unexpected failure is `status: 500, code: "internal"`.
- **`run_agent` says what a run typically costs** (40-130 credits for a question answered from one page) **and spends at most 500 credits unless told otherwise**; the API's own default stays 2,000.
- **`scrape_urls` says how to scroll and take a screenshot**: `{"type": "scroll", "repeat": 5}`, and `formats="markdown,screenshot"` for a picture given as `screenshotUrl`.
- **The server starts faster when the API is slow**: it waits at most 1.5 s, not 5, to learn whether the API runs agents.

### Added

- **`archive_project`**, for a connection that cannot delete (a connected app never has admin): the project stops running, no longer counts toward the plan's projects, and is deleted after 30 days unless restored in the app. `delete_project`'s `admin_only` answer now points to it. `MeshArc.projects.archive()` and `.restore()` do the same from the SDK.

## 0.7.7 - 2026-11-13

### Changed

- **`search_web` says how a search is read and charged today.** Results come from Google's results page, and when Google refuses or reads short, from DuckDuckGo's and then Bing's, with the answer that has the most results about the query given and topped up from the others. A search costs at most 4 credits whatever read it; DuckDuckGo's or Bing's page is 1 when its results are used. It no longer says "4 credits or more". A search aims to answer within about 35 seconds.
- **A limit's notice says whether the tier the page needs is likely to read it.** The API's `outlook` on a page's `limit` (`{tier, likely, why}`) is added to the MCP tools' `notice` line and kept in `notices`, so an assistant does not offer an upgrade with no word of whether it would help.

### Fixed

- **`scrape()` and `scrape_one()` say where a one-URL scrape's `destinationSync` is.** One URL waited for returns only the page, which does not carry it: pass `wait=False` for the job envelope, and `batch(id, wait=True)` reads it once the job is done. 0.7.6's docstring said "the job says", without that.

## 0.7.6 - 2026-11-13

### Added

- **A one-off scrape or crawl writes where it names.** `scrape()` and `scrape_one()` take `destination=`, the id of one of the workspace's destinations (a database, a warehouse, a bucket): when the job is done its pages are written there as well as returned, and the job says how the write went under `destinationSync`. `crawl()` passes `destination=` through to the API the same way. The API has accepted it since 1 Oct 2026.

## 0.7.5 - 2026-11-12

### Fixed

- **A hosted one-URL `scrape_urls` comes back within the wait.** 0.7.4 let the API hold the request for the wait and then polled for the wait again, so a page still being read came back as a job after about twice the wait (~90 s hosted), past the minute many MCP clients allow. The API's hold is now the whole wait, as `search_web`'s is.

## 0.7.4 - 2026-11-12

### Changed

- **mesharc.dev runs the agent** since 12 Nov 2026: the README no longer says it refuses agent runs, follow-ups, agent tables, agent monitors and triggers that start an agent run, nor that the MCP `run_agent`, `continue_agent` and agent `create_monitor` answer `agents_unavailable` there. No code changes; a deployment not set up for agents still refuses them with 501 `agents_unavailable`.
- **A hosted one-URL `scrape_urls`, and `full=true`, come back as a job when they outlast the wait**, as a batch does, instead of holding the call until the client gives up (a walled page ran 230 s with nothing back). `get_job(kind="batch")` reads a one-URL scrape as its page, `get_job(kind="extract")` reads a `full=true` one, and `cancel_job(kind="extract")` stops one. Run locally (stdio) they wait, as before.
- **The client has `get_extract(id)`**, an `extract` started earlier as it stands.
- **The MCP server leaves out `run_agent` and `continue_agent` when the API runs no agents.** At start it reads the API's `/meta`; with `agents: false` the two tools, and the line of the instructions naming them, are not offered, so an assistant is not handed a tool that only answers 501 `agents_unavailable`. An API that does not say (one older than the field), or cannot be reached, keeps them as before.
- **A multi-page `scrape_urls` or crawl answer carries `index` only when it adds something.** With every page excerpted in full, the index was the same list as `pages` again; it is now left out. It stays when a page was cut, or when there are more pages than are shown.

## 0.7.3 - 2026-11-12

### Fixed

- **A search no engine answered is `blocked`, with `outcome` saying why**, as the API released on 12 Nov 2026 sends it -- not the `no_results` status 0.7.1 described. `outcome` is `"no_results"` (every engine refused or had nothing; nothing charged) or `null` (the search did not run: the credits left could not pay for a results page). `web_search()` returns it as before; the MCP `search_web` tool now hands `outcome` on with the `attempts`, so a search stopped for credits no longer reads as one that found nothing. A `no_results` status is still read.

## 0.7.2 - 2026-11-11

### Fixed

- **The MCP `get_changes` tool gives its runs' counts as numbers**, as `start_run`, `list_runs` and `get_project` do: `pages`, `changed` and `errors` are numbers (`changed` null for a baseline), without the display text and the `pagesN` twins beside them.

### Added

- **A hosted `search_web` handed back as a job says how long it waited** (`waitedMs`), so a search that outlasts the wait can be traced.

## 0.7.1 - 2026-11-11

### Changed

- **A search no engine answered is `no_results`**, which `web_search()` returns rather than raises and the MCP `search_web` tool shows with its `attempts`; an API before 11 Nov 2026 says `blocked` for the same, and both are read. **Upgrade before the API that sends `no_results`**: 0.7.0 raises `MeshArcError` 502 on it.
- **A page whose site does not exist is `unreachable`** (`errorCode` `DNS_FAILED`) in the MCP tools' descriptions and answers; `missing` stays a page the site says it does not have.

## 0.7.0 - 2026-11-11

The agent features below -- runs, follow-ups, agent tables, agent monitors, and triggers that start an agent run -- need a deployment that runs agents. mesharc.dev does not yet: it refuses them with 501 `agents_unavailable`, which the client raises as `MeshArcError` and the MCP tools return as `{"code": "agents_unavailable"}`.

### Added

- **What a limit held back is said, not swallowed.** Since 10 Nov 2026 a page a limit stopped -- the plan's tier, the free plan's stealth trial, the credits left -- carries `limit` (`{needs, reason, ceiling, unlockedBy, upgradeUrl, message}`), and a crawl, scrape, batch or search answer `notices`, a line per reason; both pass through as the API sends them. When the client waited for the answer (`crawl(wait=True)`, `Crawl.wait()` and `pages()`, `scrape()`, `batch(wait=True)`, `web_search()`), each notice's `message` is logged once as a warning on the `mesharc` logger (`logging.getLogger("mesharc").setLevel(logging.ERROR)` quiets it); `Crawl.notices` reads them off a crawl. The MCP tools `scrape_urls`, `crawl_site`, `search_web` and `get_job` put a `notice` line first in the answer, and `notices` with each `upgradeUrl` after the answer's own fields, so an assistant tells the person instead of quietly returning less. `usage()` and `billing()` document the stealth trial they carry (`credits.stealth` and `month.stealth`, `{limit, used, left}`).
- **The agent's saved logins need no picking.** `agent()`, `AgentRun.follow_up()` and `agent_batches` take `logins`, the saved logins the agent may sign in with: left out, every one (`"auto"`); `"none"`, or a list of login ids, changes that. The agent reads pages signed out, as the public sees them, and signs in page by page where a page needs the account, with the login for that page's site, so one run can read a site's public pages signed out and its account pages signed in. `login_id` is the older form of a list of one.
- **Follow-ups and conversations.** `AgentRun.follow_up(prompt, ...)` asks the next question in a run's conversation -- it takes what `agent()` takes, answers after everything asked and found before it, and may read again, free, any page the conversation read -- and returns its `AgentRun`. `conversations(q=None, limit=25)` walks the workspace's conversations, the latest message first; `conversation(id)` reads one with every run in it. A message that is not the conversation's latest is a 409 `conflict`.
- **`agent()` takes `login_id=`, `data_connections=` and `proposals=`**: a saved login its site is read with; up to two of the workspace's data-provider connections (People Data Labs, Financial Modeling Prep), which the agent looks company and financial data up with on your own key, at no MeshArc credits, each record one of its `sources` as `{url, title, provider}`; and leave to propose things to watch, for a member to approve. Each is sent only when given. `trace()` knows the `lookup` step.
- **`arc.agent_batches`: the agent over every row of a table.** `preview`, `start`, `get`, `rows`, `wait`, `list`, `cancel` and `export` -- one agent run a row, its prompt and starting URLs filled from the row's columns as `{{column}}`, its answer the row's new columns; `max_credits_per_row` caps each row and the batch never spends more than rows x that cap.
- **Monitors in full.** `monitors.create` and `update` take `budget` (per run and per month, in credits), `alerts` (email and a chat webhook), `add_to_project`, `rows` (follow a list answer record by record), `destination` and `sentiment` (a news monitor's tone, scored by your LLM connection); `{}`, `""` and `False` are sent and clear a setting, only `None` is left out. New: `monitors.overview()`, `rows()`, `rows_page()`, `row()`, `row_events()` and `export_rows()`.
- **`arc.triggers`** (`create`, `list`, `get`, `update`, `delete`, `fires`, `preview`): a project's change or a monitor's run starts an agent run, a re-crawl, a monitor run or a re-check. **`arc.proposals`** (`list`, `approve`, `dismiss`): what agents proposed to watch. **`estimate(kind, schedule, ...)`**: about what a crawl, search or agent on a schedule costs a month, before it is saved.
- **Sub-accounts.** `arc.sub_accounts` (`list`, `create`, `get`, `update`, `keys`, `create_key`, `revoke_key`) makes and manages workspaces for your customers on a Scale or Enterprise plan. `arc.as_sub_account(id)`, or `MeshArc(key, tenant=id)`, is a client whose every request carries `X-MeshArc-Tenant` and acts on that sub-account. `TENANT_HEADER` names the header.
- **`arc.connections`** (`providers`, `list`, `create`, `get`, `update`, `delete`, `test`) and **`arc.logins`** (`list`, `update`, `test`, `delete`): the workspace's connections -- a data provider among them -- and its saved logins. Admin keys only.
- **Four MCP tools: `create_monitor`, `list_monitors`, `pause_monitor` and `get_monitor_rows`**, twenty-one in all. `create_monitor` keeps a web search (news too) or an agent question on a schedule, an agent one held to its starting sites as `run_agent` is, with an optional monthly cap and record-by-record following, and sends its own idempotency key from its inputs and the ten-minute window. `list_monitors` lists them, or reads one with its latest runs; `pause_monitor` pauses and resumes one; `get_monitor_rows` reads an agent monitor's records and what moved, within 60,000 characters. `list_monitors` and `get_monitor_rows` only read and work on a read-only connection; the other two need write access.
- **The MCP `create_project` tool takes `max_credits_per_run` and `max_credits_per_month`**: a run stops at its cap, keeping what it read, and scheduled runs are skipped once the month has spent its cap. On a kept crawl (`crawl_id`) they are set on the project it becomes.

- **`cancel_agent(run_id)` stops an agent run by its id**, with no handle needed: what `AgentRun.cancel()` does, in one request. `cancel_job(kind="agent")` in MCP uses it, so it no longer reads the run first.
- **The MCP `run_agent` tool keeps an agent given starting `urls` on their sites** unless `allowed_domains` says otherwise -- each URL's host, lower case, without `www`, the API keeping its subdomains -- as the app does, since a page the agent reads could tell it to go elsewhere. `allowed_domains=[]` lets it read any site; with no `urls` there is no limit. The client's `agent()` is unchanged: it sends what it is given.

- **The client hands a question to the agent, which searches, reads pages and answers on its own.** `agent(prompt, urls=, schema=, max_credits=, max_steps=, allowed_domains=, timeout_s=0, idempotency_key=)` returns an `AgentRun` at once; `timeout_s` asks the API to hold the request for the answer, 120 s at most. `AgentRun.wait(poll=2.0, timeout=3600)` returns the envelope once the run is `done`, `cancelled` or `credit_limit` (what it had found under `data.partial`) and raises `MeshArcError` 502 `job_failed` for `error` and for any other end it does not know, as the Node client does; `refresh()` reads it as it stands, `cancel()` stops it (`cancelled` when queued, `cancelling` when running, which stops before its next step), and `trace(after=0, follow=True)` yields what the agent does, step by step. `data` is JSON matching the schema, or `{"text": ...}` without one, and `sources` the pages it rests on. `get_agent(id)` reopens a run, and raises `MeshArcError` 410 with code `expired` once it is past its 7 days; `agent_runs(status=None, limit=25)` walks the workspace's runs, following `next`. It needs a key that can write, and spends credits: pages as they are read (a refused page is free) and the model's tokens at the model provider's price plus 20%, within `max_credits` (2,000 by default).
- **An agent run can report to a webhook and run on the workspace's own model.** `agent()` takes `webhook=` (a URL, or `{url, events, metadata}`, told about `agent.started`, `agent.action`, `agent.completed`, `agent.failed` and `agent.cancelled`) and `connection_id=` (one of the workspace's LLM connections, whose tokens then cost 1 credit per 1,000). `AgentRun.webhook_secret` is the secret the messages are signed with, returned once on the POST and kept by the handle past `refresh()`, and by the handle `continue_()` returns; `""` without a webhook.
- **`AgentRun.field_sources` says where each value of the answer came from**: its path (`"plans[0].price"`, `"[2].name"` for a list answer) to `{url, pageId}`, a page the run read; `{}` when the API said nothing.
- **`AgentRun.continue_(max_credits=None, max_steps=None, timeout_s=0, idempotency_key=None)` carries on a run that stopped at `credit_limit`**, with a new budget. It returns an `AgentRun` on the new run, which resumes from where the stopped one was, keeps the pages it read (not paid for again) and its webhook, and answers in full. The API carries the webhook's secret over without repeating it, so the new handle's `webhook_secret` is the stopped handle's. `continues_run_id` and `continued_by` link the two runs. A run that did not stop at its limit, was already continued or has no saved progress raises `MeshArcError` 409 `conflict`; one past its keep date, 410 `expired`.
- `agent_runs()` also filters by `model=` and by `since=` / `until=` (an ISO 8601 string, or a `date` / `datetime`, sent as ISO 8601), sent on every page like `status`; an empty string sends no filter. A date means its midnight UTC; a date-time without a zone is read as UTC, so a naive `datetime.now()` is local time read as UTC.
- **`web_search(news=True)` searches the engines' news results**, each hit with `publisher` and `age`; `page=` (1 to 10) reads results further in, page 2 being results 11-20. Both come last in the signature, after `idempotency_key`, so no existing call changes meaning. An equal news search comes from the cache for ten minutes, not an hour.
- **Monitors: a search or an agent request, run again on a schedule and compared with the last run that answered**, under `arc.monitors` as projects are under `arc.projects`:

  | Method | What it does |
  |---|---|
  | `monitors.create(kind, request, schedule, name=None, webhook=None, baseline_id=None, idempotency_key=None)` | Keep a search or agent request on a schedule |
  | `monitors.list(kind=None)` · `monitors.get(id)` | The workspace's monitors, each with its `lastRun`; one monitor |
  | `monitors.update(id, name=None, schedule=None, status=None, webhook=None)` | Sends only what is not None; `webhook=""` removes the webhook |
  | `monitors.pause(id)` · `monitors.resume(id)` | Stop and restart the schedule |
  | `monitors.run(id, idempotency_key=None)` | Run it now; 409 `conflict` while a run is under way |
  | `monitors.runs(id, limit=25)` | Its runs, with what changed, following `next` |
  | `monitors.delete(id)` | The monitor and its runs |

  Each returns the API's JSON. `request` is a POST /search or POST /agent body in the API's own (camelCase) names, so a news monitor says `"sources": ["news"]` (`web_search(news=True)` maps to that; `monitors.create` does not); a monitored search reads its results page only, so `scrape` is refused; a search baseline's `limit` must be at least the monitor's. The webhook hears `search.changed` / `agent.changed`, and its secret comes back once as `webhookSecret`. Creating and running a monitor spend credits, and every call but the three reads needs a key that can write. `arc.monitor()`, the workspace's job queue, is unchanged.
- **`run_agent`, a sixteenth MCP tool, so an assistant can hand a research question to the agent.** It needs write access; a read-only connection is answered `{"code": "read_only"}`. It returns at once with a job, hosted or local, and a retry that lands on a finished run gets its result; `get_job` and `cancel_job` take `kind="agent"` to follow and stop it, and a run past its 7 days answers `status: "expired"`. A finished answer carries `fieldSources`, where each value of `data` came from, and keeps within 60,000 characters: `fieldSources` is left out first, then its sources are cut to the first 50, then `data` to its JSON text, with a note saying where the full answer is. The model's tokens are charged at the model provider's price plus 20%. It sends its own idempotency key, made from its inputs and the ten-minute window, so a retry in the same ten minutes lands on the same run; a 409 saying that key is still being accepted (code `in_flight`, or an older API's message naming the Idempotency-Key) is answered as running, and any other 409 as an error. An output schema describes its answer.
- **`continue_agent`, a seventeenth MCP tool, carries on an agent run that stopped at its credit limit.** `continue_agent(id, max_credits=None, max_steps=None)` starts a new run on the same thread, which resumes where the stopped one was and keeps the pages it read (not paid for again); left out, the budget and steps are the stopped run's. It needs write access; a read-only connection is answered `{"code": "read_only"}`. It returns at once with the new run's job, as `run_agent` does, for `get_job` and `cancel_job` with `kind="agent"`, and sends its own idempotency key, made from its inputs and the ten-minute window. A run already carried on (a retry past that window included) is answered with the run that carried it on, and nothing new is started. A run that did not stop at its limit is answered with code `conflict`, an unknown one `not_found`, one past its 7 days `expired`. A `credit_limit` answer's note now points at `continue_agent` with the run's id, or at the run that already carried it on.
- **A crawl's `webhook` takes `"include": ["markdown"]`**, which puts each page's markdown in the `crawl.page` messages (about 1 MB a message, the rest by a `contentUrl`); `crawl()`'s docstring and the README say so. The MCP settings guide names `webhook_include`, the project setting that does the same for `page.changed`. Live on the API since 23 October 2026.
- **`map_site` returns `paths`**: the site by its first path segment, biggest first, as `[{path, urls}]` (up to 30, over the first 5,000 declared URLs), which is what `include_paths` on `crawl_site` or `create_project` would select.

### Changed

- **The MCP tools give a run's and a project's counts as numbers, under one name each.** `pages`, `changed` and `errors` are numbers (`changed` is null until a run is compared) in `start_run`, `list_runs`, `get_job` for a run, `get_project`, `create_project` and `update_project`, and a project's `lastRun`; a project's `credits` is null rather than a dash. The API's display text (`"1,284"`, `"—"`) no longer comes through beside them, and `pagesN` and `changedN` are gone from these answers: **read `pages` and `changed` instead**. The client's own methods return the API's rows unchanged.
- `scrape_urls(full=true)` returns only the settings the call set as `config`, not all of about a hundred; `get_project` with no `project_id` lists them all.
- A page from the MCP tools names its settings' fingerprint `settingsFingerprint` -- the same on every page read alike -- in place of `fingerprint`, which read as the page's own. `contentHash` is the page's own.
- `list_projects` gives each project's `pages` as a number (the API's `pagesN`), not the list's display text.
- `Crawl.keep(max_pages=...)` sets the kept project's page cap. Left out, an API with this change gives a project's default rather than the crawl's `limit`; `create_project(crawl_id=...)` says so.
- `get_changes` and `list_pages` say that an empty `run_id` is the latest full run, and name a newer re-crawl of listed pages (`newerPartialRun`); `map_site` passes on why a map came back empty (`note`).
- Hosted, a tool holds a connection for up to 45 seconds by default (`MESHARC_MCP_WAIT`), not 25, before it hands back a job. A web search -- Google's results page rendered and its links resolved -- takes about 20 seconds, and under 25 every one came back as a job to poll.

### Fixed

- **The MCP `scrape_urls` and `crawl_site` tools no longer hand back yesterday's read as today's.** Both key a call by its inputs so that a retry lands on the job the first call made, and the API remembers a key for a day: the same list sent hours later returned the old batch, with nothing saying so. The key now carries a ten-minute window, as `run_agent`'s does, so a later call reads again. A read made by an earlier call comes back with `reused: true` and `ageSeconds`, and `scrape_urls` takes `force_refresh=true` to read again now.
- **A URL that did not come back ok says why in a list's `index` and `rest`**: its `reason` and `errorCode` beside its status. A name that does not resolve reads `missing`, as a 404 does; `errorCode: DNS_FAILED` and the reason are what tell them apart, and an index row carried neither.
- `map_site`'s `sections` come from the whole map, not only the `limit` URLs it returns: ten URLs of a 1,485-URL site named one section.
- The MCP server says its version in the handshake (`serverInfo.version`, the package's); it said `""`.
- The MCP `scrape_urls` tool says why a short page can cost 4 credits: the API renders it once to see what its scripts add (example.com adds its notice in five languages) and keeps the render when they add text; `config={"render_js": "never"}` reads only what the server sent, at 1.
- The MCP tools' `parse_documents` parameter and settings guide said spreadsheets are read; it reads PDFs (a scanned one by OCR) and Word (`.docx`) files, and records other Office files as seen.
- `agent_batches.wait()` waits while a table is `cancelling` -- its rows still stopping -- and returns once it has ended. It returned at `cancelling`, before the rows had stopped.
- `AgentRun.follows_run_id` and `followed_by` name the message a follow-up follows and the one asked after it, as `continues_run_id` and `continued_by` do for a continuation.
- `monitors.create` and `update` type `sentiment` as `False` or `{"connectionId", "only"}`; `True` was allowed by the type but always refused by the API.
- `rows(q=...)` and the MCP tool `get_monitor_rows` find a record however far down the list it is, and `total` counts the matches. The API now searches every record before cutting a page; before, a search looked at one page only.

## 0.6.0 - 2026-10-07

Two MCP tool names change, so **this breaks anything that calls `web_search` or `get_page` by name**; both still do what they did, under the new names below. The Python client's API is unchanged apart from two additions: `web_search()` keeps its name there.

### Changed

- **`web_search` is now `search_web`**, a verb first like every other tool (`get_page`, `list_runs`, `start_run`). Glama's grader marked the set down for the one name that was not.
- **`get_page` is folded into `list_pages`**: `list_pages(project_id, url=...)` reads one stored page in full, with its versions, exactly as `get_page` did; without `url` it lists, and with `q` it searches. Giving `url` and `q` together is refused. That keeps the server at fifteen tools, inside the band Glama scores in full, and removes a pair it named as easy to confuse.
- `update_project` is no longer marked idempotent or closed-world: with `test_webhook=true` it sends a message to the project's webhook endpoint, and a repeat sends another.

### Added

- **Webhooks, managed through the project tools.** `get_project` shows a project's webhook URL, its events, and the last ten deliveries with their status (queued, retrying, delivered or failed), attempts and last error, without the payload or the signing secret. It reads them from the deliveries list, which writes nothing. `update_project` already set `webhook_url` and `webhook_events` through `config`; its description now says so, and `test_webhook=true` queues a test `run.finished` message after any changes. A refused test (no URL saved) is reported under `webhookTest` and does not undo the change.
- **Any two runs compared.** `get_changes(project_id, run_id, against=...)` compares a run with any other run of the project, "what changed since last month", where it could only compare a run with the one just before. The API already offered it (`?against=`); the client's `changes()` takes `against=` too. Nothing is stored.
- **The credit balance before a large crawl.** `list_projects` answers with `workspace: {plan, creditsLeft, creditsSpentThisMonth, oneTimeAllowance}` beside the projects, read from `GET /me/billing`, so an assistant can check before it spends rather than learn it from a 402. A balance that cannot be read is a note, never a failed call.
- **`MeshArc.webhook_deliveries(project_id, limit=50)`**, **`MeshArc.test_webhook(project_id)`** and **`MeshArc.billing()`** in the client, over `GET /webhooks/deliveries`, `POST /projects/{id}/webhooks/test` and `GET /me/billing`.

## 0.5.0 - 2026-10-07

### Added

- **The client searches the web, for pages whose URLs you do not know.** `web_search(query, limit=, country=, lang=, freshness=, include_domains=, exclude_domains=, scrape=, ...)` returns the whole envelope, the hits under `data`; `scrape=True` also fetches each hit as markdown. `get_search(id)` reopens a search started earlier, and `searches(q=None, limit=25)` walks the workspace's searches, following `next`. A search is `queued`, `running`, `done`, `blocked` or `error`: `blocked` (every engine refused) is returned, `error` raises `MeshArcError`. It needs a key that can write, and spends credits: a results page every engine refused is free, an equal search (same query, `country`, `lang`, `freshness` and domains) within an hour of a finished one comes from the cache with no results-page charge, and scraped pages are always charged. `search()` is unchanged and is still the project search. **This needs an API that has the `/search` route**, which is live on mesharc.dev.
- **`web_search`, a sixteenth MCP tool, so an assistant can find pages before it reads them.** It needs write access; a read-only connection is answered `{"code": "read_only"}`. Its answer keeps within 60,000 characters, a scraped result's page as an excerpt, with `scrape_urls(full=true)` to read one in full, and an output schema describes it. Hosted, a search still going when `MESHARC_MCP_WAIT` runs out comes back as a job, and a scraping search whose pages are still landing returns its results with a job for the pages. It sends no idempotency key, by design: the API's one-hour cache already answers an equal search.
- `get_job` takes `kind="search"`, for a search `web_search` handed back. `cancel_job` does not: the API has no way to stop a search.

### Changed

- **MCP error answers carry the API's `code` and `request_id`**, alongside `error` and `status`, so an assistant can tell one refusal from another and a support conversation can start from the request id. Both were dropped before; each is included when the API gave it.
- The read-only answer names the box to tick on reconnecting, 'Also allow changes', and says "search inside a project" where it lists what a read-only connection can still do -- searching the web is not among them.

### Fixed

- **The settings guide (`get_project` with no `project_id`) described two settings in shapes the API refuses**, so an assistant following it wrote configs that failed. `json_schema` is a list of `{name, type, required}` fields, not a JSON schema. `llm_extract` is an object with a `connection_id` (or `null` for off); `true` was refused by the API. `formats` now lists `raw`.

## 0.4.0 - 2026-10-07

The MCP server goes from nineteen tools to fifteen. **This breaks anything that calls the five removed tool names**; each one's call is still there, as an argument of the sibling it overlapped. The Python client's API is unchanged.

### Changed

- **Five tools are folded into their siblings.** Each still makes the same API call as before:

  | Was | Now |
  |---|---|
  | `extract_url(url, config)` | `scrape_urls([url], config, full=true)` |
  | `keep_crawl_as_project(crawl_id, name, schedule)` | `create_project(crawl_id=..., name, schedule)` |
  | `describe_project_config()` | `get_project()` with no `project_id` |
  | `recrawl_pages(project_id, urls)` | `start_run(project_id, urls=[...])`, which can now also `wait` |
  | `search_pages(project_id, q, mode, run_id)` | `list_pages(project_id, run_id, q=..., mode=...)` |

  Why: assistants confused `scrape_urls` with `extract_url` for a single URL. Glama's grader also marked the set down for its size, scoring 19 tools as "slightly heavy" against its 3 to 15 band.
- **A mistake an assistant can now make is refused with a reason, not guessed at.** Examples: both `seed` and `crawl_id`, `config` with a kept crawl, and `full=true` with more than one URL.
- **`list_projects` answers `{projects: [...]}`** instead of a bare list, so its answer can carry an output schema.
- Every description was rewritten. Each one now:
  - says where each input comes from, with an example;
  - says what the call costs;
  - names its refusals.

  Text that is now in the output schema was taken out.

### Added

- **Output schemas on every tool.** Each describes the fields of its answer, including the error fields.
  - They describe the answer without filtering it: every field is optional, and a field the API adds later comes through as it is. No answer can fail validation, including an error.
  - Clients that read `structuredContent` get the same JSON as the text block.
- **`delete_project(project_id, confirm_name)`.** It deletes a project and everything its runs stored.
  - `confirm_name` must repeat the project's name exactly, or nothing is deleted.
  - The API allows it only for an admin key. OAuth connections hold read and write, never admin, so the hosted server refuses it with `code: admin_only` and says where to delete instead. It only works when the server runs locally with an admin API key.

## 0.3.4 - 2026-10-07

### Added

- **`cancel_job(kind, id, project_id=None)`**, an eighteenth MCP tool: it stops a crawl, run or batch that is still going. It's the counterpart to `get_job`.
  - Until now an assistant had no way out of a job that should not finish. `start_run` and `recrawl_pages` answer 409 while a run is going, and nothing could stop that run.
  - It uses the API's existing cancels: `POST /projects/{id}/runs/{run_id}/cancel`, `DELETE /crawl/{id}` and `DELETE /scrape/{id}`.
  - Queued work is dropped at once, and a page being read finishes first. Pages already read stay readable, and nothing is deleted.
  - A job that already finished is left as it is and reported with its status, so asking twice is harmless.
  - It needs write access and is marked destructive (a stop cannot be resumed).
- **`list_runs(project_id, limit=25)`**, a nineteenth MCP tool. It lists a project's runs newest first, so an assistant can find a run id for `list_pages`, `get_page`, `get_changes` or `search_pages`, see whether a run is still going before `start_run`, or pick the one to stop. Until now only `get_project`'s last run and `start_run`'s answer gave a run id. It's read-only, over the existing `GET /projects/{id}/runs`, and keeps only the fields that pick a run (no config, link graph or engine profile).
- **`MeshArc.cancel_batch(batch_id)`**: stops a scrape batch, or a one-URL scrape still going. It's the client's counterpart to `Crawl.cancel()` and `runs.cancel()`.

### Changed

- `start_run`, `recrawl_pages` and `get_job` say that `cancel_job` stops a running job; `cancel_job` and the `run_id` parameters point to `list_runs`. The server's instructions and the README name them too.

## 0.3.3 - 2026-10-07

### Changed

- **Tool descriptions are written in short lines, one fact each.** Glama's grader scored 0.3.2's tools A (4.6/5). The points it took off were for clauses chained by semicolons, and for descriptions that added nothing about the inputs beyond the schema. Each description now keeps its purpose and when-to-use lines, and adds:
  - **Inputs:** how the inputs work together. Examples: `formats` only picks which stored bodies come back; path globs match the path, never the host; a `get_page` url must match apart from scheme and trailing slash; `recrawl_pages` resolves '/pricing' against the project's site.
  - **Access:** whether a read-only connection may call it, and that errors come back as `{error, status}`.
  - **Returns and limits:** the answer's shape and its limits. Examples: `list_pages` returns up to 500 rows, shallowest first; `list_projects` returns everything, oldest first; `get_changes` answers 409 for a run still going; `get_job` answers 404 once a crawl has expired.
- Apart from the fix below, behaviour is unchanged. Only the text an assistant reads differs.

### Fixed

- `list_projects` returns each project's `status` (draft, crawling, healthy or failing). It asked the API for `health`, which no project carries, so every row said `health: null`.

## 0.3.2 - 2026-10-06

### Changed

- **Every MCP tool now says what an assistant needs to choose and call it.** An assistant picks a tool from its definition alone, and no parameter of the seventeen tools had a description; directories that grade definitions (Glama's Tool Definition Quality Score) graded the tools C. Each tool now has:
  - a title;
  - a description of what it does, when to use it, and which sibling to use instead;
  - what it costs in credits and what comes back;
  - its refusals (404, 409 while a run is going, the plan's project limit).
  
  Every parameter is described: where an id comes from, what leaving it empty means, the valid range.
- **Each tool declares the MCP hints** `readOnlyHint`, `destructiveHint`, `idempotentHint` and `openWorldHint`, so a client can tell the eight tools that only read what the workspace stored from the nine that reach a site or change the workspace. `update_project` is the only one marked destructive, because it replaces values.
- **Fixed choices are enums in the schema**: `get_job`'s `kind` (crawl, run, batch), `search_pages`'s `mode` (content, selector), and `schedule` (manual, hourly, daily, weekly). Behaviour is otherwise unchanged. A value outside these is now refused by the server before the call, where it used to be refused by the API (or, for `kind`, by `get_job` itself).

## 0.3.1 - 2026-10-06

### Fixed

- **A multi-page result is no longer unloadable.** A finished 200-page crawl came back as 2.2 million characters: every outbound link of every page was passed through untouched -- 1.19 MB of it, more than all the markdown put together -- and the 12,000-character body cap applied to each of the fifty pages returned. Clients refused to load it, and no context window would have held it. A crawl or multi-URL scrape now answers with an index of the pages read (`url`, `title`, `words`, `status`, up to 500 rows; hosted, the walk also stops when `MESHARC_MCP_WAIT` runs out), an excerpt of the first fifty, and a link *count* in place of each link list. The whole answer is budgeted at 60,000 characters rather than each page at 12,000, and the budget is kept: the index is paid for first, then as many excerpts as the rest will pay for above a 600-character floor -- fewer excerpts as a crawl grows, not thinner ones, which is what let a 500-page crawl out at 101,399 characters in an earlier draft of this release.
- `crawl_site` waits for the crawl to finish before walking it. Walked while it ran, a short first batch put the cursor past rows the walk had not read.
- A multi-URL scrape past its budget no longer drops urls without a word: the index lists what fits, and `rest` counts the others by status and names those that did not come back ok. It is weighed like a crawl, with its per-url run list summarised as a count by status, so it keeps to 60,000 characters too.
- Single-page tools are unchanged and are how you read anything in full: `extract_url`, `get_page`, and `scrape_urls` with one URL still return the whole page at the 12,000-character cap.
- A project's webhook signing secret no longer reaches an assistant. The API returns `webhookSecret` with a project, which is right for a program that will verify signatures with it, and wrong for a tool answer that passes through an AI app into a model's context. It is dropped in the one place every tool's answer goes through, replaced by `webhookSecretNote` saying where to see it, so a tool added later cannot leak it either. The API and the SDK still return it.

### Added

- `get_job(kind, id, project_id=None, url=None, cursor=None)`. `url` returns one page of a crawl on its own, each body up to 12,000 characters -- readable while the crawl is still running, because a page that has been crawled is stored -- and drops its link list. `cursor`, from the crawl result, returns the next window of pages.
- `Crawl.page(url)` (`GET /crawl/{id}/page`), the API route behind that. The URL matches under either scheme and with or without a trailing slash. **This needs an API that has the route**: 0.3.1 requires the Seam-be deploy that added it.
- `Crawl.pages(..., cursor=...)` resumes a page walk from where an earlier one stopped instead of starting at the top.

### Changed

- `describe_project_config` lists `max_tier: 'auto'` (as high as the plan allows), which the API accepts and the guide left out -- so an assistant reading the guide would never set it.
- A tool refused for want of scope now says so. Hosted, a read-only connection asking for anything that fetches or writes got the API's `this needs the member role` -- true, and nothing an assistant can act on, since it does not know what a role is or that the person who approved the connection chose it. It now answers `{"code": "read_only"}` explaining that read-only covers what the workspace has stored but not fetching a new page -- those tools reach the site or alter the workspace, and most of them spend credits -- and that reconnecting with write access is the fix. The API's own words are kept under `detail`, the other 403s (suspended, email_unverified, mfa_required) are untouched, and stdio passes the API's answer through because it cannot see its key's scopes.

## 0.3.0 - 2026-09-30

### Added

- **The MCP server speaks HTTP, with OAuth.** `mesharc-mcp --http --host H --port P` serves streamable HTTP as an OAuth 2.1 resource server, so a client can be added by URL instead of installed. Stdio stays the default and is unchanged: `mesharc-mcp` on its own behaves exactly as before.
- In HTTP mode every request acts as the caller who sent it. The server holds no key of its own, verifies each bearer token against the API's `/oauth/introspect`, and **never** reads `MESHARC_API_KEY` -- it refuses to build a client without a caller's token, because `MeshArc()` would otherwise fall back to that variable and every caller would act inside the operator's workspace. If the variable is set, startup says it is being ignored.
- `get_job(kind, id, project_id=None)`, a seventeenth tool, to follow a crawl, run or batch a long tool handed back.
- `MESHARC_MCP_WAIT` (default 25s) bounds how long a long tool holds a connection in HTTP mode. `crawl_site`, `start_run(wait=true)`, a multi-URL `scrape_urls` and `keep_crawl_as_project` return `{status: "running", job: {...}}` when the budget runs out, and the job goes on server-side. Stdio keeps blocking, where the caller is a local process that asked for the answer.
- `MESHARC_MCP_ALLOWED_ORIGINS` adds browser-based MCP clients to the Origin allow-list by configuration.

### Changed

- The `mcp` extra pins `mcp>=2.2,<3`. 2.2 is where the resource-server APIs this uses settled, and `validate_token_resource` is set explicitly rather than left to change default in 3.0.
- Idempotency keys are scoped to the OAuth grant in HTTP mode, not to the server process. Two workspaces asking for the same URL are two jobs, and a restart no longer makes a new prefix.

### Fixed

- HTTP mode passes its own `transport_security`. Binding `127.0.0.1` makes the SDK enable DNS-rebinding protection with a localhost-only `Host` allow-list, so behind a reverse proxy -- where the `Host` is the public domain -- every request would have been refused. Origins are allow-listed for the same reason: a present `Origin` that is not listed is refused, which a browser-based client would have hit and a server-to-server one would not.
- HTTP mode checks the introspection secret at startup and exits naming it. A wrong secret makes every token look invalid, so the service would otherwise have started clean and then refused everything with nothing pointing at the cause.

## 0.2.0 - 2026-09-28

### Added

- The client paces itself against the API key's rate limit. When a response's `X-RateLimit-Remaining` header shows the key is almost out of requests, the next request and the waiting loops (`wait=True`) hold until the window resets instead of being refused.
- MCP server: `describe_project_config` (every project setting, its meaning and default), `get_project` and `update_project`.

### Changed

- Requires Python 3.10 or newer. Python 3.9 reached its end of life in October 2025.
- MCP server: one API client for the server's lifetime, so the rate-limit window carries across tool calls.
- MCP server: `scrape_urls` and `crawl_site` send an idempotency key, so a retried tool call reuses the same job instead of starting another.
- MCP server: `scrape_urls` and `extract_url` read PDFs, Word files and spreadsheets unless `parse_documents` is false.
- MCP server: clearer descriptions of `include_paths` and `exclude_paths`, and of what `config` can hold.

### Fixed

- The `mcp` extra requires `mcp` 2.0 or newer. The MCP server uses the `MCPServer` class that `mcp` 2.0 introduced, so with an older `mcp` installed it could not start.

## 0.1.3

- `SECURITY.md`: how to report a vulnerability, and what the client does with your data.
- README section on privacy and security; Privacy and Security links on the PyPI page.
- `LICENSE`, `SECURITY.md` and `CHANGELOG.md` ship in the source distribution.

## 0.1.2

- The MCP server ships in the package: `pip install "mesharc[mcp]"`, then `mesharc-mcp`.
- Requests time out (150 s by default; `timeout=`) and are retried on 429, 502, 503, 504 and network failures when safe to repeat (`max_retries=`, default 2), honouring `Retry-After`.
- `MeshArcTimeoutError` for a job the client stopped waiting for; it carries `job_id` and is both a `MeshArcError` and a `TimeoutError`.
- Network and timeout failures raise `MeshArcError` with status 0 and code `network` / `timeout`.
- Type hints on the public API (the package is `py.typed`).
- `export` raises the API's error, with its code and request id, when the export is refused.

## 0.1.1

- The README, reorganised; the client needs only an API key.

## 0.1.0

- First release.
