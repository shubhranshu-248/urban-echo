# ADR 0005: Lifecycle, verification and moderation (Milestone 4)

Date: 2026-12-10. Status: accepted.

## One transition table

`lifecycle/state_machine.py` lists every allowed status change: source states, target,
who may do it (role or `system`) and whether a reason is required. All status changes go
through `apply`, which writes a `status.changed` event with the action name, so the
timeline and the audit trail are the same data. A random-walk test (3,000 random
actions by random actors) checks that nothing leaves the table and that nothing reaches
"verified" without a fix claim. Admins may take any human step but never system steps.

## Verification (U9 B)

- A fix claim (`resolutions`) carries a note and optional photos, and opens a 72-hour
  public challenge window. "Resolution submitted" never shows the "Fix verified" label.
- A moderator verifies after the window closes, or earlier once 2 residents (not the
  resolver) report "looks fixed". The person who submitted the fix can never verify it,
  whatever their role.
- "Needs more evidence" and "partially resolved" send the issue back to in progress
  with a required reason. A resident's "still there" during the window marks the claim
  disputed and does the same automatically.
- Verified issues enter a watch period (the category's `watch_days`). A "still there"
  report reopens the issue; otherwise it closes. Closing runs lazily (at most every five
  minutes, on reads) because the serverless deployment has no scheduler; admins can also
  call `POST /api/v1/admin/sweep`.

## Moderation (U16 B) and notes (U14 B)

The queue shows held reports first, then by issue priority and age. Decisions use reason
codes, and are audited. Moderators cannot moderate their own reports. A reporter can
appeal a rejection once; a different moderator decides it. Typed context notes go
through the same privacy screen as reports and are held when it trips.

## Admin bootstrap

`UE_SEED_ADMIN_EMAIL` promotes that existing account to admin on the next deploy; admins
then assign roles from the Workspace.
