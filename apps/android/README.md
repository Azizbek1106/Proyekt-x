# CIBER TRADE for Android (native)

Kotlin and Jetpack Compose. Five sections. Without a server it shows sample data that says so; with the address of
your own CIBER TRADE server it reads prices and candles from there. It only reads: there is no way to trade.
Decisions: [ADR-012 to ADR-017](../../docs/ciber-trade/DECISIONS.md). State of every feature:
[FEATURE_MATRIX.md](../../docs/ciber-trade/android/FEATURE_MATRIX.md).

```
./gradlew test                 # rules, view models, whole app on Robolectric
./gradlew :app:lintDebug
./gradlew :app:assembleDebug   # app/build/outputs/apk/debug
```

Needs JDK 17 or newer and the Android SDK (or push: GitHub Actions builds it, `.github/workflows/android-native.yml`).

| Module | Holds |
|---|---|
| `core/common`, `core/domain` | data states, money, markets, rules. Pure Kotlin |
| `core/sample` | labelled sample data, used only while no server is connected |
| `core/network` | the connection to the server: address check, HTTP, prices and candles. Read-only |
| `core/data` | the user's choices (DataStore), and the switch between sample and server |
| `core/designsystem`, `core/ui` | tokens and components; texts and shared parts of screens |
| `feature/*` | one section each; features never depend on each other |
| `app` | start, navigation, language, button voice, `AppContainer` (the one place that chooses data sources) |

## Button voice

`tools/voice/phrases.json` lists what the buttons say. Record all phrases of a language in one ElevenLabs file with long
pauses between them, then run `python3 tools/voice/make_voice.py recording.mp3 uz` (needs ffmpeg). The switch in the
profile appears only for languages that have a complete set. The voice repeats what the user did; it never speaks a
verdict, a price or a trade.
