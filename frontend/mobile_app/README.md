# CareGrid Mobile

The mobile app serves beneficiaries, restaurants and sponsors; the web gateway is for NGO, laboratory, pharmacy and administrator accounts.

## Connect to the deployed CareGrid API

```sh
flutter pub get
flutter run --dart-define=CAREGRID_API_URL=https://care-grid.duckdns.org/api/mobile/v1/
```

## Android test APK

GitHub Actions **Flutter mobile validation** publishes the signed test APK (not a Play Store release). To build on a machine with Flutter and the Android SDK:

```sh
flutter create --platforms=android --project-name caregrid_mobile --no-pub .
flutter pub get
flutter build apk --release --dart-define=CAREGRID_API_URL=https://care-grid.duckdns.org/api/mobile/v1/
```

The output is `build/app/outputs/flutter-apk/app-release.apk`. The project uses its existing debug-key signing configuration for test installs; a previously installed copy signed with a different local test key must be uninstalled before installing this APK. Do not publish this test APK to the Play Store.

## iPhone / iOS

The repository contains the branded AppIcon asset catalog and the user-provided logo mark as the launcher master. The existing platform-generation process is retained so developer-specific Xcode signing stays local. On a Mac, run:

```sh
# Only if the Xcode project is not present:
flutter create --project-name caregrid_mobile --platforms=ios --no-pub .
flutter pub get
python3 tool/app_branding.py
flutter run --dart-define=CAREGRID_API_URL=https://care-grid.duckdns.org/api/mobile/v1/
```

The branding script validates every generated icon size and opacity and sets the home-screen label to CareGrid without changing your bundle identifier or development team. Run it for an existing iOS project too. The original full logo remains available in the app; the home-screen icons use its cropped mark to stay readable at small sizes.
