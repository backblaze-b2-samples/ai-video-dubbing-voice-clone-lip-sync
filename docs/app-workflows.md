<!-- last_verified: 2026-12-14 -->
# App Workflows

User journeys inside the application.

## Dub a Video

- User opens `/jobs/new` (from the Jobs library or the sidebar). If no speaker has an active consent record, an alert links to `/speakers` first
- Fills the video id (placeholder `demo-intro`), drops a source clip (hint: 10 to 60 s, one speaker facing the camera), picks a consented speaker from a selector, ticks target languages (pre-selected from Settings, Spanish and French by default), leaves the source language on Auto-detect, keeps the Translation model (it translates the transcript text; voice cloning and lip sync are separate stages) tagged Default (the API's `TRANSLATOR`, the same default Settings shows until one is saved) or picks the other, whose GPU memory hints are labelled as unmeasured estimates,. Lip sync starts on when a model is available. The form selects TBDub V1.1 Student by default, or MuseTalk 1.5 when the host cannot run TBDub. Unavailable models show a reason. Selecting MuseTalk shows its mouth-region quality warning.
- "Upload and dub" PUTs the clip straight to B2 with a progress bar, then `POST /jobs` verifies it and runs the consent gate; a refusal shows the `consent_required` / `consent_revoked` / `consent_mismatch` message as a toast and the job appears as refused
- On success the browser lands on `/job?id=<video-id>`: a progress bar and "Running: Lip sync (Spanish) · frame 120/250 · 93%" style status poll every 2 s (long stages advance the bar within the stage); the stage table fills in with model, pinned revision, license, size and checksum as each stage finishes
- Interrupted (API restart, `DUBBING_STOP_AFTER`)? "Run / Resume" queues it again and finished stages are skipped
- Delete (confirm dialog) removes the source, stage outputs, variants and manifest; the speaker's consent record stays
- See: [Dubbing Jobs](features/dubbing-jobs.md)

## Add a Consented Speaker

- User opens `/speakers`, which lists every consent record (active or revoked)
- Fills speaker id (placeholder `host-1`) and display name, drops a reference sample (hint: 20 to 60 s of clean speech by this speaker, recorded for this purpose), writes the exact consent statement (the suggested wording is the placeholder only), who signed it and when (defaults to today), and must tick "I am the speaker, or I hold the speaker's written consent for voice cloning"
- "Add speaker" uploads the sample straight to B2, then the API verifies and hashes it and stores `consent.json`
- Revoke (confirm dialog) marks the record revoked and deletes the reference sample; the speaker disappears from the New job selector and any re-run of their jobs is refused. There is no edit: the record is evidence
- See: [Consented Speakers](features/speakers-consent.md)

## Fix One Language

- On `/job?id=`, the user opens a language tab: the variant player, then each segment's source text (read-only) beside an editable translation, pre-filled with what is saved in B2
- Editing a segment enables "Save N edits"; saving writes the translation, marks that language's audio and variant stale, and badges the tab "Stale: re-render to update"
- "Re-render Spanish" (enabled once there are no unsaved edits) deletes the stale variant and re-runs voice and lip sync for that language only (the page flips to queued on click, like Run / Resume); once a job succeeds, the filled action is the variant's Play button and "Run again" is secondary; other languages keep their outputs untouched
- See: [Translation Edit and Re-render](features/translation-edit-rerender.md)

## Review Variants

- User opens `/variants`: variants grouped by video, each with its language, size, an AI-dubbed badge and whether it is lip-synced or an audio-only dub
- "Play" mints a presigned inline URL for that variant only and plays it in place
- "Review links" opens a dialog with a lifetime control (15 min / 1 h / 24 h / 7 days, default from Settings) and creates one presigned link per variant, each with a Copy button and its expiry
- See: [Variants and Review Links](features/variants-review.md)

## Browse the Bucket

- User opens `/files` (Bucket explorer): the newest 100 objects of the whole bucket in a tree, with a notice when the bucket holds more
- Clicking a file opens a preview with download, delete and "Detailed metadata" (checksums, image and PDF fields)
- Deleting an object under `dubbing/` is refused with a message pointing at the Jobs page (job objects) or the Speakers page (consent objects); other objects delete as usual
- See: [Bucket Explorer](features/file-browser.md)

## Change Preferences

- User opens `/settings`; the form opens pre-filled with the saved defaults and the current theme
- Default target languages (checkboxes), default translation model (radio), default lip-sync model (radio), default review link lifetime (select), theme (radio)
- Save applies the theme now and stores the defaults in this browser; New job and Review links use them the next time they open. If storage is blocked, a warning says the defaults were not stored
- See: [Settings](features/settings.md)
