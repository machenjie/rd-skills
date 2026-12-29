# Jetpack Compose Contracts

Load for changes or explicit read-only assessment of Jetpack Compose state,
navigation, lifecycle, side effects, or rendering on Android.
Compose remains Reference-level detail within the Android modifier.

Official Android Developers pages below were accessed on 2026-07-24.

## Compose Decision

- Hoist state to the narrowest owner that needs to read or mutate it.
- Keep durable data ownership outside the composable.
- Separate recomposition-safe rendering from one-time effects, lifecycle work,
  navigation, and external entry handling.
- Choose saveable state only for bounded restorable values; keep durable data in
  its repository owner and bind restoration to current identity.
- Preserve stable item identity for collections in scope.

## Primary Sources

- [State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state)
- [Lifecycle of composables](https://developer.android.com/develop/ui/compose/lifecycle)
- [Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation)
- [Compose performance best practices](https://developer.android.com/develop/ui/compose/performance/bestpractices)

## Source Limits

These rolling pages do not establish the repository's Compose, Kotlin, lifecycle,
or navigation versions, compiler settings, application architecture, measured
device performance, or non-Compose behavior. Kotlin syntax alone must not load
this Reference.
