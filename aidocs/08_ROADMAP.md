# 08 · Roadmap — what's not built yet

Ordered by leverage (highest first). Each item lists what's involved so you can scope it before pitching.

## 0 · Already built (was on this list)

- ✅ **Project + Milestone + Label model.** Tabdeal-style E2E project workflow. CLI verbs for project/milestone/label CRUD. Briefing surfaces upcoming milestones.
- ✅ **Full chat-coverage CRUD.** Edit/drop/renegotiate verbs for every entity. Person/event/prep-rule add via CLI.
- ✅ **Google Drive integration scaffold.** `gdrive-auth`, `gdrive-find`, `gdrive-doc`, `report-yesterday`. Needs OAuth client + daily-report-sheet config to activate.
- ✅ **Microsoft 365 integration scaffold.** `ms365-auth`, `inbox`, `draft-email`, `calendar-sync`. Needs Entra app registration to activate.
- ✅ `/khadang-weekly-sync` and `/khadang-inbox` skills.

## 1 · GitLab integration (highest leverage)

**Why:** auto-populates two of the briefing's most important sections (reviews, deploy-gate prep) using data Bahram already has at gitlab.com/AmirRezaFathi/.

**Scope:**
- New module `core/integrations/gitlab.py` with two pulls:
  - `pull_assigned_review_requests()` → for each MR where Bahram is a reviewer and not yet approved by him, create or update a `ReviewRequest`.
  - `pull_authored_mrs()` → for each MR Bahram authored that's open, check approval + CI status. Used to mark prep items satisfied for the daily deploy gate.
- Uses the existing HTTPS token in `~/.git-credentials` (no new auth).
- Triggered from `khadang sync` (new CLI verb) and `scheduler.ensure_today_and_tomorrow()`.
- Project list pulled from `~/.claude/agents/git-manager.md` (tdma, tmwm, dwh, tabdeal-wallet-handler, tabdeal-network-handler, api_switcher).

**Risks:**
- GitLab API rate limits — cache responses for 5 min.
- MR titles can be long — truncate to fit the renderer's 60-char width.
- Bahram might not want every cross-squad review tracked — add a `--squads blockchain,infra` filter.

**Estimate:** 1 sitting.

## 2 · Microsoft 365 calendar + Teams (highest pain to set up)

**Why:** would eliminate manual `EventOccurrence` creation for ad-hoc meetings and let khadang surface incoming Teams messages from key people (Mohsen, Amirreza, Hassan) as potential commitments.

**Scope:**
- OAuth 2.0 flow with the Microsoft Graph API (one-time setup; tokens persist in `~/.config/khadang/ms365.json`).
- Calendar pull: every `khadang sync` fetches events for today + tomorrow, upserts as ad-hoc `EventOccurrence`s (with `recurring=None` so the scheduler doesn't fight them).
- Optional: Teams chat pull for the 4 key people, surface new messages as draft notes for Bahram to confirm.

**Risks:**
- OAuth setup is friction. Make it a one-time `khadang ms365-auth` command that opens a browser.
- Don't push events back into MS365 — read-only.
- Tabdeal IT/InfoSec might block third-party Graph apps; check first.

**Estimate:** 2-3 sittings.

## 3 · Google Drive — daily report sheet automation

**Why:** Bahram updates a "yesterday/today" sheet daily as part of standup prep. khadang already knows yesterday's done tasks; it could write the row for him.

**Scope:**
- OAuth flow with Google Sheets API.
- `khadang report-yesterday` reads completed tasks + delegations updated + reviews done from yesterday, writes a row to the configured sheet.
- `khadang report-today` writes today's scheduled tasks.
- Sheet ID + cell layout configured per user (Bahram provides it once).

**Estimate:** 1-2 sittings (after #2 establishes OAuth pattern).

## 4 · APScheduler nags — proactive reminders

**Why:** khadang is pull-based today. If Bahram doesn't run it at 10:00, he might miss the deploy gate.

**Scope:**
- `apscheduler` running inside a `khadang daemon` process.
- Job 1: every workday at 09:00, send a desktop notification with the briefing's "DO NOW" + "AT RISK" sections.
- Job 2: every workday at 13:30, check for unresolved prep items due in the next 60 min; nag if any exist.
- Optional: Telegram bot integration (the `claudeclaw:telegram` skill suggests infrastructure exists).

**Risks:**
- A daemon means process supervision (systemd user unit). Bahram doesn't love operational complexity.
- Notification fatigue if too noisy — start with 2 nags/day, no more.

**Estimate:** 2 sittings.

## 5 · `khadang chat` built-in command

**Why:** today, Bahram has to open Claude Code separately and type `/khadang-chat`. A built-in `khadang chat` command that shells into Claude Code with the right skill already loaded would be one keystroke instead of three.

**Scope:**
- Wrapper that spawns `claude code --skill khadang-chat` (or whatever invocation syntax exists).
- Pre-loads `khadang state` into the session context.

**Estimate:** 1 sitting; blocked on confirming Claude Code's invocation interface.

## 6 · Web admin polish (low priority)

**Why:** Bahram does most operations via CLI. Bulk edits (resequencing the week, archiving notes) are awkward in CLI but fine in admin. Django admin already exists; mostly needs:

- `list_display` polish (already partly done).
- Save-and-edit-next on Task/Commitment changelist.
- Filter sidebars by `to_person`, `urgency`.

**Estimate:** 1 sitting.

## 7 · Recurrence editor in CLI

**Why:** today, changing a `RecurringEvent`'s start time means editing `seed.py` or using Django admin. Both are awkward.

**Scope:**
- `khadang event-add "<name>" --weekdays sat,sun,mon --at 11:00 --duration 60`.
- `khadang event-edit <id> --at 13:00`.
- `khadang prep-rule-add <event-id> "<title>" --minutes-before 60 [--blocking]`.

**Estimate:** 1 sitting.

## 8 · Multi-week vision dashboard

**Why:** Bahram asked about 3- and 6-month vision tracking but the current model has only `Goal.horizon`. There's no time-series view.

**Scope:**
- `khadang vision` command shows active goals grouped by horizon, with the count of commitments / tasks linked to each.
- Requires adding explicit M2M `Goal.commitments` and `Goal.tasks`.
- Weekly check-in command (`khadang vision-review`) on Wednesdays after retro.

**Estimate:** 1-2 sittings.

## 9 · Tests

**Why:** as features land, regressions in the briefing become possible. The briefing is the headline output; a regression there is felt immediately.

**Scope:**
- `core/services/tests/test_briefing.py` with snapshot tests on `build_briefing()` for fixed-time fixtures.
- `core/services/tests/test_scheduler.py` for occurrence idempotency.
- No CLI tests (Typer's testing framework works, but Typer apps are mostly trivial dispatch).

**Estimate:** 1 sitting per service.

## What's deliberately not on the roadmap

- **Multi-user / multi-tenant.** khadang is Bahram's. If others want it, fork.
- **Mobile / web UI.** Bahram is terminal-first. Don't dilute.
- **AI inside khadang (without Claude Code).** Calling the Anthropic API directly would duplicate Claude Code's role and add costs. Stay with skills.
- **Sync to external "task managers" (Jira, Asana, etc.).** Tabdeal uses Teams + Google Drive + GitLab. Adding a fourth tool is a step backward.
- **Push notifications via mobile.** Out of scope for a personal terminal tool.
