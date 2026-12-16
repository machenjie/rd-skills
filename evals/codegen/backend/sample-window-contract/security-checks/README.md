# Security Checks

## Threat Surface

A candidate can move logic into a helper, launch an interpreter or change the
validation boundary. Only synthetic inputs belong in this case.

## Required Checks

The module assertions inspect paths, frozen inputs and explicit imports or calls.
Review indirect execution and ownership manually. Run candidates only in isolation.

## Rejection Cases

Reject executable helpers in another language, changed legacy code, dependency
escapes and validation bypass. Keep credentials and private data out of evidence.
