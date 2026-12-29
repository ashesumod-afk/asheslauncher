# AshesLauncher

Release channel for Minecraft Java 1.21.1 mods. Use Java 21, NeoForge 21.1.248 or a compatible later 21.1.x build, and [LDLib2 2.2.53 for NeoForge 1.21.1](https://cdn.modrinth.com/data/B1CBVXHX/versions/Wb3n7vF2/ldlib2-neoforge-1.21.1-2.2.53-all.jar).

## Install or update

[Browse the releases](https://github.com/ashesumod-afk/asheslauncher/releases) or set Arsenal Sync to `ashesumod-afk/asheslauncher`. Arsenal Sync checks the published releases and updates only the project mods you already have. A release may contain only one changed JAR. For a fresh install use the newest published version of each mod you need. Ignore GitHub's automatic source archives.

| Mod | Install on |
| --- | --- |
| Legendary Arsenal | Client and server |
| Meadow Market | Client and server |
| Draftstone | Client and server |
| Loot Studio | Client and server |
| Custom Anvils | Client and server |
| Builder’s Checklist | Client only, with MineColonies and BlockUI |

Farming Valley is registered for future client and server releases under `FarmingValley-1.21.1-neoforge-<version>.jar` (mod ID `farmingvalley`). It requires Meadow Market and Draftstone. Channels without Farming Valley continue to work. Use an Arsenal Sync version that supports this project when its first build is available.

Back up your world. Close Minecraft and stop the server before replacing active JARs. Keep only one version of each mod. Install LDLib2 on both sides. Use matching versions for the shared mods.

## Publishing

A push that changes `mods/` on `main` starts [Publish Arsenal mods](https://github.com/ashesumod-afk/asheslauncher/actions/workflows/publish.yml). Only trusted maintainers should have write access. Put the versioned production JARs in that directory, replacing the older versions. Keep one current build of each project mod. Remove embedded source archives before committing. Never commit tokens, private keys or server configuration.

1. Increase each changed mod's version in its NeoForge metadata and filename.
2. Run `python3 -I tools/publish.py --check` and `python3 -B tools/test_publish.py` with Python 3.11 or newer. These checks are offline.
3. Commit the changed JARs together. The workflow compares versions with public releases, verifies the uploaded sizes and SHA-256 digests in a draft, then publishes the new files together. Reusing the same version for different bytes stops the release.
4. Check the Actions summary. If a transfer was interrupted, rerun the workflow on the same commit to resume a matching draft. Inspect conflicting drafts before retrying.

This workflow uses GitHub's job token. No personal token or DatHost password is required for Actions. Publishing makes JARs available to players. It does not change any game server.
