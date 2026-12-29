# Lifecycle, Scenes, and Background Contracts

Load this Reference only when iOS/iPadOS app or scene lifecycle, restoration,
multiple scenes, or background execution changes or is under explicit read-only
assessment.

Official Apple Developer pages below were accessed on 2026-07-24.

## Lifecycle and State Decision

- Name app-process, scene-session, foreground, background, disconnection, and
  restoration events separately; callbacks are not interchangeable.
- Assign state and one-time effects to a scene, app process, account, or durable
  repository owner before allowing multiple scenes.
- Restore by stable scene and account identity; reject stale navigation, deleted
  records, and duplicate effects.

## Background Decision

- For scheduled work or finite background time, select the declared BackgroundTasks request
  or allowance from eligibility, expiration, cancellation, and retry constraints.
- For background `URLSession` transfers, bind the session identifier and task
  to a durable operation and account. Reconnect with the same identifier on relaunch.
- Save the app delegate's completion handler for that session. Invoke it on the
  main thread after pending delegate events and related updates finish.
- Treat exact launch time, duration, and completion as unsupported assumptions.

## Primary Sources

- [Managing your app's life cycle](https://developer.apple.com/documentation/uikit/managing-your-app-s-life-cycle)
- [Supporting multiple windows on iPad](https://developer.apple.com/documentation/uikit/supporting-multiple-windows-on-ipad)
- [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks)

Background transfer sources checked on 2026-12-26

- [Downloading files in the background](https://developer.apple.com/documentation/foundation/downloading-files-in-the-background)
- [Background session event delivery](https://developer.apple.com/documentation/foundation/urlsessiondelegate/urlsessiondidfinishevents%28forbackgroundurlsession%3A%29)

## Source Limits

These rolling pages do not establish repository lifecycle adoption, registered
task identifiers, permitted execution time, supported OS/SDK/deployment range,
actual scheduling, restoration design, or device coverage.
