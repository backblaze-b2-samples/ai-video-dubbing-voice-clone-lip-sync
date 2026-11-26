# Product

## Users

Localization and media engineers who dub their own video libraries with open
models on a single GPU and must keep every intermediate traceable: which model
and revision produced each line of audio, which consent record the voice was
cloned under, and which translation a variant was rendered from. Secondary
users are AI coding agents and developers who adapt this sample to their own
dubbing pipeline.

## Product Purpose

Dub a source video into several languages with open models (Whisper
large-v3-turbo, MADLAD-400 or M2M100, MeloTTS with OpenVoice V2, MuseTalk 1.5),
cloning a voice only from a consented reference sample, and keep the source,
every stage output and each language variant in Backblaze B2 under one job with
a manifest. Success = a reviewer can fix one translated line and re-render only
that language, every variant is visibly labelled AI-dubbed, and an interrupted
job resumes from what B2 already holds.

Out of scope: real-time dubbing, multiple speakers per video, hosted dubbing or
voice APIs, fine-tuning, user accounts, publishing to video platforms, and any
model whose license restricts commercial use.

## Maturity and Support Boundary

This is a maintained open-source sample, not a hosted product. It is built with
production-minded controls, but adopters own product-specific validation,
security, deployment, operations and the license review of every model they
run. Repository defects and feature requests go through the public GitHub issue
tracker; B2 account, billing, service, and API questions go through Backblaze
Support. The sample is not covered by the Backblaze service level agreement,
and no SLA is provided for the repository software.

## Brand Personality

Precise, careful, quietly professional. The interface reads like a production
tool for media engineers: stage timelines, checksums, pinned revisions and
consent records are first-class, not hidden. Synthetic media is always named as
such (the AI-dubbed label is everywhere a variant appears).

## Anti-references

- **Magic-button demos.** No "dub anything instantly" framing; every stage, model
  and checksum is visible.
- **Hidden provenance.** A variant without its consent record, model revision or
  AI label is a defect.
- **Generic AI/SaaS slop.** No gradient text, hero metrics or decorative motion.

## Design Principles

- **Consent before capability.** No voice is cloned without a stored consent
  record, and the UI makes the gate visible.
- **Traceability by default.** Every artifact is in B2 with a checksum and the
  model revision that produced it.
- **Fix the smallest thing.** Editing one language never re-renders the others.
- **Every state is designed.** Loading, empty, refused, failed and partial jobs
  each say what happened and what to do next.

## Accessibility & Inclusion

Target **WCAG 2.1 AA**. Body text ≥ 4.5:1, visible focus indicators, full
keyboard navigation, labelled form controls (including the consent checkbox and
every translation segment), and a `prefers-reduced-motion` alternative for
every animation. Full light and dark theme parity.
