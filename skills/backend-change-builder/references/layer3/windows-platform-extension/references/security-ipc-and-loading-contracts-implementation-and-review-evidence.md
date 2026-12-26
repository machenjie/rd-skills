# Security, IPC, and Loading Implementation and Review Evidence

Load this Reference only when triggered and a current verifiable prior Windows security, IPC, and loading
boundary requires implementation or review evidence. Accept a current Brief decision, explicit requirement, accepted contract, or settled code and tests (never the change under review).

## Required Decision Input

- Consume the accepted decisions for affected principal/session, privilege/container,
  secret, IPC, or DLL boundaries.
- Record absent mechanisms without expanding authority.
- Return routing changes to the owning coordinator or session.

## Implementation and Review Evidence

- Exercise relevant denied elevation, AppContainer, user/session, secret, IPC, or
  DLL-loading paths from those decisions; preserve negative proof for each affected boundary.
- Prove recovery does not broaden scope, expose secrets, or silently lower trust.

## Required Record

Return an evidence record, proof limit, and validation plan for failure behavior
and residual risk.
