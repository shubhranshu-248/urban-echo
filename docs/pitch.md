# Urban Echo: pitch notes and a 3-minute demo

## The problem in one line

Cities collect complaints, but nobody can tell whether a problem is new, already known, really
fixed, or about to come back. Residents stop reporting because nothing visibly changes.

## The idea

Treat civic problems as **shared histories**, not tickets:

1. Many residents' observations join into one issue without anyone's report being deleted.
2. Every number (severity, confidence, priority) explains itself.
3. "Fixed" is a **claim**: residents get 72 hours to challenge it, a different person verifies
   it, and a watch period reopens fixes that do not hold.
4. Neighbours organise around their area, and the city's performance is published openly.

## 3-minute demo script

| Time | Where | What to say |
| --- | --- | --- |
| 0:00 | Home page | "This is Echo Nagar, a fictional neighbourhood over Nagpur. Every report here is labelled demo data." Point at the live stats. Press **Ctrl+K**, type a category. |
| 0:20 | Any issue | "Eight residents reported this; we kept every report and joined them." Open **Why this priority**: every point is explained. Show the timeline. |
| 0:45 | Report page | Start a report near an existing issue: Urban Echo shows the likely duplicate *before* you file, so residents add evidence instead of noise. |
| 1:05 | Sign in → **Ward office** | One click, no password. The work board: overdue, due soon, on track, waiting for verification. "These are service targets per category." Select two, **Acknowledge**: each step is still checked and logged. |
| 1:35 | Sign in → **Field crew** (phone width) | My jobs, nearest first, directions, residents' photos as "before", fix form with the camera. |
| 1:55 | **Circles** → demo circle | The fix-check walk: claimed fixes nearby, in walking order. "Looks fixed / still there" is what verification runs on. |
| 2:20 | Footer → **Open data** | Scorecards per service, fixes that held, CSV and GeoJSON with no names or free text, and an embeddable widget. |
| 2:45 | Footer → **Developers** | Signed webhooks (simulated, never sent), audit log, OpenAPI. Close: "Install it from the browser; it works offline." |

## What makes it different

- **Verification, not closure.** A fix needs evidence, a public challenge window, separation of
  duties and a watch period. Fixes that don't hold reopen and count against durability.
- **No silent merges.** Reports and issues are separate records; matching is scored and
  explained, and every link is typed.
- **Explainable by default.** Priority, SLA timers and scorecards all say what they count.
- **Privacy by default.** Reporters are never shown publicly, sensitive locations are
  approximate, possible personal information is held for review, circles show a member count
  but never a member list.
- **Honest prototype.** Partner actions, targets, crews and webhooks are simulated and
  labelled; synthetic data is labelled wherever it appears; demo accounts can only touch it.
- **Fast.** The API sits next to the database in Singapore, public reads come from the edge,
  and the app is installable and works offline.

## Likely questions

- **Is this connected to Nagpur Municipal Corporation?** No. It is a student prototype; all
  municipal and partner actions are simulated.
- **Why no AI?** Matching, priority and forecasts are transparent formulas that a ward officer
  can check and tune. AI can come later where it is measurably better and still explainable.
- **What stops spam or abuse?** Rate limits, moderation with reason codes and appeals, a
  personal-information screen, and server-side role checks on every action.
- **How would a city adopt it?** Replace the simulated targets with its citizen charter, connect
  webhooks to its grievance system, and invite resident associations as circles.

## Known limits

English only (i18n-ready); photo uploads in production need a storage bucket; matching and
priority weights are starting assumptions to be evaluated with real data.
