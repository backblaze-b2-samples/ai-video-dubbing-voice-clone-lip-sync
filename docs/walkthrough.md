# Walkthrough

Follow these steps from a fresh clone to dub one short clip into Spanish and French with a
cloned, consented voice, then fix one language and share the result. The test inputs are in
[`examples/`](../examples/): an AI-generated fictional speaker, not a real person (see
[ASSETS.md](../ASSETS.md)).

## 1. Set up and start the app

Create the bucket, the key and the CORS rule as described in [docs/setup-b2.md](setup-b2.md).
Then install the app; this also copies `.env.example` to `.env`:

```bash
pnpm run setup
```

Fill in `B2_APPLICATION_KEY_ID`, `B2_APPLICATION_KEY`, `B2_BUCKET_NAME` and `B2_REGION` in
`.env`. Install the model stack once (it builds the lip sync dependencies from source and
downloads the pinned weights):

```bash
pnpm models:setup:local
```

Start the web app with an API that runs the models:

```bash
pnpm dev:models
```

On a Linux host with an NVIDIA GPU, follow the [GPU host runbook](../infra/gpu-vm/README.md)
instead, which installs the API and models with `bash infra/gpu-vm/setup.sh` and adds TBDub
V1.1 Student lip sync.

Expected: The web app answers on `http://localhost:3000` and the API docs on
`http://localhost:8000/docs`.

## 2. Get the test inputs

Find the two input folders: `examples/source-video/` holds `source-video.mp4`, a 17-second
English clip of one speaker facing the camera, and `examples/consent-reference/` holds
`reference-voice.wav`, a 27-second sample of the same synthetic voice.

Expected: You have one source video and one reference voice sample ready to upload.

## 3. Add a consented speaker

Open "Speakers". Under "Add a consented speaker", enter "Speaker id" `demo-speaker` and
"Display name" `Demo Speaker`, and drop `examples/consent-reference/reference-voice.wav` on
the reference sample area. In "Consent statement" enter
`Synthetic voice generated for testing this sample; no real person's voice is used.`, enter
a name in "Signed by", keep "Signed at" as today, tick the consent confirmation checkbox
and click "Add speaker".

Expected: A toast confirms that `demo-speaker` was added with a consent record, and the
speaker shows under "Consent records" with the "Active" badge.

## 4. Dub the source video

Open "New job". Enter "Video id" `demo-intro` and drop `examples/source-video/source-video.mp4`
on the source video area. Under "Speaker" pick `Demo Speaker (demo-speaker)`, keep "Spanish"
and "French" ticked in "Target languages", keep "Source language" on "Auto-detect" and keep the
default "Translation model". Keep "Lip sync" on: "Lip-sync model" is "TBDub V1.1 Student" on a
CUDA host with the TBDub runtime and "MuseTalk 1.5" otherwise. Click "Upload and dub".

Expected: The upload progress bar fills, then the job page opens with a progress bar and a
"Running" status that names the current stage and language. The stage table fills in with
each stage's model, pinned revision, license, size and checksum, and the status badge ends
at `succeeded`. Measured stage times and GPU memory for a 10-second clip are in
[docs/verification.md](verification.md#results-on-the-reference-gpu).

## 5. Play the dubbed variants

On the job page open the "Spanish" tab and click its play button, then do the same on the
"French" tab.

Expected: Each tab plays its variant with the cloned voice, and shows the "AI-dubbed" and
"Lip-synced" badges.

## 6. Fix one translated segment and re-render that language

On the "Spanish" tab, change the text of one translated segment, click the save button
(it counts your edits), then click the re-render button for Spanish.

Expected: The tab shows "Stale: re-render to update" until the re-render starts, a toast
says only Spanish is re-rendering, and only the Spanish voice and lip sync stages run again.
The French stage records keep their checksums.

## 7. Share review links

Open "Variants", click "Review links" on the `demo-intro` group, pick a lifetime such as
"1 h" and click the create button, which names that lifetime. Click "Copy" next to a link and open it in a
new browser tab.

Expected: One presigned link per language, each with its expiry, and the copied link plays
the variant in the browser.

## 8. Check the stored outputs in B2

Open "Bucket explorer".

Expected: The job's objects are listed under `dubbing/`: the consent record and reference
sample under `dubbing/consent/demo-speaker/`, the stage outputs under
`dubbing/jobs/demo-intro/`, the variants under `dubbing/variants/demo-intro/` and the manifest
at `dubbing/manifests/demo-intro.json`.
