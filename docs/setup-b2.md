# Set up Backblaze B2

This sample needs one private bucket, one application key and one CORS rule. Backblaze's docs
cover the generic steps: [Create and Manage Buckets](https://www.backblaze.com/docs/cloud-storage-create-and-manage-buckets),
[Create and Manage App Keys](https://www.backblaze.com/docs/cloud-storage-create-and-manage-app-keys)
and [Install the B2 Command-Line Tool](https://www.backblaze.com/docs/cloud-storage-command-line-tools).

Use a bucket for this sample only. The app writes everything under `dubbing/`, but its Bucket
explorer lists and can delete any object in the bucket, so the key is limited to the bucket,
not to a prefix.

Below, `<bucket>` is your bucket name.

## Key

| Variables | Capabilities | File name prefix | Used for |
|---|---|---|---|
| `B2_APPLICATION_KEY_ID`, `B2_APPLICATION_KEY` | `listBuckets`, `listFiles`, `readFiles`, `writeFiles`, `deleteFiles` | none (whole bucket) | Signs the browser's direct uploads, stores every stage output, variant and manifest, serves review links, and lists and deletes objects in the Bucket explorer |

Copy `.env.example` to `.env` (`pnpm run setup` does this) and set the two variables to the key
ID and secret, plus `B2_BUCKET_NAME` and `B2_REGION` (the part of the bucket's Endpoint between
`s3.` and `.backblazeb2.com`, for example `us-west-004`).

## CORS

The browser uploads source videos and reference samples straight to the bucket with presigned
URLs, so the bucket needs a CORS rule that allows your web origin. Set it with the CLI, as
shown under [B2 CLI](#b2-cli). For a deployed web app, add its origin to `allowedOrigins`.

## Web console

Create the bucket as **Private**. Then open Application Keys, click Add a New Application Key
and fill in:

| Field | Value |
|---|---|
| App key name | `ai-video-dubbing` |
| Allow Access to Bucket(s) | `<bucket>` |
| Allow List All Bucket Names | off |
| Access type | Read and Write |
| File name prefix | leave empty |
| Duration (seconds) | optional: the key expires after it |

Click Create New Key and copy the key ID and the secret right away: the console shows the
secret only once.

Backblaze's docs do not say which capabilities each access type grants. Check the key with
`b2 key list --long` and, if it does not match the table, create it with the CLI instead. The
CORS rule is always set with the CLI.

## B2 CLI

Authorize the CLI with your master application key, once, for this setup only; the sample
itself uses only the key above. In the web console, under B2 Cloud Storage, click Application
Keys: the Master Application Key section has the Generate New Master Application Key button.
The console shows the master key only when it is generated, so use the key ID and key you
saved. **Generating a new master key invalidates the previous one**, so anything still using
the old one stops working.

Run these where `B2_APPLICATION_KEY_ID` and `B2_APPLICATION_KEY` are unset (a new terminal,
not one that loaded this sample's `.env`): the `b2` CLI reads the same variables and would
silently act with the sample's narrow key.

`b2 account authorize` prompts for the key ID and key, which keeps them out of shell history:

```bash
b2 account authorize
```

Create the bucket with the CORS rule for the local web app at `http://localhost:3000`, once:

```bash
b2 bucket create --cors-rules '[{"corsRuleName":"dubbing-direct-upload","allowedOrigins":["http://localhost:3000"],"allowedOperations":["s3_get","s3_head","s3_put"],"allowedHeaders":["content-type","authorization"],"exposeHeaders":["etag"],"maxAgeSeconds":3600}]' <bucket> allPrivate
```

If the bucket already exists, set the rule with `b2 bucket update` instead. It replaces every
CORS rule on the bucket:

```bash
b2 bucket update --cors-rules '[{"corsRuleName":"dubbing-direct-upload","allowedOrigins":["http://localhost:3000"],"allowedOperations":["s3_get","s3_head","s3_put"],"allowedHeaders":["content-type","authorization"],"exposeHeaders":["etag"],"maxAgeSeconds":3600}]' <bucket>
```

Then create the key. The command prints the key ID and the secret, shown only once: copy both
into `.env` right away.

```bash
b2 key create --bucket <bucket> ai-video-dubbing listBuckets,listFiles,readFiles,writeFiles,deleteFiles
```

`b2 key list --long` shows the key's bucket, prefix and capabilities. When setup is done,
`b2 account clear` removes the cached authorization, so the master key is no longer stored on
this machine.

## If it does not work

| What you see | Likely cause | What to do |
|---|---|---|
| The upload progress bar stops and the browser console shows a CORS error | The bucket has no CORS rule for the origin the web app runs on | Run the `b2 bucket update` command above with that origin in `allowedOrigins` |
| `AccessDenied` (HTTP 403) on startup or in the Bucket explorer | The key is missing a capability from the table, or it was created for another bucket or with a file name prefix | Compare `b2 key list --long` with the table and create the key again with the CLI |
| `SignatureDoesNotMatch` or `InvalidAccessKeyId` (HTTP 403) | In `.env`, the key ID and its secret are swapped, mistyped or from different keys | Copy both values again; if the secret is lost, create the key again, since B2 shows it only once |
| `pnpm dev` stops with `.env is missing required B2 variables` | `.env` is not filled in | Fill in every variable in `.env` and start again |
| The `b2` CLI is refused, or acts with an unexpected key | `B2_APPLICATION_KEY_ID` and `B2_APPLICATION_KEY` are exported in this shell, and the CLI uses them instead of the master key | Open a new terminal, or run `unset B2_APPLICATION_KEY_ID B2_APPLICATION_KEY`, then `b2 account authorize` again |
| `no such file or directory` after pasting a command | A placeholder such as `<bucket>` was pasted without your value | Replace every `<...>` with your own value |
