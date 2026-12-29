# Minecraft mod release rules

These rules cover all first-party mods published through this repository.

- Use three decimal components for every new project version. Use `1.0.0` for a first release, increment the patch for fixes, the minor for features and the major for incompatible changes. For example, `1.2.1` can advance to `1.2.2`, `1.3.0` or `2.0.0`. Use no leading zeros, prefixes, pre-release suffixes or build metadata. Check the latest release before assigning a version.
- Set the same version in the build, NeoForge metadata, JAR filename and release notes. Do not change only the displayed version. Never replace published files in place. Keep old betas available for comparison and restore. The next stable versions after Meadow Market `1.0.0-beta.29` and Draftstone `1.0.0-beta.16` can each be `1.0.0` if still available.
- Use **LivingLegends** as the display name for the project formerly called Legendary Arsenal. Keep the NeoForge ID and resource namespace `legendaryarsenal`, existing registry keys, data paths and dependency IDs. Keep the canonical public filename `LegendaryArsenal-1.21.1-neoforge-X.Y.Z.jar` so older updaters recognize the same project. Do not create a second mod ID or restart its version history.
- Preserve client-only and server-only designations. Leave external dependencies and other authors’ version formats alone. Keep app updates, mod releases, server installation and player pins separate.
- Run `python3 -I tools/publish.py --check` and `python3 -B tools/test_publish.py -v` before updating `mods/`. See the [publishing instructions](README.md#publishing).
