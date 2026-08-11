# CHANGELOG

The format is based on [Keep a Changelog](https://keepachangelog.com/), and this project adheres to [Semantic Versioning](https://semver.org/).

<!--

Unreleased

## version_tag - YYYY-DD-mm

### Added

### Changed

### Removed

-->
## 1.0.1 - 2026-22-07

- Fix maptool unload #45
- Fix image viewer being visible at QGIS startup #37

## 1.0.0 - 2026-05-06

- First stable release
- Add languages support (cy, da, de, el, es, it, nl, nn, pt, tr): thanks to the community translators!
- Fix navigation buttons
- Displaying the Panoramax panel in edit mode  

## 0.4.0 - 2025-09-29

- Calling metacatalog to get pictures
- Open metacatalog layer to layer panel
- Add some metadata to pictures (author, date, license)
- Display metadata in viewer with hyperlinks

## 0.3.1 - 2025-09-15

- Fix problem with scr transformations

## 0.3.0 - 2025-09-15

- Add integrated viewer for immersive views

## 0.2.1 - 2024-05-16

- Fix incompatible pipe (`|`) operator with QGIS's minimum Python version (3.9)
- Use the most-voted new logo proposed in #27
- Update plugin's metadata with new project URL
- Update dependencies

## 0.2.0 - 2023-08-03

- Generate an alias sluguifying the instance name
- URL Validator - RFC compliant
- Button and request to check token validity
- Button and logic (web browser opening) to associate the token with user account
- Request to download token (using QgsFileDownloader)
- Addition of a form UI (entry of the instance url and button for flow authentication)

## 0.1.0 - 2023-07-28

- First release
- Generated with the [QGIS Plugins templater](https://oslandia.gitlab.io/qgis/template-qgis-plugin/)
